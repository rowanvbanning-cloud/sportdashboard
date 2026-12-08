"""Toernooien-scherm: officiële kalenders, aangevuld met wat de tv-gids laat zien."""
import datetime as dt
import re
import unicodedata

HORIZON = dt.timedelta(days=120)
# woorden die niets zeggen over wélk toernooi het is
ALGEMEEN = {"world", "wereldbeker", "championship", "championships", "speed", "skating",
            "schaatsen", "cyclo", "cross", "tour", "open", "live", "finals", "finale",
            "mannen", "vrouwen", "dag", "ronde", "premier", "league", "2026", "2027"}


def _woorden(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return {w for w in re.split(r"[^a-z0-9]+", s) if len(w) >= 4 and not w.isdigit()}


def _kern(naam):
    """'Vier van Noord-Holland #3' en 'Wereldbeker Glasgow (m)' -> zonder volgnummer of (m)/(v)."""
    return re.sub(r"\s*(#\d+|\((m|v)\))\s*$", "", naam).strip()


def _plak(groepen):
    """Voegt gids-groepen samen die over hetzelfde toernooi gaan: zelfde sport,
    data die aansluiten en een gedeeld kenmerkend woord (meestal de plaats)."""
    uit = []
    for g in sorted(groepen, key=lambda g: -len(g["uitzendingen"])):
        doel = next((h for h in uit if h["sport"] == g["sport"]
                     and g["start"] <= h["eind"] + dt.timedelta(days=1)
                     and h["start"] <= g["eind"] + dt.timedelta(days=1)
                     and (h["woorden"] & g["woorden"]) - ALGEMEEN), None)
        if not doel:
            uit.append(g)
            continue
        doel["start"], doel["eind"] = min(doel["start"], g["start"]), max(doel["eind"], g["eind"])
        doel["zenders"] += [z for z in g["zenders"] if z not in doel["zenders"]]
        doel["uitzendingen"] += g["uitzendingen"]
        doel["woorden"] |= g["woorden"]
    return uit


def _dag(u):
    return dt.date.fromisoformat(u["start"][:10])


def bouw(kalender, uitzendingen, vandaag, laatste):
    toernooien = []
    for t in kalender:
        if t["eind"] < vandaag or t["start"] > vandaag + HORIZON:
            continue
        toernooien.append({**t, "uitzendingen": [], "woorden": _woorden(f"{t['naam']} {t['plaats']}")})

    los = {}
    for u in uitzendingen:
        if u["sport"] == "voetbal":
            continue
        woorden = _woorden(f"{u['competitie']} {u['titel']}")
        kandidaten = [t for t in toernooien if t["sport"] == u["sport"]
                      and t["start"] <= _dag(u) <= t["eind"]
                      and not (u.get("sub") == "atp" and t.get("sub") == "wta")
                      and t["woorden"] & woorden]
        if kandidaten:
            t = kandidaten[0]
            t["uitzendingen"].append(u["id"])
            t["zenders"] = t["zenders"] + [z for z in u["zenders"] if z not in t["zenders"]]
            continue
        naam = _kern(u["competitie"])
        g = los.setdefault((u["sport"], naam), {
            "bron": "gids", "sport": u["sport"], "sub": u.get("sub"), "naam": naam,
            "start": _dag(u), "eind": _dag(u), "plaats": "", "zenders": [], "uitzendingen": [],
            "woorden": set()})
        g["woorden"] |= woorden
        g["start"], g["eind"] = min(g["start"], _dag(u)), max(g["eind"], _dag(u))
        g["zenders"] += [z for z in u["zenders"] if z not in g["zenders"]]
        g["uitzendingen"].append(u["id"])

    alle = toernooien + _plak(los.values())
    uit = []
    for t in alle:
        uit.append({
            "id": re.sub(r"[^a-z0-9]+", "-", f"{t['sport']} {t['naam']} {t['start']}".lower()).strip("-"),
            "sport": t["sport"], "sub": t.get("sub"), "naam": t["naam"],
            "start": t["start"].isoformat(), "eind": t["eind"].isoformat(),
            "plaats": t["plaats"], "zenders": t["zenders"], "uitzendingen": t["uitzendingen"],
            "bron": t["bron"], "niveau": t.get("niveau"),
            "lopend": t["start"] <= vandaag <= t["eind"],
            # uit de gids: wat na het einde van de gids komt, weten we niet
            "eind_onbekend": t["bron"] == "gids" and t["eind"] >= laatste,
        })
    uit.sort(key=lambda t: (not t["lopend"], t["start"], t["naam"]))
    return uit
