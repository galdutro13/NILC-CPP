"""Consistency checks for phase-two public aggregates, using the stdlib only.

These checks require no models, corpora, GPU, or external service. They do
not replace running the extractor or comparing with the Python reference.
"""

import csv
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from urllib.parse import unquote

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/phase2"


def rows(name):
    with (REPORT / (name + ".csv")).open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def summary(name):
    return json.loads((REPORT / (name + ".json")).read_text(encoding="utf-8"))


def require(check, message):
    if not check:
        raise ValueError(message)


class ReportLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []
        self.anchors = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "id":
                require(value not in self.anchors, f"duplicate anchor {value}")
                self.anchors.add(value)
            elif key in ("src", "href"):
                self.targets.append(value)


def main():
    spec = ROOT / "tools/core"
    keys = sorted(spec.read_text().strip().split(","))
    require(len(set(keys)) == len(keys) == 145, "unexpected metric list")
    env = summary("environment")
    require(
        hashlib.sha256(spec.read_bytes()).hexdigest() == env["oracle"]["core_sha256"],
        "core hash",
    )
    primary = {r["fold"]: r for r in rows("fold-audit") if not r["subset_of"]}
    require(
        sum(int(r["documents"]) for r in primary.values()) == 1_330_000,
        "primary fold count",
    )
    for name in (
        "original",
        "original-gpu",
        "extended",
        "extended-gpu",
        "control-criteria",
        "synthetic-final",
        "million-replay",
        "scale-replay",
    ):
        totals = summary(name)
        counts = rows(name)
        require([r["metric"] for r in counts] == keys, f"columns in {name}")
        require(
            totals["metrics"] == 145
            and totals["cells"] == 145 * totals["rows"]
            and not totals["different_docs"]
            and not totals["different_cells"],
            name,
        )
        require(totals["rows"] == sum(x["documents"] for x in totals["folds"]), name)
        per_fold = []
        for fold in totals["folds"]:
            singlerun = rows(name + "-" + fold["fold"])
            per_fold.append(singlerun)
            require([r["metric"] for r in singlerun] == keys, fold["fold"])
            if fold["fold"] in primary:
                require(
                    primary[fold["fold"]]["input_sha256"] == fold["input_sha256"],
                    "input hash",
                )
            for m in singlerun:
                require(
                    not any(
                        int(m[k])
                        for k in (
                            "reference_failed",
                            "unmatched_output",
                            "unmatched_reference",
                            "divergent",
                        )
                    ),
                    m["metric"],
                )
                require(
                    sum(int(m[k]) for k in ("equal", "nan", "missing_or_exception"))
                    == fold["documents"],
                    m["metric"],
                )
        for i, r in enumerate(counts):
            require(
                int(r["rows"]) == totals["rows"]
                and int(r["divergent"]) == 0
                and all(
                    int(r[k]) == sum(int(series[i][k]) for series in per_fold)
                    for k in ("equal", "nan", "missing_or_exception", "divergent")
                )
                and int(r["equal"]) + int(r["nan"]) + int(r["missing_or_exception"])
                == totals["rows"],
                r["metric"],
            )
    for name, count, table, previous in (
        ("original", 60_120, "cpu-gpu", "previous"),
        ("extended", 60_139, "extended-cpu-gpu", "extended-previous"),
    ):
        audit = summary(name)
        require(audit["rows"] == count, "incomplete evaluation panels")
        require(rows(name) == rows(name + "-gpu"), "different GPU audit")
        require(summary(name + "-gpu") == audit, "different GPU data or evidence")
        files = {r["fold"]: r for r in rows(table)}
        require(len(files) == len(audit["folds"]), "GPU comparison panels")
        for fold in audit["folds"]:
            file = files[fold["fold"]]
            require(
                int(file["cells"]) == fold["cells"]
                and all(
                    file[k + "_sha256"] == fold["result_sha256"]
                    for k in ("cpu", "gpu1", "gpu2", "gpu4")
                ),
                "GPU file hashes",
            )
        old = summary(previous)
        require(
            old["rows"] == audit["rows"]
            and old["query_evidence_sha256"] == audit["query_evidence_sha256"]
            and [(r["input_sha256"], r["original_sha256"]) for r in old["folds"]]
            == [(r["input_sha256"], r["original_sha256"]) for r in audit["folds"]]
            and sum(int(r["divergent"]) for r in rows(previous))
            == old["different_cells"]
            and sum(r["different_docs"] for r in old["folds"]) == old["different_docs"],
            "different inputs or reference for initial version",
        )
    extended = summary("extended")
    switched = summary("snapshot-million")
    differences = rows("snapshot-million")
    require(
        [r["metric"] for r in differences] == keys
        and all(int(r["documents"]) == 1_000_000 for r in differences)
        and switched["binary_sha256"] == env["production"]["cli_sha256"]
        and switched["input_sha256"] == primary["p2million"]["input_sha256"]
        and switched["historical_output_sha256"]
        == summary("release-million")["new_sha256"]
        and switched["vacuum_output_sha256"] == summary("paired-million")["new_sha256"]
        and switched["different_cells"] == sum(int(r["different"]) for r in differences)
        and switched["different_metrics"]
        == sum(int(r["different"]) > 0 for r in differences)
        and max(int(r["different"]) for r in differences)
        <= switched["different_docs"]
        <= 1_000_000,
        "lexicon comparison",
    )
    require(
        summary("p2first")["joined"]
        == next(
            f["original_sha256"] for f in extended["folds"] if f["fold"] == "p2test"
        ),
        "incomplete p2test reference",
    )
    require(
        summary("synthetic-final")["rows"] == 77
        and summary("control-criteria")["rows"] == 63
        and summary("control-criteria")["query_evidence_sha256"]
        == extended["query_evidence_sha256"],
        "control panels",
    )
    for fold in ("million", "scale"):
        delta = summary(f"paired-{fold}")
        panel = next(
            r for r in extended["folds"] if r["fold"] == "audit" + fold.title()
        )
        require(
            delta["input_sha256"] == primary[f"p2{fold}"]["input_sha256"]
            and delta["query_evidence_sha256"] == extended["query_evidence_sha256"],
            "delta source",
        )
        require(
            delta["replay_input_sha256"] == panel["input_sha256"]
            and delta["original_sha256"] == panel["original_sha256"]
            and delta["changed_docs"] == panel["documents"]
            and delta["replay_equal"] == delta["replay_cells"] == panel["cells"],
            "delta replay",
        )
        by_metric = rows(f"paired-{fold}")
        require([r["metric"] for r in by_metric] == keys, "delta columns")
        require(
            sum(int(r["changed"]) for r in by_metric)
            == delta["changed_cells"]
            == delta["new_equal_to_python"]
            and not delta["old_equal_to_python"],
            "delta",
        )
        require(
            all(
                int(r["changed"]) == int(r["new_equal_to_python"])
                and not int(r["old_equal_to_python"])
                for r in by_metric
            ),
            "changed cells",
        )
    tests = rows("tests")
    require(
        len(tests) == 17
        and all(r["release_cuda"] == r["cpu_asan_ubsan"] == "passed" for r in tests),
        "CTest",
    )
    tools = rows("sanitizers")
    require(
        len(tools) == 5
        and all(
            not int(r[k] or 0)
            for r in tools
            for k in ("different", "errors", "hazards", "leaked_bytes")
        ),
        "Compute Sanitizer",
    )
    trials = rows("experiments")
    for tag, docs in (
        ("fresh-cpu-full", 60_139),
        ("fresh-gpu-full", 60_139),
        ("fresh-text-load", 5_179),
        ("strict-controls", 63),
    ):
        selected = [r for r in trials if r["tag"] == tag]
        require(
            sum(int(r["compared"]) for r in selected) == docs * 145
            and sum(int(r["rows"]) for r in selected) == docs
            and all(
                r["model_set"] == "vacuum" and not int(r["different"]) for r in selected
            ),
            tag,
        )
    for r in rows("benchmarks"):
        expected = env["production"][
            "baseline_cli_sha256"
            if r["tag"]
            in ("initial", "final-previous4", "final-vacbase", "final-base32")
            else "cli_sha256"
        ]
        require(expected == r["binary_sha256"], f"binary hash {r['tag']}")
        if r["fold"] in primary:
            require(r["input_sha256"] == primary[r["fold"]]["input_sha256"], r["tag"])
        if expected == env["production"]["cli_sha256"]:
            require(
                int(r["runs"]) >= 3
                and int(r["cells_checked"]) == 145 * int(r["runs"]) * int(r["rows"]),
                f"incomplete comparison {r['tag']}",
            )
    with tempfile.TemporaryDirectory() as folder:
        for name in ("benchmarks", "projections"):
            output = pathlib.Path(folder) / (name + ".csv")
            subprocess.run(
                [sys.executable, "tools/phase2/" + name + ".py", "--output", output],
                cwd=ROOT,
                check=True,
            )
            require(output.read_bytes() == (REPORT / output.name).read_bytes(), name)
    for name in ("README.md", "docs/CORE.md", "reports/phase2/RELATORIO.md"):
        path = ROOT / name
        text = path.read_text()
        require("<!--" not in text, f"draft marker in {name}")
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if not target.startswith(("https://", "http://")):
                require((path.parent / target.split("#")[0]).exists(), target)
    links = ReportLinks()
    links.feed((REPORT / "RELATORIO.html").read_text(encoding="utf-8"))
    links.close()
    require("throughput.png" in links.targets, "missing chart")
    for target in links.targets:
        if target.startswith("#"):
            require(unquote(target[1:]) in links.anchors, target)
        elif not target.startswith(("https://", "http://")):
            require((REPORT / unquote(target.split("#")[0])).exists(), target)
    print("Public tables and report links OK")


if __name__ == "__main__":
    main()
