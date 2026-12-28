"""Resume a full reference in place. Old label-only fragments have no provenance."""

import os
import re
import subprocess
import sys
from pathlib import Path

from phase2.provenance import digest


def resume(fold, tag, workers):
    if not all(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", s) for s in (fold, tag)):
        raise ValueError("invalid fold or campaign")
    root = Path(os.environ["D"]) / "data"
    expected = next(
        row.split()[2]
        for row in Path("reports/folds.txt").read_text().splitlines()
        if row.split() and row.split()[0] == fold
    )
    if digest(root / (fold + ".parquet")) != expected:
        raise ValueError("different input")
    tmp = root / (tag + ".ref.tmp")
    if not tmp.exists() or not Path(str(tmp) + ".origin.json").exists():
        raise ValueError("no verified reference to resume, start a new campaign")
    if any(root.glob(tag + ".part-*.ref*")):
        raise ValueError(
            "legacy fragments cannot prove their origin, start a new campaign"
        )
    name = "nilccpp-" + tag

    def running(label):
        return subprocess.check_output(
            ["docker", "ps", "--filter", "name=^/" + re.escape(label) + "$", "-q"]
        ).strip()

    if running(name):
        raise RuntimeError("reference container still running")
    if not running("nilccppdb"):
        subprocess.run(["bash", "tools/db.sh"], check=True)
    subprocess.run(
        ["bash", "tools/oracle.sh", fold, "full", workers, tag],
        env=dict(os.environ, RUNNAME=name, NILC_REF_RESUME="1"),
        check=True,
    )


if __name__ == "__main__":
    resume(*sys.argv[1:])
