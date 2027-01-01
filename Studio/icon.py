import struct as s
from pathlib import Path


def record(kind, num, data):
    return (
        s.pack(
            "<IIHHHHIHHII",
            len(data),
            32,
            65535,
            kind,
            65535,
            num,
            0,
            0x1030 if kind else 0,
            0,
            0,
            0,
        )
        + data
        + b"\0" * (-len(data) % 4)
    )


raw = Path("logo.ico").read_bytes()
group = raw[:6]
result = record(0, 0, b"")
for i in range(s.unpack_from("<H", raw, 4)[0]):
    offset = 6 + i * 16
    size, ptr = s.unpack_from("<II", raw, offset + 8)
    result += record(3, i + 1, raw[ptr : ptr + size])
    group += raw[offset : offset + 12] + s.pack("<H", i + 1)
Path("app.res").write_bytes(result + record(14, 1, group))
