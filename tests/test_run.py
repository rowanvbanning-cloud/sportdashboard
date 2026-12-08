"""De run zelf: het ochtendvenster en wat er gebeurt als alle bronnen uitvallen."""
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import run

UTC = dt.timezone.utc


class Run(unittest.TestCase):
    def test_ochtendvenster_zomer_en_winter(self):
        self.assertTrue(run.ochtend(dt.datetime(2026, 7, 1, 5, 2, tzinfo=UTC)))    # 07:02 zomertijd
        self.assertFalse(run.ochtend(dt.datetime(2026, 7, 1, 7, 2, tzinfo=UTC)))   # 09:02
        self.assertFalse(run.ochtend(dt.datetime(2026, 12, 8, 5, 2, tzinfo=UTC)))  # 06:02 wintertijd
        self.assertTrue(run.ochtend(dt.datetime(2026, 12, 8, 6, 2, tzinfo=UTC)))   # 07:02
        self.assertTrue(run.ochtend(dt.datetime(2026, 3, 29, 5, 2, tzinfo=UTC)))   # dag van de omschakeling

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
                    mock.patch.object(run.f1, "f1", fout):
                self.assertEqual(run.main([]), 1)
            nieuw = json.loads(schema.read_text())
            self.assertTrue(nieuw["update_mislukt"])
            self.assertEqual(nieuw["uitzendingen"], [{"id": "x"}])
            self.assertFalse(json.loads(rapport.read_text())["bronnen"]["ziggogo"]["ok"])


if __name__ == "__main__":
    unittest.main()
