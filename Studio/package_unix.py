"""Linux x86-64 and macOS cross-packager, run on Linux. See PROJE.md for tools."""

import argparse, hashlib, json, os, plistlib, subprocess as sp, sys, shutil, tarfile, zipfile
from pathlib import Path
import package as win

ROOT = win.ROOT
OUT = ROOT.parent
CACHE = OUT / "deps"
STEM = win.STEM
LOCK = json.loads((ROOT / "dependencies.json").read_text())


def run(*args):
    sp.run([str(a) for a in args], check=True)


def fetch(name):
    f = CACHE / name
    rec = LOCK[name]
    if not f.exists():
        CACHE.mkdir(exist_ok=True)
        run("curl", "-fLsS", rec["url"], "-o", f)
    with f.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != rec["sha256"]:
            raise ValueError("SHA256 " + str(f))
    return f


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data, encoding="utf-8")


def prepare(arch):
    sub = CACHE / arch
    sub.mkdir(exist_ok=True, parents=True)
    for asset in ["python-" + arch + ".tar.gz"] + (
        ["fflinux.tar.xz"] if arch == "linux" else []
    ):
        f = fetch(asset)
        if not (sub / ("python" if asset.startswith("python") else "bin")).exists():
            with tarfile.open(f) as t:
                for info in t:
                    if asset == "fflinux.tar.xz":
                        if "/" not in info.name:
                            continue
                        info.name = info.name.split("/", 1)[1]
                        if info.name not in (
                            "LICENSE.txt",
                            "bin/ffmpeg",
                            "bin/ffprobe",
                        ):
                            continue
                    t.extract(info, sub, filter="data")
    native = ROOT / "vidstab"
    solver = [
        "-O3",
        "-shared",
        "-DVIDSTAB_STATIC_DEFINE",
        "-DUSE_IPM",
        native / "lpsolver_ipm.c",
        native / "denge_path.c",
    ]
    if arch == "linux":
        run("gcc", "-fPIC", *solver, "-lm", "-o", sub / "denge_path.so")
        run(
            "gcc",
            "-shared",
            "-O2",
            "-fPIC",
            "-I",
            ROOT / "gpu",
            ROOT / "gpu/flow.c",
            "-ldl",
            "-o",
            sub / "flow.so",
        )
    else:
        zig = [
            os.environ.get("ZIG", "zig"),
            "cc",
            "-target",
            ("aarch64" if arch == "arm64" else "x86_64") + "-macos.13.0",
        ]
        run(*zig, *solver, "-o", sub / "denge_path.dylib")
        run(*zig, "-shared", "-O2", ROOT / "gpu/metal.c", "-o", sub / "metal.dylib")
        run(*zig, "-O2", ROOT / "mac-launch.c", "-o", sub / "Denge")


def chosen(n):
    if "__pycache__" in n or "/tests/" in n or "/test/" in n or "/include/" in n:
        return False
    if n.startswith("PyOpenColorIO/bin/") or "/libqpdf." in n:
        return False
    if n.startswith("PySide6/Qt/lib/"):
        return n.split("/")[3].split(".")[0].replace("libQt6", "Qt") in [
            "QtCore",
            "QtGui",
            "QtWidgets",
            "QtDBus",
            "QtNetwork",
            "QtSvg",
            "QtOpenGL",
            "QtXcbQpa",
            "QtWaylandClient",
            "QtWaylandEglClientHwIntegration",
            "QtPrintSupport",
            "QtConcurrent",
            "libicudata",
            "libicui18n",
            "libicuuc",
        ]
    if n.startswith("PySide6/Qt/plugins/"):
        return n.split("/")[3] in [
            "platforms",
            "platformthemes",
            "imageformats",
            "iconengines",
            "styles",
            "xcbglintegrations",
            "wayland-shell-integration",
            "wayland-graphics-integration-client",
            "wayland-decoration-client",
        ]
    if n.startswith("PySide6/"):
        return n.startswith(
            (
                "PySide6/QtCore.",
                "PySide6/QtGui.",
                "PySide6/QtWidgets.",
                "PySide6/libpyside6.",
                "PySide6/support/",
                "PySide6/_",
                "PySide6/Qt/translations/qtbase_tr",
            )
        )
    return True


