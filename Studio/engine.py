"""Denge AI Studio. Offline two-pass stabilization. Run in a private, empty job folder."""

import os, json, subprocess as sp
from pathlib import Path
from fractions import Fraction
from contextlib import contextmanager

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "4"
import cv2
import motion as mtools
import pathopt
from effects import Stack
import compute, hardware, sys
from hardware import NAMES, check
import numpy as np

ROOT = Path(__file__).resolve().parent
BANDS = 15
FLAGS = getattr(sp, "CREATE_NO_WINDOW", 0)


def gaussian(x, sigma):
    n = min(len(x) - 1, max(1, int(3 * sigma)))
    if not n:
        return x.copy()
    weights = np.exp(-0.5 * (np.arange(-n, n + 1) / sigma) ** 2)
    xp = np.pad(x, ((n, n), (0, 0)), mode="edge")
    return np.column_stack(
        [np.convolve(v, weights / weights.sum(), "valid") for v in xp.T]
    )


def predict(path, fps, weights, gpu=None):
    # Resample each trajectory at the training cadence. Remove linear pan and scale.
    offsets = np.linspace(-0.55, 0.55, 33)
    times = np.arange(len(path))
    samples = times[:, None] + offsets * fps
    x = np.stack([np.interp(samples, times, v) for v in path.T], axis=1)
    x -= x.mean(-1, keepdims=True)
    x -= (x * offsets).sum(-1, keepdims=True) * offsets / (offsets @ offsets)
    scale = x.std(-1).clip(0.000001)
    z = (x / scale[..., None]).astype("f")
    if gpu and gpu.ctx.value:
        try:
            y = gpu.infer(z, weights) * scale
            return gaussian(y, max(0.4, 0.022 * fps))
        except Exception as err:
            gpu.fail(err)
    a, b, c, d, e, f = weights
    y = (np.tanh(np.tanh(z @ a + d) @ b + e) @ c + f)[..., 0] * scale
    # Reduce isolated prediction spikes. At shot boundaries use the classical estimate.
    return gaussian(y, max(0.4, 0.022 * fps))


def track(prev, frame, pts, seed):
    # Hardware flow is a starting point. Verify the correspondence in both directions.
    opt = dict(winSize=(15, 15), maxLevel=3, criteria=(3, 18, 0.012))
    if seed is not None:
        guess = np.ascontiguousarray(seed.reshape(pts.shape), dtype=np.float32)
        cur, ok, err = cv2.calcOpticalFlowPyrLK(
            prev, frame, pts, guess, flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **opt
        )
    else:
        cur, ok, err = cv2.calcOpticalFlowPyrLK(prev, frame, pts, None, **opt)
    back, ok2, _ = cv2.calcOpticalFlowPyrLK(frame, prev, cur, None, **opt)
    good = (
        (ok[:, 0] > 0)
        & (ok2[:, 0] > 0)
        & (err[:, 0] < 28)
        & (np.linalg.norm((back - pts)[:, 0], axis=1) < 1.15)
    )
    return pts[good, 0], cur[good, 0]


def robust(a, b, penalty):
    v = np.ones(len(b))
    for _ in range(5):
        at = a.T * v
        beta = np.linalg.solve(at @ a + penalty, at @ b)
        r = np.abs(b - a @ beta)
        v = np.minimum(1.0, max(0.22, 1.7 * np.median(r)) / np.maximum(0.0001, r)) ** 2
    return beta


