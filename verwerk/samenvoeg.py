"""Samenvoegen en controleren volgens OPDRACHT.md 4.2.

- Ziggo GO is officieel voor lineaire tv. tvgids.nl is de controle:
  zelfde zender + sport binnen 15 min = extra bron; wijkt de tijd af = onzeker.
- Alleen in tvgids.nl = onzeker.
- NOS-sitemap en Premier Padel zijn officieel voor hun eigen streams.
- Dezelfde wedstrijd op meerdere zenders wordt één regel, ook als een tweede zender later
  instapt (darts: Viaplay TV+ vanaf 23:00); die tijd staat dan bij die zender in "vanaf".
- Een lege titel of alleen een nummer uit Ziggo GO wordt aangevuld met de ronde uit
  tvgids.nl ("WK darts · Dag 9 - Eerste Ronde" -> "Dag 9: Eerste Ronde").
"""
import datetime as dt
import re
import unicodedata

from .teams import andere_ploeg, zelfde_wedstrijd

TOL = dt.timedelta(minutes=15)
ZWAK = re.compile(r"^\s*\d*\s*$")  # Ziggo GO geeft soms een lege titel of alleen een nummer ("17")
OMTREK = dt.timedelta(hours=2)
NAAD = dt.timedelta(minutes=10)


def aaneen(items):
    """Ontdubbelt en plakt opeenvolgende stukken van hetzelfde programma aan elkaar
    (tvgids.nl knipt een lange uitzending soms op in blokken van 45 minuten)."""
    uit, gezien = [], set()
    for x in sorted(items, key=lambda i: (i["bron"], i["zender"], i["start"] or dt.datetime.min.replace(tzinfo=dt.timezone.utc))):
        # de stream van Viaplay toont meer wedstrijden tegelijk, een tv-zender maar één
        sleutel = (x["bron"], x["zender"], x["start"], x.get("datum"), x["sub"] if x["bron"] == "viaplay" else "")
        if sleutel in gezien:
            continue
        gezien.add(sleutel)
        vorige = uit[-1] if uit else None
        if (vorige and vorige["bron"] == x["bron"] and vorige["zender"] == x["zender"]
                and vorige["titel"] == x["titel"] and vorige["sub"] == x["sub"]
                and vorige["eind"] and x["start"] and x["start"] - vorige["eind"] <= NAAD):
            vorige["eind"] = max(vorige["eind"], x["eind"] or vorige["eind"])
            vorige["live"] = vorige["live"] or x["live"]
            continue
        uit.append(dict(x))
    return uit


def _nieuw(k, status, bronnen):
    return {"sport": k["sport"], "sub": k["sub_sport"], "competitie": k["competitie"],
            "titel": k["weergave"], "start": k["start"], "eind": k["eind"],
            "datum": k.get("datum"), "zenders": [k["zender"]], "soort": k["soort"],
            "status": status, "afwijking": None, "bronnen": list(bronnen), "teams": k["teams"],
            "ploegen": k.get("ploegen") or list(k["teams"])}


def tvgids_ronde(t):
    """De ronde uit een tvgids-titel: wat na de laatste ' · ' staat, of de weergave."""
    if not ZWAK.match(t.get("weergave") or ""):
        return t["weergave"]
    _, punt, rest = t["titel"].rpartition(" · ")
    return rest.replace(" - ", ": ", 1).strip() if punt else ""


def _past(a, b):
    return a["zender"] == b["zender"] and a["sport"] == b["sport"] \
        and a["start"] and b["start"] and abs(a["start"] - b["start"]) <= TOL


def _kenmerk(*teksten):
    """Woorden die zeggen wélk evenement het is, meestal de plaats: 'Wereldbeker Gavere (v)' -> gavere."""
    s = unicodedata.normalize("NFKD", " ".join(teksten)).encode("ascii", "ignore").decode().lower()
    return {w for w in re.split(r"[^a-z0-9]+", s) if len(w) >= 4} - ALGEMEEN


