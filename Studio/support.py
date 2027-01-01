"""Local files, diagnostics, comparison frames and worker thread."""

from pathlib import Path
import os, sys, tempfile, time, subprocess as sp, shutil, traceback, json, threading
from PySide6.QtCore import QThread, Signal, QStandardPaths
import engine as E
import quality
import pathopt
import effects
from media_tools import findff, MISSING
import cv2, numpy as np
import compute, hardware, platform

BASE = Path(__file__).resolve().parent


def metrics():
    cmd = shutil.which("nvidia-smi")
    if not cmd:
        return ""
    try:
        b = sp.check_output(
            [
                cmd,
                "--query-gpu=name,temperature.gpu,memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            creationflags=E.FLAGS,
            timeout=3,
            stderr=sp.DEVNULL,
        )
        name, t, u, m, p = b.decode().splitlines()[0].split(", ")
        return f"{name.replace('NVIDIA GeForce ', '')}   ·   {t} °C    ·    {u} / {m} MB    ·    %{p}"
    except Exception:
        return ""


def diagnose(ff, config, notify, tick):
    lines = [
        "GimbalFlow 2.1.0    •    Donanım testi",
        time.strftime("%Y-%m-%d %H:%M"),
        platform.system() + " • " + platform.machine(),
        hardware.summary(ff),
        metrics(),
    ]
    try:
        ok = pathopt.self_test()
        lines.append(
            "vid.stab L1   " + ("geçti (CPU)" if ok else "sayısal test başarısız")
        )
    except Exception as exc:
        lines.append("vid.stab L1 kullanılamadı. " + str(exc))
    try:
        lines.append(
            "OpenColorIO "
            + effects.ocio().__version__
            + "   ·   "
            + str(len(effects.EFFECTS) - 1)
            + " efekt"
        )
    except Exception as err:
        lines.append("OpenColorIO   ·   " + str(err))
    notify("GPU kontrolü", 0.1, 0, "")
    cfg = dict(config, cuda=True, flow=True)
    gpu = compute.device(cfg)
    try:
        if gpu.ctx.value:
            lines.extend(
                [
                    gpu.name,
                    gpu.backend + " görüntü dönüşümü ve AI sayısal testi geçti.",
                    "AI motoru   "
                    + ("TensorRT" if gpu.trt_state else gpu.backend)
                    + (" · karma FP16" if gpu.fp16 else " · FP32"),
                ]
            )
            if gpu.backend == "CUDA":
                image = np.random.default_rng(7).integers(0, 256, (360, 640), np.uint8)
                pts = cv2.goodFeaturesToTrack(image, 200, 0.01, 8)
                flow = gpu.optical(image, np.roll(image, 5, axis=1), pts)
                ok = (
                    flow is not None
                    and abs(np.median(flow[:, 0] - pts[:, 0, 0]) - 5) < 1
                )
                lines.append(
                    "NVIDIA Optical Flow   "
                    + ("geçti" if ok else "kullanılamadı, OpenCV devrede")
                )
            if getattr(gpu, "trt_note", None):
                lines.append("TensorRT   " + gpu.trt_note)
        else:
            lines.append("GPU hesaplama kullanılamadı. İşlemci devrede. " + gpu.reason)
    finally:
        gpu.close()
    tick()
    if not ff:
        lines.append(MISSING)
    else:
        lines.append(
            "Video araçları   ·   "
            + ("Paket içi" if Path(ff).parent == BASE / "bin" else "Sistem")
        )
        for tool in (Path(ff), Path(ff).with_name("ffprobe" + Path(ff).suffix)):
            lines.append(
                E.read([str(tool), "-version"])
                .decode(errors="replace")
                .splitlines()[0][:80]
            )
        src = str(BASE / "Ornek.mp4")
        base = [ff, "-v", "error", "-nostdin", "-abort_on", "empty_output"]
        raw = ["-i", src, "-an"]
        for index, mode in enumerate(hardware.options() + [0]):
            key = hardware.NAMES[mode]
            notify(key + " sınanıyor", 0.22 + index * 0.075, 0, "")
            if mode:
                ok = hardware.pilot(base, raw, mode, 640, 360, 30)[0] == mode
            else:
                ok = E.check(
                    base
                    + raw
                    + ["-frames:v", "4", "-c:v", "libx264", "-f", "null", "-"]
                )
            lines.append(key + "   " + ("geçti" if ok else "kullanılamadı"))
            tick()
        try:
            with tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "test.mp4"
                start = time.monotonic()
                rep = E.run(
                    ff,
                    src,
                    out,
                    dict(
                        cfg,
                        duration=4,
                        profile="Otomatik",
                        strength=100,
                        jelly=True,
                        crop=6,
                        ai=True,
                        encoder=hardware.AUTO,
                        target=None,
                        gyro=None,
                        start=0,
                        fps60=False,
                        size=0,
                    ),
                    notify,
                    tick,
                )
                if E.media(ff, str(out))[-1] <= 0:
                    raise ValueError("Test videosu okunamadı.")
                lines += [
                    "Uçtan uca MP4 testi geçti.",
                    "Etkin GPU işlemleri   " + (" · ".join(rep["used"]) or "yok"),
                    f"{rep['encoder']}   ·   {rep['frames']} kare   ·   {time.monotonic() - start:.1f} sn",
                ]
                tick()
                try:
                    lines.append(quality.compare(ff, src, out))
                except Exception as exc:
                    lines.append("Görüntü ölçümü yapılamadı. " + str(exc))
        except Stop:
            raise
        except Exception as err:
            lines.append("Uçtan uca MP4 testi başarısız. " + str(err))
    return "\n".join(filter(None, lines))


def poster(ff, source, start):
    raw = E.read(
        [
            ff,
            "-loglevel",
            "error",
            "-ss",
            str(start),
            "-i",
            source,
            "-map",
            "0:V:0",
            "-frames:v",
            "1",
            "-vf",
            "scale=960:620:force_original_aspect_ratio=decrease",
            "-c:v",
            "mjpeg",
            "-f",
            "image2pipe",
            "-",
        ]
    )
    if not raw:
        raise ValueError("İlk kare alınamadı.")
    return raw


def comparison(ff, source, out, start, w, h, tick):
    scale = min(880 / w, 520 / h, 1)
    w, h = max(2, round(w * scale / 2) * 2), max(2, round(h * scale / 2) * 2)
    vf = f"fps=20,scale={w}:{h},setsar=1"
    cmd = [
        ff,
        "-v",
        "error",
        "-ss",
        str(start),
        "-i",
        source,
        "-i",
        str(out),
        "-filter_complex",
        f"[0:V:0]{vf}[a];[1:V:0]{vf}[b];[a][b]hstack=shortest=1",
        "-an",
        "-t",
        "4",
        "-pix_fmt",
        "bgr24",
        "-f",
        "rawvideo",
        "-",
    ]
    pairs = []
    with E.pipe(cmd) as stream:
        while True:
            tick()
            frame = E.read_frame(stream, (h, w * 2, 3))
            if frame is None:
                break
            pairs.append(
                tuple(
                    cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 91])[
                        1
                    ].tobytes()
                    for im in (frame[:, :w], frame[:, w:])
                )
            )
    return pairs


