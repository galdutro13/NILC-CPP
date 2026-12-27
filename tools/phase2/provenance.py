"""Bind immutable outputs and recovered rows to the inputs that produced them."""

import fcntl
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pyarrow.parquet as pq


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inventory(root):
    root = Path(root)
    return {
        p.relative_to(root).as_posix(): digest(p)
        for p in sorted(root.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }


def sidecar(output):
    return output.with_name(output.name + ".origin.json")


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def store(path, value):
    # A hard link publishes a complete file without overwriting a competing run.
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as tmp:
        json.dump(value, tmp, sort_keys=True)
        tmp.write("\n")
    try:
        os.link(tmp.name, path)
    finally:
        os.unlink(tmp.name)


def seal(output, source, producer, profile, settings):
    if digest(source) != settings["input_sha256"]:
        raise ValueError("input changed during extraction")
    body = {
        "version": 1,
        "producer": producer,
        "profile": profile,
        "settings": settings,
        "output_sha256": digest(output),
    }
    store(sidecar(output), dict(body, manifest_sha256=fingerprint(body)))


def verify(output, source, producer, profile):
    origin = json.loads(sidecar(output).read_text())
    saved = origin.pop("manifest_sha256")
    settings = origin["settings"]
    if (
        saved != fingerprint(origin)
        or origin["version"] != 1
        or origin["producer"] != producer
        or origin["profile"] != profile
        or settings["input_sha256"] != digest(source)
        or origin["output_sha256"] != digest(output)
    ):
        raise ValueError(f"incompatible input, producer or output for {output.name}")
    return saved


def reference_settings(source, columns, workers):
    root = Path(os.environ["N"])
    db = Path(os.environ["S"]) / "bundle/tools/postgres/cohmetrix_pt_br"
    if not db.exists():
        db = root / "env/cohmetrix_pt_br"
    return dict(
        input_sha256=digest(source),
        image=os.environ["IMG"],
        source=inventory(root / "text_metrics"),
        database=digest(db) if db.is_file() else None,
        oracle=digest("tools/oracle.py"),
        reader=digest("tools/phase2/reference_input.py"),
        columns=columns,
        workers=workers,
        long_first=os.getenv("NILC_REF_LONG"),
        cpus=os.getenv("NILC_REF_CPUS"),
    )


def checked_rows(output, ledger, settings, keys):
    """Every complete record needs a receipt from its own run and position."""
    seen = set()
    seed = fingerprint(settings).encode()
    offset = 0
    with output.open("rb") as f, ledger.open("rb") as checks:
        for line in f:
            if not line.endswith(b"\n"):
                break
            seed = hashlib.sha256(seed + line).hexdigest().encode()
            if checks.readline() != seed + b"\n":
                raise ValueError("reference row has no matching receipt")
            key = json.loads(line)["id"]
            if key not in keys or key in seen:
                raise ValueError("unknown or repeated reference ID")
            seen.add(key)
            offset += len(line)
        if checks.read(1):
            raise ValueError("reference rows missing")
    return seen, offset, seed


def produce(source, target, columns, workers, resume):
    tmp = target.with_name(target.name + ".tmp")
    ledger = target.with_name(target.name + ".rows")
    meta = sidecar(tmp)
    done = target.with_name(target.name + ".done")
    settings = reference_settings(source, columns, workers)
    if target.exists() or sidecar(target).exists() or tmp.is_symlink():
        raise FileExistsError(target)
    ids = pq.read_table(source, columns=["document_id"])[0].to_pylist()
    keys = set(ids)
    if None in keys or len(keys) != len(ids):
        raise ValueError("duplicate or missing input ID")
    env = dict(os.environ)
    env.pop("NILC_REF_DONE", None)
    if resume:
        if json.loads(meta.read_text()) != settings:
            raise ValueError("input or resources differ from partial run")
        rows, n, seed = checked_rows(tmp, ledger, settings, keys)
        if n < tmp.stat().st_size:
            with (
                tmp.open("rb+") as f,
                tempfile.NamedTemporaryFile(
                    prefix=tmp.name + ".tail-", dir=tmp.parent, delete=False
                ) as tail,
            ):
                f.seek(n)
                tail.write(f.read())
                tail.flush()
                f.truncate(n)
        with done.open("w") as file:
            for key in rows:
                print(json.dumps(key), file=file)
        env["NILC_REF_DONE"] = str(done)
    else:
        tmp.touch(exist_ok=False)
        ledger.touch(exist_ok=False)
        store(meta, settings)
        seed = fingerprint(settings).encode()
    # Keep the raw data protocol unchanged. Publish only after both stages succeed.
    script = (
        "set -eo pipefail; source tools/env.sh; NET=nilccppnet; "
        '"$PY" tools/phase2/reference_input.py "$1" | ref /code/oracle.py "$2" "$3"'
    )
    with (
        tmp.open("ab") as out,
        ledger.open("ab") as receipts,
        subprocess.Popen(
            ["bash", "-c", script, "oracle", str(source), columns, workers],
            stdout=subprocess.PIPE,
            env=env,
        ) as proc,
    ):
        for line in proc.stdout:
            if not line.endswith(b"\n"):
                raise ValueError("truncated response")
            json.loads(line)
            seed = hashlib.sha256(seed + line).hexdigest().encode()
            out.write(line)
            receipts.write(seed + b"\n")
            out.flush()
            receipts.flush()
        if proc.wait():
            raise RuntimeError("reference failed, partial run retained")
    rows, bytes_read, _ = checked_rows(tmp, ledger, settings, keys)
    if rows != keys or bytes_read != tmp.stat().st_size:
        raise ValueError("incomplete reference output")
    if settings != reference_settings(source, columns, workers):
        raise ValueError("reference source changed")
    os.link(tmp, target)
    profile = "core" if columns == Path("tools/core").read_text().strip() else columns
    seal(target, source, "python", profile, settings)
    tmp.unlink()
    meta.unlink()
    ledger.unlink()
    done.unlink(missing_ok=True)


if __name__ == "__main__":
    inp, dest, selection, count = sys.argv[1:]
    output = Path(dest)
    with Path(dest + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        produce(
            Path(inp), output, selection, count, bool(os.environ.get("NILC_REF_RESUME"))
        )
