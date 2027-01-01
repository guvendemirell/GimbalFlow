"""Run with python test_path.py from Studio after building the solver."""

from media_tools import findff
import tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
import engine
import pathopt
import quality


def check_limits():
    for side in (False, True):
        for fps in (24, 30, 60):
            rng = np.random.default_rng(fps)
            motion = np.zeros((620, 18))
            motion[:, :3] = rng.normal(0, [3, 5, 0.01], size=(620, 3)) + [1.8, 0, 0]
            motion[:, 3:] = rng.normal(0, 0.4, size=(620, 15))
            motion[[0, 110]] = 0
            cfg = dict(profile="Otomatik", tuning=("Yürüyüş", 0.215, 1.23, 1), crop=6)
            plans = engine.plan(
                motion, [0, 110, 620], fps, 640, 360, 1, [True] * 4, side, cfg
            )
            assert len(plans) == 620 and cfg.get("l1frames") == 620, cfg
            for (x, y, t), rows, crop in plans:
                assert crop <= 0.06
                band = max(abs(rows))
                assert (
                    2 * abs(x) + abs(t) * 360 + (0 if side else 2 * band)
                    <= 639 * crop + 1e-6
                )
                assert (
                    2 * abs(y) + abs(t) * 640 + (2 * band if side else 0)
                    <= 359 * crop + 1e-6
                )
    motion[:] = 0
    motion[1:, 0] = 1.7
    plans = engine.plan(motion, [0, 620], 30, 640, 360, 1, [True] * 4, False, cfg)
    assert max(p[2] for p in plans) == 0
    motion[1:, 1] = np.sin(np.arange(619))
    with patch.object(pathopt, "native", side_effect=OSError("missing")):
        plans = engine.plan(motion, [0, 620], 30, 640, 360, 1, [True] * 4, False, cfg)
        assert cfg.get("l1fallback") == "missing"
    cfg["strength"] = 0
    plans = engine.plan(motion, [0, 620], 30, 640, 360, 1, [True] * 4, False, cfg)
    assert max(p[2] for p in plans) == 0


def moving_scene():
    ff = findff()
    src = "Yuruyus.mp4"
    a, x = quality.pan_measure(quality.decode(ff, src))
    with tempfile.TemporaryDirectory() as tmp:
        dst = Path(tmp) / "out.mp4"
        rep = engine.run(
            ff, src, dst, dict(profile="Otomatik", cuda=False, encoder=0, crop=6)
        )
        b, y = quality.pan_measure(quality.decode(ff, dst))
        print("acceleration", a, b, "net travel", x, y)
        assert rep["l1frames"] == 120 and rep["crop"] <= 6
        assert b < 0.25 * a and 0.85 < y / x < 1.15


if __name__ == "__main__":
    assert pathopt.self_test()
    check_limits()
    moving_scene()
    print("OK")