ALGEMEEN = {"wereldbeker", "world", "schaatsen", "speed", "skating", "cyclo", "cross", "veldrijden",
            "mannen", "vrouwen", "finale", "live", "sport", "sprint", "allround"}


def _geslacht(tekst):
    v = bool(re.search(r"\(v\)|vrouwen", tekst, re.I))
    m = bool(re.search(r"\(m\)|\bmannen", tekst, re.I))
    return "vrouwen" if v and not m else "mannen" if m and not v else None


def _nos_bij(o, uitz):
    """Dezelfde koers bij NOS en op Eurosport: zelfde sport, binnen 15 minuten, zelfde plaats."""
    plaats = _kenmerk(o["titel"], o["sub"])
    raak = [u for u in uitz if u["sport"] == o["sport"] and u["start"] and u["soort"] == "live"
            and abs(u["start"] - o["start"]) <= TOL and "NOS Live" not in u["zenders"]
            and plaats & _kenmerk(u["competitie"], u["titel"])]
    return min(raak, key=lambda u: abs(u["start"] - o["start"]), default=None)


def _viaplay_bij(v, uitz):
    raak = [u for u in uitz if u["sport"] == v["sport"] and u["start"] and u["soort"] == "live"
            and abs(u["start"] - v["start"]) <= OMTREK and zelfde_wedstrijd(u["ploegen"], v["ploegen"])]
    return min(raak, key=lambda u: abs(u["start"] - v["start"]), default=None)


def samenvoegen(kandidaten, tz, npo_zenders=("NPO 1", "NPO 2", "NPO 3")):
    per_bron = {}
    for k in aaneen(kandidaten):
        per_bron.setdefault(k["bron"], []).append(k)
    ziggo, tvg = per_bron.get("ziggogo", []), per_bron.get("tvgids", [])

    # tvgids-items die bij een Ziggo-item horen (wel of niet getoond)
    bij_ziggo = {id(t) for t in tvg for z in ziggo if _past(z, t)}
    gebruikt = set()
    uitz = []
    conflicten = 0

    for z in ziggo:
        if z["soort"] is None:
            continue
        u = _nieuw(z, "bevestigd", ["ziggogo"])
        gelijk = [t for t in tvg if _past(z, t)]
        if gelijk:
            u["bronnen"].append("tvgids")
            gebruikt.update(id(t) for t in gelijk)
            if ZWAK.match(u["titel"] or ""):
                u["titel"] = next((r for r in map(tvgids_ronde, gelijk) if r), u["titel"])
            ander = next((a for a in (andere_ploeg(z.get("ploegen") or [], t.get("ploegen") or []) for t in gelijk) if a), None)
            if ander:  # 23-12: Ziggo GO zei Louisiana, tvgids.nl Louisville
                u["status"], u["afwijking"] = "onzeker", f"tvgids.nl noemt {ander}"
                conflicten += 1
        else:
            anders = [t for t in tvg if id(t) not in bij_ziggo and id(t) not in gebruikt
                      and t["zender"] == z["zender"] and t["sport"] == z["sport"]
                      and abs(t["start"] - z["start"]) <= OMTREK]
            if anders:
                t = min(anders, key=lambda t: abs(t["start"] - z["start"]))
                gebruikt.add(id(t))
                u["status"] = "onzeker"
                u["afwijking"] = f"tvgids.nl: {t['start'].astimezone(tz):%H:%M}"
                u["bronnen"].append("tvgids")
                conflicten += 1
        if ZWAK.match(u["titel"] or ""):
            u["titel"] = ""   # alleen een nummer ("34") en geen ronde uit tvgids.nl (die kijkt 8 dagen vooruit): weglaten
        uitz.append(u)

    for t in tvg:
        if id(t) in gebruikt or id(t) in bij_ziggo or t["soort"] is None:
            continue
        u = _nieuw(t, "onzeker", ["tvgids"])
        u["afwijking"] = "alleen in tvgids.nl"
        uitz.append(u)

    for o in per_bron.get("nos", []):
        if o["soort"] is None:
            continue
        paar = [u for u in uitz if u["sport"] == o["sport"] and u["start"]
                and abs(u["start"] - o["start"]) <= TOL
                and all(z in npo_zenders for z in u["zenders"])]
        if paar:
            u = paar[0]
            u["zenders"].append("NOS Live")
            u["bronnen"].append("nos")
            u["status"], u["afwijking"] = "bevestigd", None
            continue
        u = _nos_bij(o, uitz)
        if not u:
            uitz.append(_nieuw(o, "bevestigd", ["nos"]))
            continue
        gids, nos = _geslacht(f"{u['competitie']} {u['titel']}"), _geslacht(o["titel"])
        u["zenders"].append("NOS Live")
        u["bronnen"].append("nos")
        u["status"], u["afwijking"] = "bevestigd", None
        if gids and nos and gids != nos:
            u["competitie"], u["titel"] = o["competitie"], o["weergave"]
            u["status"], u["afwijking"] = "onzeker", f"NOS zegt {nos}, {u['zenders'][0]} zegt {gids}"
            conflicten += 1

    for v in per_bron.get("viaplay", []):
        if v["soort"] is None:
            continue
        u = _viaplay_bij(v, uitz)
        if not u:
            uitz.append(_nieuw(v, "bevestigd", ["viaplay"]))
            continue
        u["zenders"].append("Viaplay")
        u["bronnen"].append("viaplay")
        if u["zenders"][0].startswith("Viaplay") and abs(u["start"] - v["start"]) <= TOL:
            u["status"], u["afwijking"] = "bevestigd", None

    for p in per_bron.get("padel", []):
        uitz.append(_nieuw(p, "bevestigd", ["padel"]))

    return ontdubbel(uitz), conflicten


