"""Ziggo GO: de programmagids van Ziggo zelf. Telt als officieel (de eigen gids van de provider)."""
import datetime as dt

from . import http

URL = ("https://staticqbr-prod-nl.gnp.cloud.ziggogo.tv/eng/web/epg-service-lite/"
       "nl/en/events/segments/{dag}{uur:02d}0000")


def parse(data, zenders):
    """data: één segment (JSON). zenders: {ziggo-id: zendernaam}."""
    items = []
    for kanaal in data.get("entries", []):
        naam = zenders.get(kanaal.get("channelId"))
        if not naam:
            continue
        for ev in kanaal.get("events", []):
            live = bool(ev.get("isLive"))
            eerste = bool(ev.get("premiere"))
            items.append({
                "bron": "ziggogo",
                "zender": naam,
                "start": dt.datetime.fromtimestamp(ev["startTime"], dt.timezone.utc),
                "eind": dt.datetime.fromtimestamp(ev["endTime"], dt.timezone.utc),
                "titel": ev.get("title") or "",
                "sub": ev.get("seriesName") or "",
                "live": live,
                "eerste": eerste,
                "herhaling": not live and not eerste,
            })
    return items


def haal(dagen, zenders):
    """Vier segmenten van zes uur per UTC-dag."""
    items, fouten = [], []
    for dag in dagen:
        for uur in (0, 6, 12, 18):
            url = URL.format(dag=dag.strftime("%Y%m%d"), uur=uur)
            try:
                items += parse(http.get_json(url), zenders)
            except Exception as e:  # één segment kwijt = die uren alleen via tvgids.nl
                fouten.append(f"{url}: {type(e).__name__}: {e}"[:200])
    if not items:
        raise RuntimeError("; ".join(fouten) or "Ziggo GO leverde niets")
    return items, fouten
