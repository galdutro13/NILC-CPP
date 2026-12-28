"""Test the optional model index, stale-model checks and atomic publication."""

import os
import pathlib
import subprocess
import tempfile
import struct
from unittest.mock import patch
import pyarrow.parquet as pq

root = pathlib.Path(os.environ["D"])
exe = pathlib.Path(os.environ.get("NILC_CLI", root / "build/nilc-cpp"))
with tempfile.TemporaryDirectory(dir=root / "state") as tmp:
    tmp = pathlib.Path(tmp)
    models = tmp / "models"
    models.mkdir()
    for path in (root / "models").iterdir():
        (models / path.name).symlink_to(path)
    index = tmp / "core.idx"
    dest = tmp / "out"

    def call(*args, fail=False):
        proc = subprocess.run(
            [exe, *args, "--models", models], capture_output=True, text=True
        )
        assert (proc.returncode == 0) != fail, proc.stderr
        assert not list(tmp.glob("*.tmp.*"))
        if fail:
            assert not dest.exists()
        return proc.stderr

    call("index", "--output", index)
    assert "exists" in call("index", "--output", index, fail=True)
    assert index.stat().st_size > 0
    with index.open("r+b") as f:
        magic = f.read(8)
        f.seek(0)
        # The previous format lost the gender and number of marked nouns.
        f.write(b"NILCIDX4")
        f.flush()
        assert "format" in call(
            "extract",
            "--input",
            root / "data/official.parquet",
            "--output",
            dest,
            "--index",
            index,
            "--profile",
            "core",
            fail=True,
        )
        f.seek(0)
        f.write(magic)
    for profile in ["core", "full"]:
        extract = [
            "extract",
            "--input",
            root / "data/official.parquet",
            "--output",
            dest,
            "--profile",
            profile,
            "--threads",
            "3",
        ]
        call(*extract)
        plain = pq.read_table(dest)
        dest.unlink()
        call(*extract, "--index", index)
        assert pq.read_table(dest).equals(plain)
        dest.unlink()
        # The optimized trigram tables have their own mapping. Require
        # bit-identical sentence scores against the original KenLM reader,
        # both with prefetch and without, and an unchanged published table.
        for mode in ("0", "1", "2"):
            with patch.dict(os.environ, NILC_GRAM=mode, NILC_VERIFY_GRAM="1"):
                call(*extract, "--index", index)
                assert pq.read_table(dest).equals(plain), (profile, mode)
                dest.unlink()
    # Compact LSA storage is valid only for lossless round trips.
    vectors = models / "lsa.vec"
    source = vectors.resolve()
    try:
        os.environ["NILC_COMPACT_LSA"] = "1"
        call(*extract, "--index", index)
        assert pq.read_table(dest).equals(plain)
        dest.unlink()
        vectors.unlink()
        with vectors.open("wb") as f:
            f.write(struct.pack("=d", 0.1))
            f.truncate(source.stat().st_size)
        assert "not representable" in call(*extract, "--index", index, fail=True)
    finally:
        os.environ.pop("NILC_COMPACT_LSA", None)
        vectors.unlink(missing_ok=True)
        vectors.symlink_to(source)
    # Change a model source without changing the length of the file.
    vocab = models / "lsa.words"
    data = vocab.read_bytes()
    vocab.unlink()
    vocab.write_bytes(bytes([data[0] ^ 1]) + data[1:])
    assert "stale" in call(*extract, "--index", index, fail=True)
    vocab.write_bytes(data)
    with index.open("r+b") as f:
        f.seek(-8, os.SEEK_END)
        byte = f.read(1)[0]
        f.seek(-1, os.SEEK_CUR)
        f.write(bytes([byte ^ 1]))
    assert "damaged" in call(*extract, "--index", index, fail=True)
    with index.open("r+b") as f:
        f.truncate(1024)
    assert "truncated" in call(*extract, "--index", index, fail=True)
print("model index ok")
