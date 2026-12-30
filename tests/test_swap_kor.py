"""Swap-körningen utan credits: Kie och modellerna är låtsas, men det som skickas till Kie kontrolleras mot Kies regler."""
import json, os, tempfile, unittest
from pathlib import Path
from unittest import mock
from PIL import Image
os.environ.setdefault("STUDIO_HOME", tempfile.mkdtemp())
from studio import workspace as W, gen, brands as BR, providers as P  # noqa: E402
from studio.config import ensure_home  # noqa: E402
from studio.video import swap as SW  # noqa: E402
from studio.video.probe import run  # noqa: E402


class FejkKie:
    def __init__(self, trasig_video=False):
        self.anrop, self.trasig = [], trasig_video

    def upload(self, p):
        return "https://x/" + Path(p).name

    def run(self, model, inp, log=None):
        self.anrop.append((model, inp))
        if "seedance" in model:
            har_ram, har_ref = "first_frame_url" in inp, any(k.startswith("reference_") for k in inp)
            assert har_ram != har_ref, "422: startbild och referenser får inte skickas ihop"
            if self.trasig:
                raise RuntimeError("Kie nere")
        return {"urls": ["u"], "credits": 6.0 if "nano" in model else 40.0, "taskId": "t"}

    def download(self, url, out):
        if out.suffix == ".png":
            Image.new("RGB", (1536, 2752), "gray").save(out, format="JPEG")   # som Kie: JPEG fast filen heter .png
        else:
            run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=gray:s=360x640:d=4", str(out)])


class FejkModell:
    name = model = "fejk"

    def __init__(self, poang, stilla):
        self.poang, self.stilla, self.prompter = list(poang), stilla, []

    def text(self, prompt, system="", images=(), **k):
        self.prompter.append(prompt)
        if "ONE product" in prompt:
            return '{"look": "six square buttons and a digital display", "not": "round knobs"}'
        if "Image 1 is an AI-edited" in prompt:
            assert Path(images[0]).exists()
            if self.poang[0] is None:
                raise RuntimeError("modellen nere")
            return json.dumps({"poang": self.poang.pop(0), "fel": ["has round knobs"], "kommentar": "rattar kvar"})
        if "ANALYS AV" in prompt:
            return json.dumps({"produkt": {"byts": True, "till": "vår"}, "stilla": self.stilla, "prompt_startbild": "S", "prompt_video": "V"})
        return "{}"
    watch_video = lambda self, v, p, s: '{"poang": 8}'  # noqa: E731


class Kor(unittest.TestCase):
    def setUp(self):
        ensure_home()
        self.v = Path(tempfile.mkdtemp()) / "in.mp4"
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc2=s=360x640:d=4", "-pix_fmt", "yuv420p", str(self.v)])
        d = BR.image_dir("TSU", "catalog")
        d.mkdir(parents=True, exist_ok=True)
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=blue:s=300x300", "-frames:v", "1", str(d / "p1.jpg")])
        (d / "utseende.json").unlink(missing_ok=True)
        BR.write_cards("TSU", "catalog", [{"id": "p1", "namn": "Radio", "beskrivning": "", "bilder": ["p1.jpg"], "falt": {}}])
        self.kod = W.create_batch(W.next_batch_kod("TSU"), "video", "x")["kod"]
        self.s = SW.new_swap(self.kod, str(self.v), "byt", val={"produkter": ["p1"]})

    def kor(self, poang, stilla=False, trasig=False):
        kie, m = FejkKie(trasig), FejkModell(poang, stilla)
        with mock.patch.object(gen, "kie", lambda: kie), mock.patch.object(P, "get", lambda *a: m):
            try:
                s, fel = SW.kor(self.kod, self.s["id"], log=lambda *_: None), None
            except Exception as e:  # noqa: BLE001
                s, fel = SW.load(self.kod, self.s["id"]), e
        return s, fel, kie, m

    def test_rorelse_skickar_startbild_som_referens_1(self):
        s, fel, kie, m = self.kor([9])
        self.assertIsNone(fel)
        v = kie.anrop[-1][1]
        self.assertTrue(v["reference_image_urls"][0].endswith("startbild.png"))
        self.assertIn("reference_video_urls", v)
        self.assertIn("six square buttons", kie.anrop[0][1]["prompt"])
        self.assertTrue(any("ANALYS AV" in p and "six square buttons" in p for p in m.prompter))
        self.assertEqual(s["status"], "att_granska")

    def test_stilla_scen_anvander_bara_startbild(self):
        s, fel, kie, _ = self.kor([9], stilla=True)
        self.assertIsNone(fel)
        self.assertIn("first_frame_url", kie.anrop[-1][1])

    def test_fel_produkt_gors_om_en_gang(self):
        s, fel, kie, _ = self.kor([3, 8])
        self.assertIsNone(fel)
        self.assertEqual([a[0].split("/")[-1] for a in kie.anrop], ["nano-banana-3", "nano-banana-3", "seedance-2-mini"])
        self.assertIn("has round knobs", kie.anrop[1][1]["prompt"])
        self.assertLessEqual(s["kostnad"]["verklig"], s["kostnad"]["uppskattad"])

    def test_stoppar_innan_videon_nar_produkten_ar_fel(self):
        s, fel, kie, _ = self.kor([3, 4])
        self.assertIn("Startbilden blev inte rätt", str(fel))
        self.assertEqual(s["kostnad"]["verklig"], 12)

    def test_okontrollerad_startbild_betalas_inte_igen(self):
        s, fel, kie, _ = self.kor([None])
        self.assertIn("Kunde inte kontrollera", str(fel))
        self.assertEqual(len(kie.anrop), 1)
        s, fel, kie, _ = self.kor([9], stilla=True)
        self.assertIsNone(fel)
        self.assertEqual([a[0].split("/")[-1] for a in kie.anrop], ["seedance-2-mini"])
        with Image.open(SW._dir(self.kod, self.s["id"]) / "startbild.png") as im:
            self.assertEqual(im.format, "PNG")

    def test_stillbild_ar_gratis_mjuk_och_sparar_ai_videon(self):
        s, fel, _, _ = self.kor([9])
        d, innan = SW._dir(self.kod, self.s["id"]), s["kostnad"]["verklig"]
        im = Image.new("RGB", (1530, 2720), "gray")
        im.paste("red", (565, 1160, 965, 1560))
        im.save(d / "startbild.png")
        s = SW.stillbild(self.kod, self.s["id"], 0.1, log=lambda *_: None)
        self.assertEqual((s["kostnad"]["verklig"], s["status"]), (innan, "att_granska"))
        self.assertTrue((d / "result_ai.mp4").exists())
        self.assertAlmostEqual(SW.probe(d / "result.mp4")["langd"], 4, delta=0.1)
        bredd = []
        for t in (0, 1, 2, 3, 3.9):
            f = SW.frame_at(d / "result.mp4", t, d / "t.png", width=360)
            with Image.open(f) as r:
                bredd.append(sum(1 for x in range(360) if r.convert("RGB").getpixel((x, 320))[1] < 60))
        self.assertEqual(bredd, sorted(bredd))
        self.assertAlmostEqual(bredd[-1] / bredd[0], 1.1, delta=0.03)

    def test_godkand_startbild_betalas_inte_tva_ganger(self):
        self.kor([9], trasig=True)
        s, fel, kie, _ = self.kor([9])
        self.assertIsNone(fel)
        self.assertEqual(len(kie.anrop), 1)


if __name__ == "__main__":
    unittest.main()