def _sleutel(u):
    return tuple(u["teams"]) if u["teams"] else (u["competitie"].lower(), u["titel"].lower())


def _stapt_in(v, u):
    """Live uitzending u begint terwijl v (zelfde titel, andere zender) al loopt."""
    return u["soort"] == "live" and v["eind"] and v["start"] < u["start"] < v["eind"] \
        and not set(u["zenders"]) & set(v["zenders"])


def ontdubbel(uitz):
    """Zelfde uitzending op meerdere zenders = één regel (zelfde teams, of zelfde
    competitie en titel). Van een samenvatting blijft alleen de eerste uitzending staan."""
    uit, samenvattingen = [], set()
    for u in sorted(uitz, key=lambda u: (u["start"] is None, u["start"] or 0)):
        if u["soort"] == "samenvatting":
            sleutel = (u["sport"], _sleutel(u))
            if sleutel in samenvattingen:
                continue
            samenvattingen.add(sleutel)
        doel = next((v for v in uit if v["sport"] == u["sport"] and v["soort"] == u["soort"]
                     and _sleutel(v) == _sleutel(u) and u["start"] and v["start"]
                     and (abs(v["start"] - u["start"]) <= TOL or _stapt_in(v, u))), None)
        if not doel:
            uit.append(u)
            continue
        if u["start"] - doel["start"] > TOL:
            for z in u["zenders"]:
                if z not in doel["zenders"]:
                    doel.setdefault("vanaf", {})[z] = u["start"]
        doel["zenders"] += [z for z in u["zenders"] if z not in doel["zenders"]]
        doel["bronnen"] += [b for b in u["bronnen"] if b not in doel["bronnen"]]
        if u["status"] == "onzeker":
            doel["status"] = "onzeker"
            doel["afwijking"] = "; ".join(filter(None, [doel["afwijking"], f"{u['zenders'][0]}: {u['afwijking']}"]))
        if u["eind"] and (not doel["eind"] or u["eind"] > doel["eind"]):
            doel["eind"] = u["eind"]
    return uit
