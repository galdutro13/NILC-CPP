"""Check the pinned exports. D points at the candidate models directory's parent."""

import os
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