def estimate(prev, frame, sideways, jelly, gpu=None):
    h, w = prev.shape
    pts = cv2.goodFeaturesToTrack(prev, 800, 0.004, max(5, min(w, h) / 60), blockSize=5)
    if pts is None or len(pts) < 14:
        return None
    seed = gpu.optical(prev, frame, pts) if gpu else None
    p, q = track(prev, frame, pts, seed)
    if seed is not None and len(p) < 0.55 * len(pts):
        alt = track(prev, frame, pts, None)
        if len(alt[0]) > len(p):
            p, q = alt
    if len(p) < max(12, 0.14 * len(pts)):
        return None
    m, mask = cv2.estimateAffinePartial2D(
        p, q, method=cv2.RANSAC, ransacReprojThreshold=3.0, maxIters=250
    )
    if m is None or mask.sum() < 0.29 * len(p):
        return None
    centre = np.array([(w - 1) / 2, (h - 1) / 2])
    delta = m[:, :2] @ centre + m[:, 2] - centre
    angle = np.arctan2(m[1, 0], m[0, 0])
    if abs(angle) > 0.22 or np.linalg.norm(delta) > 0.22 * max(w, h):
        return None
    rows = np.zeros(BANDS)
    if jelly and len(p) >= 38:
        # Fit scan-axis translation, zoom and rotation independently of horizontal wobble.
        across, scan = (1, 0) if sideways else (0, 1)
        centered = p - centre
        u, v = centered[:, across], centered[:, scan]
        diff = q - p
        extent = (w if sideways else h) - 1
        if np.ptp(u) > 0.45 * (h if sideways else w) and np.ptp(v) > 0.68 * extent:
            a = np.column_stack([np.ones(len(p)), u, v])
            dy, slope, zoom = robust(a, diff[:, scan], np.diag([0.001, 1.0, 1.0]))
            if (
                abs(dy - delta[scan]) < 4
                and abs(slope * (-1 if sideways else 1) - angle) < 0.04
            ):
                # Fractional row locations determine a smooth, regularized displacement curve.
                t = np.clip(p[:, scan] / extent, 0, 1) * (BANDS - 1)
                basis = np.maximum(0.0, 1.0 - np.abs(t[:, None] - np.arange(BANDS)))
                second = np.diff(np.eye(BANDS), n=2, axis=0)
                penalty = (0.008 * len(p)) * (second.T @ second) + np.eye(BANDS) * 0.014
                y = diff[:, across] + slope * v - zoom * u
                curve = robust(basis, y - np.median(y), penalty) + np.median(y)
                delta[across] = np.mean(curve)
                delta[scan] = dy
                rows = np.clip(curve - delta[across], -0.035 * extent, 0.035 * extent)
                angle = (-1 if sideways else 1) * slope
    return np.r_[delta, angle, rows]


def quiet_path(path, fps):
    # Prefer a stable centre on a stationary shot, while preserving sustained pans.
    n = len(path)
    if n < max(10, 0.6 * fps):
        return False
    step = np.diff(path, axis=0)
    span = np.ptp(path, axis=0)
    energy = np.sqrt(np.mean(step**2, axis=0))
    if not np.any(energy[:2] > 0.15):
        return False
    # Do not lock a slow sustained pan just because there is also hand shake.
    t = np.linspace(-0.5, 0.5, n)
    drift = t @ path[:, :2] / (t @ t)
    noise = np.std(path[:, :2] - t[:, None] * drift, axis=0)
    if np.any(np.abs(drift) > np.maximum(2.0, 2.4 * noise)):
        return False
    return np.all(span < np.maximum(energy * max(8, 0.39 * fps), [2.0, 2.0, 0.006]))


