"""Offline SDR grading with OCIO and time-based OpenCV effects. Inputs are BGR."""

from pathlib import Path
from functools import lru_cache
from math import sin, cos, pi, exp
import os
import cv2 as cv
import numpy as np

# exposure, contrast, saturation, warmth, tint, matte lift, split tone
LOOKS = {
    "Orijinal": (0, 1, 1, 0, 0, 0, 0),
    "Sinematik • Turkuaz ve amber": (0.03, 1.16, 1.09, 0.04, 0, 0.024, 1),
    "Gün batımı": (0.14, 1.04, 1.15, 0.19, 0.03, 0.02, 0.25),
    "Kuzey": (0.02, 1.13, 0.87, -0.15, -0.03, 0.01, 0.18),
    "Pastel": (0.17, 0.86, 0.79, 0.03, 0.045, 0.055, 0),
    "Analog 35 mm": (-0.04, 1.17, 0.88, 0.10, -0.018, 0.065, 0.5),
    "Gece neonları": (-0.15, 1.29, 1.43, -0.10, 0.13, 0.01, 0.68),
    "Soluk film": (0.05, 0.94, 0.63, 0.08, 0.015, 0.10, 0.4),
    "Canlı doğa": (0.07, 1.09, 1.38, 0.015, -0.05, 0, 0),
    "Portre": (0.14, 0.97, 0.93, 0.065, 0.018, 0.01, 0),
    "Okyanus": (0.04, 1.08, 1.2, -0.12, -0.09, 0.03, 0.6),
    "Mor saat": (-0.05, 1.05, 1.06, -0.045, 0.135, 0.04, -0.46),
    "Sepya": (0.08, 1.08, 0, 0.23, 0.01, 0.045, 0),
    "Siyah beyaz": (0.03, 1.17, 0, 0, 0, 0.015, 0),
    "Kara film": (-0.16, 1.48, 0, 0, 0, 0.01, 0),
    "Gümüş": (0.12, 0.93, 0, -0.05, 0, 0.055, 0),
    "Çöl": (0.09, 1.24, 0.76, 0.16, -0.04, 0.03, 0.16),
}
EFFECTS = [
    "Kapalı",
    "Glitch",
    "VHS kaset",
    "RGB ayrışması",
    "Neon kontur",
    "Işık sızıntısı",
    "Rüya parıltısı",
    "Altın toz",
    "Bokeh ışıkları",
    "Kar",
    "Yağmur",
    "Ritmik zoom",
    "Dalga",
    "Ayna",
    "Çizgi roman",
    "Karakalem",
    "Piksel mozaik",
    "Eski projektör",
    "Tünel zoom",
    "Yumuşak vinyet",
    "Tarayıcı",
]
LUT = "Özel LUT (.cube)"


@lru_cache(maxsize=1)
def ocio():
    try:
        if os.name == "nt":
            root = Path(__file__).resolve().parent / "runtime"
            # Keep the two packaged binary directories active during import.
            with (
                os.add_dll_directory(str(root / "PySide6")),
                os.add_dll_directory(str(root / "PyOpenColorIO" / "bin")),
            ):
                import PyOpenColorIO as lib
        else:
            import PyOpenColorIO as lib
        return lib
    except (ImportError, OSError) as exc:
        raise ValueError(
            "OpenColorIO açılamadı. Tam 2.0 paketini kontrol edin. " + str(exc)
        ) from exc


