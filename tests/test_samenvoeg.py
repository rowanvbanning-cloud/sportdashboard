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

    def test_lege_of_nummertitel_krijgt_ronde_uit_tvgids(self):
        # Ziggo GO gaf op 19 en 20-12 bij Viaplay TV+ "" en "17" als titel (14-12 gemeten).
        for zwak in ("", "17"):
            z = k("ziggogo", "Viaplay TV+", 12, 30, sub=zwak)
            t = k("tvgids", "Viaplay TV+", 12, 30, titel="WK darts · Dag 10 - Tweede Ronde", sub="")
            u, _ = samenvoegen([z, t], TZ)
            self.assertEqual(u[0]["titel"], "Dag 10: Tweede Ronde")

    def test_nummertitel_niet_meer_dubbel(self):
        # 21-12 13:30 stond twee keer: Viaplay TV "Dag 11: Tweede Ronde" en Viaplay TV+ "19".
        u, _ = samenvoegen([
            k("ziggogo", "Viaplay TV", 12, 30, sub="Dag 11: Tweede Ronde", duur=240),
            k("ziggogo", "Viaplay TV+", 12, 30, sub="19", duur=240),
            k("tvgids", "Viaplay TV+", 12, 30, titel="WK darts · Dag 11 - Tweede Ronde", sub="", duur=240)], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual(u[0]["zenders"], ["Viaplay TV", "Viaplay TV+"])

    def test_tweede_zender_stapt_later_in(self):
        # Dag 4: Viaplay TV vanaf 20:00, Viaplay TV+ vanaf 23:00, zelfde sessie = één regel.
        u, _ = samenvoegen([k("ziggogo", "Viaplay TV", 19, sub="Dag 4: Eerste Ronde", duur=240),
                            k("ziggogo", "Viaplay TV+", 22, sub="Dag 4: Eerste Ronde", duur=60)], TZ)
        self.assertEqual(len(u), 1)
        self.assertEqual(u[0]["zenders"], ["Viaplay TV", "Viaplay TV+"])
        self.assertEqual(u[0]["vanaf"]["Viaplay TV+"].hour, 22)

    def test_middag_en_avond_zelfde_titel_blijven_los(self):
        u, _ = samenvoegen([k("ziggogo", "Viaplay TV", 12, 30, sub="Dag 5: Eerste Ronde", duur=240),
                            k("ziggogo", "Viaplay TV", 19, sub="Dag 5: Eerste Ronde", duur=240)], TZ)
        self.assertEqual(len(u), 2)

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


class NummerTitel(unittest.TestCase):
    """21-12: na de 8 dagen van tvgids.nl gaf Ziggo GO alleen "34" als titel; dat wordt leeg, de competitie blijft."""
    def test_nummer_zonder_tvgids_wordt_leeg(self):
        import datetime as dt
        from zoneinfo import ZoneInfo
        from verwerk import samenvoeg
        t = dt.datetime(2027, 1, 1, 19, 0, tzinfo=dt.timezone.utc)
        k = {"bron": "ziggogo", "zender": "Viaplay TV+", "start": t, "eind": t + dt.timedelta(hours=4), "titel": "2027 PDC World Darts Championship",
             "sub": "34", "live": True, "eerste": True, "herhaling": False, "sport": "darts", "sub_sport": None, "soort": "live",
             "competitie": "2027 PDC World Darts Championship", "weergave": "34", "teams": []}
        uitz, _ = samenvoeg.samenvoegen([k], ZoneInfo("Europe/Amsterdam"))
        self.assertEqual(uitz[0]["titel"], "")
        self.assertEqual(uitz[0]["competitie"], "2027 PDC World Darts Championship")
