"""Camera profiles, subject tracking, horizon and optional angular velocity metadata."""

import csv, struct
import numpy as np
import cv2

# temporal smoothing (sec), vertical multiplier, translation/rotation gain
PROFILES = {
    "Otomatik": (0.16, 1.0, 1.0),
    "Yürüyüş": (0.215, 1.23, 1.0),
    "Koşu": (0.29, 1.35, 1.03),
    "Araç içi": (0.12, 1.35, 0.94),
    "Motosiklet": (0.145, 1.14, 1.02),
    "Bisiklet": (0.19, 1.32, 0.99),
    "Drone": (0.32, 1.0, 0.89),
    "Cep telefonu": (0.16, 1.08, 0.95),
    "Sinematik": (0.41, 1.0, 0.96),
    "Tripod": (0.45, 1.0, 1.0),
    "Sanal gimbal": (0.30, 1.13, 1.0),
}


def profile(data, w, h, fps, cfg):
    rate = (
        np.linalg.norm(np.diff(data[:, :2], axis=0, prepend=0), axis=1)
        * 100
        / min(w, h)
    )
    score = float(np.percentile(rate, 85))
    name = cfg.get("profile", "Otomatik")
    if name == "Otomatik":
        power = np.std(data[:, :2], axis=0)
        name = (
            "Koşu"
            if score > 2.4
            else (
                "Yürüyüş"
                if power[1] > power[0] * 1.25
                else ("Sanal gimbal" if score > 0.65 else "Cep telefonu")
            )
        )
    sigma, vertical, gain = PROFILES[name]
    graph = [float(a.max()) for a in np.array_split(rate, min(len(rate), 160))]
    return (name, sigma, vertical, gain), score, graph


