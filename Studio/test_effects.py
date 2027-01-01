"""Exercise the color processor, effect timeline and final H.264/AAC output."""
from pathlib import Path
import subprocess as sp
import tempfile
import numpy as np
import effects
import engine
from media_tools import findff


def test_filters(folder):
    frame = np.random.default_rng(7).integers(0, 256, (180, 320, 3), dtype=np.uint8)
    assert np.array_equal(frame, effects.Stack({}).render(frame, 0.0))
    for key, names in (("look", list(effects.LOOKS)[1:]), ("fx", effects.EFFECTS[1:])):
        for name in names:
            stack = effects.Stack({key: name})
            for t in (0.36, 4800.2):
                result = stack.render(frame.copy(), t)
                assert result.shape == frame.shape and result.dtype == frame.dtype, name
                assert not np.array_equal(result, frame), name
        print(key, len(names))
    cube = folder / "swap.cube"
    cube.write_text("LUT_3D_SIZE 2\n" + "".join(
        f"{b} {g} {r}\n" for b in (0, 1) for g in (0, 1) for r in (0, 1)
    ), encoding="ascii")
    processor = effects.Stack(dict(look=effects.LUT, cube=str(cube)))
    assert np.allclose(processor.render(frame, 0), frame[:, :, ::-1], atol=1)
    print("LUT OK")


def test_export(folder, ff):
    src, dst = str(folder / "input.mp4"), str(folder / "output.mp4")
    sp.run([ff, "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30:duration=2",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", src], check=True)
    report = engine.run(ff, src, dst, dict(encoder=0, cuda=False, fx_only=True, fx="Ayna",
                        fx2="Neon kontur", fx_mix=100, fx2_mix=75, fx_start=.5, fx_duration=.75))
    assert report["frames"] == 60 and report["crop"] == 0
    meta = engine.media(ff, dst)[0]
    assert {"h264", "aac"} <= {s["codec_name"] for s in meta["streams"]}
    pcm = sp.check_output([ff, "-v", "error", "-i", dst, "-ac", "1", "-ar", "48000", "-f", "s16le", "-"])
    sound = np.frombuffer(pcm, dtype="<i2")
    assert 95000 <= len(sound) <= 98000 and sound.std() > 1000

    def decode(path):
        raw = sp.check_output([ff, "-v", "error", "-i", path, "-pix_fmt", "bgr24", "-f", "rawvideo", "-"])
        return np.frombuffer(raw, np.uint8).reshape(60, 180, 320, 3).astype(np.float32)

    delta = np.abs(decode(src) - decode(dst)).mean(axis=(1, 2, 3))
    print("MAE", [round(float(x.mean()), 2) for x in (delta[:15], delta[15:38], delta[38:])])
    assert delta[:15].max() < 8 and delta[15:38].min() > 25 and delta[38:].max() < 8
    print("60 frames, H264 + AAC OK")
    report = engine.run(ff, str(Path(__file__).with_name("Yuruyus.mp4")), str(folder / "walk.mp4"),
                        dict(encoder=0, cuda=False, look="Kuzey", fx="Altın toz", fx2="Işık sızıntısı",
                             profile="Otomatik", crop=6))
    print(report["frames"], report["l1frames"], report["crop"], report["effects"])
    assert report["frames"] == report["l1frames"] == 120 and report["crop"] <= 6


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test_filters(Path(tmp))
        test_export(Path(tmp), findff())
