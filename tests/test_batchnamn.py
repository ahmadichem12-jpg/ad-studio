"""Batchnamn som folk skriver dem. Kör: python -m unittest tests.test_batchnamn"""
import os, tempfile, unittest
from pathlib import Path

os.environ.setdefault("STUDIO_HOME", tempfile.mkdtemp())
from studio import workspace as W  # noqa: E402
from studio.config import HOME, ensure_home  # noqa: E402


class Batchnamn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_home()
        (Path(HOME) / "produkter" / "P907-testbrand.md").write_text("# testbrand\n", encoding="utf-8")

    def test_skrivsatt(self):
        for s in ("P909 Batch 2", "p909 batch2", "P909-batch2", "P909 2", " P909  BATCH  2 "):
            self.assertEqual(W.tolka_batch(s), ("P909", 2), s)
        self.assertEqual(W.tolka_batch("P909"), ("P909", None))
        self.assertEqual(W.tolka_batch("Testbrand 3"), ("P907", 3))

    def test_fel(self):
        for s in ("", "P909 hej", "../x", "P909 batch 0"):
            with self.assertRaises(ValueError, msg=s):
                W.tolka_batch(s)

    def test_skapa_och_oppna(self):
        a = W.open_or_create("P909 Batch 2", brief="ett")
        self.assertEqual((a["kod"], a["tagg"], a["fanns"]), ("P909-batch2", "P909", False))
        b = W.open_or_create("p909 2", brief="två")
        self.assertTrue(b["fanns"])
        self.assertEqual((W.batch_dir("P909-batch2") / "brief.md").read_text(), "ett")
        self.assertEqual(W.open_or_create("P909")["kod"], "P909-batch3")
        with self.assertRaises(ValueError):
            W.open_or_create("P909 2", lab="static")


if __name__ == "__main__":
    unittest.main()
