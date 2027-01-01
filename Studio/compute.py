"""Replaceable Metal and OpenCL backends. Never use a CPU OpenCL device as a GPU."""

import ctypes as c
import os, sys
from pathlib import Path
import numpy as np
from accelerator import CUDA

P = c.c_void_p
U = c.c_size_t
I = c.c_int
ROOT = Path(__file__).resolve().parent / "gpu"


class Metal:
    backend = "Metal"

    def __init__(self, source):
        self.lib = c.CDLL(str(ROOT / "metal.dylib"))
        self.lib.metal_begin.restype = P
        self.lib.metal_begin.argtypes = [c.c_char_p, P, U]
        self.lib.metal_end.argtypes = [P]
        self.lib.metal_end.restype = None
        self.lib.metal_run.argtypes = [P, I, U] + [P, U] * 4
        name = c.create_string_buffer(256)
        self.handle = self.lib.metal_begin(source, name, len(name))
        if not self.handle:
            raise RuntimeError("Metal başlatılamadı")
        self.name = name.value.decode(errors="replace")

    def run(self, op, a, b, out, d):
        args = [v for buf in (a, b, out, d) for v in (buf.ctypes.data, buf.nbytes)]
        if not self.lib.metal_run(self.handle, op, int(d[0]), *args):
            raise RuntimeError("Metal işlem hatası")

    def close(self):
        if self.handle:
            self.lib.metal_end(self.handle)
        self.handle = None


class OpenCL:
    backend = "OpenCL"

    def call(self, key, *args):
        code = getattr(self.lib, "cl" + key)(*args)
        if code:
            raise RuntimeError(f"OpenCL {key} ({code})")

    def make(self, kind, *args):
        api = getattr(
            self.lib,
            "clCreate"
            + (
                "CommandQueue"
                if kind == "CommandQueue"
                else "ProgramWithSource"
                if kind == "Program"
                else kind
            ),
        )
        api.restype = P
        err = I()
        handle = P(api(*args, c.byref(err)))
        if err.value or not handle.value:
            raise RuntimeError(f"OpenCL {kind} ({err.value})")
        self.handles.append(
            (
                getattr(
                    self.lib, "clRelease" + ("MemObject" if kind == "Buffer" else kind)
                ),
                handle,
            )
        )
        return handle

    def close(self, limit=0):
        while len(self.handles) > limit:
            release, obj = self.handles.pop()
            release(obj)

    def __init__(self, source):
        self.lib = (
            c.WinDLL("OpenCL.dll", winmode=0x800)
            if os.name == "nt"
            else c.CDLL("libOpenCL.so.1")
        )
        self.handles = []
        plats = (P * 32)()
        count = c.c_uint()
        self.call("GetPlatformIDs", 32, plats, c.byref(count))
        for addr in plats[: count.value]:
            devices = (P * 32)()
            if self.lib.clGetDeviceIDs(
                P(addr), c.c_uint64(4), 32, devices, c.byref(count)
            ):
                continue
            for ptr in devices[: count.value]:
                try:
                    dev = P(ptr)
                    buf = c.create_string_buffer(512)
                    self.call("GetDeviceInfo", dev, 0x102B, U(len(buf)), buf, None)
                    self.name = buf.value.decode(errors="replace")
                    self.ctx = self.make("Context", None, 1, c.byref(dev), None, None)
                    self.queue = self.make("CommandQueue", self.ctx, dev, c.c_uint64(0))
                    src = c.c_char_p(source)
                    prog = self.make("Program", self.ctx, 1, c.byref(src), None)
                    self.call("BuildProgram", prog, 1, c.byref(dev), None, None, None)
                    self.ops = [
                        self.make("Kernel", prog, n)
                        for n in (b"predictMotion", b"stabilize")
                    ]
                    return
                except Exception:
                    self.close()
        raise RuntimeError("OpenCL uyumlu GPU bulunamadı")

    def run(self, op, a, b, out, d):
        mark = len(self.handles)
        try:
            k = self.ops[op]
            for i, arr in enumerate((a, b, out, d)):
                buf = self.make(
                    "Buffer",
                    self.ctx,
                    c.c_uint64(2 if i == 2 else 36),
                    U(arr.nbytes),
                    None if i == 2 else P(arr.ctypes.data),
                )
                if i == 2:
                    dst = buf
                self.call("SetKernelArg", k, i, U(c.sizeof(P)), c.byref(buf))
            size = U(int(d[0]))
            self.call(
                "EnqueueNDRangeKernel",
                self.queue,
                k,
                1,
                None,
                c.byref(size),
                None,
                0,
                None,
                None,
            )
            self.call(
                "EnqueueReadBuffer",
                self.queue,
                dst,
                1,
                U(0),
                U(out.nbytes),
                P(out.ctypes.data),
                0,
                None,
                None,
            )
        finally:
            self.close(mark)


class Portable:
    fp16 = False
    trt_state = None

    def __init__(self, driver):
        self.driver = driver
        self.backend = driver.backend
        self.name = driver.name
        self.used = set()
        self.reason = ""
        self.ctx = P(1)

    def close(self):
        self.driver.close()
        self.ctx = P()

    def fail(self, err):
        self.close()
        self.reason = f"{self.backend} • {err}"
        self.name = "CPU"

    def optical(self, *args):
        return None

    def infer(self, z, weights):
        x = np.ascontiguousarray(z, dtype="f")
        if x.shape[-1] != 33 or [a.shape for a in weights] != [
            (33, 48),
            (48, 24),
            (24, 1),
            (48,),
            (24,),
            (1,),
        ]:
            raise ValueError("model")
        model = np.concatenate([a.ravel() for a in weights]).astype("f")
        y = np.empty(x.shape[:-1], dtype="f")
        if y.size:
            self.driver.run(0, x, model, y, np.array([y.size, 0, 0, 0], dtype="i"))
        self.used.add("AI " + self.backend)
        return y

    def warp(self, frame, entry, sx, sy, side):
        (dx, dy, t), rows, crop = entry
        h, w = frame.shape[:2]
        if (
            len(rows) != 15
            or frame.shape != (h, w, 3)
            or frame.dtype != np.uint8
            or min(h, w) < 2
        ):
            raise ValueError("frame")
        params = np.array(
            [
                np.cos(t) * (1 - crop),
                np.sin(t) * (1 - crop),
                (w - 1) / 2 - dx * sx,
                (h - 1) / 2 - dy * sy,
                *(rows * (sy if side else sx)),
            ],
            dtype="f",
        )
        dst = np.empty((h, w, 3), np.uint8)
        self.driver.run(
            1,
            np.ascontiguousarray(frame),
            params,
            dst,
            np.array([w * h, w, h, side], dtype="i"),
        )
        self.used.add("Düzeltme " + self.backend)
        return dst


def device(cfg):
    enabled = cfg.get("cuda", True)
    mac = sys.platform == "darwin"
    gpu = CUDA(dict(cfg, cuda=enabled and not mac))
    if not enabled or gpu.ctx.value:
        return gpu
    other = None
    try:
        other = Portable((Metal if mac else OpenCL)((ROOT / "compute.cl").read_bytes()))
        other.verify()
        return other
    except Exception as e:
        if other:
            other.close()
        gpu.reason = " • ".join(filter(None, [gpu.reason, str(e)]))
        return gpu


Portable.verify = CUDA.verify
