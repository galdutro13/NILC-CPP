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

    def test_changed_input(self):
        import hashlib

        root = self.home
        q = root / "phase2"
        cols = sorted((root / "tools/core").read_text().strip().split(","))
        values = {k: float(k == "words") for k in cols}
        pq.write_table(
            pa.Table.from_pylist([dict(document_id="x", **values)]),
            q / "out/frozen-fold",
        )
        (root / "data/old.ref").write_text(
            json.dumps(dict(id="x", values=values)) + "\n"
        )
        cfg = {
            "settings": {
                "fold": "fold",
                "input_sha256": hashlib.sha256(self.source.read_bytes()).hexdigest(),
            }
        }
        (q / "state/old.reference.json").write_text(json.dumps(cfg))
        self.save("O gato dorme.")
        result = self.run_shell('"$PY" tools/phase2/signoff.py stale frozen fold=old')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertFalse((root / "reports/phase2/stale.json").exists())

    def test_verified_resume(self):
        cmd = "bash tools/oracle.sh fold full 1 retry"
        # One complete row and a producer error leave a verifiable checkpoint.
        stop = self.shell.replace(")))'\n}", ")))'\n  return 4\n}")
        self.assertNotEqual(self.run_shell(stop + cmd).returncode, 0)
        tmp = self.home / "data/retry.ref.tmp"
        self.assertEqual(json.loads(tmp.read_bytes())["values"]["words"], 1)
        target = self.home / "data/retry.ref"
        resume = "NILC_REF_RESUME=1 " + cmd
        self.save("O gato dorme.")
        self.assertNotEqual(self.run_shell(resume).returncode, 0)
        self.save("Pai.")
        self.assertNotEqual(
            self.run_shell(resume.replace("full", "core")).returncode, 0
        )
        model = self.home / "nilc/text_metrics/resource"
        model.write_text("change")
        self.assertNotEqual(self.run_shell(resume).returncode, 0)
        model.unlink()
        original = tmp.read_bytes()
        tmp.write_bytes(original.replace(b'"words": 1', b'"words": 9'))
        self.assertNotEqual(self.run_shell(resume).returncode, 0)
        self.assertFalse(target.exists())
        tmp.write_bytes(original + b'{"id":')
        result = self.run_shell(resume)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(target.read_bytes(), original)
        self.assertTrue(list(tmp.parent.glob("retry.ref.tmp.tail-*")))
        self.assertEqual(
            self.run_shell("bash tools/oracle.sh fold full 1 fresh").returncode, 0
        )
        self.assertEqual(
            target.read_bytes(), (self.home / "data/fresh.ref").read_bytes()
        )

    def test_signed_artifacts(self):
        sys.path.insert(0, str(self.home / "tools/phase2"))
        self.addCleanup(sys.path.pop, 0)
        from provenance import digest, seal, sidecar, verify

        target = self.home / "data/result"
        target.write_bytes(b"output")
        seal(
            target,
            self.source,
            "cpp",
            "core",
            dict(input_sha256=digest(self.source), models={"key": "sha"}),
        )
        verify(target, self.source, "cpp", "core")
        with self.assertRaises(ValueError):
            verify(target, self.source, "cpp", "full")
        target.write_bytes(b"out")
        with self.assertRaises(ValueError):
            verify(target, self.source, "cpp", "core")
        target.write_bytes(b"output")
        self.save("Outro texto.")
        with self.assertRaises(ValueError):
            verify(target, self.source, "cpp", "core")
        self.save("Pai.")
        manifest = json.loads(sidecar(target).read_text())
        manifest["settings"]["models"] = {"other": "sha"}
        sidecar(target).write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            verify(target, self.source, "cpp", "core")


if __name__ == "__main__":
    unittest.main()
