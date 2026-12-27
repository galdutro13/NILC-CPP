"""Regression tests for repeatable runs. Use only a disposable workspace."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


class Artifacts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = root = Path(temp.name)
        (root / "tools").symlink_to(Path(__file__).resolve().parents[1] / "tools")
        for d in (
            "data",
            "reports",
            "state",
            "phase2/out",
            "phase2/state",
            "nilc/text_metrics",
        ):
            (root / d).mkdir(parents=True)
        self.source = root / "data/fold.parquet"
        self.save("Pai.")
        self.env = dict(
            os.environ,
            D=temp.name,
            S=temp.name,
            P=temp.name,
            PY=sys.executable,
            PYTHONSAFEPATH="1",
            PYTHONPATH=str(root / "tools/phase2"),
            Q=str(root / "phase2"),
        )
        self.env.pop("NILC_REF_DONE", None)
        self.env.pop("NILC_REF_LONG", None)
        # The dummy producer consumes the real reference protocol, including IDs.
        self.shell = """
date() { echo 1800000000; }
docker() {
  "$PY" -c 'import sys,json
for line in sys.stdin:
 key,text=json.loads(line)
 print(json.dumps(dict(id=key,values={"words":len(text.split())},seconds=0.1)))'
}
export -f date docker
"""

    def save(self, text):
        pq.write_table(pa.table({"document_id": ["x"], "text": [text]}), self.source)

    def run_shell(self, body):
        return subprocess.run(
            ["bash", "-c", self.shell + body],
            cwd=self.home,
            check=False,
            env=self.env,
            capture_output=True,
            text=True,
        )

    def test_no_clobber(self):
        cmd = "bash tools/oracle.sh fold full 1 saved"
        first = self.run_shell(cmd)
        self.assertEqual(first.returncode, 0, first.stderr)
        target = self.home / "data/saved.ref"
        original = target.read_bytes()
        self.assertEqual(json.loads(original)["values"]["words"], 1)
        self.save("O gato dorme.")
        second = self.run_shell(cmd)
        self.assertEqual(target.read_bytes(), original)
        self.assertNotEqual(second.returncode, 0)

    def test_interrupted_and_parallel(self):
        partial = self.home / "data/old.ref.tmp"
        partial.write_bytes(b"interrupted")
        self.assertNotEqual(
            self.run_shell("bash tools/oracle.sh fold full 1 old").returncode, 0
        )
        self.assertEqual(partial.read_bytes(), b"interrupted")
        with ThreadPoolExecutor(2) as pool:
            runs = list(
                pool.map(self.run_shell, ["bash tools/oracle.sh fold full 1 lock"] * 2)
            )
        self.assertEqual(sum(p.returncode == 0 for p in runs), 1)
        self.assertEqual(len((self.home / "data/lock.ref").read_text().splitlines()), 1)

    def test_constant_clock(self):
        # Concurrent launches must reserve different names, even with one clock tick.
        def reserve(_):
            proc = self.run_shell("source tools/env.sh; benchmark_tag fold full 1")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            tag = proc.stdout.strip()
            self.assertTrue(tag.startswith("fold.full.1.1800000000."))
            self.assertTrue((self.home / "state" / tag).is_dir())
            return tag

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(len(set(pool.map(reserve, range(8)))), 8)
        self.assertNotEqual(
            self.run_shell(
                "source tools/env.sh; benchmark_tag ../fold full 1"
            ).returncode,
            0,
        )


if __name__ == "__main__":
    unittest.main()
