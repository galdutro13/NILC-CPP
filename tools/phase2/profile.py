"""Resolve our CPU sampler's instruction addresses with addr2line and ELF maps."""

import collections
import pathlib
import subprocess
import sys
import numpy as np

path = pathlib.Path(sys.argv[1])
raw = np.fromfile(path, np.uint64)
seen = 0
counts = collections.Counter()
lines = collections.Counter()
for row in path.with_suffix(path.suffix + ".maps").read_text().splitlines():
    cols = row.split(maxsplit=5)
    if "x" not in cols[1]:
        continue
    begin, end = [int(v, 16) for v in cols[0].split("-")]
    addresses = raw[(raw >= begin) & (raw < end)]
    if not len(addresses):
        continue
    seen += len(addresses)
    fn = pathlib.Path(cols[5]) if len(cols) > 5 else None
    tag = fn.name if fn else "JIT"
    if (
        fn
        and fn.is_file()
        and (
            "nilc" in str(fn)
            or tag.startswith(
                ("libblas", "liblapack", "libc.", "libstdc++", "libicu", "libpcre")
            )
        )
    ):
        keys, weights = np.unique(
            addresses - begin + int(cols[2], 16), return_counts=True
        )
        data = "".join(f"{int(k):x}\n" for k in keys)
        info = subprocess.run(
            ["addr2line", "-f", "-C", "-e", str(fn)],
            input=data,
            text=True,
            capture_output=True,
            check=True,
        ).stdout.splitlines()
        for routine, source, weight in zip(info[::2], info[1::2], weights, strict=True):
            counts[tag, routine[:125]] += int(weight)
            lines[source.split("/")[-1]] += int(weight)
    else:
        counts[tag, "*"] += len(addresses)
counts["unmapped", "*"] += len(raw) - seen
print("Samples", len(raw))
for c in [counts, lines]:
    for label, n in c.most_common(35):
        print(f"{100 * n / len(raw):5.1f}% {n:7} {label}")
