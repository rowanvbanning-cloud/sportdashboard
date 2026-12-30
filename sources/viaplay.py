"""Viaplay: alle live sport op de stream, plus de partijen per darts-sessie, uit de eigen
sportpagina van Viaplay (officieel voor de Viaplay-stream). Sinds 22-12 ook voetbal en handbal:
de meeste Premier League-duels staan alleen op de stream en dus in geen enkele tv-gids. Viaplay noemt per sessie de partijen in speelvolgorde, zonder tijd per
partij: alleen de sessie heeft een begintijd, daarna volgen de partijen elkaar op."""
import datetime as dt
import re

from . import http

URL = "https://content.viaplay.com/pcdash-nl/sport?date={dag}"
# eerste deel van het pad bij Viaplay -> sport in config/filters.json. Darts loopt via sessies().
SPORT = {"voetbal": "voetbal", "handball": "handbal", "handbal": "handbal", "tennis": "tennis",
         "golf": "golf", "ishockey": "ijshockey", "ijshockey": "ijshockey", "basketbal": "basketbal"}
VROUWEN = re.compile(r"women|vrouwen|\bwsl\b", re.I)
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
    # Tot eind december "A v B", daarna ook "A vs B" (30-12)
    spelers = [PLAATSING.sub("", s).strip() for s in re.split(r"\s+vs?\.?\s+", titel)]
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
        if not start:
            continue
        eind = p["epg"].get("end")
        sessies.append({
            "guid": p["system"].get("guid"), "naam": (p.get("content") or {}).get("title") or "Darts",
            "start": dt.datetime.fromisoformat(start.replace("Z", "+00:00")),
            "eind": dt.datetime.fromisoformat(eind.replace("Z", "+00:00")) if eind else None,
            "partijen": partijen,
        })
    return sessies


def _tijd(t):
    return dt.datetime.fromisoformat(t.replace("Z", "+00:00")) if t else None


def parse_live(data):
    """Eén dag (JSON). Geeft de live wedstrijden op de stream in de vorm van de tv-gidsen."""
    items = []
    for p in _producten(data):
        pad = p.get("publicPath", "")
        inhoud, sport = p.get("content", {}), SPORT.get(pad.split("/")[0])
        titel, start = inhoud.get("title") or "", _tijd(p["epg"].get("start"))
        if (not sport or not start or " - " not in titel or VROUWEN.search(f"{pad} {titel}")
                or "liveStream" not in p["system"].get("flags", [])):
            continue
        items.append({
            "guid": p["system"].get("guid"), "bron": "viaplay", "zender": "Viaplay",
            "start": start, "eind": _tijd(p["epg"].get("end")),
            "titel": (inhoud.get("format") or {}).get("title") or "", "sub": titel.strip(),
            "live": True, "eerste": True, "herhaling": False, "sport": sport,
        })
    return items


def haal(dagen):
    """Eén verzoek per dag. Geeft (wedstrijden, darts-sessies, fouten)."""
    items, sessies, gezien, fouten = [], [], set(), []
    for dag in dagen:
        url = URL.format(dag=dag.isoformat())
        try:
            data = http.get_json(url)
        except Exception as e:
            fouten.append(f"{url}: {type(e).__name__}: {e}"[:200])
            continue
        for doel, lijst in ((items, parse_live(data)), (sessies, parse(data))):
            for x in lijst:
                if x["guid"] not in gezien:
                    gezien.add(x["guid"])
                    doel.append(x)
    if len(fouten) == len(dagen):
        raise RuntimeError("; ".join(fouten[:2]))
    return items, sessies, fouten


def koppel(items, sessies, marge=dt.timedelta(minutes=45)):
    """Hang de partijen aan de darts-uitzending die binnen de marge begint. Viaplay begint
    vaak 5 minuten eerder dan de tv-gids, en Viaplay TV+ stapt soms pas om 20:30 in bij een
    stream van 19:55. Een uitzending zonder sessie blijft zoals hij is."""
    for item in items:
        if item["sport"] != "darts" or item["tijd_volgt"]:
            continue
        start = dt.datetime.fromisoformat(item["start"])
        beste = min((s for s in sessies if s["partijen"]), key=lambda s: abs(s["start"] - start), default=None)
        if beste and abs(beste["start"] - start) <= marge:
            item["partijen"] = beste["partijen"]
            if "viaplay" not in item["bronnen"]:
                item["bronnen"].append("viaplay")
    return items


def ontbrekend(items, sessies, marge=dt.timedelta(minutes=45)):
    """Darts-sessies op de stream die in geen enkele tv-gids staan."""
    tijden = [dt.datetime.fromisoformat(i["start"]) for i in items
              if i["sport"] == "darts" and not i["tijd_volgt"]]
    return [s for s in sessies if all(abs(s["start"] - t) > marge for t in tijden)]
