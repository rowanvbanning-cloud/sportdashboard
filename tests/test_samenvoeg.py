"""Verificatieregels uit OPDRACHT.md 4.2."""
import datetime as dt
import unittest
from zoneinfo import ZoneInfo

from verwerk.samenvoeg import aaneen, samenvoegen

TZ = ZoneInfo("Europe/Amsterdam")


def k(bron, zender, uur, minuut=0, sport="darts", titel="PDC WK", sub="Dag 1", soort="live",
      teams=(), duur=120, datum=None):
    start = dt.datetime(2026, 12, 12, uur, minuut, tzinfo=dt.timezone.utc) if uur is not None else None
    return {"bron": bron, "zender": zender, "start": start,
            "eind": start + dt.timedelta(minutes=duur) if start else None,
            "titel": titel, "sub": sub, "live": soort == "live", "eerste": True, "herhaling": False,
            "sport": sport, "sub_sport": None, "soort": soort, "competitie": titel,
            "weergave": sub, "teams": list(teams), "datum": datum}


class Samenvoegen(unittest.TestCase):
    def test_bevestigd_door_beide_gidsen(self):
        u, c = samenvoegen([k("ziggogo", "Viaplay TV", 19), k("tvgids", "Viaplay TV", 19, 10)], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual(u[0]["status"], "bevestigd")
        self.assertEqual(u[0]["bronnen"], ["ziggogo", "tvgids"])

    def test_ziggo_alleen_is_bevestigd(self):
        u, _ = samenvoegen([k("ziggogo", "Viaplay TV", 19)], TZ)
        self.assertEqual(u[0]["status"], "bevestigd")

    def test_afwijkende_tijd_is_onzeker(self):
        u, c = samenvoegen([k("ziggogo", "Viaplay TV", 19), k("tvgids", "Viaplay TV", 19, 45)], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual(c, 1)
        self.assertEqual(u[0]["status"], "onzeker")
        self.assertEqual(u[0]["afwijking"], "tvgids.nl: 20:45")

    def test_alleen_tvgids_is_onzeker(self):
        u, _ = samenvoegen([k("tvgids", "Eurosport 1", 12)], TZ)
        self.assertEqual(u[0]["status"], "onzeker")

    def test_nos_stream_bij_npo_uitzending(self):
        u, _ = samenvoegen([k("tvgids", "NPO 1", 13, 5, sport="schaatsen", titel="Wereldbeker"),
                            k("nos", "NOS Live", 13, 5, sport="schaatsen", titel="Wereldbeker Stavanger")], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual(u[0]["zenders"], ["NPO 1", "NOS Live"])
        self.assertEqual(u[0]["status"], "bevestigd")

    def test_zelfde_wedstrijd_twee_zenders(self):
        teams = ("real betis", "como")
        u, _ = samenvoegen([k("ziggogo", "Ziggo Sport", 20, sport="voetbal", teams=teams),
                            k("ziggogo", "Ziggo Sport 2", 20, sport="voetbal", teams=teams)], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual(u[0]["zenders"], ["Ziggo Sport", "Ziggo Sport 2"])

    def test_verschillende_wedstrijden_zelfde_tijd_blijven_los(self):
        u, _ = samenvoegen([k("ziggogo", "ESPN", 13, sport="voetbal", teams=("ajax", "psv")),
                            k("ziggogo", "ESPN 2", 13, sport="voetbal", teams=("az", "nec"))], TZ)
        self.assertEqual(len(u), 2)

    def test_samenvatting_alleen_eerste(self):
        u, _ = samenvoegen([k("ziggogo", "Ziggo Sport", 6, soort="samenvatting"),
                            k("ziggogo", "Ziggo Sport 2", 12, soort="samenvatting")], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual(u[0]["start"].hour, 6)

    def test_herhaling_niet_tonen(self):
        u, _ = samenvoegen([k("ziggogo", "Viaplay TV", 3, soort=None)], TZ)
        self.assertEqual(u, [])

    def test_padeldagen_zonder_tijd_blijven_los(self):
        dagen = [dt.date(2026, 12, d) for d in (10, 11)]
        u, _ = samenvoegen([k("padel", "YouTube (Premier Padel)", None, sport="padel", datum=d)
                            for d in dagen], TZ)
        self.assertEqual(len(u), 2)

    def test_blokken_aaneen(self):
        stukken = [k("tvgids", "NPO 1", 13, 5, duur=45), k("tvgids", "NPO 1", 13, 50, duur=45)]
        self.assertEqual(len(aaneen(stukken)), 1)


if __name__ == "__main__":
    unittest.main()
