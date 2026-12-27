"""Exercise the acceptance gates in isolation, using only synthetic data."""

import csv
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "phase2"))


def main(work):
    files = [
        "tools/core",
        "tools/profile",
        "tools/metrics.py",
        "tools/phase2/signoff.py",
        "tools/phase2/trial.py",
        "tools/phase2/provenance.py",
        "tools/phase2/query_errors.py",
    ]
    for name in files:
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, work / name)
    data = work / "data"
    out = work / "phase2" / "out"
    report = work / "reports" / "phase2"
    for path in (data, out, report):
        path.mkdir(parents=True)
    os.environ.update(D=str(work), Q=str(work / "phase2"))
    os.chdir(work)
    from provenance import digest, seal, sidecar
    from trial import CORE, compare

    src = data / "sample.parquet"
    cpp = out / "candidate-sample"
    oracle = data / "oracle.ref"
    ids = ["one", "two"]
    pq.write_table(pa.table({"document_id": ids, "text": ["A.", "B."]}), src)
    low = next(k for k in CORE if k.endswith("_min"))
    values = {name: [1.0, 0.0] for name in CORE}
    values["lsa_span_mean"][1] = None
    values["lsa_span_std"][1] = None
    values[low][0] = None
    values["words"][1] = float("nan")

    def table(v, ids=ids):
        return pa.table({"document_id": ids, **v})

    pq.write_table(table(values), cpp)
    rows = [
        {"id": key, "values": {k: v[i] for k, v in values.items()}}
        for i, key in enumerate(ids)
    ]
    rows[1]["values"].update(lsa_span_mean="LinAlgError", lsa_span_std="LinAlgError")
    rows[0]["values"][low] = "ValueError"

    def check(label, expected, entries, twice=False, proof=False):
        oracle.write_text("".join(json.dumps(row) + "\n" for row in entries))
        for output, producer in ((oracle, "python"), (cpp, "cpp")):
            sidecar(output).unlink(missing_ok=True)
            seal(output, src, producer, "core", {"input_sha256": digest(src)})
        result = subprocess.run(
            [
                sys.executable,
                "tools/phase2/signoff.py",
                label,
                "candidate",
                *(["sample=oracle"] * (1 + int(twice))),
                *(["--query-errors", "evidence"] if proof else []),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if (result.returncode == 0) != expected:
            raise RuntimeError(label, result.stdout, result.stderr)
        if expected or label in ("ulp", "nan", "null", "exception"):
            result = json.loads((report / (label + ".json")).read_text())
            assert result["cells"] == 290 and result["different_cells"] == int(
                not expected
            )
            with (report / (label + ".csv")).open() as f:
                assert [r["metric"] for r in csv.DictReader(f)] == CORE

    check("ok", True, reversed(rows))  # Oracle may finish out of order.
    check("duplicate", False, rows + rows[:1])
    check("missing", False, rows[:1])
    check("overlap", False, rows, twice=True)
    check("metric", False, [rows[0], {"id": ids[1], "values": {"words": 0}}])
    wrong = json.loads(json.dumps(rows))
    wrong[0]["values"][low] = "UnexpectedError"
    check("exception", False, wrong)
    for label, column, replacement in [
        ("ulp", "paragraphs", [1.0000000000000002, 0.0]),
        ("nan", "words", [1.0, None]),
        ("null", low, [float("nan"), 0.0]),
    ]:
        bad = {**values, column: replacement}
        pq.write_table(table(bad), cpp)
        check(label, False, rows)
        pq.write_table(table(values), out / "baseline")
        assert compare(src, out / "baseline", cpp) == (2, {column: 1})
    pq.write_table(table(values, ids=ids[::-1]), cpp)
    check("order", False, rows)
    try:
        compare(src, out / "baseline", cpp)
    except ValueError:
        pass
    else:
        raise AssertionError("accepted a changed document order")
    # A PostgreSQL ValueError is acceptable only for a NULL, with evidence
    # from the original for this exact text, document and metric.
    text = "O ga\x00to."
    pq.write_table(pa.table({"document_id": ids, "text": [text, "B."]}), src)
    pq.write_table(table({**values, "cw_freq": [None, 0.0]}), cpp)
    sql = json.loads(json.dumps(rows))
    sql[0]["values"]["cw_freq"] = "ValueError"
    error = "A string literal cannot contain NUL (0x00) characters."

    def evidence(s=text, metric="cw_freq", message=error):
        row = {
            "id": ids[0],
            "text_sha256": hashlib.sha256(s.encode()).hexdigest(),
            "errors": {metric: message},
        }
        (data / "evidence.queries").write_text(json.dumps(row) + "\n")

    check("sql-unconfirmed", False, sql)
    evidence()
    check("sql-confirmed", True, sql, proof=True)
    evidence(s=text + "!")
    check("sql-text", False, sql, proof=True)
    evidence(metric="dalechall_adapted")
    check("sql-metric", False, sql, proof=True)
    evidence(message="another ValueError")
    check("sql-message", False, sql, proof=True)
    evidence()
    pq.write_table(table({**values, "cw_freq": [float("nan"), 0.0]}), cpp)
    check("sql-nan", False, sql, proof=True)
    print("audit gates ok")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        try:
            main(pathlib.Path(tmp))
        finally:
            os.chdir(ROOT)
