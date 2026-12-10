"""Herkenning en voetbalregels, met titels zoals ze echt in de gidsen staan."""
import datetime as dt
import json
import unittest
from pathlib import Path

from verwerk.herken import Herkenner, norm

FILTERS = json.loads((Path(__file__).parents[1] / "config" / "filters.json").read_text(encoding="utf-8"))
START = dt.datetime(2026, 12, 12, 19, 0, tzinfo=dt.timezone.utc)


def item(titel, sub="", live=True, eerste=True):
    return {"bron": "ziggogo", "zender": "Ziggo Sport", "start": START, "eind": None,
            "titel": titel, "sub": sub, "live": live, "eerste": eerste, "herhaling": False}


class Herkennen(unittest.TestCase):
    def setUp(self):
        ko = [{"thuis": "Real Madrid", "uit": "Manchester City", "start": START}]
        self.h = Herkenner(FILTERS, ko)

    def sport(self, *a, **k):
        r = self.h.herken(item(*a, **k))
        return (r["sport"], r["sub_sport"]) if r else None

    def test_norm(self):
        self.assertEqual(norm("N.E.C."), "nec")
        self.assertEqual(norm("FC Twente '65"), "twente")
        self.assertEqual(norm("AFC Ajax"), "ajax")

    def test_geen_snooker(self):
        self.assertIsNone(self.sport("World Snooker Tour", "UK Championship"))

    def test_pool_en_biljart(self):
        self.assertEqual(self.sport("Mosconi Cup 2026"), ("biljart", "pool"))
        self.assertEqual(self.sport("Biljart: World Cup driebanden"), ("biljart", "biljart"))
        self.assertIsNone(self.sport("Premier League", "Liverpool - Chelsea"))

    def test_tennis_atp(self):
        self.assertEqual(self.sport("2026 Next Gen ATP Finals", "Dag 1"), ("tennis", "atp"))
        self.assertEqual(self.sport("NK tennis: finale (v)"), ("tennis", None))

    def test_darts(self):
        self.assertEqual(self.sport("2027 PDC World Darts Championship", "Dag 5"), ("darts", None))
        self.assertIsNone(self.sport("Darts Helden", "Michael van Gerwen"))

    def test_voetbal_ajax_en_klassieker(self):
        self.assertEqual(self.sport("Eredivisie Soccer", "Ajax - SC Cambuur"), ("voetbal", None))
        self.assertEqual(self.sport("Eredivisie Soccer", "PSV - Feyenoord"), ("voetbal", None))
        self.assertIsNone(self.sport("Eredivisie Soccer", "PSV - Telstar"))
        self.assertIsNone(self.sport("Dutch Eerste Divisie Soccer", "Jong Ajax - FC Emmen"))

    def test_voetbal_europees(self):
        self.assertEqual(self.sport("UEFA Europa League", "FC Ararat-Armenia - N.E.C."), ("voetbal", None))
        self.assertIsNone(self.sport("UEFA Champions League", "Arsenal - Real Madrid"))
        self.assertEqual(self.sport("UEFA Champions League", "Real Madrid - Manchester City"), ("voetbal", None))
        self.assertIsNone(self.sport("UEFA Champions League", "Bayern München - FC Barcelona (v)"))

    def test_oranje_alleen_voetbal(self):
        self.assertEqual(self.sport("UEFA Nations League", "Nederland - Duitsland"), ("voetbal", None))
        self.assertIsNone(self.sport("WK handbal", "Nederland - Duitsland"))

    def test_hockey_alleen_als(self):
        self.assertEqual(self.sport("Hockey Pro League: Nederland - België (m)"), ("hockey", None))
        self.assertIsNone(self.sport("Hockey: Hoofdklasse", "Kampong - Bloemendaal"))

    def test_herhaling_en_samenvatting(self):
        self.assertIsNone(self.h.herken(item("Darts", live=False, eerste=False))["soort"])
        r = self.h.herken(item("UEFA Champions League Highlights", "Viking FK - Feyenoord", live=False))
        self.assertEqual(r["soort"], "samenvatting")

    def test_weergave(self):
        r = self.h.herken({**item("Schaatsen: wereldbeker Stavanger"), "bron": "nos"})
        self.assertEqual((r["competitie"], r["weergave"]), ("Wereldbeker Stavanger", ""))


class Splits(unittest.TestCase):
    def test_tvgids_ronde_apart(self):
        from verwerk.herken import splits
        self.assertEqual(splits({"titel": "Tennis: Next Gen ATP Finals · Dag 3", "sub": ""}),
                         ("Next Gen ATP Finals", "Dag 3"))
        self.assertEqual(splits({"titel": "Schaatsen: wereldbeker Stavanger", "sub": ""}),
                         ("Wereldbeker Stavanger", ""))

if __name__ == "__main__":
    unittest.main()
