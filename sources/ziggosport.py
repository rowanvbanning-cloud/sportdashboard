"""Ziggo Sport: het gidsbestand van ziggosport.nl zelf. Controlebron voor de Ziggo Sport-zenders."""
import datetime as dt

from . import http

URL = "https://www.ziggosport.nl/cache/site/ZiggosportNL/json/epg/epg-{dag}.json"
# Ziggo Sport 1 en kanaal 14 zenden hetzelfde uit; in de app heet dat Ziggo Sport.
ZENDER = {"Ziggo Sport 1": "Ziggo Sport", "Ziggo Sport Kanaal 14": "Ziggo Sport"}


def parse(data):
    items = []
    for kanaal in data:
        naam = ZENDER.get(kanaal["channel"], kanaal["channel"])
        for p in kanaal["programming"]:
            if p.get("live") and " - " in p["title"] or p.get("live") and ": " in p["title"]:
                items.append({"zender": naam, "titel": p["title"],
                              "start": dt.datetime.fromtimestamp(p["timeStart"], dt.timezone.utc),
                              "eind": dt.datetime.fromtimestamp(p["timeEnd"], dt.timezone.utc)})
    return items


def haal(dagen):
    items, fouten = [], []
    for dag in dagen:
        url = URL.format(dag=dag.isoformat())
        try:
            items += parse(http.get_json(url))
        except Exception as e:
            fouten.append(f"{url}: {type(e).__name__}: {e}"[:200])
    if len(fouten) == len(dagen):
        raise RuntimeError("; ".join(fouten[:2]))
    return items, fouten
