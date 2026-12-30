"""Officiële bronnen die bevestigen of tegenspreken, en wat er blijft staan als een bron uitvalt (22-12)."""
import datetime as dt
import unittest
from zoneinfo import ZoneInfo

from run import laad
from sources import competities, viaplay, ziggosport
from tests.test_samenvoeg import k
from verwerk import bewaar, controle
from verwerk.herken import Herkenner
from verwerk.samenvoeg import samenvoegen
from verwerk.teams import andere_ploeg, zelfde, zelfde_wedstrijd

TZ = ZoneInfo("Europe/Amsterdam")
UTC = dt.timezone.utc


def vb(bron, zender, uur, minuut, thuis, uit):
    x = k(bron, zender, uur, minuut, sport="voetbal", titel="Premier League", sub=f"{thuis} - {uit}",
          teams=(thuis.lower(), uit.lower()))
    return {**x, "ploegen": [thuis, uit]}


def product(pad, titel, comp, start="2026-12-26T14:50:00.000Z", flags=("liveStream",)):
    return {"publicPath": pad, "epg": {"start": start, "end": None},
            "system": {"guid": pad, "flags": list(flags)},
            "content": {"title": titel, "format": {"title": comp}}}


class Herhaling(unittest.TestCase):
    def test_premier_league_alleen_in_de_gids_is_een_herhaling(self):
        echt, herhaling = vb("ziggogo", "Viaplay TV", 20, 25, "Ipswich", "Coventry"), vb("ziggogo", "Viaplay TV", 18, 25, "Everton", "Aston Villa")
        uitz, _ = samenvoegen([herhaling, echt], TZ)
        self.assertEqual(len(uitz), 2)
        for u in uitz:
            if "Ipswich" in u["ploegen"]:
                u["bronnen"].append("premierleague")
        self.assertEqual([u["ploegen"][0] for u in controle.zonder_herhaling(uitz)], ["Ipswich"])


class Teams(unittest.TestCase):
    def test_korte_en_lange_namen(self):
        self.assertTrue(zelfde("Man City", "Manchester City"))
        self.assertTrue(zelfde("Hull", "Hull City"))
        self.assertFalse(zelfde("Man United", "Manchester City"))

    def test_volgorde_mag_omgekeerd(self):
        self.assertTrue(zelfde_wedstrijd(["New York Rangers", "New Jersey Devils"],
                                         ["New Jersey Devils", "New York Rangers"]))
        self.assertFalse(zelfde_wedstrijd(["Finale"], ["Finale"]))


    def test_andere_ploeg_is_tegenspraak_maar_een_afkorting_niet(self):
        self.assertEqual(andere_ploeg(["Jacksonville State", "Louisiana"], ["Jacksonville State", "Louisville"]), "Louisville")
        self.assertIsNone(andere_ploeg(["Air Force", "Texas-San Antonio"], ["Air Force", "UTSA"]))
        self.assertIsNone(andere_ploeg(["Internazionale", "Lazio"], ["Inter", "Lazio"]))


