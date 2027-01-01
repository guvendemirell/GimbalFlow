"""Independent video measurements for the bundled test chart only."""

import subprocess as sp
import numpy as np
import os


def decode(ff, video):
    raw = sp.check_output(
        [
            ff,
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(video),
            "-an",
            "-vf",
            "fps=30,scale=640:360:flags=area,format=gray",
            "-frames:v",
            "120",
            "-f",
            "rawvideo",
            "-",
        ],
        stderr=sp.PIPE,
        creationflags=sp.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    if len(raw) != 120 * 360 * 640:
        raise ValueError("Örnek klip 120 kareye çözülemedi.")
    return np.frombuffer(raw, np.uint8).reshape(120, 360, 640)


def measure(ff, video):
    frames = decode(ff, video)
    # Weighted centre of the dark stripe. Fit out per-frame tilt for curvature.
    # Locate the black core by its two white borders to reject dark windows.
    crop = frames[:, 8:-8, 286:354].astype(np.float32)
    sums = np.cumsum(crop, axis=2)
    contrast = (
        sums[:, :, 19:]
        - sums[:, :, 13:-6]
        - 2 * (sums[:, :, 13:-6] - sums[:, :, 6:-13])
        + sums[:, :, 6:-13]
        - sums[:, :, :-19]
    )
    core = 10 + np.argmax(contrast, axis=2)
    dark = np.maximum(0.0, 148.0 - crop) * (abs(np.arange(68) - core[:, :, None]) <= 5)
    area = dark.sum(2)
    if (area < 300).any():
        raise ValueError("Test çizgisi bulunamadı.")
    x = (dark @ np.arange(68)) / area
    u = np.arange(x.shape[1]) - (x.shape[1] - 1) / 2
    mid = x.mean(1)
    residual = x - mid[:, None] - (x @ u)[:, None] * u / (u @ u)
    # Subpixel edge of the light curb, measured independently of camera estimates.
    profile = np.median(frames[:, 304:344:1, ::3], axis=2).astype(float)
    grad = -np.diff(profile, axis=1)
    k = np.argmax(grad[:, :34], axis=1)
    if (grad[:, :34].max(1) < 30).any() or k.min() < 2 or k.max() > 32:
        raise ValueError("Yol kenarı bulunamadı.")
    ix = k[:, None] + np.arange(-2, 3)
    weights = np.maximum(0.0, np.take_along_axis(grad, ix, axis=1))
    pos = (weights * ix).sum(1) / weights.sum(1)
    return np.array([np.std(pos), np.std(mid), np.sqrt(np.mean(residual**2))])


def compare(ff, src, dest):
    before, after = measure(ff, src), measure(ff, dest)
    names = ["Dikey sarsıntı", "Yatay sarsıntı", "Çizgi eğriliği"]
    lines = ["Örnek video testi   ·   640 × 360 ölçeğinde"]
    for name, a, b in zip(names, before, after):
        pct = 100 * (1 - b / a)
        lines.append(
            f"{name}   {a:.2f} → {b:.2f} px   (%{abs(pct):.0f} "
            + ("azalma" if pct >= 0 else "artış")
            + ")"
        )
    if np.any(after >= before * 0.8):
        lines.append("Uyarı  •  En az bir ölçümde iyileşme %20’nin altında.")
    return "\n".join(lines)


def pan_measure(frames, tick=lambda: None):
    """Estimate frame-to-frame change in velocity independently of the export plan."""
    import cv2 as cv

    h, w = frames[0].shape
    center = np.array([w / 2, h / 2])
    motion = []
    for prev, frame in zip(frames, frames[1:]):
        tick()
        pts = cv.goodFeaturesToTrack(prev, 260, 0.025, 13, blockSize=4)
        if pts is None:
            raise ValueError("Referans noktası yok.")
        q, mask, err = cv.calcOpticalFlowPyrLK(
            prev, frame, pts, None, winSize=(27, 27), maxLevel=2
        )
        valid = (mask[:, 0] > 0) & (err[:, 0] < 40)
        if valid.sum() < 12:
            raise ValueError("Yeterli referans noktası yok.")
        m, _ = cv.estimateAffinePartial2D(pts[valid], q[valid], method=cv.LMEDS)
        if m is None:
            raise ValueError("Kamera hareketi ölçülemedi.")
        motion.append(m[:, :2] @ center + m[:, 2] - center)
    acc = np.diff(motion, axis=0)
    return np.sqrt(np.mean(np.sum(acc**2, axis=1))), np.sum(motion, axis=0)[0]


def pan_compare(ff, src, dest, tick):
    a, x = pan_measure(decode(ff, src), tick)
    b, y = pan_measure(decode(ff, dest), tick)
    text = f"Yürüyüş örneği   ·   640 × 360, 30 kare/sn\nSarsıntı (ivme)   {a:.2f} → {b:.2f} px/kare²\nToplam yatay kayma   {abs(x):.1f} → {abs(y):.1f} px"
    if b >= 0.8 * a:
        text += "\nUyarı  •  İyileşme %20’nin altında."
    if abs(y) < 0.7 * abs(x):
        text += "\nUyarı  •  Kamera kaydırması da bastırılmış olabilir."
    return text
