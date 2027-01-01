import cv2 as cv, numpy as np, subprocess as sp, os
from pathlib import Path
from media_tools import findff

W, H = 640, 360


def generate(pan=False):
    rng = np.random.default_rng(44)
    city = np.zeros((480, 800, 3), np.uint8)
    city[:] = (236, 200, 145)
    cv.circle(city, (580, 70), 39, (190, 231, 255), -1)
    for i in range(12):
        l = i * 72 - 14
        height = int(rng.integers(80, 230))
        cv.rectangle(
            city,
            (l, height),
            (l + 70, 374),
            tuple(int(a) for a in rng.integers(135, 235, 3)),
            -1,
        )
        cv.rectangle(city, (l, height), (l + 70, height + 5), (92, 72, 52), -1)
        for j in range(height + 16, 319, 32):
            for k in range(3):
                cv.rectangle(
                    city,
                    (l + 7 + k * 21, j),
                    (l + 21 + k * 21, j + 21),
                    (81, 65, 48),
                    -1,
                )
                cv.rectangle(
                    city,
                    (l + 8 + k * 21, j + 2),
                    (l + 20 + k * 21, j + 19),
                    (158, 144, 101),
                    -1,
                )
        cv.rectangle(city, (l + 7, 344), (l + 42, 374), (78, 60, 45), -1)
    city[375:] = (83, 80, 74)
    city[374:382] = (204, 204, 190)
    for i in range(18):
        city[404:409, i * 47 : i * 47 + 30] = (198, 224, 247)
    for i in [98, 229, 558, 715]:
        cv.rectangle(city, (i - 5, 256), (i + 5, 381), (40, 60, 73), -1)
        for k in range(23):
            cv.circle(
                city,
                (i + int(rng.integers(-20, 20)), int(rng.integers(210, 300))),
                int(rng.integers(12, 24)),
                (69, 132 + int(rng.integers(-23, 23)), 55),
                -1,
            )
    # Fiducial line for independent wobble measurement
    city[:, 390:411] = (245, 245, 245)
    city[:, 397:404] = (5, 5, 5)
    city = np.clip(
        city.astype(float) + rng.normal(0, 4, city.shape[:2])[:, :, None], 0, 255
    ).astype("uint8")
    y, x = np.indices((H, W), dtype="float32")
    proc = sp.Popen(
        [
            findff(),
            "-y",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            "640x360",
            "-r",
            "30",
            "-i",
            "-",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "14",
            "walk.mp4",
        ],
        stdin=sp.PIPE,
    )
    for i in range(120):
        t = i / 30
        dx = 4 * np.sin(t * 6.28 * 1.6) + 1.5 * np.sin(t * 6.28 * 6.7)
        dy = 7.2 * np.sin(t * 6.28 * 1.95) + 2.9 * np.cos(t * 6.28 * 4.2)
        bend = 3.7 * np.sin(y / H * 8.8 + t * 6.28 * 4.8)
        if pan:
            dx += (i - 59.5) * 0.94
            angle = 0.008 * np.sin(2 * np.pi * 1.3 * t)
            dx = dx - (y - H / 2) * angle
            dy = dy + (x - W / 2) * angle
            bend = bend * 0.48
        frame = cv.remap(
            city,
            (x + 80 + dx + bend).astype("f"),
            (y + 60 + dy).astype("f"),
            cv.INTER_CUBIC,
        )
        proc.stdin.write(frame)
    proc.stdin.close()
    assert proc.wait() == 0


def measure(filename):
    import quality

    values = quality.measure(findff(), filename)
    print(
        filename,
        "vertical / horizontal / curvature (px)",
        np.round(values, 3),
        flush=True,
    )
    return values


if __name__ == "__main__":
    import tempfile
    import engine

    # Optical correction should not zoom in on a linear pan. Verify the crop budget on large steps.
    steps = np.zeros((120, 18))
    steps[1:, 1] = np.tile([80.0, -80.0], 60)[:119]
    for wide, cap in [(True, 0.06), (False, 0.17)]:
        plan = engine.plan(
            steps, [0, 120], 30, 640, 360, 1, [True, True, True, wide], False
        )
        assert abs(max(p[2] for p in plan) - cap) < 1.0e-6
    steps[1:, 1] = 1
    assert (
        max(
            abs(p[0][1])
            for p in engine.plan(steps, [0, 120], 30, 640, 360, 1, [True] * 4, False)[
                40:80
            ]
        )
        < 0.02
    )
    assert not engine.quiet_path(np.cumsum(steps[:, :3], axis=0), 30)
    ff = findff()
    assert ff is not None
    old = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            generate()
            before = measure("walk.mp4")
            results = []
            for bits in ("1111", "1101"):
                assert (
                    engine.process(
                        ff,
                        str(Path("walk.mp4").resolve()),
                        1,
                        0,
                        1,
                        [b == "1" for b in bits],
                    )
                    == 0
                )
                os.replace("video.mp4", bits + ".mp4")
                results.append(measure(bits + ".mp4"))
            assert np.all(results[0] < before * 0.25)
            assert results[0][2] < results[1][2] * 0.75
        finally:
            os.chdir(old)