class Viaplay(unittest.TestCase):
    def test_alleen_live_mannenwedstrijden(self):
        data = {"x": [product("voetbal/premier-league/a", "Fulham - Brighton", "Premier League"),
                      product("handball/bundesliga/b", "Gummersbach - Füchse Berlin", "Bundesliga"),
                      product("voetbal/womens-super-league/c", "Arsenal - Chelsea", "WSL"),
                      product("voetbal/premier-league/d", "Premier League Samenvattingen", "Premier League"),
                      product("snooker/snooker/e", "Championship League Snooker", "Snooker")]}
        self.assertEqual([(i["sport"], i["sub"]) for i in viaplay.parse_live(data)],
                         [("voetbal", "Fulham - Brighton"), ("handbal", "Gummersbach - Füchse Berlin")])

    def test_handbal_bundesliga_wordt_geen_voetbal(self):
        item = viaplay.parse_live({"x": product("handball/bundesliga/b", "Gummersbach - Füchse Berlin", "Bundesliga")})[0]
        self.assertEqual(Herkenner(laad("filters.json")).herken(item)["sport"], "handbal")

    def test_meer_wedstrijden_tegelijk_op_de_stream(self):
        u, _ = samenvoegen([vb("viaplay", "Viaplay", 14, 50, "Fulham", "Brighton"),
                            vb("viaplay", "Viaplay", 14, 50, "Ipswich", "Brentford")], TZ)
        self.assertEqual(len(u), 2)

    def test_stream_en_tv_zender_worden_een_regel_en_lossen_twijfel_op(self):
        # 26-12: tvgids.nl zette Tottenham-Bournemouth een uur te vroeg; Viaplay zelf besliste.
        u, _ = samenvoegen([vb("ziggogo", "Viaplay TV+", 14, 55, "Tottenham Hotspur", "Bournemouth"),
                            vb("tvgids", "Viaplay TV+", 13, 55, "Tottenham Hotspur", "Bournemouth"),
                            vb("viaplay", "Viaplay", 14, 50, "Tottenham", "Bournemouth")], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual((u[0]["status"], u[0]["zenders"]), ("bevestigd", ["Viaplay TV+", "Viaplay"]))


class NosEnEurosport(unittest.TestCase):
    def koers(self, bron, zender, minuut, comp, titel):
        x = k(bron, zender, 12, minuut, sport="wielrennen", titel=comp, sub=titel)
        return {**x, "ploegen": []}

    def test_zelfde_koers_is_een_regel(self):
        u, _ = samenvoegen([self.koers("ziggogo", "Eurosport 1", 30, "UCI Cyclo-cross World Cup", "Gavere - Vrouwen"),
                            self.koers("nos", "NOS Live", 40, "Wereldbeker Gavere (v)", "")], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual((u[0]["zenders"], u[0]["status"]), (["Eurosport 1", "NOS Live"], "bevestigd"))

    def test_tegenspraak_wordt_getoond(self):
        u, _ = samenvoegen([self.koers("ziggogo", "Eurosport 1", 30, "UCI Cyclo-cross World Cup", "Namen: Mannen"),
                            self.koers("nos", "NOS Live", 40, "Wereldbeker Namen (v)", "")], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual((u[0]["status"], u[0]["afwijking"]),
                         ("onzeker", "NOS zegt vrouwen, Eurosport 1 zegt mannen"))

    def test_andere_plaats_blijft_apart(self):
        u, _ = samenvoegen([self.koers("ziggogo", "Eurosport 1", 30, "UCI Cyclo-cross World Cup", "Gavere - Vrouwen"),
                            self.koers("nos", "NOS Live", 40, "Wereldbeker Zonhoven (v)", "")], TZ)
        self.assertEqual(len(u), 2)


class Controle(unittest.TestCase):
    def een(self, zender="Viaplay TV", uur=14, minuut=55):
        return samenvoegen([vb("ziggogo", zender, uur, minuut, "Hull City", "Liverpool")], TZ)[0]

    def test_ziggosport_bevestigt_of_spreekt_tegen(self):
        gids = ziggosport.parse([{"channel": "Ziggo Sport Kanaal 14", "programming": [
            {"title": "Hull City - Liverpool", "live": True,
             "timeStart": int(dt.datetime(2026, 12, 12, 16, tzinfo=UTC).timestamp()),
             "timeEnd": int(dt.datetime(2026, 12, 12, 18, tzinfo=UTC).timestamp())}]}])
        goed = self.een("Ziggo Sport", 16, 0)
        self.assertEqual(controle.ziggosport(goed, gids, TZ), [])
        self.assertEqual((goed[0]["status"], goed[0]["bronnen"]), ("bevestigd", ["ziggogo", "ziggosport"]))
        fout = self.een("Ziggo Sport", 15, 0)
        controle.ziggosport(fout, gids, TZ)
        self.assertEqual((fout[0]["status"], fout[0]["afwijking"]), ("onzeker", "ziggosport.nl: 17:00"))

    def test_aftrap(self):
        w = {"sport": "voetbal", "competitie": "Premier League", "thuis": "Hull City", "uit": "Liverpool",
             "start": dt.datetime(2026, 12, 12, 15, tzinfo=UTC)}
        u = self.een()
        self.assertEqual(controle.aftrap(u, [w], "premierleague", TZ), [])
        self.assertEqual((u[0]["aftrap"], u[0]["status"]), (w["start"], "bevestigd"))
        u = self.een()
        controle.aftrap(u, [{**w, "start": w["start"] + dt.timedelta(hours=3)}], "premierleague", TZ)
        self.assertEqual(u[0]["afwijking"], "aanvang volgens het speelschema: 19:00")
        ander = {**w, "thuis": "Fulham"}
        self.assertEqual(controle.aftrap(self.een(), [ander], "premierleague", TZ), [ander])

    def test_pl_zonder_aftraptijd_telt_niet(self):
        w = {"kickoff": {"completeness": 2, "millis": 1.8e12},
             "teams": [{"team": {"name": "A"}}, {"team": {"name": "B"}}]}
        self.assertEqual(competities.parse_pl({"content": [w]}), [])


class Bewaren(unittest.TestCase):
    NU = dt.datetime(2026, 12, 22, 12, tzinfo=TZ)

    def item(self, **anders):
        return {"id": "a", "sport": "darts", "sub": None, "soort": "live", "titel": "Dag 12", "tijd_volgt": False,
                "start": "2026-12-22T20:00+01:00", "eind": "2026-12-23T00:30+01:00", "zenders": ["Viaplay TV"],
                "bronnen": ["ziggogo"], "status": "bevestigd", "afwijking": None, **anders}

    def bewaar(self, nieuw, vorig, uit):
        return bewaar.uitzendingen(nieuw, vorig, uit, {"ziggogo": "2026-12-22T11:00+01:00"}, self.NU)

    def test_uitval_houdt_de_laatste_goede_stand(self):
        u = self.bewaar([], [self.item()], {"ziggogo": None})
        self.assertEqual((len(u), u[0]["bewaard"]), (1, "2026-12-22T11:00+01:00"))

    def test_bron_die_werkt_mag_iets_laten_vallen(self):
        self.assertEqual(self.bewaar([], [self.item()], {"tvgids": None}), [])

    def test_voorbij_komt_niet_terug(self):
        oud = self.item(start="2026-12-22T08:00+01:00", eind="2026-12-22T09:00+01:00")
        self.assertEqual(self.bewaar([], [oud], {"ziggogo": None}), [])

    def test_alleen_de_mislukte_dagen(self):
        self.assertEqual(self.bewaar([], [self.item()], {"ziggogo": {"2026-12-24"}}), [])
        self.assertEqual(len(self.bewaar([], [self.item()], {"ziggogo": {"2026-12-22"}})), 1)

    def test_partijen_blijven_als_viaplay_uitvalt(self):
        oud = self.item(bronnen=["ziggogo", "viaplay"], partijen=["A – B"])
        u = self.bewaar([self.item()], [oud], {"viaplay": None})
        self.assertEqual((len(u), u[0]["partijen"]), (1, ["A – B"]))

    def test_tegelijk_op_viaplay_blijft_apart(self):
        a = self.item(sport="voetbal", titel="Fulham - Brighton", zenders=["Viaplay"], bronnen=["viaplay"])
        b = {**a, "titel": "Ipswich - Brentford"}
        self.assertEqual(len(self.bewaar([], [a, b], {"viaplay": None})), 2)

    def test_oude_stand_gaat_voor_op_alleen_tvgids(self):
        herhaling = self.item(titel="Inter - Lazio", start="2026-12-22T22:30+01:00", bronnen=["tvgids"], status="onzeker")
        u = self.bewaar([herhaling], [self.item()], {"ziggogo": None})
        self.assertEqual([i["titel"] for i in u], ["Dag 12"])

    def test_dagen_uit_foutregels(self):
        d = bewaar.dagen_uit(["https://x/segments/20261224060000: URLError", "https://tvgids.nl/gids/25-12-2026/npo1: x",
                              "https://content.viaplay.com/pcdash-nl/sport?date=2026-12-26: x",
                              "https://tvgids.nl/gids/npo1: x"], dt.date(2026, 12, 22))
        self.assertEqual(d, {"2026-12-22", "2026-12-24", "2026-12-25", "2026-12-26"})


if __name__ == "__main__":
    unittest.main()