@lru_cache(maxsize=12)
def processor(look, cube, modified, exposure, contrast, saturation, warmth):
    o = ocio()
    group = o.GroupTransform()
    if look == LUT:
        if not cube:
            raise ValueError("Önce bir .cube LUT dosyası seçin.")
        o.ClearAllCaches()
        group.appendTransform(o.FileTransform(src=cube, interpolation=o.INTERP_BEST))
    ev, c, sat, temp, tint, lift, split = LOOKS.get(look, LOOKS["Orijinal"])
    sat *= 1 + saturation / 100
    temp += warmth * 0.0024
    # Diagonal balance, chroma, offset and tonal contrast in display-referred SDR.
    m = np.eye(4)
    m[:3, :3] = sat * np.eye(3) + (1 - sat) * np.tile([0.2126, 0.7152, 0.0722], (3, 1))
    gain = 2 ** ((ev + exposure / 100) / 2.2)
    c *= 1 + contrast * 0.006
    m[:3] *= (
        gain
        * c
        * np.array([1 + temp + tint * 0.35, 1 - tint * 0.55, 1 - temp + tint * 0.45])
    )[:, None]
    off = (1 - c) * 0.43
    group.appendTransform(
        o.MatrixTransform(matrix=m.ravel().tolist(), offset=[off, off, off, 0])
    )
    curve = o.Lut1DTransform(length=256)
    for i in range(256):
        x = i / 255
        y = x + lift * (1 - x)
        cold = (1 - x) ** 2
        warm = x * x
        val = np.array([y, y, y]) + split * (
            cold * np.array([0, 0.06, 0.092]) + warm * np.array([0.064, 0.005, -0.066])
        )
        curve.setValue(i, *np.clip(val, 0, 1).tolist())
    group.appendTransform(curve)
    try:
        return (
            o.Config.CreateRaw()
            .getProcessor(group)
            .getOptimizedCPUProcessor(
                o.BIT_DEPTH_UINT8, o.BIT_DEPTH_UINT8, o.OPTIMIZATION_DEFAULT
            )
        )
    except Exception as exc:
        raise ValueError("Renk dönüşümü oluşturulamadı. " + str(exc)) from exc


def zoom(img, z):
    h, w = img.shape[:2]
    return cv.warpAffine(
        img,
        cv.getRotationMatrix2D(((w - 1) / 2, (h - 1) / 2), 0, z),
        (w, h),
        flags=cv.INTER_LINEAR,
        borderMode=cv.BORDER_REFLECT_101,
    )


def light(img, overlay):
    h, w = img.shape[:2]
    overlay = cv.resize(overlay, (w, h), interpolation=cv.INTER_LINEAR)
    return cv.add(img, cv.multiply(255 - img, overlay, scale=1 / 255))