class ScanAnchor:
    """Estimate relative scan distortion on a stationary shot without integrating flow errors."""

    def __init__(self, gray, side):
        self.side = side
        image = gray.T if side else gray
        self.h, self.w = image.shape
        self.active = min(image.shape) >= 144
        self.ref = cv2.Sobel(image, cv2.CV_32F, 1, 0)
        self.pose = np.zeros(3)
        self.values = [np.zeros(BANDS)]

    def add(self, gray, step):
        if not self.active:
            return
        self.pose += step[:3]
        x, y, a = self.pose
        if self.side:
            x, y, a = y, x, -a
        w, h = self.w, self.h
        if abs(x) > 0.075 * w or abs(y) > 0.08 * h or abs(a) > 0.035:
            self.active = False
            return
        mat = cv2.getRotationMatrix2D(((w - 1) / 2, (h - 1) / 2), -np.degrees(a), 1)
        mat[:, 2] += [x, y]
        aligned = cv2.warpAffine(
            gray.T if self.side else gray,
            mat,
            (w, h),
            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_REPLICATE,
        )
        img = cv2.Sobel(aligned, cv2.CV_32F, 1, 0)
        samples = []
        radius = max(5, round(0.024 * w))
        margin = round(0.11 * w)
        band = max(2, h // 110)
        for j in np.rint(np.linspace(band, h - 1 - band, 3 * BANDS)).astype(int):
            if j + y < band or j + y >= h - band:
                continue
            s = slice(j - band, j + band + 1)
            patch = self.ref[s, margin:-margin]
            if cv2.norm(patch) < 8 * np.sqrt(patch.size):
                continue
            scores = cv2.matchTemplate(
                img[s, margin - radius : radius - margin], patch, cv2.TM_CCORR_NORMED
            )[0]
            k = np.argmax(scores)
            if scores[k] < 0.65 or k == 0 or k == len(scores) - 1:
                continue
            l, c, r = scores[k - 1 : k + 2]
            dx = k - radius + 0.5 * (r - l) / max(0.0001, 2 * c - l - r)
            samples.append((j / (h - 1), dx))
        if len(samples) < 1.6 * BANDS or np.ptp(np.array(samples)[:, 0]) < 0.75:
            self.active = False
            return
        t, d = np.array(samples).T
        basis = np.maximum(0, 1 - np.abs(t[:, None] * (BANDS - 1) - np.arange(BANDS)))
        second = np.diff(np.eye(BANDS), n=2, axis=0)
        curve = robust(basis, d, 0.14 * second.T @ second + np.eye(BANDS) * 0.001)
        if np.median(abs(basis @ curve - d)) > 0.55:
            self.active = False
            return
        self.values.append(curve + x)

    def finish(self, data, start, fps):
        if not self.active or len(self.values) < 10:
            return
        path = np.cumsum(data[start:], axis=0)
        if not quiet_path(path[:, :3], fps):
            return
        offsets = np.asarray(self.values)
        axis = int(self.side)
        path[:, axis] = offsets.mean(1)
        path[:, 3:] = offsets - path[:, axis, None]
        data[start:] = list(np.diff(path, axis=0, prepend=np.zeros_like(path[:1])))


def plan(motion, cuts, fps, w, h, level, flags, sideways, cfg=None, gpu=None):
    ai, walk, jelly, wide = flags
    weights = None
    if ai:
        with np.load(ROOT / "motion.npz", allow_pickle=False) as model:
            weights = [model["arr_" + str(i)] for i in range(6)]
    plans = []
    cfg = cfg or {}
    for start, end in zip(cuts, cuts[1:]):
        path = np.cumsum(motion[start:end], axis=0)
        base = path[:, :3]
        sigma = (
            [0.105, 0.16, 0.235][level] if not walk else [0.155, 0.215, 0.29][level]
        ) * fps
        if "tuning" in cfg:
            name, s, vertical, gain = cfg["tuning"]
            sigma = s * fps
        correction = gaussian(base, sigma) - base
        if "tuning" in cfg:
            correction[:, 1] = (
                gaussian(base[:, 1:2], sigma * vertical) - base[:, 1:2]
            )[:, 0]
        elif walk:
            correction[:, 1] = (gaussian(base[:, 1:2], sigma * 1.23) - base[:, 1:2])[
                :, 0
            ]
        if ai and len(path) >= 5:
            learned = predict(base, fps, weights, gpu)
            edge = np.minimum(np.arange(len(path)), np.arange(len(path))[::-1])
            mix = np.minimum(1, edge / (0.55 * fps))[:, None] * (0.42 if walk else 0.68)
            correction += (learned - correction) * mix
        correction *= [0.75, 1.0, 1.0][level]
        fixed = False
        limit = cfg.get("crop", 6 if wide else 17) / 100
        strength = cfg.get("strength", 100) / 100
        extra = 0.032 if cfg.get("edges") else 0.0
        gain = cfg.get("tuning", (None, None, None, 1.0))[3]
        name = cfg.get("tuning", (None,))[0]
        if "tuning" in cfg:
            fixed = quiet_path(base, fps) and cfg.get("profile", "Otomatik") in (
                "Otomatik",
                "Yürüyüş",
                "Tripod",
            )
            if name == "Tripod" or fixed:
                centre = np.median(base, axis=0)
                correction = centre - base
                if fixed and ai and name != "Tripod":
                    correction += 0.045 * (learned - correction)
            elif name == "Sanal gimbal":
                correction = 0.7 * correction + 0.3 * (
                    gaussian(base, sigma * 1.6) - base
                )
        rows = np.zeros_like(path[:, 3:])
        if jelly:
            rows = (gaussian(path[:, 3:], 0.105 * fps) - path[:, 3:]) * 0.9
            if fixed:
                rows = np.mean(path[:, 3:], axis=0) - path[:, 3:]
            rows = rows.clip(-0.018 * min(w, h), 0.018 * min(w, h))
        use_l1 = (
            "tuning" in cfg
            and cfg.get("l1", True)
            and name != "Tripod"
            and not fixed
            and len(path) >= max(10, int(0.36 * fps))
            and strength > 0
            and limit + extra > 0
        )
        linear = len(path) >= 3 and np.max(np.abs(np.diff(path, n=2, axis=0))) < 1.0e-6
        if linear and name != "Tripod" and "tuning" in cfg:
            correction.fill(0)
            rows.fill(0)
        elif use_l1:
            try:
                # Estimate a slowly moving centre, keeping fast corrections out of the prior.
                desired = gaussian(base + correction, max(1, 0.085 * fps))
                scale = np.clip(s / 0.20, 0.7, 1.65)
                candidate = rows
                if jelly:
                    candidate = (gaussian(path[:, 3:], 0.13 * fps) - path[:, 3:]).clip(
                        -0.018 * min(w, h), 0.018 * min(w, h)
                    )
                correction, rows = pathopt.optimize(
                    base,
                    desired,
                    candidate,
                    fps,
                    w,
                    h,
                    sideways,
                    limit + extra,
                    scale,
                    cfg.get("_tick", lambda: None),
                )
                gain = 1.0
                cfg["l1frames"] = cfg.get("l1frames", 0) + len(path)
            except (OSError, ArithmeticError, AttributeError) as err:
                cfg["l1fallback"] = str(err)
        if cfg.get("horizon"):
            angles = cfg["angles"][start:end]
            if np.any(np.isfinite(angles)):
                offsets = angles - base[:, 2]
                correction[:, 2] = -base[:, 2] - np.nanmedian(offsets)
        if cfg.get("target"):
            track = cfg["positions"][start:end]
            valid = np.isfinite(track[:, 0])
            correction[valid, :2] = 0.12 * correction[valid, :2] + 0.88 * track[valid]
        correction *= gain * strength
        # Bound the source footprint analytically. A single zoom per shot avoids zoom pumping.
        dx, dy, theta = abs(correction.T)
        rows *= cfg.get("strength", 100) / 100
        band = abs(rows).max(1)
        margin = np.maximum(
            (2 * dx + theta * h + (0 if sideways else 2 * band)) / (w - 1),
            (2 * dy + theta * w + (2 * band if sideways else 0)) / (h - 1),
        )
        crop = min(
            limit,
            np.max(margin) * 1.003
            if len(path) < 200
            else np.quantile(margin, 0.995) * 1.015,
        )
        factor = np.minimum(1, (crop + extra) / np.maximum(margin, 1e-12))
        for vec, dist, k in zip(correction, rows, factor):
            if jelly and "tuning" in cfg and fixed:
                axis = int(sideways)
                grid = np.linspace(-0.5, 0.5, BANDS)
                # Translate the estimated reference scan positions into output coordinates.
                loc = grid * (1 - crop) - centre[1 - axis] / (
                    (w if sideways else h) - 1
                )
                dist = np.interp(loc, grid, dist)
            plans.append((vec * k, dist * k, crop))
    return plans


def warp(frame, entry, x, y, sx, sy, sideways, gpu=None, previous=None, relative=None):
    (dx, dy, theta), rows, crop = entry
    h, w = frame.shape[:2]
    if gpu and gpu.ctx.value and previous is None:
        try:
            return gpu.warp(frame, entry, sx, sy, sideways)
        except Exception as err:
            gpu.fail(err)
    co = np.float32(np.cos(theta) * (1 - crop))
    si = np.float32(np.sin(theta) * (1 - crop))
    mx = co * x + si * y + np.float32((w - 1) / 2 - dx * sx)
    my = co * y - si * x + np.float32((h - 1) / 2 - dy * sy)
    if sideways:
        my -= np.interp(
            np.linspace(0, 1, w), np.linspace(0, 1, BANDS), rows * sy
        ).astype("f")[None, :]
    else:
        mx -= np.interp(
            np.linspace(0, 1, h), np.linspace(0, 1, BANDS), rows * sx
        ).astype("f")[:, None]
    if gpu and gpu.ctx.value:
        try:
            result = gpu.warp(frame, entry, sx, sy, sideways)
        except Exception as err:
            gpu.fail(err)
            result = cv2.remap(
                frame, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101
            )
    else:
        result = cv2.remap(
            frame, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101
        )
    if previous is not None:
        outside = (mx < 0) | (my < 0) | (mx > w - 1) | (my > h - 1)
        if outside.any():
            u = mx[outside] - (w - 1) / 2 - relative[0] * sx
            v = my[outside] - (h - 1) / 2 - relative[1] * sy
            cs, sn = np.cos(relative[2]), np.sin(relative[2])
            px = (cs * u + sn * v + (w - 1) / 2).astype("f")
            py = (cs * v - sn * u + (h - 1) / 2).astype("f")
            # Only sample missing pixels, respecting OpenCV's remap size limit.
            coords = np.column_stack((px, py))
            result[outside] = np.concatenate(
                [
                    cv2.remap(
                        previous,
                        a[:, None, :],
                        None,
                        cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REFLECT_101,
                    )[:, 0]
                    for a in np.array_split(coords, 1 + len(coords) // 30000)
                ]
            )
    return result


@contextmanager
def pipe(args, write=False):
    with open(os.devnull, "ab") as log:
        proc = sp.Popen(
            args,
            stdin=sp.PIPE if write else sp.DEVNULL,
            stdout=sp.DEVNULL if write else sp.PIPE,
            stderr=log,
            creationflags=FLAGS,
        )
        stream = proc.stdin if write else proc.stdout
        try:
            yield stream
            stream.close()
            if proc.wait():
                raise RuntimeError("FFmpeg failed")
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            if not stream.closed:
                stream.close()


def read_frame(stream, shape):
    buf = stream.read(int(np.prod(shape)))
    if not buf:
        return None
    return np.frombuffer(buf, np.uint8).reshape(shape)


def read(cmd):
    return sp.check_output(cmd, creationflags=FLAGS, stdin=sp.DEVNULL, stderr=sp.PIPE)


def probe(ff, source):
    return json.loads(
        read(
            [
                str(Path(ff).with_name("ffprobe" + Path(ff).suffix)),
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                source,
            ]
        )
    )


def media(ff, source):
    meta = probe(ff, source)
    v = next(
        (
            s
            for s in meta["streams"]
            if s["codec_type"] == "video"
            and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    if not v:
        raise ValueError("Video akışı bulunamadı.")
    rotation = next(
        (a["rotation"] for a in v.get("side_data_list", []) if "rotation" in a), 0
    )
    side = abs(round(rotation / 90)) % 2 == 1
    w, h = v["width"], v["height"]
    if side:
        w, h = h, w
    rate = Fraction(
        v["avg_frame_rate"]
        if v.get("avg_frame_rate", "0/0") not in ("0/0", "0")
        else v["r_frame_rate"]
    ).limit_denominator(10000)
    if not 1 <= float(rate) <= 240 or min(w, h) < 64 or max(w, h) > 16384:
        raise ValueError("Desteklenmeyen boyut veya kare hızı.")
    return (
        meta,
        w,
        h,
        side,
        rate,
        float(v.get("duration") or meta["format"].get("duration") or 0),
    )


def run(
    ff, source, dest, cfg, progress=lambda *a: None, tick=lambda: None, analysis=False
):
    cfg = cfg.copy()
    device = compute.device(cfg)
    try:
        try:
            return _run(ff, source, dest, cfg, progress, tick, analysis, device)
        except (RuntimeError, BrokenPipeError, sp.CalledProcessError, ValueError):
            if not (device.used & {"NVDEC", "VideoToolbox çözme"}):
                raise
            tick()
            device.used.clear()
            cfg.update(nvdec=False, encoder=0)
            progress(
                "Donanım çözme başarısız, işlemciyle yeniden deneniyor", 0, 0, "CPU"
            )
        return _run(ff, source, dest, cfg, progress, tick, analysis, device)
    finally:
        device.close()


def _run(ff, source, dest, cfg, progress, tick, analysis, gpu):
    eco = cfg.get("eco", True)
    cv2.setNumThreads(3 if eco else min(8, os.cpu_count() or 4))
    meta, w, h, side, rate, length = media(ff, source)
    start = cfg.get("start", 0.0)
    duration = cfg.get("duration", 0) or max(0.0, length - start)
    if length and start >= length:
        raise ValueError("Başlangıç, klibin dışında.")
    fps = float(rate)
    only = cfg.get("fx_only", False) and not analysis
    effects = Stack({} if analysis else cfg)
    if only:
        cfg.update(
            ai=False,
            jelly=False,
            sensor=False,
            horizon=False,
            target=None,
            edges=False,
            strength=0,
            l1=False,
        )
    if (
        effects.animated
        and duration
        and cfg.get("fx_start", 0) >= duration + cfg.get("fx_offset", 0)
    ):
        raise ValueError("Efektin başlangıcı seçilen bölümün dışında.")
    ratio = min(1, 800 / max(w, h))
    aw, ah = max(16, round(w * ratio)), max(16, round(h * ratio))
    common = [
        ff,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-abort_on",
        "empty_output",
    ]
    if eco:
        common += ["-threads:v", "4", "-filter_threads", "2"]
    seek = (
        (["-ss", str(start)] if start else [])
        + (["-t", str(duration)] if duration else [])
        + ["-i", source]
    )
    raw = seek + ["-map", "0:V:0", "-an"]
    decode = common + raw
    test = ["-frames:v", "4", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p"]
    apple = sys.platform == "darwin"
    accel = ["-hwaccel", "videotoolbox" if apple else "cuda"]
    if (
        cfg.get("nvdec", True)
        and (apple or (gpu.ctx.value and gpu.backend == "CUDA"))
        and check(common + accel + raw + test + ["-f", "null", "-"])
    ):
        decode = common + accel + raw
        gpu.used.add("VideoToolbox çözme" if apple else "NVDEC")
    clock = "fps=" + str(rate)
    flags = [
        cfg.get("ai", True),
        cfg.get("profile") in ("Koşu", "Yürüyüş"),
        cfg.get("jelly", True),
        True,
    ]
    cuts = [0]
    data = []
    angles = []
    positions = []
    colors = []
    anchor = None
    use_anchor = flags[2] and cfg.get("profile", "Otomatik") in (
        "Otomatik",
        "Tripod",
        "Yürüyüş",
    )
    prev = None
    tracker = mtools.Track(cfg.get("target"))
    try:
        gyro = (
            mtools.sensor(cfg.get("gyro"), meta, ff, source, read)
            if cfg.get("sensor", True)
            else None
        )
    except sp.SubprocessError:
        gyro = None

    def notify(text, i, total):
        progress(
            text,
            i / max(1, total),
            i,
            " · ".join(sorted(gpu.used))
            or (gpu.backend + " hazır" if gpu.ctx.value else "CPU"),
        )

    with pipe(
        decode
        + [
            "-vf",
            clock + f",scale={aw}:{ah}:flags=area,format=bgr24",
            "-f",
            "rawvideo",
            "-",
        ]
    ) as stream:
        while True:
            tick()
            image = read_frame(stream, (ah, aw, 3))
            if image is None:
                break
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            n = len(data)
            if n % 5 == 0:
                notify(
                    "Kareler okunuyor" if only else "Hareket analizi", n, duration * fps
                )
            if cfg.get("color") and n % 10 == 0:
                colors.append(image[::8, ::8].mean((0, 1)))
            if only:
                data.append(np.zeros(3 + BANDS))
                positions.append((np.nan, np.nan))
                angles.append(np.nan)
                continue
            step = None if prev is None else estimate(prev, gray, side, flags[2], gpu)
            if step is not None and cv2.absdiff(prev, gray).mean() > 65:
                step = None
            if step is None:
                if anchor:
                    anchor.finish(data, cuts[-1], fps)
                anchor = ScanAnchor(gray, side) if use_anchor else None
                if n:
                    cuts.append(n)
                step = np.zeros(3 + BANDS)
            elif anchor:
                anchor.add(gray, step)
            angles.append(
                mtools.horizon(gray)
                if cfg.get("horizon") and (n % 6 == 0 or cuts[-1] == n)
                else np.nan
            )
            pos = tracker.step(prev, gray, cuts[-1] == n)
            positions.append(pos if pos is not None else (np.nan, np.nan))
            data.append(step)
            prev = gray
    if not data:
        raise ValueError("Seçilen aralıkta görüntü yok.")
    if anchor:
        anchor.finish(data, cuts[-1], fps)
    cuts.append(len(data))
    data = np.asarray(data)
    gy = gyro is not None and mtools.mix_gyro(data, gyro, start, fps, cuts)
    tuning, score, graph = mtools.profile(data, aw, ah, fps, cfg)
    cfg.update(tuning=tuning, positions=np.array(positions), angles=np.array(angles))
    color = np.ones(3)
    if colors:
        avg = np.mean(colors, axis=0)
        color = np.clip(
            avg.mean()
            / np.maximum(avg, 1)
            * np.clip(120 / max(1, avg.mean()), 0.88, 1.2),
            0.78,
            1.35,
        )
    progress("Kamera yolu", 1, len(data), tuning[0])
    cfg.update(_tick=tick, l1frames=0, l1fallback="")
    plans = plan(data, cuts, fps, aw, ah, 1, flags, side, cfg, gpu)
    report = dict(
        profile="Yalnızca efekt" if only else tuning[0],
        effects=effects.description,
        l1frames=cfg["l1frames"],
        l1fallback=cfg["l1fallback"],
        shake=round(score, 3),
        graph=graph,
        crop=round(100 * max(p[2] for p in plans), 2),
        gyro=bool(gy),
        frames=len(data),
        shots=len(cuts) - 1,
        tracked=int(np.isfinite(cfg["positions"][:, 0]).sum()),
        horizon=int(np.isfinite(cfg["angles"]).sum()),
    )
    if analysis:
        return report
    mode, pre = hardware.pilot(
        common, raw, cfg.get("encoder", hardware.AUTO), w, h, fps
    )
    x = np.arange(w, dtype="f")[None, :] - (w - 1) / 2
    y = np.arange(h, dtype="f")[:, None] - (h - 1) / 2
    if cfg.get("fps60") and len(plans) < 4:
        raise ValueError("60 FPS için en az dört kare seçin.")
    detail = None
    if cfg.get("detail") and cfg.get("size", 0) > min(w, h) and max(w, h) <= 2200:
        with np.load(ROOT / "detail.npz", allow_pickle=False) as model:
            detail = list(model.values())
        report["detail"] = True
    rawsize = f"{2 * w}x{2 * h}" if detail else f"{w}x{h}"
    chain = mtools.filters(cfg, w, h, fps)
    if cfg.get("fps60") and fps < 59.99:
        chain = "tpad=stop_mode=clone:stop=3," + chain
    if cfg.get("flicker") and len(plans) < 5:
        chain = chain.replace("deflicker=size=5:mode=am,", "")
    startframes = set(cuts)
    while True:
        encode = (
            common
            + pre
            + [
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "bgr24",
                "-s",
                rawsize,
                "-framerate",
                str(rate),
                "-i",
                "pipe:0",
            ]
            + seek
            + [
                "-map",
                "0:v:0",
                "-map",
                "1:a:0?",
                "-vf",
                hardware.filters(mode, chain),
                "-c:v",
            ]
            + hardware.enc_args(mode, w, h, fps)
        )
        if eco and not mode:
            encode += ["-threads:v", "4"]
        encode += [
            "-af",
            "aresample=async=1:first_pts=0",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-t",
            str(len(plans) / fps),
            "-movflags",
            "+faststart",
            str(dest),
        ]
        previous = None
        try:
            with (
                pipe(
                    decode + ["-vf", clock + ",format=bgr24", "-f", "rawvideo", "-"]
                ) as src,
                pipe(encode, True) as dst,
            ):
                for i, entry in enumerate(plans):
                    tick()
                    if i % 3 == 0:
                        notify("Dışa aktarma · " + NAMES[mode], i, len(plans))
                    frame = read_frame(src, (h, w, 3))
                    if frame is None:
                        raise ValueError("Kare sayısı değişti.")
                    if i in startframes:
                        previous = None
                    result = (
                        frame
                        if only
                        else warp(
                            frame,
                            entry,
                            x,
                            y,
                            w / aw,
                            h / ah,
                            side,
                            gpu,
                            previous,
                            data[i, :3],
                        )
                    )
                    if cfg.get("edges"):
                        previous = frame
                    output = mtools.enhance(result, cfg, color)
                    output = effects.render(output, i / fps + cfg.get("fx_offset", 0.0))
                    if detail:
                        output = mtools.magnify(output, detail)
                    dst.write(output)
                if src.read(1):
                    raise ValueError("Kare sayısı değişti.")
            break
        except (BrokenPipeError, OSError, RuntimeError):
            if not mode:
                raise
            mode, pre = 0, []
    report.update(
        encoder=NAMES[mode],
        trt_note=getattr(gpu, "trt_note", ""),
        device=gpu.name,
        used=sorted(gpu.used),
        fallback=gpu.reason,
    )
    return report


def process(ff, source, level, mode, eco, flags):
    # Compatibility hook for the synthetic benchmark, in its private temp folder.
    run(
        ff,
        source,
        "video.mp4",
        dict(
            encoder=mode,
            eco=eco,
            profile="Yürüyüş",
            strength=100,
            ai=flags[0],
            jelly=flags[2],
            cuda=False,
            crop=6 if flags[3] else 17,
        ),
    )
    return mode
