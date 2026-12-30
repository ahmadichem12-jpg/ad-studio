"""Flera delar utan credits: AI-stegen ersätts med en grön platta. Kör: python -m unittest tests.test_multi"""
import hashlib, os, re, shutil, subprocess, tempfile, unittest
from pathlib import Path

HEM = tempfile.mkdtemp()
os.environ["STUDIO_HOME"] = HEM
from studio import workspace as W, gen  # noqa: E402
from studio.config import ensure_home  # noqa: E402
from studio.video import multi as MU, swap as SW  # noqa: E402
from studio.video.probe import probe  # noqa: E402


def ff(*a):
    return subprocess.run(["ffmpeg", "-hide_banner", "-y", *map(str, a)], capture_output=True, text=True, check=True)


def testvideo(ut: Path, langder, fps="30000/1001"):
    farger = ["red", "blue", "yellow", "white", "purple"]
    inp, fc = [], ""
    for i, s in enumerate(langder):
        inp += ["-f", "lavfi", "-i", f"color={farger[i]}:s=360x640:r={fps}:d={s}"]
        fc += f"[{i}:v]"
    n = len(langder)
    ff(*inp, "-f", "lavfi", "-i", f"sine=440:d={sum(langder)}", "-filter_complex", f"{fc}concat=n={n}:v=1:a=0[v]", "-map", "[v]", "-map", f"{n}:a",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", ut)


def farg_per_ruta(p: Path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vf", "scale=1:1:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return [tuple(raw[i:i + 3]) for i in range(0, len(raw), 3)]


def ljud(p: Path):
    return hashlib.md5(subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vn", "-c:a", "copy", "-f", "adts", "-"], capture_output=True, check=True).stdout).hexdigest()


gron = lambda c: c[1] > 100 and c[0] < 60 and c[2] < 60  # noqa: E731


class Flera(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_home()
        cls.v = Path(HEM) / "in.mp4"
        testvideo(cls.v, [2, 3, 2.5, 4.2])
        cls.korda = []

        def fejk(kod, sid, log=print):
            cls.korda.append(sid)
            s = SW.load(kod, sid)
            # annan storlek och bildfrekvens än originalet, som Seedance ger
            ff("-f", "lavfi", "-i", f"color=0x00c800:s=720x1280:r=24:d={s['sekunder']}", "-pix_fmt", "yuv420p", SW._dir(kod, sid) / "result.mp4")
            s["status"], s["kostnad"]["verklig"] = "att_granska", 10.0
            return SW.save(s)
        cls.riktig, SW.kor = SW.kor, fejk

    @classmethod
    def tearDownClass(cls):
        SW.kor = cls.riktig
        shutil.rmtree(HEM, ignore_errors=True)

    def ny(self, src=None):
        kod = W.create_batch(W.next_batch_kod("TST"), "video", "x")["kod"]
        return kod, MU.new(kod, str(src or self.v), "byt personen")

    def test_hela_flodet(self):
        kod, m = self.ny()
        self.assertEqual(len(m["scener"]), 4, m["scener"])
        self.assertEqual([s["langd"] for s in m["scener"]], [2.0, 3.0, 2.5, 4.2])
        m = MU.valj(kod, m["id"], [1, 3], onskan_per_scen={3: "bara produkten"})
        a, b = m["scener"][1], m["scener"][3]
        self.assertEqual((SW.load(kod, a["swap"])["onskan"], SW.load(kod, b["swap"])["onskan"]), ("byt personen", "bara produkten"))
        # referensklippet: bara scenens egna rutor (blå), utfyllt till det modellen gör
        ref = SW._dir(kod, a["swap"]) / "clip.mp4"
        self.assertAlmostEqual(probe(ref)["langd"], 4, delta=0.1)
        self.assertTrue(all(c[2] > 150 and c[0] < 60 for c in farg_per_ruta(ref)))
        self.assertEqual(SW.load(kod, b["swap"])["sekunder"], 5)
        self.assertAlmostEqual(m["kostnad"]["kvar"], (5 * 8 + 13) + (5 * 10 + 13), delta=1)

        MU.kor(kod, m["id"], log=lambda *_: None)
        ut = MU._dir(kod, m["id"]) / "result.mp4"
        fore, efter = farg_per_ruta(self.v), farg_per_ruta(ut)
        self.assertEqual(len(fore), len(efter))
        for i, c in enumerate(efter):
            i_bytt = any(s["fran"] <= i < s["till"] for s in (a, b))
            self.assertEqual(gron(c), i_bytt, (i, c))
            if not i_bytt:
                self.assertTrue(all(abs(x - y) < 6 for x, y in zip(c, fore[i])), (i, c, fore[i]))
        self.assertEqual(ljud(self.v), ljud(ut))
        self.assertEqual(probe(self.v)["fps"], probe(ut)["fps"])

        n = len(self.korda)
        MU.kor(kod, m["id"], log=lambda *_: None)
        self.assertEqual(len(self.korda), n, "klara scener får inte köras (betalas) igen")
        with self.assertRaises(ValueError):
            MU.sla_ihop(kod, m["id"], 1)
        MU.valj(kod, m["id"], [0])
        self.assertEqual(MU.load(kod, m["id"])["scener"][1]["swap"], a["swap"], "betalt resultat får inte försvinna")
        m = MU.set_status(kod, m["id"], "godkand")
        self.assertTrue((W.batch_dir(kod) / "Exports" / m["export"]).exists())

    def test_lang_scen_dela_och_ihop(self):
        v = Path(HEM) / "lang.mp4"
        testvideo(v, [17, 2], "25")
        kod, m = self.ny(v)
        self.assertTrue(m["scener"][0]["for_lang"])
        with self.assertRaises(ValueError):
            MU.valj(kod, m["id"], [0])
        m = MU.dela(kod, m["id"], 8.5)
        self.assertEqual([s["for_lang"] for s in m["scener"]], [False] * 3)
        self.assertEqual(len(MU.sla_ihop(kod, m["id"], 0)["scener"]), 2)

    def test_en_scen_misslyckas(self):
        kod, m = self.ny()
        m = MU.valj(kod, m["id"], [0, 2])
        fejk, trasig = SW.kor, m["scener"][2]["swap"]

        def kor(k, sid, log=print):
            if sid == trasig:
                raise RuntimeError("Kie nere")
            return fejk(k, sid, log)
        SW.kor = kor
        try:
            with self.assertRaises(RuntimeError):
                MU.kor(kod, m["id"], log=lambda *_: None)
        finally:
            SW.kor = fejk
        m = MU.load(kod, m["id"])
        self.assertEqual((m["status"], m["har_resultat"]), ("fel", True))
        self.assertIn("scen 3", m["fel"])
        self.assertGreater(m["kostnad"]["kvar"], 0)

    def test_pris_raknar_referensen(self):
        self.assertEqual(gen.estimate_video("bytedance/seedance-2-mini", 4)["credits"], 40)


if __name__ == "__main__":
    unittest.main()
