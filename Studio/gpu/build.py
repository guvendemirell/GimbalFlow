"""Set NVRTC to libnvrtc.so.12 and put ptxas on PATH. CUDA 12.1."""

import ctypes as C, os, subprocess

lib = C.CDLL(os.environ["NVRTC"])
program = C.c_void_p()
assert not lib.nvrtcCreateProgram(
    C.byref(program), open("studio.cu", "rb").read(), b"studio.cu", 0, None, None
)
rc = lib.nvrtcCompileProgram(
    program, 1, (C.c_char_p * 1)(b"--gpu-architecture=compute_75")
)
log = C.create_string_buffer(65536)
lib.nvrtcGetProgramLog(program, log)
print(log.value.decode())
if rc:
    raise SystemExit(rc)
size = C.c_size_t()
assert not lib.nvrtcGetPTXSize(program, C.byref(size))
data = C.create_string_buffer(size.value)
assert not lib.nvrtcGetPTX(program, data)
open("studio.ptx", "wb").write(data.value)
subprocess.run(
    ["ptxas", "-v", "-arch=sm_75", "studio.ptx", "-o", "studio.cubin"], check=True
)
