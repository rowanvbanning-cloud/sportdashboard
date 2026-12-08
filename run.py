"""Dagelijkse run: bronnen ophalen, herkennen, samenvoegen, controleren en wegschrijven.

python3 run.py            altijd draaien
python3 run.py --ochtend  alleen tussen 07:00 en 09:00 NL-tijd en als vandaag nog niet gelukt
"""
import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from sources import f1, nos, padel, tvgids, uefa, umb, wnt, wta, ziggogo
from verwerk import controleer, herken, samenvoeg, toernooien

TZ = ZoneInfo("Europe/Amsterdam")
MAP = Path(__file__).resolve().parent
SCHEMA = MAP / "data" / "schedule.json"
RAPPORT = MAP / "data" / "rapport.json"
DAGEN = 8  # vandaag + 7
GIDSEN = ("ziggogo", "tvgids", "nos")


def laad(naam):
    return json.loads((MAP / "config" / naam).read_text(encoding="utf-8"))


def iso(t):
    return t.astimezone(TZ).isoformat(timespec="minutes")


class Rapport:
    def __init__(self):
        self.bronnen, self.meldingen = {}, []

    def bron(self, naam, fn, *args):
        try:
            uitkomst = fn(*args)
        except Exception as e:  # één bron mag de run niet stoppen
            self.bronnen[naam] = {"ok": False, "fout": f"{type(e).__name__}: {e}"[:300]}
            return None
        aantal = len(uitkomst[0] if isinstance(uitkomst, tuple) else uitkomst)
        self.bronnen[naam] = {"ok": True, "items": aantal}
        if not aantal:
            self.meldingen.append(f"{naam}: leverde 0 items (opmaak van de site veranderd?)")
        return uitkomst


def al_gedaan(vandaag):
    try:
        vorig = json.loads(SCHEMA.read_text(encoding="utf-8"))
        return vorig["bijgewerkt"][:10] == vandaag.isoformat() and not vorig.get("update_mislukt")
    except (OSError, ValueError, KeyError):
        return False


def ochtend(nu):
    """Het venster van de dagelijkse run: 07:00 tot 09:00 NL-tijd, zomer en winter."""
    return 7 <= nu.astimezone(TZ).hour < 9