def publish(temp, path):
    for index in range(10000):
        dest = (
            path if not index else path.with_name(f"{path.stem} ({index}){path.suffix}")
        )
        try:
            if os.name == "nt":
                os.rename(temp, dest)
            else:
                os.link(temp, dest)
            return dest
        except FileExistsError:
            pass
    raise ValueError("Çıktı adı bulunamadı.")


class Stop(Exception):
    pass


class Worker(QThread):
    pulse = Signal(str, int, str)
    result = Signal(str, object)

    def __init__(self, task, sources, cfg, dest):
        super().__init__()
        self.task = task
        self.sources = sources
        self.cfg = cfg
        self.dest = dest
        self.paused = False
        self.aborted = False
        self.last = ""
        self.base = time.monotonic()

    def tick(self):
        while self.paused and not self.aborted:
            time.sleep(0.1)
        if self.aborted:
            raise Stop

    def notify(self, s, p, i, dev):
        if self.last != s:
            self.base = time.monotonic()
            self.last = s
        t = max(0.01, time.monotonic() - self.base)
        speed = (
            f"  ·  {i / t:.1f} kare/sn  ·  ~{int(t * (1 - p) / p)} sn"
            if i > 0 and 0.01 < p < 1
            else ""
        )
        self.pulse.emit(s, max(0, min(100, round(p * 100))), dev + speed)

    def run(self):
        try:
            self.work()
        except Stop:
            self.result.emit("message", "İptal edildi. Tamamlanan dosyalar korundu.")
        except Exception as err:
            self.result.emit("error", str(err) + "\n" + traceback.format_exc()[-1200:])

    def work(self):
        ff = findff()
        if self.task == "test":
            text = diagnose(ff, self.cfg, self.notify, self.tick)
            try:
                dest = (
                    Path(
                        QStandardPaths.writableLocation(
                            QStandardPaths.AppLocalDataLocation
                        )
                    )
                    / "Raporlar"
                )
                dest.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    "w",
                    prefix="Kart-testi-",
                    suffix=".txt",
                    dir=dest,
                    delete=False,
                    encoding="utf-8",
                ) as f:
                    f.write(text)
                text += "\n\nRapor kaydedildi\n" + f.name
            except OSError:
                text += (
                    "\n\nRapor diske yazılamadı. Kopyala düğmesini kullanabilirsiniz."
                )
            self.result.emit("test", text)
            return
        if not ff:
            raise ValueError(MISSING)
        completed = []
        for idx, source in enumerate(self.sources):
            self.tick()
            cfg = self.cfg.copy()
            try:
                meta, w, h, side, rate, total = E.media(ff, source)
                if self.task == "poster":
                    self.result.emit(
                        "poster",
                        (poster(ff, source, cfg["start"]), w, h, float(rate), total),
                    )
                    return
                if self.task == "analyze":
                    rep = E.run(ff, source, None, cfg, self.notify, self.tick, True)
                    self.result.emit("report", rep)
                    return
                preview = self.task == "preview"
                if preview:
                    offset = (
                        cfg.get("fx_start", 0.0) if effects.Stack(cfg).animated else 0.0
                    )
                    if offset and not cfg.get("target"):
                        remain = (cfg.get("duration") or total - cfg["start"]) - offset
                        if remain <= 0:
                            raise ValueError(
                                "Efekt başlangıcı seçilen bölümün dışında."
                            )
                        cfg["start"] += offset
                        cfg["fx_offset"] = offset
                        cfg["duration"] = min(4, remain)
                    else:
                        cfg["duration"] = min(4, cfg.get("duration") or 4)
                dest = None if preview else Path(self.dest)
                if dest:
                    dest.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=dest, prefix="gimbalflow-") as folder:
                    tmp = Path(folder) / "render.mp4"

                    def progress(s, p, i, dev):
                        self.notify(
                            f"{idx + 1}/{len(self.sources)}  ·  " + s, p, i, dev
                        )

                    rep = E.run(ff, source, tmp, cfg, progress, self.tick)
                    self.tick()
                    if E.media(ff, str(tmp))[-1] <= 0:
                        raise ValueError("Geçersiz çıktı")
                    self.result.emit("report", rep)
                    if preview:
                        self.notify("Önizleme hazırlanıyor", 1, 0, "")
                        pairs = comparison(
                            ff, source, tmp, cfg["start"], w, h, self.tick
                        )
                        if not pairs:
                            raise ValueError("Klip önizleme için çok kısa.")
                        self.result.emit("preview", (pairs, rep))
                        return
                    outfile = publish(tmp, dest / (Path(source).stem + " - GimbalFlow.mp4"))
                    desc = " · ".join(rep["used"] + [rep["encoder"]])
                    extra = []
                    if rep.get("effects"):
                        extra.append("Efektler   ·   " + rep["effects"])
                    if cfg.get("fx_only"):
                        extra.append("Sabitleme kapalı")
                    if rep["l1frames"]:
                        extra.append(f"vid.stab L1   ·   {rep['l1frames']} kare")
                    if rep["l1fallback"]:
                        extra.append(
                            "L1 yerine standart yumuşatma kullanıldı. "
                            + rep["l1fallback"]
                        )
                    if rep.get("trt_note"):
                        extra.append("TensorRT devre dışı. " + rep["trt_note"])
                    if rep["gyro"]:
                        extra.append("Jiroskop kullanıldı")
                    if rep["tracked"]:
                        extra.append("Hedef takibi " + str(rep["tracked"]) + " kare")
                    if rep.get("detail"):
                        extra.append("AI büyütme")
                    if rep["fallback"]:
                        extra.append(
                            "AI ve düzeltme için işlemci seçildi. Ayrıntılar için Kartımı test et düğmesini kullanın."
                        )
                    notes = [str(outfile), desc, " · ".join(extra)]
                    if len(self.sources) == 1:
                        self.result.emit("output", str(outfile))
                        self.notify("Kayıt kontrol ediliyor", 1, 0, "")
                        if (
                            Path(source).resolve()
                            in (
                                (BASE / "Ornek.mp4").resolve(),
                                (BASE / "Yuruyus.mp4").resolve(),
                            )
                            and cfg["start"] == 0
                            and rep["frames"] == 120
                            and not rep.get("effects")
                            and not cfg.get("fx_only")
                        ):
                            try:
                                if Path(source).name == "Yuruyus.mp4":
                                    notes.append(
                                        quality.pan_compare(
                                            ff, source, outfile, self.tick
                                        )
                                    )
                                else:
                                    notes.append(quality.compare(ff, source, outfile))
                            except Stop:
                                raise
                            except Exception as exc:
                                notes.append("Görüntü ölçümü yapılamadı. " + str(exc))
                        self.tick()
                        try:
                            pairs = comparison(
                                ff, source, outfile, cfg["start"], w, h, self.tick
                            )
                            if not pairs:
                                raise ValueError("Klip çok kısa.")
                            self.result.emit("preview", (pairs, rep))
                        except Stop:
                            raise
                        except Exception as exc:
                            notes.append(
                                "Kayıt tamamlandı. Karşılaştırma açılamadı. " + str(exc)
                            )
                    completed.append("\n".join(notes))
            except Stop:
                raise
            except Exception as exc:
                if len(self.sources) == 1:
                    raise
                completed.append("Hata • " + Path(source).name + " • " + str(exc))
        self.result.emit("done", "\n".join(completed))
