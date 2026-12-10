"""De run zelf: één keer per dag bijwerken en wat er gebeurt als alle bronnen uitvallen."""
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import run

UTC = dt.timezone.utc


class Run(unittest.TestCase):
    def test_dagelijks_slaat_over_als_vandaag_al_gedaan(self):
        with tempfile.TemporaryDirectory() as map_:
            schema = Path(map_) / "schedule.json"
            vandaag = dt.datetime.now(run.TZ).date().isoformat()
            schema.write_text(json.dumps({"bijgewerkt": f"{vandaag}T07:02+01:00", "update_mislukt": False}))
            haal = mock.Mock(side_effect=AssertionError("mag niet ophalen"))
            with mock.patch.object(run, "SCHEMA", schema), mock.patch.object(run.ziggogo, "haal", haal):
                self.assertEqual(run.main(["--dagelijks"]), 0)
            haal.assert_not_called()

    def test_dagelijks_draait_ook_laat_op_de_dag(self):
        # GitHub startte geplande runs in december 2026 pas tussen 18:38 en 23:18 UTC.
        with tempfile.TemporaryDirectory() as map_:
            schema = Path(map_) / "schedule.json"
            schema.write_text(json.dumps({"bijgewerkt": "2026-12-08T17:01+01:00", "update_mislukt": False}))
            with mock.patch.object(run, "SCHEMA", schema):
                self.assertFalse(run.al_gedaan(dt.date(2026, 12, 11)))
                self.assertTrue(run.al_gedaan(dt.date(2026, 12, 8)))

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
                    mock.patch.object(run.f1, "f1", fout), mock.patch.object(run.viaplay, "darts", fout):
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
