"""UEFA: wedstrijden met fase, om de knock-outfase van de Champions League te herkennen."""
import datetime as dt

from . import http

URL = ("https://match.uefa.com/v5/matches?competitionId={comp}&seasonYear={seizoen}"
       "&fromDate={van}&toDate={tot}&offset=0&limit=100&order=ASC")


def parse(data):
    items = []
    for m in data:
        ronde = m.get("round") or {}
        items.append({
            "thuis": (m.get("homeTeam") or {}).get("internationalName", ""),
            "uit": (m.get("awayTeam") or {}).get("internationalName", ""),
            "start": dt.datetime.fromisoformat(m["kickOffTime"]["dateTime"].replace("Z", "+00:00")),
            "knockout": ronde.get("phase") == "TOURNAMENT" and ronde.get("mode") == "KNOCK_OUT",
        })
    return items


def champions_league(van, tot):
    # Een UEFA-seizoen heet naar het jaar waarin het eindigt (2026/27 = 2027).
    seizoen = van.year + 1 if van.month >= 7 else van.year
    return parse(http.get_json(URL.format(comp=1, seizoen=seizoen, van=van, tot=tot)))
