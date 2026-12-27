"""Check the pinned exports. D points at the candidate models directory's parent."""

import os
import sys
import math
import unittest
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
from brwac import HEADER, zipf

MODELS = Path(os.environ["D"]) / "models"


def pairs(name):
    with (MODELS / name).open(encoding="utf8") as f:
        for line in f:
            yield line.rstrip("\n").rsplit("\t", 1)


class Frequencies(unittest.TestCase):
    def test_highest_id(self):
        values = {}
        repeated = 0
        for key, value in pairs("freq.tsv"):
            repeated += key in values
            values[key] = int(value)
        self.assertEqual(repeated, 0)
        self.assertEqual(len(values), 724883)
        self.assertEqual(
            [values[k] for k in ("c", "ex", "sr", "casa")], [552327, 27, 788801, 350476]
        )

    def test_brwac(self):
        lines = pairs("brwac.tsv")
        self.assertEqual(next(lines), HEADER.split("\t"))
        values = dict(lines)
        self.assertEqual(len(values), 649706)
        self.assertEqual(float(values["brasil_nprop"]), 6.001)
        self.assertEqual(float(values["brasil_n"]), 3.768)

    def test_zipf(self):
        lines = ["País\t45\tN", "PAÍS\t5\tn", "país\t11\tNPROP", "outra\t39\tA"]
        expected = {
            "país_n": round(math.log10(500000000), 3),
            "país_nprop": round(math.log10(110000000), 3),
            "outra_a": round(math.log10(390000000), 3),
        }
        self.assertEqual(zipf(lines, 100), expected)
        self.assertEqual(zipf(reversed(lines), 100), expected)
        with self.assertRaises(ValueError):
            zipf(lines[:-1], 100)
        with self.assertRaises(ValueError):
            zipf(["a\t-1\tn"], -1)


if __name__ == "__main__":
    unittest.main()
