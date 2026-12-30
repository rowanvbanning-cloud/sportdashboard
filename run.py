"""Dagelijkse run: bronnen ophalen, herkennen, samenvoegen, controleren en wegschrijven.

python3 run.py            altijd draaien
python3 run.py --gepland  alleen als de laatste gelukte run langer dan RUST geleden is
"""
import argparse
import datetime as dt
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

from sources import (competities, f1, nos, padel, tvgids, uefa, umb, viaplay, wnt, wta, ziggogo,
                     ziggosport)
from verwerk import bewaar, controle, controleer, herken, samenvoeg, toernooien

TZ = ZoneInfo("Europe/Amsterdam")
MAP = Path(__file__).resolve().parent
SCHEMA = MAP / "data" / "schedule.json"
RAPPORT = MAP / "data" / "rapport.json"
DAGEN = 14  # Ziggo GO levert 14 dagen vooruit (getest 19-12); alleen tvgids.nl stopt na GIDS_DAGEN
GIDS_DAGEN = 8
# GitHub plant elk half uur een run, maar laat er veel vallen en start ze soms vlak na
# elkaar. Een run die binnen RUST na een gelukte run start, slaat zichzelf over.
RUST = dt.timedelta(minutes=50)
GIDSEN = ("ziggogo", "tvgids", "nos")
# Bronnen die gewoon leeg kunnen zijn: UEFA tussen twee speelrondes, Viaplay buiten het
# darts-seizoen, Premier Padel in een week zonder toernooi. Een kapotte bron valt al uit
# met een fout (ok: false); 0 items is hier dus geen alarm.
MAG_LEEG = {"uefa", "viaplay", "padel-schema", "premierleague", "eredivisie", "nhl"}
ONBEKEND_DAGEN = 8  # zo ver vooruit tonen we een Premier League-duel waarvan geen bron de zender noemt


def laad(naam):
    return json.loads((MAP / "config" / naam).read_text(encoding="utf-8"))


def iso(t):
    return t.astimezone(TZ).isoformat(timespec="minutes")


class Rapport:
    def __init__(self):
        self.bronnen, self.meldingen = {}, []
        self.uit = {}  # {bron: None (helemaal) of de dagen die ontbreken}

    def bron(self, naam, fn, *args):
        try:
            uitkomst = fn(*args)
        except Exception as e:  # één bron mag de run niet stoppen
            self.bronnen[naam] = {"ok": False, "fout": f"{type(e).__name__}: {e}"[:300]}
            self.uit[naam] = None
            return None
        aantal = len(uitkomst[0] if isinstance(uitkomst, tuple) else uitkomst)
        self.bronnen[naam] = {"ok": True, "items": aantal}
        if not aantal and naam not in MAG_LEEG:
            self.meldingen.append(f"{naam}: leverde 0 items (opmaak van de site veranderd?)")
            self.uit[naam] = None
        return uitkomst

    def deels(self, naam, fouten, vandaag):
        """Een deel van de dagen lukte niet: alleen die dagen blijven op de vorige stand."""
        self.meldingen += [f"{naam}: {m}" for m in fouten]
        if fouten and naam not in self.uit:
            self.uit[naam] = bewaar.dagen_uit(fouten, vandaag)


