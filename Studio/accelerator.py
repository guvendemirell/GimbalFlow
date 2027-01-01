"""CUDA driver bindings. All methods, including close(), run on the owning worker thread."""

import ctypes as c
from pathlib import Path
import os
import numpy as np

P = c.c_void_p
I = c.c_int
U = c.c_size_t
ref = c.byref
ROOT = Path(__file__).resolve().parent / "gpu"


class CUDA:
    backend = "CUDA"

    def __init__(self, cfg):
        self.ctx = P()
        self.flow = None
        self.flow_off = not cfg.get("flow", True)
        self.buffers = {}
        self.kernels = {}
        self.used = set()
        self.reason = ""
        self.fp16 = cfg.get("fp16", True)
        self.trt = cfg.get("trt", False)
        self.trt_state = None
        self.name = "CPU"
        if not cfg.get("cuda", True):
            return
        try:
            self.lib = (
                c.WinDLL("nvcuda.dll", winmode=0x800)
                if os.name == "nt"
                else c.CDLL("libcuda.so.1")
            )
            self.call("cuInit", 0)
            device = I()
            count = I()
            self.call("cuDeviceGetCount", ref(count))
            picks = []
            for i in range(count.value):
                self.call("cuDeviceGet", ref(device), i)
                name = c.create_string_buffer(128)
                self.call("cuDeviceGetName", name, 128, device)
                major, minor = I(), I()
                self.call("cuDeviceComputeCapability", ref(major), ref(minor), device)
                cap = major.value * 10 + minor.value
                if cap >= 75:
                    picks.append(
                        (
                            cap,
                            -i,
                            device.value,
                            name.value.decode(errors="replace"),
                        )
                    )
            if not picks:
                raise OSError("CUDA 7.5+ aygıt yok")
            cap, _, dev, self.name = max(picks)
            self.call("cuCtxCreate_v2", ref(self.ctx), 0, dev)
            blob = (ROOT / ("studio.cubin" if cap == 75 else "studio.ptx")).read_bytes()
            self.module = P()
            self.call("cuModuleLoadData", ref(self.module), c.c_char_p(blob))
            for key in ("infer", "remap"):
                fn = P()
                self.call("cuModuleGetFunction", ref(fn), self.module, key.encode())
                self.kernels[key] = fn
            self.verify()
        except Exception as err:
            self.fail(err)

    def verify(self):
        # Test real outputs, not merely the presence of a driver.
        im = np.arange(32 * 24 * 3, dtype=np.uint8).reshape(24, 32, 3)
        with np.load(ROOT.parent / "motion.npz") as m:
            weights = [m["arr_" + str(i)] for i in range(6)]
        z = np.random.default_rng(3).normal(size=(4, 3, 33)).astype("f")
        a, b, d, e, f, g = weights
        refval = (np.tanh(np.tanh(z @ a + e) @ b + f) @ d + g)[..., 0]
        if not np.allclose(self.infer(z, weights), refval, atol=0.008):
            raise ValueError("AI testi")
        test = self.warp(im, ((1, 0, 0), np.zeros(15), 0), 1, 1, False)
        if not np.array_equal(test[:, 1:], im[:, :-1]):
            raise ValueError("Dönüşüm testi")
        self.used.clear()

    def call(self, key, *args):
        code = getattr(self.lib, key)(*args)
        if code:
            raise RuntimeError(f"{key} ({code})")

    def fail(self, err):
        self.reason = str(err)
        self.close()
        self.name = "CPU"

    def close(self):
        if self.ctx.value:
            self.end_flow()
            self.trt_state = None
            self.lib.cuCtxDestroy_v2(self.ctx)
            self.ctx = P()
            self.buffers.clear()

    def alloc(self, key, a, upload=False):
        ptr, sz = self.buffers.get(key, (None, 0))
        if a.nbytes > sz:
            if ptr:
                self.call("cuMemFree_v2", ptr)
            ptr = U()
            self.call("cuMemAlloc_v2", ref(ptr), U(a.nbytes))
            self.buffers[key] = (ptr, a.nbytes)
        if upload:
            if not a.flags.c_contiguous:
                raise ValueError("buffer")
            self.call("cuMemcpyHtoD_v2", ptr, P(a.ctypes.data), U(a.nbytes))
        return ptr

    def launch(self, key, n, *args):
        params = (P * len(args))(*[c.addressof(val) for val in args])
        self.call(
            "cuLaunchKernel",
            self.kernels[key],
            (n + 127) // 128,
            1,
            1,
            128,
            1,
            1,
            0,
            None,
            params,
            None,
        )

    def download(self, ptr, out):
        self.call("cuMemcpyDtoH_v2", P(out.ctypes.data), ptr, U(out.nbytes))
        return out

    def infer(self, z, weights):
        z = np.ascontiguousarray(z, dtype="f")
        out = np.empty(z.shape[:-1], np.float32)
        n = out.size
        if n > 32768:
            return np.concatenate(
                [self.infer(z[i : i + 8192], weights) for i in range(0, len(z), 8192)]
            )
        if z.shape[-1] != 33 or [a.shape for a in weights] != [
            (33, 48),
            (48, 24),
            (24, 1),
            (48,),
            (24,),
            (1,),
        ]:
            raise ValueError("model")
        x = self.alloc("x", z, True)
        y = self.alloc("y", out)
        if self.trt:
            try:
                if self.trt_state is None:
                    from trt_optional import network

                    self.trt_state = network(weights, self.fp16)
                self.trt_state(n, x.value, y.value)
                self.call("cuCtxSynchronize")
                self.used.add("TensorRT")
                return self.download(y, out)
            except Exception as err:
                self.trt = False
                self.trt_note = str(err)
        model = np.concatenate([a.ravel() for a in weights]).astype("f")
        self.launch(
            "infer", n, x, self.alloc("model", model, True), y, I(n), I(self.fp16)
        )
        self.used.add("AI CUDA")
        return self.download(y, out)

    def warp(self, frame, entry, sx, sy, side):
        (dx, dy, t), rows, crop = entry
        h, w = frame.shape[:2]
        if len(rows) != 15 or frame.dtype != np.uint8 or frame.shape != (h, w, 3):
            raise ValueError("frame")
        param = np.array(
            [
                np.cos(t) * (1 - crop),
                np.sin(t) * (1 - crop),
                (w - 1) / 2 - dx * sx,
                (h - 1) / 2 - dy * sy,
                *(rows * (sy if side else sx)),
            ],
            dtype="f",
        )
        src = self.alloc("src", frame, True)
        dst = self.alloc("dst", frame)
        self.launch(
            "remap", w * h, src, dst, self.alloc("p", param, True), I(w), I(h), I(side)
        )
        res = self.download(dst, np.empty_like(frame))
        self.used.add("Düzeltme CUDA")
        return res

    def end_flow(self):
        if self.flow:
            self.dll.finish(self.flow)
        self.flow = None

    def optical(self, a, b, pts):
        if self.flow_off or not self.ctx.value:
            return None
        h, w = a.shape
        try:
            if not self.flow:
                self.dll = c.CDLL(
                    str(ROOT / ("flow.dll" if os.name == "nt" else "flow.so"))
                )
                self.dll.begin.restype = P
                self.dll.finish.restype = None
                self.ptr = (U * 3)()
                self.pitch = (I * 3)()
                self.flow = P(self.dll.begin(self.ctx, w, h, self.ptr, self.pitch))
                if not self.flow:
                    raise OSError("NVOF başlatılamadı")
                # Verify direction and S10.5 units with a known displacement.
                probe = np.random.default_rng(8).integers(
                    0, 256, (h, w), dtype=np.uint8
                )
                dx = self.field(probe, np.roll(probe, 4, axis=1))[4:-4, 4:-4, 0]
                med = np.median(dx)
                if not 3.3 < abs(med) < 4.7:
                    raise ValueError("NVOF kalibrasyonu")
                self.sign = np.sign(med)
            field = self.field(a, b) * self.sign
            xy = (pts[:, 0] / 4).astype(int)
            cur = pts[:, 0] + field[xy[:, 1], xy[:, 0]]
            self.used.add("NVOF")
            return cur
        except Exception:
            self.end_flow()
            self.flow_off = True
            return None

    def field(self, a, b):
        h, w = a.shape
        for i, img in enumerate((a, b)):
            buf = np.zeros((h, self.pitch[i]), np.uint8)
            buf[:, :w] = img
            self.call(
                "cuMemcpyHtoD_v2", U(self.ptr[i]), P(buf.ctypes.data), U(buf.nbytes)
            )
        if self.dll.calculate(self.flow):
            raise RuntimeError("NVOF")
        self.call("cuCtxSynchronize")
        raw = np.empty(((h + 3) // 4, self.pitch[2]), np.uint8)
        self.download(U(self.ptr[2]), raw)
        return (
            raw[:, : 4 * ((w + 3) // 4)]
            .copy()
            .view(np.int16)
            .reshape(len(raw), -1, 2)
            .astype("f")
            / 32
        )
