"""Generate the application, source backup and installer from a Studio working tree."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent
BUILD = OUT / "build"
VER = re.search(
    r'!define VER "([^"]+)"', (ROOT / "setup.nsi").read_text(encoding="utf-8")
).group(1)
STEM = f"GimbalFlow-{VER}"
DEPS = {"bin", "runtime"}
DEV = {
    "package.py",
    "test_hardware.py",
    "mac-launch.c",
    "dependencies.json",
    "package_unix.py",
    "test_path.py",
    "test_effects.py",
    "benchmark.py",
    "train.py",
    "train_detail.py",
    "icon.py",
    "setup.nsi",
    "PROJE.md",
    "app.rc",
    "launch.c",
}


def select():
    # Do not archive personal files, caches or exports placed next to the code.
    names = DEV | {
        "GimbalFlow.exe",
        "Ornek.mp4",
        "Yuruyus.mp4",
        "README.txt",
        "check.svg",
        "down.svg",
        "logo.ico",
        "icon.png",
        "wordmark.png",
        "down_light.svg",
        "check_light.svg",
        "logo.svg",
        "theme.css",
        "detail.npz",
        "motion.npz",
    }
    for f in sorted(ROOT.rglob("*")):
        p = f.relative_to(ROOT)
        if (
            not f.is_file()
            or f.is_symlink()
            or any(s.startswith(".") or s == "__pycache__" for s in p.parts)
        ):
            continue
        if p.suffix in {".so", ".lib", ".pyc", ".res", ".whl"}:
            continue
        if len(p.parts) == 1:
            if p.name not in names and p.suffix != ".py":
                continue
        elif p.parts[0] not in DEPS | {"gpu", "licenses", "vidstab"}:
            continue
        yield p


def archive(files, tag):
    dst = OUT / f"{STEM}-{tag}.zip"
    tmp = dst.with_suffix(".zip.tmp")
    with zipfile.ZipFile(
        tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3
    ) as z:
        for p in files:
            z.write(ROOT / p, "Studio/" + p.as_posix())
    with zipfile.ZipFile(tmp) as z:
        assert len(z.infolist()) == len(files)
        for p in files:
            if z.read("Studio/" + p.as_posix()) != (ROOT / p).read_bytes():
                raise OSError(str(p))
    tmp.replace(dst)
    print(dst.name, len(files), dst.stat().st_size, flush=True)


def stage(folder, files):
    folder.mkdir(parents=True, exist_ok=False)
    for p in files:
        (folder / p).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / p, folder / p)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-only", action="store_true")
    parser.add_argument("--full-zip", action="store_true")
    args = parser.parse_args()
    files = list(select())
    source = [p for p in files if p.parts[0] not in DEPS]
    if not args.full_zip:
        archive(source, "Kaynak")
    if args.source_only:
        return
    for name in [
        "bin/ffmpeg.exe",
        "bin/ffprobe.exe",
        "runtime/pythonw.exe",
        "runtime/PyOpenColorIO/PyOpenColorIO.pyd",
        "runtime/PyOpenColorIO/bin/OpenColorIO_2_6.dll",
        "runtime/PySide6/QtCore.pyd",
        "GimbalFlow.exe",
        "vidstab/denge_path.dll",
    ]:
        if Path(name) not in files:
            raise FileNotFoundError(name + " eksik. PROJE.md dosyasına bakın.")
    if args.full_zip:
        archive(files, "Tam-Proje")
        return
    app = [
        p for p in files if p.as_posix() not in DEV and p.as_posix() != "gpu/build.py"
    ]
    stage(BUILD / "app", app)
    stage(BUILD / "source", source)

    def win(p):
        return str(p).replace("/", "\\").replace("$", "$$")

    with (BUILD / "remove.nsh").open("w", encoding="utf-8-sig") as out:
        for p in app:
            print(f'Delete "$INSTDIR\\{win(p)}"', file=out)
        dirs = sorted(
            {d for p in app for d in p.parents if d != Path(".")},
            key=lambda d: (-len(d.parts), str(d)),
        )
        for d in dirs:
            print(f'RMDir "$INSTDIR\\{win(d)}"', file=out)
    subprocess.run(
        ["makensis", "-INPUTCHARSET", "UTF8", "-V2", "setup.nsi"], cwd=ROOT, check=True
    )


if __name__ == "__main__":
    main()
