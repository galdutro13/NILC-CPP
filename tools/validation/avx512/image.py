"""Construct a minimal initramfs without requiring devices or mount privileges."""

import hashlib
import stat
from pathlib import Path

out = bytearray()


def put(name, mode, data=b"", major=0, minor=0):
    key = name.encode() + b"\0"
    fields = [
        len(out) + 1,
        mode,
        0,
        0,
        1,
        0,
        len(data),
        0,
        0,
        major,
        minor,
        len(key),
        0,
    ]
    out.extend(b"070701" + "".join(f"{x:08x}" for x in fields).encode() + key)
    out.extend(bytes(-len(out) % 4))
    out.extend(data)
    out.extend(bytes(-len(out) % 4))


put("dev", stat.S_IFDIR | 0o755)
put("dev/console", stat.S_IFCHR | 0o600, b"", 5, 1)
for line in Path("/tests/checksums").read_text().splitlines():
    sha, name = line.split()
    data = Path("/tests", name).read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"test changed after compilation: {name}")
    put(name, stat.S_IFREG | 0o755, data)
put("TRAILER!!!", 0)
out.extend(bytes(-len(out) % 512))
Path("init.cpio").write_bytes(out)
