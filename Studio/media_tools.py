"""Prefer the matching bundled executables. Never modify PATH."""

import os, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MISSING = "FFmpeg veya ffprobe eksik. Lütfen platformunuza uygun tam paketi kurun."


def findff(root=ROOT, windows=os.name == "nt"):
    ext = ".exe" if windows else ""
    tools = [Path(root) / "bin" / (name + ext) for name in ("ffmpeg", "ffprobe")]
    if all(
        p.is_file() and p.stat().st_size and (windows or os.access(p, os.X_OK))
        for p in tools
    ):
        return str(tools[0])
    if windows:
        return ""
    path = shutil.which("ffmpeg")
    return path if path and Path(path).with_name("ffprobe").is_file() else ""
