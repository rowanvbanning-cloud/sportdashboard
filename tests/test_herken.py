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
        self.assertEqual(self.sport("Premier League", "Liverpool - Chelsea"), ("voetbal", None))

    def test_tennis_atp(self):
        self.assertEqual(self.sport("2026 Next Gen ATP Finals", "Dag 1"), ("tennis", "atp"))
        self.assertEqual(self.sport("NK tennis: finale (v)"), ("tennis", None))

    def test_darts(self):
        self.assertEqual(self.sport("2027 PDC World Darts Championship", "Dag 5"), ("darts", None))
        self.assertIsNone(self.sport("Darts Helden", "Michael van Gerwen"))

    def test_voetbal_ajax_en_klassieker(self):
        self.assertEqual(self.sport("Eredivisie Soccer", "Ajax - SC Cambuur"), ("voetbal", "belangrijk"))
        self.assertEqual(self.sport("Eredivisie Soccer", "PSV - Feyenoord"), ("voetbal", "belangrijk"))
        # Sinds 19-12 staat alle live voetbal erin; alleen de regels hierboven zijn "belangrijk".
        self.assertEqual(self.sport("Eredivisie Soccer", "PSV - Telstar"), ("voetbal", None))
        self.assertEqual(self.sport("Dutch Eerste Divisie Soccer", "Jong Ajax - FC Emmen"), ("voetbal", None))

    def test_voetbal_europees(self):
        self.assertEqual(self.sport("UEFA Europa League", "FC Ararat-Armenia - N.E.C."), ("voetbal", "belangrijk"))
        self.assertEqual(self.sport("UEFA Champions League", "Arsenal - Real Madrid"), ("voetbal", None))
        self.assertEqual(self.sport("UEFA Champions League", "Real Madrid - Manchester City"), ("voetbal", "belangrijk"))
        self.assertIsNone(self.sport("UEFA Champions League", "Bayern München - FC Barcelona (v)"))

    def test_oranje_alleen_voetbal(self):
        self.assertEqual(self.sport("UEFA Nations League", "Nederland - Duitsland"), ("voetbal", "belangrijk"))
        self.assertEqual(self.sport("WK handbal", "Nederland - Duitsland"), ("handbal", None))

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


class AlleLiveSport(unittest.TestCase):
    """19-12: alle live sport, titels uit de Ziggo GO-gids van die dag."""
    def setUp(self):
        self.h = Herkenner(FILTERS)

    def sport(self, titel, sub="", zender="Ziggo Sport"):
        r = self.h.herken({**item(titel, sub), "zender": zender})
        return (r["sport"], r["sub_sport"]) if r else None

    def test_buitenlands_voetbal(self):
        self.assertEqual(self.sport("Serie A", "AS Roma - Juventus"), ("voetbal", None))
        self.assertEqual(self.sport("Spanish Primera Division Soccer", "FC Barcelona - Real Sociedad"), ("voetbal", None))
        self.assertEqual(self.sport("Bundesliga", "FC Union Berlin - TSG Hoffenheim", "Viaplay TV"), ("voetbal", None))
        self.assertEqual(self.sport("EFL Championship", "Birmingham City - West Ham United", "Viaplay TV"), ("voetbal", None))

    def test_geen_praat_of_vrouwen(self):
        self.assertIsNone(self.sport("Serie A Matchday"))
        self.assertIsNone(self.sport("ESPN Live", "Feyenoord - FC Twente Voorbeschouwing", "ESPN"))
        self.assertIsNone(self.sport("VriendenLoterij Eretribune", "Episode 42", "ESPN"))
        self.assertIsNone(self.sport("Women's Super League", "Brighton & Hove Albion - Chelsea"))
        self.assertIsNone(self.sport("Eredivisie Vrouwen Soccer", "Ajax - FC Utrecht", "ESPN"))

    def test_nieuwe_sporten(self):
        self.assertEqual(self.sport("FIS Alpine Ski World Cup", "Val Gardena: Afdaling: Mannen", "Eurosport 1"), ("wintersport", None))
        self.assertEqual(self.sport("FIL World Cup Luge", "Yanqing: Mixed: Dubbels", "Eurosport 2"), ("wintersport", None))
        self.assertEqual(self.sport("2026 EHF European Women's Handball Championship", "Finale: France - Germany", "Ziggo Sport 4"), ("handbal", None))
        self.assertEqual(self.sport("WTGL Golf", "Halve Finale 1: New York Golf Club - Atlanta Drive", "Ziggo Sport 6"), ("golf", None))
        self.assertEqual(self.sport("Enfusion", "Enfusion #166", "Viaplay TV"), ("vechtsport", None))

    def test_vangnet(self):
        self.assertEqual(self.sport("Shooting", "Malta - Final", "Eurosport 1"), ("overig", None))
        # Alleen op sportzenders, en nooit wat een sport zelf uitsluit
        self.assertIsNone(self.sport("3FM Serious Request Live", "Episode 35", "NPO 3"))
        self.assertIsNone(self.sport("World Snooker Tour", "Scottish Open: Finale", "Eurosport 1"))
        self.assertIsNone(self.sport("Darts Helden", "Michael van Gerwen", "Ziggo Sport"))

    def test_biatlon_lege_ploegen_en_oude_super_bowl(self):
        # 30-12: tvgids.nl schrijft biatlon zonder h en zet 'vs' neer zolang de ploegen ontbreken
        self.assertEqual(self.sport("Biatlon: Wereldbeker Pokljuka (v) · Sprint", "", "Eurosport 2"), ("wintersport", None))
        self.assertIsNone(self.sport("NCAA College Basketball · CBB: vs ", "", "ESPN 3"))
        self.assertIsNone(self.sport("Super Bowl LVIII", "", "ESPN 4"))
        self.assertEqual(self.sport("Super Bowl LXI", "", "ESPN 4"), ("overig", None))

    def test_tvgids_nederlands_en_samenvatting(self):
        self.assertEqual(self.sport("Alpineskiën", "Wereldbeker Alta Badia", "Eurosport 1"), ("wintersport", None))
        self.assertIsNone(self.sport("Sunday NFL Countdown", "Episode 20", "ESPN 4"))
        r = self.h.herken({**item("VriendenLoterij Eredivisie Hoogtepunten", "Excelsior - AZ", live=False), "zender": "ESPN 2"})
        self.assertIsNone(r["soort"])
        r = self.h.herken({**item("VriendenLoterij Eredivisie Hoogtepunten", "Go Ahead Eagles - Ajax", live=False), "zender": "ESPN 2"})
        self.assertEqual(r["soort"], "samenvatting")
