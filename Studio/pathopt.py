"""Bounded L1 camera paths via the replaceable vid.stab solver module."""

import ctypes as ct
from functools import lru_cache
from pathlib import Path
import os, sys
import numpy as np


@lru_cache(maxsize=1)
def native():
    root = Path(__file__).resolve().parent / "vidstab"
    lib = ct.CDLL(
        str(
            root
            / (
                "denge_path.dll"
                if os.name == "nt"
                else "denge_path.dylib"
                if sys.platform == "darwin"
                else "denge_path.so"
            )
        )
    )
    f = lib.denge_path
    f.argtypes = [ct.c_int] + [
        np.ctypeslib.ndpointer(np.float64, 1, flags="C_CONTIGUOUS")
    ] * 5
    f.restype = ct.c_int
    return f


def solve(path, prior, bounds, fps, scale, tick):
    # Overlapping windows retain a bounded memory footprint on long takes.
    n = len(path)
    size = 256
    overlap = min(96, max(24, round(1.5 * fps)))
    speed = np.clip(fps / 30 * scale, 0.5, 3.0)
    weights = np.array([0.075, 0.16 * speed, 5.0 * speed**2, 24.0 * speed**3])
    sol = np.zeros(n)
    start = 0
    while start < n:
        tick()
        end = min(n, start + size)
        seg = slice(start, end)
        x, desired, room = [
            np.ascontiguousarray(v[seg], dtype=np.float64)
            for v in (path, prior, bounds)
        ]
        buf = np.empty_like(x)
        unit = max(0.1, np.max(room))
        origin = x[0]
        # Normalization keeps the solver independent of resolution and large pans.
        for factor in (1.0, 0.2, 4.0):
            u = unit * factor
            if native()(
                len(x),
                (x - origin) / u,
                (desired - origin) / u,
                room / u,
                weights / weights.max(),
                buf,
            ):
                buf[:] = np.clip(buf * u, -room, room)
                break
        else:
            raise ArithmeticError("L1 çözüm bulunamadı")
        if start:
            t = np.linspace(0, 1, overlap)
            w = t * t * (3 - 2 * t)
            buf[:overlap] = sol[start : start + overlap] * (1 - w) + buf[:overlap] * w
        sol[seg] = buf
        if end == n:
            break
        start = end - overlap
    return sol


def self_test():
    x = np.arange(24, dtype=float)
    p = x + 1.3 * np.sin(x * 2)
    b = np.full(len(x), 1.8)
    c = solve(p, x, b, 30, 1, lambda: None)
    return bool(np.max(np.abs(c)) < 1.801 and np.std(np.diff(p + c, 2)) < 0.04)


def optimize(base, prior, rows, fps, w, h, side, limit, scale, tick):
    # Work in equivalent pixels at the frame edge, prioritise roll correction,
    # then allocate the actual free border independently to both translations.
    half = np.array([(w - 1) / 2, (h - 1) / 2])
    room = limit * half
    edge = max(half)
    amax = min(room / half[::-1])
    rot = (
        solve(
            base[:, 2] * edge,
            prior[:, 2] * edge,
            np.full(len(base), 0.82 * amax * edge),
            fps,
            scale,
            tick,
        )
        / edge
    )
    left = room[None, :] - np.abs(rot[:, None]) * half[::-1]
    bands = np.max(np.abs(rows), axis=1)
    axis = int(side)
    rows = (
        rows
        * np.minimum(1.0, 0.60 * left[:, axis] / np.maximum(0.0001, bands))[:, None]
    )
    left[:, axis] -= np.max(np.abs(rows), axis=1)
    shift = [
        solve(base[:, j], prior[:, j], np.maximum(left[:, j], 0.001), fps, scale, tick)
        for j in (0, 1)
    ]
    return np.column_stack([*shift, rot]), rows
