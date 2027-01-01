"""Simulated hardware routing + a real encode retry on a machine without GPU drivers."""

from unittest.mock import patch
from pathlib import Path
import tempfile, sys
import hardware as h
import engine
from media_tools import findff


def routing():
    assert h.order("win32", ["Intel UHD", "NVIDIA GeForce RTX 2060"])[0] == 1
    assert h.order("win32", ["AMD Radeon RX 6700"])[0] == 2
    assert h.order("win32", ["Intel Iris Xe"])[0] == 3
    assert h.order("linux", ["AMD PCI 0x4444"])[0] == 5
    assert h.options("darwin") == [4]
    assert h.apple_devices('{"SPDisplaysDataType":[{"sppci_model":"Apple M2"}]}') == [
        "Apple M2"
    ]
    assert h.apple_devices("not-json") == []
    for system, wanted in [("win32", 3), ("linux", 1), ("darwin", 4)]:
        with (
            patch.object(sys, "platform", system),
            patch.object(h, "devices", return_value=()),
        ):
            assert h.choose(-1, lambda m, p: m == wanted)[0] == wanted
            assert h.choose(-1, lambda m, p: False) == (0, [])
            assert h.choose(0, lambda m, p: True) == (0, [])
    print("Windows • Linux • macOS routing OK")


def actual_fallback():
    ff = findff()
    with tempfile.TemporaryDirectory() as folder:
        dest = Path(folder) / "test.mp4"
        with (
            patch.object(h, "pilot", return_value=(1, [])),
            patch.object(
                h,
                "enc_args",
                side_effect=lambda m, *args: ["invalid_encoder"] if m else h.CODECS[0],
            ),
        ):
            report = engine.run(
                ff,
                str(Path(__file__).with_name("Ornek.mp4")),
                dest,
                dict(encoder=-1, cuda=False, fx_only=True, fx="Ayna", duration=0.5),
            )
        assert report["encoder"] == h.NAMES[0] and engine.media(ff, str(dest))[-1] > 0.4
    print("Encoder failure -> H.264 CPU OK")


if __name__ == "__main__":
    routing()
    actual_fallback()
