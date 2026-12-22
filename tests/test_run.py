"""De run zelf: niet te vaak bijwerken en wat er gebeurt als alle bronnen uitvallen."""
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import run

UTC = dt.timezone.utc


class Run(unittest.TestCase):
    def test_open_zender_van_betaalde_dienst_is_gratis(self):
        zcfg = run.laad("zenders.json")
        start = dt.datetime(2026, 12, 15, 19, tzinfo=UTC)
        u = {"sport": "darts", "sub": None, "competitie": "PDC", "titel": "Dag 5", "start": start,
             "eind": None, "datum": None, "soort": "live", "status": "bevestigd", "afwijking": None,
             "bronnen": ["ziggogo"]}
        self.assertTrue(run.naar_json({**u, "zenders": ["Viaplay TV", "Viaplay TV+"]}, zcfg)["gratis"])
        self.assertFalse(run.naar_json({**u, "zenders": ["Viaplay TV+"]}, zcfg)["gratis"])

    def test_gepland_slaat_over_vlak_na_een_run(self):
        with tempfile.TemporaryDirectory() as map_:
            schema = Path(map_) / "schedule.json"
            kort = (dt.datetime.now(run.TZ) - dt.timedelta(minutes=30)).isoformat(timespec="minutes")
            schema.write_text(json.dumps({"bijgewerkt": kort, "update_mislukt": False}))
            haal = mock.Mock(side_effect=AssertionError("mag niet ophalen"))
            with mock.patch.object(run, "SCHEMA", schema), mock.patch.object(run.ziggogo, "haal", haal):
                self.assertEqual(run.main(["--gepland"]), 0)
            haal.assert_not_called()

    def test_gepland_draait_na_de_rust(self):
        # GitHub startte geplande runs in december 2026 uren te laat en vlak na elkaar.
        nu = dt.datetime(2026, 12, 11, 22, 0, tzinfo=run.TZ)
        with tempfile.TemporaryDirectory() as map_:
            schema = Path(map_) / "schedule.json"
            schema.write_text(json.dumps({"bijgewerkt": "2026-12-11T19:30+01:00", "update_mislukt": False}))
            with mock.patch.object(run, "SCHEMA", schema):
                self.assertFalse(run.recent_gedaan(nu))
                self.assertTrue(run.recent_gedaan(nu - dt.timedelta(minutes=110)))
            schema.write_text(json.dumps({"bijgewerkt": "2026-12-11T21:30+01:00", "update_mislukt": True}))
            with mock.patch.object(run, "SCHEMA", schema):
                self.assertFalse(run.recent_gedaan(nu))

    def test_alles_uitgevallen_houdt_oude_data(self):
        with tempfile.TemporaryDirectory() as map_:
            schema, rapport = Path(map_) / "schedule.json", Path(map_) / "rapport.json"
            oud = {"bijgewerkt": "2026-12-07T07:02+01:00", "update_mislukt": False,
                   "uitzendingen": [{"id": "x"}], "toernooien": []}
            schema.write_text(json.dumps(oud))
            fout = mock.Mock(side_effect=OSError("geen netwerk"))
            with mock.patch.multiple(run, SCHEMA=schema, RAPPORT=rapport), \
                    mock.patch.object(run.ziggogo, "haal", fout), mock.patch.object(run.tvgids, "haal", fout), \
                    mock.patch.object(run.nos, "haal", fout), mock.patch.object(run.padel, "toernooien", fout), \
                    mock.patch.object(run.uefa, "champions_league", fout), mock.patch.object(run.wta, "wta", fout), \
                    mock.patch.object(run.umb, "umb", fout), mock.patch.object(run.wnt, "wnt", fout), \
                    mock.patch.object(run.f1, "f1", fout), mock.patch.object(run.viaplay, "haal", fout), \
                    mock.patch.object(run.ziggosport, "haal", fout), \
                    mock.patch.multiple(run.competities, premier_league=fout, nhl=fout, eredivisie=fout):
                self.assertEqual(run.main([]), 1)
            nieuw = json.loads(schema.read_text())
            self.assertTrue(nieuw["update_mislukt"])
            self.assertEqual(nieuw["uitzendingen"], [{"id": "x"}])
            self.assertFalse(json.loads(rapport.read_text())["bronnen"]["ziggogo"]["ok"])


class Meldingen(unittest.TestCase):
    def test_lege_seizoensbron_geeft_geen_melding(self):
        r = run.Rapport()
        r.bron("uefa", lambda: [])
        r.bron("wta", lambda: [])
        self.assertEqual(r.bronnen["uefa"], {"ok": True, "items": 0})
        self.assertEqual(r.meldingen, ["wta: leverde 0 items (opmaak van de site veranderd?)"])


if __name__ == "__main__":
    unittest.main()