class Effects:
    def __init__(self, cfg):
        self.look = cfg.get("look", "Orijinal")
        self.name = cfg.get("fx", EFFECTS[0])
        self.mix = cfg.get("grade_mix", 100) / 100
        self.strength = cfg.get("fx_mix", 75) / 100
        self.speed = cfg.get("fx_speed", 100) / 100
        self.start = cfg.get("fx_start", 0.0)
        self.duration = cfg.get("fx_duration", 0.0)
        self.proc = None
        self.grid = None
        self.radial = None
        values = tuple(
            cfg.get(k, 0) for k in ("exposure", "contrast", "saturation", "warmth")
        )
        if self.mix and (self.look != "Orijinal" or any(values)):
            cube = cfg.get("cube", "") if self.look == LUT else ""
            if self.look == LUT and (
                not cube
                or Path(cube).suffix.lower() != ".cube"
                or not Path(cube).is_file()
                or Path(cube).stat().st_size > 64 * 1024**2
            ):
                raise ValueError("Geçerli bir .cube dosyası seçin (en fazla 64 MB).")
            self.proc = processor(
                self.look, cube, Path(cube).stat().st_mtime_ns if cube else 0, *values
            )
        self.animated = self.name != EFFECTS[0] and self.strength > 0
        self.active = self.proc is not None or self.animated
        self.description = " · ".join(
            (
                [
                    ("OpenColorIO • " + self.look)
                    if self.look != "Orijinal"
                    else "OpenColorIO • Özel renk"
                ]
                if self.proc
                else []
            )
            + ([self.name] if self.animated else [])
        )

    def render(self, frame, seconds):
        img = frame
        if self.proc is not None:
            rgb = cv.cvtColor(frame, cv.COLOR_BGR2RGB)
            self.proc.applyRGB(rgb)
            img = cv.cvtColor(rgb, cv.COLOR_RGB2BGR)
            if self.mix < 1:
                img = cv.addWeighted(frame, 1 - self.mix, img, self.mix, 0)
        t = seconds - self.start
        if not self.animated or t < 0 or (self.duration and t >= self.duration):
            return img
        k = self.strength
        out = self.effect(img, t * self.speed, k)
        if self.name in ("Ritmik zoom", "Dalga", "Tünel zoom"):
            return out
        return cv.addWeighted(img, 1 - k, out, k, 0) if k < 1 else out

    def effect(self, img, t, k):
        h, w = img.shape[:2]
        name = self.name
        phase = 2 * pi * t
        rng = np.random.default_rng(2049 + int(t * 24))
        if name in ("Glitch", "VHS kaset", "RGB ayrışması"):
            d = max(1, round(w * (0.006 + 0.013 * (0.5 + 0.5 * sin(phase * 1.4)))))
            b, g, r = cv.split(img)
            if name == "VHS kaset":
                d = max(1, w // 370)
                img = cv.merge([np.roll(b, d, 1), g, np.roll(r, -d, 1)])
                img = cv.GaussianBlur(img, (5, 1), 1.1)
                img[::3] = (img[::3] * 0.76).astype("uint8")
                y = int((t * 0.24 % 1) * h)
                img[y : y + max(3, h // 45)] = np.roll(
                    img[y : y + max(3, h // 45)], d * 4, 1
                )
                return self.noise(img, rng, 10)
            out = cv.merge([np.roll(b, d, 1), g, np.roll(r, -d, 1)])
            if name == "Glitch":
                for _ in range(7):
                    y = int(rng.integers(h))
                    s = slice(y, y + int(rng.integers(2, max(4, h // 14))))
                    out[s] = np.roll(
                        out[s], int(rng.integers(-w // 11, w // 11 + 1)), 1
                    )
            return out
        if name == "Ritmik zoom":
            return zoom(img, 1 + k * 0.16 * (0.5 - 0.5 * cos(phase * 1.5)) ** 3)
        if name == "Tünel zoom":
            d = k * 0.095 * (0.65 + 0.35 * sin(phase))
            out = img.astype("f")
            for i in range(1, 7):
                cv.accumulate(zoom(img, 1 + d * i / 6), out)
            return cv.convertScaleAbs(out, alpha=1 / 7)
        if name == "Dalga":
            if self.grid is None or self.grid[0].shape != (h, w):
                self.grid = np.indices((h, w), dtype="f")
            y, x = self.grid
            mx = x + k * (0.018 * w) * np.sin(
                np.arange(h, dtype="f")[:, None] * (14 / h) + phase
            )
            my = y + k * (0.012 * h) * np.sin(
                np.arange(w, dtype="f")[None, :] * (12 / w) - phase
            )
            return cv.remap(
                img, mx, my, cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT_101
            )
        if name == "Ayna":
            result = img.copy()
            result[:, w - w // 2 :] = img[:, : w // 2][:, ::-1]
            return result
        if name == "Piksel mozaik":
            cols = round(58 + 27 * sin(phase * 0.6))
            return cv.resize(
                cv.resize(
                    img,
                    (cols, max(2, round(cols * h / w))),
                    interpolation=cv.INTER_AREA,
                ),
                (w, h),
                interpolation=cv.INTER_NEAREST,
            )
        gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
        if name == "Karakalem":
            blur = cv.GaussianBlur(gray, (0, 0), max(2, w / 140))
            return cv.cvtColor(cv.divide(gray, blur, scale=245), cv.COLOR_GRAY2BGR)
        if name == "Çizgi roman":
            lines = cv.adaptiveThreshold(
                cv.medianBlur(gray, 5),
                255,
                cv.ADAPTIVE_THRESH_MEAN_C,
                cv.THRESH_BINARY,
                9,
                5,
            )
            return cv.bitwise_and((img // 32) * 32 + 15, img * 0 + 255, mask=lines)
        if name == "Neon kontur":
            edge = cv.Canny(gray, 40, 110)
            color = cv.applyColorMap(
                (gray.astype("uint16") + (int(t * 52) % 256)).astype("uint8"), cv.COLORMAP_TURBO
            )
            mask = cv.dilate(edge, np.ones((3, 3), np.uint8))
            core = cv.bitwise_and(color, color, mask=mask)
            glow = cv.GaussianBlur(core, (0, 0), max(1.5, w / 225))
            return cv.addWeighted(
                cv.addWeighted(img, 0.23, glow, 1.75, 0), 1, core, 1.35, 0
            )
        if name in ("Yumuşak vinyet", "Eski projektör"):
            if self.radial is None or self.radial.shape != (h, w):
                yy, xx = np.ogrid[-1 : 1 : h * 1j, -1 : 1 : w * 1j]
                self.radial = (
                    np.clip(1 - 0.32 * (xx**2 + yy**2) ** 1.32, 0.18, 1)
                ).astype("f")
            if name == "Eski projektör":
                v = self.noise(cv.cvtColor(gray, cv.COLOR_GRAY2BGR), rng, 15)
                img = cv.transform(v, np.diag([0.76, 0.95, 1.08]).astype("f"))
                if rng.random() < 0.36:
                    x = int(rng.integers(w))
                    cv.line(img, (x, 0), (x + 2, h), (170, 190, 210), 1)
            return (img * self.radial[:, :, None]).astype("uint8")
        ratio = min(1, 700 / max(h, w))
        a, b = max(12, round(w * ratio)), max(12, round(h * ratio))
        if name == "Rüya parıltısı":
            cut = cv.resize(img, (a, b), interpolation=cv.INTER_AREA)
            glow = cv.GaussianBlur(
                cv.subtract(cut, (85, 85, 85, 0)), (0, 0), max(2, a / 52)
            )
            return light(img, cv.convertScaleAbs(glow, alpha=1.45))
        if name in ("Işık sızıntısı", "Tarayıcı"):
            y, x = np.mgrid[0 : 1 : b * 1j, 0 : 1 : a * 1j]
            if name == "Tarayıcı":
                pos = (t * 0.52 % 1) * 1.35 - 0.15
                dist = y - pos
                overlay = np.exp(-900 * dist**2)[:, :, None] * [255, 254, 95] + np.exp(
                    -60 * dist**2
                )[:, :, None] * [155, 131, 25]
            else:
                z = (x - 0.5 - 0.65 * sin(phase * 0.28)) ** 2 + (
                    y - 0.45 - 0.42 * cos(phase * 0.44)
                ) ** 2
                overlay = np.exp(-5 * z)[:, :, None] * [18, 87, 248] + np.exp(-24 * z)[
                    :, :, None
                ] * [65, 136, 202]
            return light(img, overlay.clip(0, 255).astype("uint8"))
        snow = name == "Kar"
        rain = name == "Yağmur"
        big = name == "Bokeh ışıkları"
        canvas = np.zeros((b, a, 3), np.uint8)
        particles = np.random.default_rng(182)
        for x, y, r, s in particles.random((28 if big else 225, 4)):
            u = int(
                a
                * (
                    (
                        x
                        + 0.036 * sin(phase * 0.29 + s * 15)
                        + (-0.15 * t if rain else 0)
                    )
                    % 1
                )
            )
            speed = (
                (0.1 + 0.24 * r) * (5 if rain else 1)
                if snow or rain
                else -(0.045 + 0.12 * r)
            )
            v = int(b * ((y + speed * t) % 1))
            if rain:
                cv.line(
                    canvas,
                    (u, v),
                    (u - 3, v + int(8 + r * 18)),
                    (135, 125, 118),
                    1,
                    cv.LINE_AA,
                )
                continue
            val = (0.34 + 0.66 * r) * (0.76 + 0.24 * sin(phase * 0.8 + 12 * s))
            color = (
                (240, 245, 250)
                if snow
                else ((245, 145, 107) if big and s > 0.52 else (55, 168, 255))
            )
            size = max(1, int((a * 0.065 if big else min(a, b) * 0.009) * (0.2 + r)))
            cv.circle(
                canvas, (u, v), size, tuple(int(c * val) for c in color), -1, cv.LINE_AA
            )
        return light(img, cv.GaussianBlur(canvas, (0, 0), 6 if big else 0.62))

    @staticmethod
    def noise(img, rng, amount):
        grain = rng.normal(0, amount, img.shape[:2]).astype("int16")
        return cv.add(img, cv.merge((grain, grain, grain)), dtype=cv.CV_8U)


class Stack:
    def __init__(self, cfg):
        self.first = Effects(cfg)
        self.second = None
        if cfg.get("fx2", EFFECTS[0]) != EFFECTS[0]:
            self.second = Effects(
                dict(
                    fx=cfg["fx2"],
                    fx_mix=cfg.get("fx2_mix", 50),
                    fx_speed=cfg.get("fx_speed", 100),
                    fx_start=cfg.get("fx_start", 0.0),
                    fx_duration=cfg.get("fx_duration", 0.0),
                )
            )
        self.description = " + ".join(
            x.description for x in (self.first, self.second) if x and x.active
        )
        self.animated = any(x and x.animated for x in (self.first, self.second))

    def render(self, img, t):
        img = self.first.render(img, t)
        return self.second.render(img, t) if self.second else img
