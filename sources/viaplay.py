"""Viaplay: de partijen per darts-sessie, uit de eigen sportpagina van Viaplay (officieel voor
de Viaplay-stream). Viaplay noemt per sessie de partijen in speelvolgorde, zonder tijd per
partij: alleen de sessie heeft een begintijd, daarna volgen de partijen elkaar op."""
import datetime as dt
import re

from . import http

URL = "https://content.viaplay.com/pcdash-nl/sport/darts?date={dag}"
PLAATSING = re.compile(r"^\(\d+\)\s*")  # "(8) James Wade" -> "James Wade"


def _producten(o):
    if isinstance(o, dict):
        if "epg" in o and "system" in o:
            yield o
        for v in o.values():
            yield from _producten(v)
    elif isinstance(o, list):
        for v in o:
            yield from _producten(v)


def _partij(titel):
    spelers = [PLAATSING.sub("", s).strip() for s in titel.split(" v ")]
    return " – ".join(spelers) if len(spelers) == 2 and all(spelers) else ""


def parse(data):
    """Eén dag (JSON). Geeft sessies met start, eind en de partijen in volgorde."""
    sessies = []
    for p in _producten(data):
        href = p.get("_links", {}).get("self", {}).get("href", "")
        if "/sport/darts/" not in href:
            continue
        partijen = [_partij(k.get("title", "")) for k in p["system"].get("keyTimes", [])]
        partijen = [x for x in partijen if x]
        start = p["epg"].get("start")
        if not partijen or not start:
            continue
        eind = p["epg"].get("end")
        sessies.append({
            "guid": p["system"].get("guid"),
            "start": dt.datetime.fromisoformat(start.replace("Z", "+00:00")),
            "eind": dt.datetime.fromisoformat(eind.replace("Z", "+00:00")) if eind else None,
            "partijen": partijen,
        })
    return sessies


def darts(dagen):
    """Eén verzoek per dag. Een dag zonder partijen (loting nog niet bekend) levert niets."""
    sessies, gezien = [], set()
    for dag in dagen:
        for s in parse(http.get_json(URL.format(dag=dag.isoformat()))):
            if s["guid"] not in gezien:
                gezien.add(s["guid"])
                sessies.append(s)
    return sessies


def koppel(items, sessies, marge=dt.timedelta(minutes=45)):
    """Hang de partijen aan de darts-uitzending die binnen de marge begint. Viaplay begint
    vaak 5 minuten eerder dan de tv-gids, en Viaplay TV+ stapt soms pas om 20:30 in bij een
    stream van 19:55. Een uitzending zonder sessie blijft zoals hij is."""
    for item in items:
        if item["sport"] != "darts" or item["tijd_volgt"]:
            continue
        start = dt.datetime.fromisoformat(item["start"])
        beste = min(sessies, key=lambda s: abs(s["start"] - start), default=None)
        if beste and abs(beste["start"] - start) <= marge:
            item["partijen"] = beste["partijen"]
            if "viaplay" not in item["bronnen"]:
                item["bronnen"].append("viaplay")
    return items
