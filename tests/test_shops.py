"""Brand -> produkter -> batcher. Kör: python -m unittest tests.test_shops"""
import os, tempfile, unittest

os.environ.setdefault("STUDIO_HOME", tempfile.mkdtemp())
from studio import brands as BR, workspace as W  # noqa: E402
from studio.config import HOME, ensure_home  # noqa: E402


class Shops(unittest.TestCase):
    def test_brand_med_flera_produkter(self):
        ensure_home()
        W.open_or_create("P819 batch 1")  # batch som finns innan produkten har ett brand
        s = BR.create_shop("Min Butik")
        self.assertEqual((s["id"], s["produkter"]), ("min-butik", []))
        BR.add_product("min-butik", "p817", "Sovsäck")
        BR.add_product("min-butik", "P819")
        shop = next(x for x in BR.list_shops() if x["id"] == "min-butik")
        self.assertEqual((shop["namn"], shop["produkter"]), ("Min Butik", ["P817", "P819"]))
        rad = {b["tagg"]: b for b in BR.list_brands()}
        self.assertEqual(rad["P817"]["produkt"], "Sovsäck")
        self.assertEqual(rad["P819"]["produkt"], "")
        self.assertEqual(rad["P819"]["batcher"]["video"], 1)
        BR.create_shop("Annan")
        for f in (lambda: BR.create_shop("min butik"), lambda: BR.create_shop(" "), lambda: BR.add_product("annan", "P817"),
                  lambda: BR.add_product("finns-inte", "P1"), lambda: BR.add_product("annan", "../x"), lambda: W.tolka_batch("min-butik 2")):
            self.assertRaises(ValueError, f)

    def test_befintlig_profil_utan_brands_json(self):
        ensure_home()
        (HOME / "produkter" / "P827-gammal.md").write_text("# gammal · P827 · Lampa\n", encoding="utf-8")
        self.assertIn({"id": "gammal", "namn": "Gammal", "produkter": ["P827"]}, BR.list_shops())


if __name__ == "__main__":
    unittest.main()
