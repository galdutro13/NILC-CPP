"""Audit the prefix experiment without private texts or an NLPNet model."""

import io
import json
import struct
import sys
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))
from prefix_history import REPORTS, SIZE, feed, selection, validate


class Prefix(unittest.TestCase):
    def test_midpoints(self):
        for n in [0, 1, 1023, 1024, 1025, *SIZE]:
            chosen = selection(n)
            self.assertEqual(len(chosen), min(n, 1024))
            self.assertEqual(sorted(set(chosen)), chosen)
            if n <= 1024:
                self.assertEqual(chosen, list(range(n)))
            else:
                for i, index in enumerate(chosen):
                    self.assertLessEqual(index * 2048, (2 * i + 1) * n)
                    self.assertLess((2 * i + 1) * n, (index + 1) * 2048)

    def test_probe_protocol(self):
        raw = '1 1 1 2 0 0 0 1\n[0,2,0,0,"a"]\n1 2 0 0 0 0 0 0\n'
        p = SimpleNamespace(stdin=io.BytesIO(), stdout=io.BytesIO(raw.encode()))
        counts, samples = feed(p, ["a", "é."], [[0], []])
        self.assertEqual(counts, [[1, 1, 1, 2, 0, 0, 0], [1, 2, 0, 0, 0, 0, 0]])
        self.assertEqual(samples, [[0, 0, 2, 0, 0, "a"]])
        self.assertEqual(
            p.stdin.getvalue(),
            struct.pack("<4Q", 2, 1, 1, 0)
            + b"a"
            + struct.pack("<2Q", 3, 0)
            + "é.".encode(),
        )
        with self.assertRaises(ValueError):
            feed(p, ["a"], [[]])

    def test_results(self):
        record = json.loads((REPORTS / "operator-prefix.json").read_text())
        with redirect_stdout(io.StringIO()):
            validate(record)
        for i, band in enumerate(record["bands"]):
            for key in band:
                altered = deepcopy(record)
                altered["bands"][i][key] += 1
                with self.subTest(i=i, key=key), self.assertRaises(ValueError):
                    validate(altered)
        for key in ("probe", "image", "reader", "versions", "python"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**record, key: ""})


if __name__ == "__main__":
    unittest.main()
