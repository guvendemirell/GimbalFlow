"""Offline hardware inventory and H.264 selection. A name alone never enables a codec."""

from pathlib import Path
from functools import lru_cache
import ctypes as ct
import platform, json, subprocess as sp, sys, os, shutil

AUTO = -1
NAMES = [
    "İşlemci (x264)",
    "NVIDIA NVENC",
    "AMD AMF",
    "Intel Quick Sync",
    "Apple VideoToolbox",
    "Linux VA-API",
]
CODECS = [
    ["libx264", "-crf", "18", "-preset", "fast"],
    [
        "h264_nvenc",
        "-preset",
        "p4",
        "-tune",
        "hq",
        "-rc",
        "vbr",
        "-cq",
        "19",
        "-b:v",
        "0",
    ],
    ["h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", "18", "-qp_p", "20"],
    ["h264_qsv", "-global_quality", "20"],
    ["h264_videotoolbox", "-allow_sw", "0", "-b:v", "12M"],
    ["h264_vaapi", "-qp", "20"],
]
FLAGS = getattr(sp, "CREATE_NO_WINDOW", 0)


def read(cmd):
    try:
        return sp.check_output(
            cmd, timeout=7, stdin=sp.DEVNULL, stderr=sp.DEVNULL, creationflags=FLAGS
        ).decode(errors="replace")
    except (OSError, sp.SubprocessError):
        return ""


def win_devices():
    class Display(ct.Structure):
        _fields_ = [
            ("cb", ct.c_uint32),
            ("name", ct.c_wchar * 32),
            ("description", ct.c_wchar * 128),
            ("flags", ct.c_uint32),
            ("device", ct.c_wchar * 128),
            ("key", ct.c_wchar * 128),
        ]

    enum = ct.WinDLL("user32.dll", winmode=0x800).EnumDisplayDevicesW
    d = Display()
    d.cb = ct.sizeof(d)
    for i in range(128):
        if not enum(None, i, ct.byref(d), 0):
            break
        if not d.flags & 8 and d.description:
            yield d.description


def linux_devices():
    vendors = {
        "0x10de": "NVIDIA",
        "0x1002": "AMD",
        "0x8086": "Intel",
        "0x106b": "Apple",
    }
    for d in sorted(Path("/sys/bus/pci/devices").glob("*")):
        try:
            if not (d / "class").read_text().startswith("0x03"):
                continue
            vendor = vendors.get((d / "vendor").read_text().strip(), "GPU")
            pci = read(["lspci", "-s", d.name]) if shutil.which("lspci") else ""
            yield (
                pci.partition(": ")[2].strip()
                or vendor + " PCI " + (d / "device").read_text().strip()
            )
        except OSError:
            continue


def apple_devices(raw):
    try:
        return [
            str(d.get("sppci_model") or d.get("_name"))
            for d in json.loads(raw)["SPDisplaysDataType"]
            if d.get("sppci_model") or d.get("_name")
        ]
    except (ValueError, TypeError, KeyError, AttributeError):
        return []


@lru_cache(maxsize=1)
def devices():
    names = []
    if sys.platform == "darwin":
        names = apple_devices(
            read(["/usr/sbin/system_profiler", "SPDisplaysDataType", "-json"])
        )
        if not names and platform.machine() == "arm64":
            names = ["Apple Silicon"]
    else:
        cmd = shutil.which("nvidia-smi")
        if cmd:
            names += (
                read([cmd, "--query-gpu=name", "--format=csv,noheader"])
                .strip()
                .splitlines()
            )
        try:
            names.extend(win_devices() if os.name == "nt" else linux_devices())
        except (OSError, AttributeError):
            pass
    return tuple(dict.fromkeys(n.strip() for n in names if n.strip()))


def options(system=None):
    system = system or sys.platform
    if system == "darwin":
        return [4]
    if system == "win32":
        return [1, 2, 3]
    return [1, 5, 3, 2]


def order(system, names):
    text = " ".join(names).lower()
    vendors = {
        1: ("nvidia", "geforce", "quadro"),
        2: ("amd", "radeon", "advanced micro"),
        3: ("intel",),
        4: ("apple",),
        5: ("intel", "amd", "radeon", "advanced micro"),
    }
    return sorted(options(system), key=lambda m: not any(s in text for s in vendors[m]))


def enc_args(mode, w, h, fps):
    args = CODECS[mode].copy()
    if mode == 4:
        args[-1] = str(int(max(3e6, min(100e6, w * h * fps * 0.2))))
    return args


def filters(mode, chain):
    return chain + (",format=nv12,hwupload" if mode == 5 else "")


def candidates(mode):
    for m in order(sys.platform, devices()) if mode == AUTO else [mode]:
        if m == 5:
            for dev in sorted(Path("/dev/dri").glob("renderD*")):
                yield m, ["-vaapi_device", str(dev)]
        elif m in options():
            yield m, []


def choose(mode, probe):
    if mode != 0:
        for m, pre in candidates(mode):
            if probe(m, pre):
                return m, pre
    return 0, []


def check(cmd):
    try:
        return (
            sp.run(
                cmd,
                creationflags=FLAGS,
                stdin=sp.DEVNULL,
                stdout=sp.DEVNULL,
                stderr=sp.DEVNULL,
                timeout=15,
            ).returncode
            == 0
        )
    except (OSError, sp.TimeoutExpired):
        return False


def pilot(common, raw, mode, w, h, fps):
    def probe(m, pre):
        return check(
            common
            + pre
            + raw
            + [
                "-frames:v",
                "4",
                "-vf",
                filters(m, "pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p"),
                "-c:v",
            ]
            + enc_args(m, w, h, fps)
            + ["-f", "null", "-"]
        )

    return choose(mode, probe)


@lru_cache(maxsize=1)
def summary(ff):
    label = " · ".join(devices()) or "GPU adı alınamadı"
    if not ff:
        return label
    src = str(Path(__file__).with_name("Ornek.mp4"))
    mode, _ = pilot(
        [ff, "-v", "error", "-nostdin", "-abort_on", "empty_output"],
        ["-i", src, "-an"],
        AUTO,
        640,
        360,
        30,
    )
    return label + "\nOtomatik kodlayıcı · " + NAMES[mode]
