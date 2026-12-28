"""Check historical batch recovery without reading a single corpus document."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))
from census_recovery import ERROR, aborted, endpoint, historical, split
from panel import AUX, CORE, FULL, sha


class FailedBatch(unittest.TestCase):
    def test_isolate_all_failures_without_reordering(self):
        for n in (1, 7, 256, 4095):
            fails = {0, n // 2, n - 1}
            plan = split(
                0, n, lambda i, s, fails=fails: not fails.intersection(range(i, i + s))
            )
            self.assertEqual(
                [j for i, s, _ in plan for j in range(i, i + s)], list(range(n))
            )
            self.assertEqual(
                [(i, s) for i, s, k in plan if k == "core"],
                [(i, 1) for i in sorted(fails)],
            )

    def test_only_unambiguous_empty_tree_is_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "A-full.log"
            for error in (b"", b"disk full\n", ERROR + ERROR):
                log.write_bytes(error)
                self.assertFalse(aborted(root))
            log.write_bytes(ERROR)
            self.assertTrue(aborted(root))
            self.assertEqual(endpoint(root, "B", "full").stem, "B-full")
            self.assertEqual(endpoint(root, "A", "core").stem, "A-core")
            for suffix in (".parquet", ".json"):
                file = log.with_suffix(suffix)
                file.touch()
                self.assertFalse(aborted(root))
                file.unlink()

    def test_reassembled_ordinals_and_nulls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "input.parquet"
            ids = list("abcdefg")
            pq.write_table(pa.table({"document_id": ids, "text": ids}), src)
            (root / "A-full.log").write_bytes(ERROR)

            def run(
                file, group, dest, side, exe, mode, models, digest, check, **kwargs
            ):
                path = dest / f"A-{mode}.parquet"
                if not check:
                    if mode == "full" and set(group) & {"a", "d"}:
                        import subprocess

                        path.with_suffix(".log").write_bytes(ERROR)
                        raise subprocess.CalledProcessError(1, ["old"])
                    keys = FULL if mode == "full" else CORE
                    cells = [float(ids.index(item)) for item in group]
                    t = pa.table(
                        {"document_id": group, **{k: cells for k in sorted(keys)}}
                    )
                    if mode == "full":
                        for k in sorted(AUX):
                            t = t.append_column(
                                k, pa.array([0] * len(group), type=pa.uint32())
                            )
                    pq.write_table(t, path)
                return None, sha(path)

            with patch("census_recovery.evaluate", run):
                params = src, ids, root, None, None, "binary"
                out, stamp = historical(*params, False)
                self.assertEqual(stamp, historical(*params, True)[1])
                self.assertEqual(out.ids, ids)
                self.assertEqual(out.missing.sum(), 14)
                for k in CORE:
                    np.testing.assert_array_equal(
                        out.values[:, out.names.index(k)], range(7)
                    )
                target = root / "A-recovered.json"
                meta = json.loads(target.read_text())
                self.assertEqual(meta["failed"], [0, 3])
                meta["failed"].pop()
                target.write_text(json.dumps(meta))
                with self.assertRaisesRegex(ValueError, "changed replay"):
                    historical(*params, True)


if __name__ == "__main__":
    unittest.main()