def horizon(gray):
    h, w = gray.shape
    lines = cv2.HoughLinesP(
        cv2.Canny(gray, 60, 150),
        1,
        np.pi / 360,
        threshold=max(18, w // 10),
        minLineLength=w * 0.26,
        maxLineGap=w * 0.025,
    )
    if lines is None:
        return np.nan
    x, y, u, v = lines[:, 0].T
    ang = np.arctan2(v - y, u - x)
    angles = ang[abs(ang) < 0.19]
    if len(angles) < 2 or np.std(angles) > 0.065:
        return np.nan
    return np.median(angles)


class Track:
    def __init__(self, target):
        self.target = target
        self.pos = None

    def step(self, prev, cur, reset):
        if not self.target:
            return None
        h, w = cur.shape
        if prev is None:
            self.pos = np.array(self.target, np.float32) * [w - 1, h - 1]
            self.start = self.pos.copy()
        elif reset:
            self.pos = None
        elif self.pos is not None:
            x, y = np.round(self.pos).astype(int)
            r = max(12, min(w, h) // 12)
            mask = np.zeros_like(cur)
            cv2.circle(mask, (x, y), r, 255, -1)
            pts = cv2.goodFeaturesToTrack(prev, 60, 0.005, 3, mask=mask)
            if pts is None or len(pts) < 3:
                self.pos = None
            else:
                end, ok, err = cv2.calcOpticalFlowPyrLK(prev, cur, pts, None)
                delta = (end - pts)[:, 0][(ok[:, 0] > 0) & (err[:, 0] < 23)]
                if len(delta) < 3:
                    self.pos = None
                else:
                    self.pos += np.median(delta, axis=0)
                    if np.any(self.pos < 0) or np.any(self.pos >= [w, h]):
                        self.pos = None
        return self.start - self.pos if self.pos is not None else None


def gpmf(raw):
    pos = 0
    scale = 1.0
    while pos + 8 <= len(raw):
        key, fmt, sz, n = struct.unpack_from(">4sBBH", raw, pos)
        end = pos + 8 + sz * n
        if end > len(raw):
            break
        values = raw[pos + 8 : end]
        pos = (end + 3) & ~3
        if fmt == 0:
            yield from gpmf(values)
        if not values:
            continue
        if key == b"SCAL" and fmt in b"sSlL":
            scale = int.from_bytes(values[:sz], "big", signed=fmt in b"sl") or 1
        if key == b"GYRO" and sz == 6 and fmt == ord("s"):
            # GoPro default ZXY order. Only use the optical-axis rate.
            yield np.frombuffer(values, ">i2").reshape(-1, 3)[:, 0] / scale


def sensor(path, meta, ff, source, read):
    if path:
        tscale, gscale = 1.0, 1.0
        rows = []
        col = None
        with open(path, encoding="utf-8-sig") as file:
            for line in file:
                v = [a.strip().lower() for a in line.replace(";", ",").split(",")]
                if v[0] == "tscale":
                    tscale = float(v[1])
                elif v[0] == "gscale":
                    gscale = float(v[1])
                elif len(v) >= 2:
                    if v[0] in ("t", "time", "timestamp", "time_s"):
                        col = next(
                            (v.index(k) for k in ("gz", "gyro_z", "z") if k in v), None
                        )
                        continue
                    if col is not None:
                        rows.append((float(v[0]) * tscale, float(v[col]) * gscale))
        a = np.asarray(rows)
        if len(a) < 2 or not np.isfinite(a).all() or np.any(np.diff(a[:, 0]) <= 0):
            raise ValueError(
                "Jiroskop dosyası için t,gx,gy,gz sütunları ve artan zaman gerekli."
            )
        return a[:, 0], a[:, 1]
    for stream in meta["streams"]:
        if (
            stream.get("codec_tag_string") == "gpmd"
            and float(meta["format"].get("duration", 0)) < 3600
        ):
            buf = read(
                [
                    ff,
                    "-v",
                    "error",
                    "-i",
                    source,
                    "-map",
                    "0:" + str(stream["index"]),
                    "-c",
                    "copy",
                    "-f",
                    "data",
                    "-",
                ]
            )
            rows = list(gpmf(buf))
            if rows:
                z = np.concatenate(rows)
                return np.linspace(0, float(meta["format"]["duration"]), len(z)), z
    return None


def mix_gyro(data, sensor, start, fps, cuts):
    t, z = sensor
    t = t - t[0]
    path = np.cumsum(np.diff(t, prepend=0) * z)
    times = np.arange(len(data)) / fps + start
    angles = np.interp(times, t, path)
    rate = np.diff(angles, prepend=angles[0])
    rate[cuts[:-1]] = 0
    mask = (times > 0) & (times < t[-1]) & (abs(rate) < 0.18)
    if mask.sum() < 10:
        return False
    x = data[mask, 2]
    y = rate[mask]
    if min(x.std(), y.std()) < 1e-5:
        return False
    corr = np.corrcoef(x, y)[0, 1]
    if abs(corr) < 0.45:
        return False
    data[mask, 2] = x * 0.45 + np.sign(corr) * y * 0.55
    return True


def enhance(frame, cfg, color):
    if cfg.get("color"):
        frame = cv2.transform(frame, np.diag(color).astype("f"))
    if cfg.get("deblur"):
        # Two regularized Landweber steps with a short isotropic PSF.
        base = frame.astype("f")
        out = base.copy()
        for _ in range(2):
            err = base - cv2.GaussianBlur(out, (5, 5), 1.05)
            out += 0.8 * cv2.GaussianBlur(err, (3, 3), 0.6)
        frame = np.clip(out, 0, 255).astype("uint8")
    return frame


def filters(cfg, w, h, fps):
    chain = []
    if cfg.get("flicker"):
        chain.append("deflicker=size=5:mode=am")
    if cfg.get("noise"):
        chain.append("hqdn3d=3:2:4:3")
    if cfg.get("sharp"):
        chain.append("unsharp=5:5:0.6:3:3:0")
    if cfg.get("fps60") and fps < 59.99:
        chain.append(
            "minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
        )
    size = cfg.get("size", 0)
    if size:
        ratio = size / min(w, h)
        nw, nh = [max(2, round(v * ratio / 2) * 2) for v in (w, h)]
        if max(nw, nh) > 2 * size:
            ratio = 2 * size / max(w, h)
            nw, nh = [max(2, round(v * ratio / 2) * 2) for v in (w, h)]
        chain.append(f"scale={nw}:{nh}:flags=lanczos")
    return ",".join(
        chain + ["pad=ceil(iw/2)*2:ceil(ih/2)*2", "setsar=1", "format=yuv420p"]
    )


def magnify(frame, weights):
    """2x phase-specific luminance residuals, tiled to bound memory."""
    a, b, bias, c = weights
    h, w = frame.shape[:2]
    y = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype("f") / 128
    hr = cv2.resize(frame, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)
    dc = (np.maximum(0, bias) @ b) + c
    for i in range(0, h, 80):
        top = max(0, i - 2)
        src = y[top : i + 82]
        n = min(80, h - i)
        z = np.empty((n, w, 20), "f")
        for j in range(20):
            z[:, :, j] = cv2.filter2D(src, -1, a[:, j].reshape(5, 5))[
                i - top : i - top + n
            ]
        residual = np.maximum(z + bias, 0) @ b + c - dc
        target = (y[i : i + n, :, None] + residual).reshape(n, w, 2, 2).transpose(
            0, 2, 1, 3
        ).reshape(n * 2, w * 2) * 128
        stripe = hr[2 * i : 2 * (i + n)]
        delta = np.clip(target - cv2.cvtColor(stripe, cv2.COLOR_BGR2GRAY), -22, 22)
        stripe[:] = np.clip(stripe.astype("f") + 0.7 * delta[:, :, None], 0, 255)
    return hr
