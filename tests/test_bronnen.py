"""Parsers op opgeslagen echte data (tests/fixtures, opgehaald op 08-12-2026)."""
import datetime as dt
import json
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

from sources import nos, padel, tvgids, umb, viaplay, wnt, ziggogo

F = Path(__file__).parent / "fixtures"
TZ = ZoneInfo("Europe/Amsterdam")


def lees(naam):
    return (F / naam).read_text(encoding="utf-8")


class Bronnen(unittest.TestCase):
    def test_ziggogo(self):
        items = ziggogo.parse(json.loads(lees("ziggogo_segment.json")),
                              {"NL_000231_000000": "Viaplay TV"})
        self.assertTrue(items)
        self.assertEqual({i["zender"] for i in items}, {"Viaplay TV"})
        pl = next(i for i in items if i["sub"] == "Ipswich Town - Newcastle United")
        self.assertTrue(pl["live"])
        self.assertEqual(pl["start"].astimezone(TZ).strftime("%H:%M"), "15:55")

    def test_tvgids_zenders_per_kolom(self):
        items = tvgids.parse(lees("tvgids_12-12-2026_viaplaytv-ziggosport2-npo1.html"),
                             ["Viaplay TV", "Ziggo Sport 2", "NPO 1"], dt.date(2026, 12, 12), TZ)
        schaatsen = [i for i in items if "Stavanger" in i["titel"]]
        self.assertTrue(schaatsen)
        self.assertTrue(all(i["zender"] == "NPO 1" for i in schaatsen))
        self.assertEqual(schaatsen[0]["start"].astimezone(TZ).strftime("%H:%M"), "14:05")
        self.assertTrue(schaatsen[0]["live"])

    def test_tvgids_ronde_in_titel_zonder_witruimte(self):
        items = tvgids.parse(lees("tvgids_12-12-2026_viaplaytv-ziggosport2-npo1.html"),
                             ["Viaplay TV", "Ziggo Sport 2", "NPO 1"], dt.date(2026, 12, 12), TZ)
        self.assertFalse([i["titel"] for i in items if "\n" in i["titel"] or "  " in i["titel"]])
        self.assertTrue(any(" · " in i["titel"] for i in items))

    def test_tvgids_verkeerde_dag(self):
        with self.assertRaises(tvgids.VerkeerdeDag):
            tvgids.parse(lees("tvgids_12-12-2026_viaplaytv-ziggosport2-npo1.html"),
                         ["Viaplay TV", "Ziggo Sport 2", "NPO 1"], dt.date(2026, 12, 20), TZ)

    def test_nos(self):
        items = nos.parse(lees("nos_livestreams.xml").encode())
        st = [i for i in items if i["titel"] == "Schaatsen: wereldbeker Stavanger"]
        self.assertTrue(st)
        self.assertEqual(st[0]["start"].tzinfo, dt.timezone.utc)
        self.assertNotIn("url", st[0])

    def test_padel_dag(self):
        data = json.loads(lees("padel_mexico_2026-11-28.json"))["data"]
        t = {"naam": "MEXICO MAJOR"}
        items = padel.parse_dag(data, t, dt.date(2026, 11, 28))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["zender"], "Red Bull TV")
        self.assertEqual(items[0]["start"], dt.datetime(2026, 11, 28, 22, 0, tzinfo=dt.timezone.utc))
        self.assertIn("Halve finales", items[0]["sub"])

    def test_umb(self):
        lijst = umb.parse_umb(lees("umb_calendar.html"))
        h = next(t for t in lijst if "HURGHADA" in t["plaats"])
        self.assertEqual((h["start"], h["eind"]), (dt.date(2026, 12, 6), dt.date(2026, 12, 12)))

    def test_umb_kaarten(self):
        lijst = umb.parse_umb(lees("umb_calendar_kaarten.html"))
        h = next(t for t in lijst if "HURGHADA" in t["plaats"])
        self.assertEqual((h["start"], h["eind"]), (dt.date(2026, 12, 6), dt.date(2026, 12, 12)))

    def test_wnt(self):
        lijst = wnt.parse_wnt(lees("wnt_schedule.html"))
        hanoi = next(t for t in lijst if "Hanoi" in t["plaats"])
        self.assertEqual((hanoi["start"], hanoi["eind"]), (dt.date(2026, 12, 10), dt.date(2026, 12, 13)))
        self.assertEqual(hanoi["sub"], "pool")

    def test_viaplay_darts_partijen_in_volgorde(self):
        sessies = viaplay.parse(json.loads(lees("viaplay_darts_2026-12-15.json")))
        self.assertEqual([s["start"].astimezone(TZ).strftime("%H:%M") for s in sessies], ["13:30", "19:55"])
        self.assertEqual(sessies[1]["partijen"], ["Cristo Reyes – Archie Self", "James Hurrell – Charlie Manby",
                                                   "Jonny Clayton – Joe Hunt", "Damon Heta – Anton Ostlund"])

    def test_viaplay_partij_met_v_en_vs(self):
        self.assertEqual(viaplay._partij("(1) Luke Humphries v Jermaine Wattimena"), "Luke Humphries – Jermaine Wattimena")
        self.assertEqual(viaplay._partij("Ross Smith vs Stephen Bunting"), "Ross Smith – Stephen Bunting")
        self.assertEqual(viaplay._partij("WK Darts: Finale"), "")

    def test_viaplay_koppel_aan_tv_uitzending(self):
        sessies = viaplay.parse(json.loads(lees("viaplay_darts_2026-12-15.json")))
        items = [
            {"sport": "darts", "tijd_volgt": False, "start": "2026-12-15T20:00+01:00", "bronnen": ["ziggogo"]},
            {"sport": "darts", "tijd_volgt": False, "start": "2026-12-15T23:00+01:00", "bronnen": ["ziggogo"]},
            {"sport": "tennis", "tijd_volgt": False, "start": "2026-12-15T13:30+01:00", "bronnen": ["ziggogo"]},
        ]
        viaplay.koppel(items, sessies)
        self.assertEqual(items[0]["partijen"][0], "Cristo Reyes – Archie Self")
        self.assertIn("viaplay", items[0]["bronnen"])
        self.assertNotIn("partijen", items[1])  # 23:00 is geen sessiestart: niets gokken
        self.assertNotIn("partijen", items[2])

    def test_viaplay_koppel_als_tv_later_instapt(self):
        # 19-12: Viaplay TV+ om 20:30, de stream om 19:55. Dat is dezelfde sessie.
        sessies = viaplay.parse(json.loads(lees("viaplay_darts_2026-12-15.json")))
        items = [{"sport": "darts", "tijd_volgt": False, "start": "2026-12-15T20:30+01:00", "bronnen": ["ziggogo"]}]
        viaplay.koppel(items, sessies)
        self.assertEqual(items[0]["partijen"][0], "Cristo Reyes – Archie Self")


if __name__ == "__main__":
    unittest.main()
