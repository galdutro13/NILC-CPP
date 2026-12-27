"""Verify all selected DELAF candidates and the invariance to row order."""

import json
import os
import subprocess
import tempfile
from itertools import groupby
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(os.environ["D"])
MODELS = ROOT / "models"
EXE = Path(os.environ.get("NILC_CLI", ROOT / "build/nilc-cpp"))


def check_export():
    path = Path(__file__).resolve().parents[1] / "tools/lemma-choices.tsv"
    preferences = {}
    for line in path.read_text(encoding="utf8").splitlines():
        w, p, l = line.split("\t")
        preferences[w, p] = l
    assert len(preferences) == 25
    found = set()
    with (MODELS / "delaf.tsv").open(encoding="utf8") as f:
        header, mode = f.readline().rstrip().split("\t")
        assert header == "#nilc-delaf-v2" and mode in ("preferred", "binary")
        rows = (s.rstrip("\n").split("\t") for s in f)
        groups = 0
        for key, options in groupby(rows, lambda t: (t[0], t[1])):
            values = list(options)
            lemmas = {t[2] for t in values}
            selected = [t[2] for t in values if t[3] == "1"]
            preferred = preferences.get(key)
            if preferred is not None:
                assert preferred in lemmas and len(lemmas) > 1
                found.add(key)
            wanted = preferred if mode == "preferred" and preferred else min(lemmas)
            assert selected == [wanted], (key, selected, wanted)
            groups += 1
    assert groups == 874558 and len(found) == 25


def check_order(tmp):
    source = tmp / "input"
    tests = [
        "O jogo. Eu jogo.",
        "Eu jogo. Ele joga.",
        "ladrilho. ladrilho.",
        "Ele foi professor. Ele era professor.",
        "Eu fui ao museu. Ele foi.",
        "Lisboa. Lisboa.",
        "O menino foi visto. A menina viu.",
        "Qzxzy. QZXZY.",
    ]
    pq.write_table(
        pa.table({"document_id": list(map(str, range(len(tests)))), "text": tests}),
        source,
    )
    alternative = tmp / "models"
    alternative.mkdir()
    for path in MODELS.iterdir():
        other = alternative / path.name
        if path.name not in {"nouns.tsv", "hyp.tsv", "delaf.tsv"}:
            other.symlink_to(path.resolve())
        else:
            with path.open("rb") as src, other.open("wb") as dest:
                dest.write(src.readline())
                dest.writelines(reversed(src.readlines()))

    def run(models, fail=False):
        dest = tmp / "out"
        p = subprocess.run(
            [
                EXE,
                "extract",
                "--input",
                source,
                "--output",
                dest,
                "--models",
                models,
                "--profile",
                "core",
                "--threads",
                "2",
            ],
            capture_output=True,
            check=False,
            text=True,
        )
        if fail:
            assert p.returncode and "DELAF" in p.stderr and not dest.exists(), p.stderr
            return
        assert not p.returncode, p.stderr
        values = pq.read_table(dest).to_pylist()
        dest.unlink()
        return json.dumps(values, sort_keys=True)

    assert run(MODELS) == run(alternative)
    nouns = alternative / "nouns.tsv"
    header, body = nouns.read_bytes().split(b"\n", 1)
    new = b"binary" if header.endswith(b"preferred") else b"preferred"
    nouns.write_bytes(header.split(b"\t")[0] + b"\t" + new + b"\n" + body)
    run(alternative, True)


if __name__ == "__main__":
    check_export()
    with tempfile.TemporaryDirectory() as folder:
        check_order(Path(folder))
    print("DELAF selection and order ok")
