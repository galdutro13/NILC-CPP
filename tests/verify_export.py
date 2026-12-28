"""Separate checks for the private resource pack built from the corrected Python."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))

import export_check


class ExportCheck(unittest.TestCase):
    @staticmethod
    def digest(b):
        return hashlib.sha256(b).hexdigest()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "models"
        self.data.mkdir()
        self.files = {
            "model": b"binary data",
            "psy.tsv": b"olho\t7\n",
            "tep.tsv": "cão\tS\t1\namo\tV\t7\namo\tV\t7\n".encode(),
        }
        self.hashes = {k: self.digest(v) for k, v in self.files.items()}
        self.canonical = self.digest(
            b"".join(sorted(self.files["tep.tsv"].splitlines(keepends=True)))
        )
        for k, v in self.files.items():
            (self.data / k).write_bytes(v)

    def check(self):
        return export_check.verify(self.data, self.hashes, self.canonical)

    def test_reordering_does_not_hide_the_local_hash(self):
        self.assertEqual(self.check(), self.hashes)
        tmp = self.data / "tep.tsv"
        tmp.write_bytes(b"".join(tmp.read_bytes().splitlines(keepends=True)[::-1]))
        changed = self.check()
        self.assertNotEqual(changed, self.hashes)
        self.assertEqual(changed["tep.tsv"], self.digest(tmp.read_bytes()))

    def test_reject_corrupt_exports(self):
        lines = self.files["tep.tsv"].splitlines(keepends=True)
        for name, wrong in (
            ("tep.tsv", b"".join(lines[:2])),
            ("tep.tsv", b"".join(lines[:2] + [lines[0]])),
            ("tep.tsv", b"".join(lines)[:-1]),
            ("tep.tsv", b"".join(lines).replace(b"\t7", b"\t8")),
            ("psy.tsv", b"olho\t8\n"),
            ("model", b"binary datA"),
        ):
            with self.subTest(name=name, wrong=wrong):
                (self.data / name).write_bytes(wrong)
                with self.assertRaises(ValueError):
                    self.check()
                (self.data / name).write_bytes(self.files[name])
        (self.data / "model").unlink()
        with self.assertRaises(ValueError):
            self.check()

    def test_preserve_previous_receipt(self):
        p = self.root / "hashes"
        export_check.save(p, self.hashes)
        first = p.read_text()
        with self.assertRaises(FileExistsError):
            export_check.save(p, {"x": "foo"})
        self.assertEqual(first, p.read_text())
        self.assertEqual(
            dict(line.split("  ")[::-1] for line in first.splitlines()), self.hashes
        )


if __name__ == "__main__":
    unittest.main()