def naar_json(u, zcfg):
    diensten = zcfg["diensten"]
    if u["start"]:
        start, tijd_volgt = iso(u["start"]), False
    else:
        start = dt.datetime.combine(u["datum"], dt.time(0), TZ).isoformat(timespec="minutes")
        tijd_volgt = True
    sleutel = f"{u['sport']}|{start}|{u['competitie']}|{u['titel']}|{u['zenders'][0]}"
    return {
        "id": hashlib.sha1(sleutel.encode()).hexdigest()[:10],
        "sport": u["sport"], "sub": u["sub"],
        "competitie": u["competitie"], "titel": u["titel"],
        "start": start, "eind": iso(u["eind"]) if u["eind"] else None, "tijd_volgt": tijd_volgt,
        "zenders": u["zenders"], "soort": u["soort"],
        "gratis": any(diensten[zcfg["zenders"][z]["dienst"]]["gratis"] for z in u["zenders"]
                      if z in zcfg["zenders"]),
        "status": u["status"], "afwijking": u["afwijking"], "bronnen": u["bronnen"],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ochtend", action="store_true")
    args = ap.parse_args(argv)

    nu = dt.datetime.now(TZ)
    vandaag = nu.date()
    if args.ochtend and (not ochtend(nu) or al_gedaan(vandaag)):
        print(f"Overgeslagen: {nu:%H:%M} NL-tijd, vandaag al bijgewerkt: {al_gedaan(vandaag)}")
        return 0

    zcfg, fcfg = laad("zenders.json"), laad("filters.json")
    datums = [vandaag + dt.timedelta(days=i) for i in range(DAGEN)]
    laatste = datums[-1]
    ziggo_ids = {i: naam for naam, z in zcfg["zenders"].items() for i in z.get("ziggogo", [])}
    tvgids_ids = {z["tvgids"]: naam for naam, z in zcfg["zenders"].items() if "tvgids" in z}

    r = Rapport()
    ruw = []
    for naam, uitkomst in (("ziggogo", r.bron("ziggogo", ziggogo.haal, datums, ziggo_ids)),
                           ("tvgids", r.bron("tvgids", tvgids.haal, datums, tvgids_ids, TZ))):
        if uitkomst:
            ruw += uitkomst[0]
            r.meldingen += [f"{naam}: {m}" for m in uitkomst[1]]
    ruw += r.bron("nos", nos.haal) or []
    padel_kal = r.bron("padel-kalender", padel.toernooien,
                       sorted({vandaag.year, (vandaag + toernooien.HORIZON).year})) or []
    ruw += r.bron("padel-schema", padel.uitzendingen, padel_kal, vandaag, laatste) or []
    cl = r.bron("uefa", uefa.champions_league, vandaag, laatste) or []
    kalender = list(padel_kal)
    kalender += r.bron("wta", wta.wta, vandaag, vandaag + toernooien.HORIZON) or []
    kalender += r.bron("umb", umb.umb) or []
    kalender += r.bron("wnt", wnt.wnt) or []
    kalender += r.bron("f1", f1.f1) or []

    if not any(r.bronnen[b]["ok"] for b in GIDSEN):
        # Alles uitgevallen: de data van gisteren blijft staan, met een melding.
        try:
            vorig = json.loads(SCHEMA.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            vorig = {"bijgewerkt": None, "uitzendingen": [], "toernooien": []}
        vorig["update_mislukt"] = True
        vorig["laatste_poging"] = iso(nu)
        SCHEMA.write_text(json.dumps(vorig, ensure_ascii=False, indent=1), encoding="utf-8")
        schrijf_rapport(nu, r, {}, [])
        print("Update mislukt: geen enkele gids bereikbaar.")
        return 1

    hk = herken.Herkenner(fcfg, [w for w in cl if w["knockout"]])
    kandidaten = [k for k in (hk.herken(x) for x in ruw) if k]
    uitz, conflicten = samenvoeg.samenvoegen(kandidaten, TZ)

    begin = dt.datetime.combine(vandaag, dt.time(0), TZ)
    einde = dt.datetime.combine(laatste + dt.timedelta(days=1), dt.time(0), TZ)

    def tonen(u):
        if not u["start"]:
            return vandaag <= u["datum"] <= laatste
        eind = u["eind"] or u["start"] + dt.timedelta(hours=3)
        return eind > nu and begin <= u["start"] < einde

    items = [naar_json(u, zcfg) for u in uitz if tonen(u)]
    items.sort(key=lambda i: (i["start"], i["sport"], i["titel"]))
    goed, ongeldig = controleer.splits(items, fcfg["sporten"], zcfg["zenders"])
    lijst = toernooien.bouw(kalender, goed, vandaag, laatste)

    SCHEMA.write_text(json.dumps({
        "bijgewerkt": iso(nu),
        "update_mislukt": False,
        "bronnen_uitgevallen": [b for b, v in r.bronnen.items() if not v["ok"]],
        "uitzendingen": goed,
        "toernooien": lijst,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    tel = {"uitzendingen": len(goed), "onzeker": sum(i["status"] == "onzeker" for i in goed),
           "conflicten": conflicten, "toernooien": len(lijst)}
    schrijf_rapport(nu, r, tel, ongeldig)
    print(json.dumps({"bronnen": r.bronnen, **tel, "ongeldig": len(ongeldig)}, ensure_ascii=False, indent=1))
    return 0


def schrijf_rapport(nu, r, tel, ongeldig):
    RAPPORT.write_text(json.dumps({
        "run": iso(nu), "bronnen": r.bronnen, "meldingen": r.meldingen,
        **tel, "ongeldig": ongeldig,
    }, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