def populate(root, arch):
    mac = arch != "linux"
    sub = CACHE / arch
    for p in win.select():
        if (
            p.parts[0] in win.DEPS
            or str(p) in win.DEV
            or p.suffix in (".dll", ".exe")
            or str(p) in ["gpu/build.py", "boot.py"]
            or (mac and p.suffix in (".cubin", ".ptx"))
            or p.parts[:2] == ("licenses", "FFmpeg")
        ):
            continue
        copy(ROOT / p, root / p)
    copy(sub / "python/bin/python3.12", root / "python/bin/python3.12")
    lib = Path("python/lib/python3.12")
    for f in (sub / lib).rglob("*"):
        p = f.relative_to(sub / lib)
        if (
            not f.is_file()
            or p.parts[0]
            in ("site-packages", "ensurepip", "idlelib", "tkinter", "turtledemo")
            or f.name.startswith(("_tkinter", ".empty"))
            or "__pycache__" in p.parts
        ):
            continue
        copy(f, root / lib / p)
    tools = []
    for name in LOCK:
        if not name.endswith(".whl"):
            continue
        if mac:
            if "macosx" not in name or not name.endswith(
                ("universal2.whl", ("arm64" if arch == "arm64" else "x86_64") + ".whl")
            ):
                continue
        elif "manylinux" not in name:
            continue
        tools.append(name)
        with zipfile.ZipFile(fetch(name)) as z:
            for n in z.namelist():
                if not n.endswith("/") and chosen(n):
                    z.extract(n, root / lib / "site-packages")
    assert len(tools) == 5, tools
    if mac:
        copy(sub / "metal.dylib", root / "gpu/metal.dylib")
        copy(sub / "denge_path.dylib", root / "vidstab/denge_path.dylib")
    else:
        copy(sub / "flow.so", root / "gpu/flow.so")
        copy(sub / "denge_path.so", root / "vidstab/denge_path.so")
    for t in ["ffmpeg", "ffprobe"]:
        if mac:
            tools.append(t + "-darwin-" + arch)
        copy(fetch(tools[-1]) if mac else sub / "bin" / t, root / "bin" / t)
    if not mac:
        tools.append("fflinux.tar.xz")
    tools.append("python-" + arch + ".tar.gz")
    copy(
        ROOT / "licenses/GPL-3" if mac else sub / "LICENSE.txt",
        root / "licenses/FFmpeg/LICENSE",
    )
    write(
        root / "licenses/FFmpeg/KAYNAK.txt",
        (
            "https://github.com/eugeneware/ffmpeg-static/releases/tag/b6.1.1\nhttps://ffmpeg.org/releases/ffmpeg-"
            + ("6.0" if arch == "arm64" else "6.1.1")
            + ".tar.xz"
            if mac
            else "https://github.com/FFmpeg-Builds/FFmpeg-Builds\nhttps://github.com/FFmpeg/FFmpeg/commit/bb18a56c46"
        )
        + "\nFFmpeg ve ffprobe GPL araçları ayrı süreçlerde çalıştırılır. Derleme seçenekleri için bin/ffmpeg -buildconf komutunu kullanın.\n",
    )
    write(
        root / "licenses/dagitim.json",
        json.dumps({n: LOCK[n] for n in tools}, indent=2),
    )
    for f in root.rglob("*"):
        f.chmod(
            0o755
            if f.is_dir() or f.name in ["ffmpeg", "ffprobe", "python3.12"]
            else 0o644
        )


def mac_app(arch, base, root):
    from PIL import Image

    c = base / "Denge AI Studio.app/Contents"
    copy(CACHE / arch / "Denge", c / "MacOS/Denge")
    (c / "MacOS/Denge").chmod(0o755)
    Image.open(ROOT / "logo.ico").resize((1024, 1024)).save(c / "Resources/Denge.icns")
    (c / "Info.plist").write_bytes(
        plistlib.dumps(
            dict(
                CFBundleDisplayName="Denge AI Studio",
                CFBundleName="Denge AI Studio",
                CFBundleIdentifier="studio.denge.video",
                CFBundlePackageType="APPL",
                CFBundleExecutable="Denge",
                CFBundleIconFile="Denge.icns",
                CFBundleVersion=win.VER,
                CFBundleShortVersionString=win.VER,
                LSMinimumSystemVersion="13.0",
                NSHighResolutionCapable=True,
                NSPrincipalClass="NSApplication",
            )
        )
    )
    copy(root / "README.txt", base / "OKU.txt")