def vorige_stand():
    try:
        return json.loads(SCHEMA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def recent_gedaan(nu):
    try:
        vorig = json.loads(SCHEMA.read_text(encoding="utf-8"))
        return not vorig.get("update_mislukt") and \
            nu - dt.datetime.fromisoformat(vorig["bijgewerkt"]) < RUST
    except (OSError, ValueError, KeyError, TypeError):
        return False


def naar_json(u, zcfg):
    diensten = zcfg["diensten"]
    if u["start"]:
        start, tijd_volgt = iso(u["start"]), False
    else:
        start = dt.datetime.combine(u["datum"], dt.time(0), TZ).isoformat(timespec="minutes")
        tijd_volgt = True
    sleutel = f"{u['sport']}|{start}|{u['competitie']}|{u['titel']}|{(u['zenders'] or [''])[0]}"
    return {
        "id": hashlib.sha1(sleutel.encode()).hexdigest()[:10],
        "sport": u["sport"], "sub": u["sub"],
        "competitie": u["competitie"], "titel": u["titel"],
        "start": start, "eind": iso(u["eind"]) if u["eind"] else None, "tijd_volgt": tijd_volgt,
        "zenders": u["zenders"], "soort": u["soort"],
        # Een open zender van een betaalde dienst (Viaplay TV) is per zender gratis.
        "gratis": any(zcfg["zenders"][z].get("gratis", diensten[zcfg["zenders"][z]["dienst"]]["gratis"])
                      for z in u["zenders"] if z in zcfg["zenders"]),
        "status": u["status"], "afwijking": u["afwijking"], "bronnen": u["bronnen"],
        **({"vanaf": {z: f"{t.astimezone(TZ):%H:%M}" for z, t in u["vanaf"].items()}}
           if u.get("vanaf") else {}),
        **({"aftrap": iso(u["aftrap"])} if u.get("aftrap") else {}),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--gepland", action="store_true")
    args = ap.parse_args(argv)

    nu = dt.datetime.now(TZ)
    vandaag = nu.date()
    if args.gepland and recent_gedaan(nu):
        print(f"Overgeslagen: minder dan {RUST.seconds // 60} minuten geleden bijgewerkt ({nu:%H:%M} NL-tijd)")
        return 0

    zcfg, fcfg = laad("zenders.json"), laad("filters.json")
    datums = [vandaag + dt.timedelta(days=i) for i in range(DAGEN)]
    laatste = datums[-1]
    ziggo_ids = {i: naam for naam, z in zcfg["zenders"].items() for i in z.get("ziggogo", [])}
    tvgids_ids = {z["tvgids"]: naam for naam, z in zcfg["zenders"].items() if "tvgids" in z}

    r = Rapport()
    jaren = sorted({vandaag.year, (vandaag + toernooien.HORIZON).year})
    # Elke bron is een andere site: tegelijk ophalen, per site blijft het één verzoek tegelijk.
    with ThreadPoolExecutor() as pool:
        haal = {naam: pool.submit(r.bron, naam, fn, *a) for naam, fn, *a in (
            ("ziggogo", ziggogo.haal, datums, ziggo_ids),
            ("tvgids", tvgids.haal, datums[:GIDS_DAGEN], tvgids_ids, TZ),
            ("nos", nos.haal),
            ("viaplay", viaplay.haal, datums),
            ("ziggosport", ziggosport.haal, datums),
            ("premierleague", competities.premier_league),
            ("eredivisie", competities.eredivisie, vandaag),
            ("nhl", competities.nhl, vandaag),
            ("uefa", uefa.champions_league, vandaag, laatste),
            ("padel-kalender", padel.toernooien, jaren),
            ("wta", wta.wta, vandaag, vandaag + toernooien.HORIZON),
            ("umb", umb.umb),
            ("wnt", wnt.wnt),
            ("f1", f1.f1))}
    uitkomst = {naam: f.result() for naam, f in haal.items()}
    padel_kal = uitkomst["padel-kalender"] or []
    ruw = []
    for naam in ("ziggogo", "tvgids"):
        if uitkomst[naam]:
            ruw += uitkomst[naam][0]
            r.deels(naam, uitkomst[naam][1], vandaag)
    ruw += uitkomst["nos"] or []
    ruw += r.bron("padel-schema", padel.uitzendingen, padel_kal, vandaag, laatste) or []
    stream, darts, fouten = uitkomst["viaplay"] or ([], [], [])
    r.deels("viaplay", fouten, vandaag)
    ruw += stream
    zs = uitkomst["ziggosport"]
    if zs:
        r.deels("ziggosport", zs[1], vandaag)
    schemas = {b: uitkomst[b] or [] for b in ("premierleague", "eredivisie", "nhl")}
    cl = uitkomst["uefa"] or []
    kalender = padel_kal + [t for b in ("wta", "umb", "wnt", "f1") for t in uitkomst[b] or []]

    vorig = vorige_stand()
    laatst_goed = {**{b: vorig.get("bijgewerkt") for b in r.uit}, **vorig.get("laatst_goed", {}),
                   **{b: iso(nu) for b in r.bronnen if b not in r.uit}}
    kalender += bewaar.kalender(vorig.get("toernooien", []), r.uit)

    if not any(r.bronnen[b]["ok"] for b in GIDSEN):
        # Alles uitgevallen: de data van gisteren blijft staan, met een melding.
        vorig = vorig or {"bijgewerkt": None, "uitzendingen": [], "toernooien": []}
        vorig["update_mislukt"] = True
        vorig["laatste_poging"] = iso(nu)
        SCHEMA.write_text(json.dumps(vorig, ensure_ascii=False, indent=1), encoding="utf-8")
        schrijf_rapport(nu, r, {}, [])
        print("Update mislukt: geen enkele gids bereikbaar.")
        return 1

    hk = herken.Herkenner(fcfg, [w for w in cl if w["knockout"]])
    kandidaten = [k for k in (hk.herken(x) for x in ruw) if k]
    uitz, conflicten = samenvoeg.samenvoegen(kandidaten, TZ)
    if zs:
        r.meldingen += controle.ziggosport(uitz, zs[0], TZ)
    for bron, wedstrijden in schemas.items():
        over = controle.aftrap(uitz, wedstrijden, bron, TZ)
        if bron == "premierleague" and wedstrijden and "viaplay" not in r.uit:
            uitz = controle.zonder_herhaling(uitz)
            grens = nu + dt.timedelta(days=ONBEKEND_DAGEN)
            uitz += [controle.zonder_zender(w, bron) for w in over if nu <= w["start"] < grens]

    einde = dt.datetime.combine(laatste + dt.timedelta(days=1), dt.time(0), TZ)

    def tonen(u):
        if not u["start"]:
            return vandaag <= u["datum"] <= laatste
        # Wat nog bezig is blijft staan, ook als het gisteravond begon (darts tot 00:30).
        eind = u["eind"] or u["start"] + dt.timedelta(hours=3)
        return eind > nu and u["start"] < einde

    items = [naar_json(u, zcfg) for u in uitz if tonen(u)]
    viaplay.koppel(items, darts)
    for d in viaplay.ontbrekend(items, darts):
        u = {"sport": "darts", "sub": None, "competitie": "WK darts" if "wk" in d["naam"].lower() else d["naam"],
             "titel": "", "start": d["start"], "eind": d["eind"], "datum": None, "zenders": ["Viaplay"],
             "soort": "live", "status": "bevestigd", "afwijking": None, "bronnen": ["viaplay"]}
        if tonen(u):
            items.append({**naar_json(u, zcfg), **({"partijen": d["partijen"]} if d["partijen"] else {})})
    items = bewaar.uitzendingen(items, vorig.get("uitzendingen", []), r.uit, laatst_goed, nu)
    goed, ongeldig = controleer.splits(items, fcfg["sporten"], zcfg["zenders"])
    if r.bronnen["viaplay"]["ok"] and not darts and any(i["sport"] == "darts" for i in goed):
        # Viaplay mag leeg zijn buiten het seizoen, maar niet als de gids darts toont.
        r.meldingen.append("viaplay: 0 sessies terwijl de gids darts toont (geblokkeerd of opmaak veranderd?)")
    lijst = toernooien.bouw(kalender, goed, vandaag, laatste)

    SCHEMA.write_text(json.dumps({
        "bijgewerkt": iso(nu),
        "update_mislukt": False,
        "bronnen_uitgevallen": [b for b, dagen in r.uit.items() if dagen is None],
        "laatst_goed": laatst_goed,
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
