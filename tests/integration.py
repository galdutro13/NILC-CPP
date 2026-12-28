"""Local offline integration checks for a prepared scratch directory."""

import os, subprocess, pathlib, tempfile
import pyarrow as pa
import pyarrow.parquet as pq
from official import expected

root = pathlib.Path(os.environ["D"])
models = root / "models"
data = root / "data"
exe = pathlib.Path(os.environ.get("NILC_CLI", root / "build/nilc-cpp"))
samples = pq.read_table(data / "official.parquet")
reference = expected(samples, data / "official.ref")


def run(src, dst, *options, success=True):
    p = subprocess.run(
        [exe, "extract", "--models", models, "--input", src, "--output", dst, *options],
        capture_output=True,
    )
    assert (p.returncode == 0) == success, (p.returncode, p.stderr[:200])
    if not success:
        assert not list(dst.parent.glob(dst.name + ".tmp.*"))


with tempfile.TemporaryDirectory(dir=root / "state") as wd:
    wd = pathlib.Path(wd)
    src = wd / "sample.parquet"
    dst = wd / "out.parquet"
    pq.write_table(samples.select(["text", "document_id"]), src, row_group_size=5)
    for profile, threads, batch, prefetch in [
        ("full", "1", "1", "0"),
        ("full", "6", "5", "1"),
        ("core", "3", "3", "1"),
    ]:
        run(
            src,
            dst,
            "--threads",
            threads,
            "--batch-size",
            batch,
            "--prefetch",
            prefetch,
            "--profile",
            profile,
        )
        actual = pq.read_table(dst)
        assert actual[0].equals(samples["document_id"])
        names = (
            pathlib.Path("tools/" + ("profile" if profile == "full" else "core"))
            .read_text()
            .strip()
            .split(",")
        )
        assert sorted(names) == actual.column_names[1:]
        for row in actual.to_pylist():
            key = row.pop("document_id")
            for name in names:
                assert row[name] == reference[key][name], (
                    key, name, row[name], reference[key][name]
                )
        dst.unlink()
    pq.write_table(
        pa.table(
            {
                "document_id": ["long", "short"],
                "text": ["gato " * 705, "O gato dormiu."],
            }
        ),
        src,
    )
    run(src, dst, "--audit", "1")
    audit = pq.read_table(dst)
    assert audit["lx_max_tokens"].to_pylist() == [705, 4]
    assert audit["lx_omitted"].to_pylist() == [1, 0]
    assert audit["lx_trees"].to_pylist() == [0, 1]
    dst.unlink()
    run(src, dst, "--profile", "core", "--audit", "1", success=False)
    dst.write_bytes(b"existing output")
    run(src, dst, success=False)
    assert dst.read_bytes() == b"existing output"
    dst.unlink()
    for args in [
        ("--threads", "0"),
        ("--batch-size", "0"),
        ("--foo", "0"),
        ("--devices", "0,0"),
        ("--devices", "0,"),
        ("--prefetch", "false"),
        ("--batch-size", "4.5"),
        ("--threads", "1a"),
        ("--input",),
        ("--profile", "bad"),
    ]:
        run(src, dst, *args, success=False)
    pq.write_table(
        pa.table({"document_id": ["a", "b"], "text": ["Olá.", None]}),
        src,
        row_group_size=1,
    )
    # The first batch is valid. A failure in the second must not publish it.
    run(src, dst, "--batch-size", "1", "--prefetch", "1", success=False)
    assert not dst.exists()
    pq.write_table(pa.table({"document_id": ["a"], "text": [123]}), src)
    run(src, dst, success=False)
    assert not dst.exists()
print("integration ok")