def dmg(arch, base):
    raw = OUT / (arch + ".hfs")
    with raw.open("wb") as f:
        f.truncate(880 * 1024**2)
    run("mkfs.hfsplus", "-v", "Denge AI Studio", raw)
    run("hfsplus", raw, "addall", base)
    for f in base.rglob("*"):
        if f.is_file() and f.name in ("Denge", "ffmpeg", "ffprobe", "python3.12"):
            run("hfsplus", raw, "chmod", "0755", "/" + str(f.relative_to(base)))
    run("hfsplus", raw, "symlink", "/Applications", "/Applications")
    run(
        "dmg",
        "build",
        raw,
        OUT
        / (
            STEM
            + "-macOS-"
            + ("Apple-Silicon" if arch == "arm64" else "Intel")
            + ".dmg"
        ),
    )


def linux(base, root):
    desk = """[Desktop Entry]
Type=Application
Name=Denge AI Studio
Comment=Video sabitleme ve efektler
Exec=denge-ai-studio
Icon=denge-ai-studio
Terminal=false
Categories=AudioVideo;Video;
"""
    runfile = """#!/bin/sh
set -eu
HERE="$(CDPATH= cd -- "$(dirname -- "$(readlink -f -- "$0")")" && pwd)"
ROOT="$HERE/opt/denge-ai-studio"
exec "$ROOT/python/bin/python3.12" -I -B -X utf8 "$ROOT/start.py" "$@"
"""
    icon = "denge-ai-studio.svg"
    desktop = "denge-ai-studio.desktop"
    write(base / "usr/share/applications" / desktop, desk)
    copy(root / "logo.svg", base / "usr/share/icons/hicolor/scalable/apps" / icon)
    write(
        base / "usr/bin/denge-ai-studio",
        runfile.replace("$HERE/opt/", "$HERE/../../opt/"),
    )
    (base / "usr/bin/denge-ai-studio").chmod(0o755)
    for p in [base, *base.rglob("*")]:
        if p.is_dir():
            p.chmod(0o755)
        elif not os.access(p, os.X_OK):
            p.chmod(0o644)
    if args.stage:
        return
    deb = OUT / "deb-root"
    shutil.copytree(base, deb, copy_function=os.link)
    write(
        deb / "DEBIAN/control",
        f"""Package: denge-ai-studio
Version: {win.VER}
Architecture: amd64
Section: video
Priority: optional
Maintainer: Denge AI Studio <dengeteam@localhost>
Depends: libc6 (>= 2.34), libstdc++6, libgl1, libegl1, libglib2.0-0, libxkbcommon0, libxkbcommon-x11-0, libfontconfig1, libdbus-1-3, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-xinerama0, libxcb-randr0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-xfixes0, libx11-xcb1, libxrender1, libxext6
Recommends: pciutils
Description: Denge AI Studio video stabilization and effects editor
""",
    )
    (deb / "DEBIAN").chmod(0o755)
    (deb / "DEBIAN/control").chmod(0o644)
    run(
        "dpkg-deb",
        "--root-owner-group",
        "-Zzstd",
        "-z8",
        "--threads-max=3",
        "-b",
        deb,
        OUT / (STEM + "-Linux-amd64.deb"),
    )
    write(base / "AppRun", runfile)
    (base / "AppRun").chmod(0o755)
    write(base / desktop, desk)
    copy(root / "logo.svg", base / icon)
    copy(root / "logo.svg", base / ".DirIcon")
    image = OUT / (STEM + "-Linux-x86_64.AppImage")
    runtime = fetch("appimage-runtime")
    run(
        "mksquashfs",
        base,
        image,
        "-noappend",
        "-comp",
        "zstd",
        "-Xcompression-level",
        "12",
        "-b",
        "1M",
        "-offset",
        runtime.stat().st_size,
        "-all-root",
        "-processors",
        "3",
        "-no-progress",
    )
    with image.open("r+b") as f:
        f.write(runtime.read_bytes())
    image.chmod(0o755)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arch", choices=["arm64", "x64", "linux"])
    parser.add_argument("--stage", action="store_true")
    args = parser.parse_args()
    arch = args.arch
    prepare(arch)
    base = OUT / ("stage-" + arch)
    root = base / (
        "opt/denge-ai-studio"
        if arch == "linux"
        else "Denge AI Studio.app/Contents/Resources/Studio"
    )
    populate(root, arch)
    if arch == "linux":
        linux(base, root)
    else:
        mac_app(arch, base, root)
        if not args.stage:
            dmg(arch, base)
