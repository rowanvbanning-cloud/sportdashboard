"""Officiële speelschema's: wanneer begint de wedstrijd echt? Controle op de tijden uit de gidsen.

Geen van deze bronnen kent de Nederlandse zender; die komt altijd uit een tv-gids of van Viaplay.
"""
import datetime as dt

from . import http

PL = ("https://footballapi.pulselive.com/football/fixtures"
      "?comps=1&page=0&pageSize=60&sort=asc&statuses=U,L")
NHL = "https://api-web.nhle.com/v1/schedule/{dag}"
EREDIVISIE = "https://fixturedownload.com/feed/json/eredivisie-{jaar}"
UTC = dt.timezone.utc


def _w(sport, comp, thuis, uit, start):
    return {"sport": sport, "competitie": comp, "thuis": thuis, "uit": uit, "start": start}


def parse_pl(data):
    lijst = []
    for w in data["content"]:
        aftrap = w.get("kickoff") or {}
        if aftrap.get("completeness") != 3 or not aftrap.get("millis"):
            continue  # alleen de dag bekend, nog geen tijd
        thuis, uit = (t["team"]["name"].replace(" & Hove Albion", "") for t in w["teams"])
        lijst.append(_w("voetbal", "Premier League", thuis, uit,
                        dt.datetime.fromtimestamp(aftrap["millis"] / 1000, UTC)))
    return lijst


def parse_nhl(data):
    def naam(t):
        return f"{t['placeName']['default']} {t['commonName']['default']}"
    return [_w("ijshockey", "NHL", naam(g["homeTeam"]), naam(g["awayTeam"]),
               dt.datetime.fromisoformat(g["startTimeUTC"].replace("Z", "+00:00")))
            for dag in data["gameWeek"] for g in dag["games"] if g.get("gameScheduleState") == "OK"]


def parse_eredivisie(data):
    return [_w("voetbal", "Eredivisie", w["HomeTeam"], w["AwayTeam"],
               dt.datetime.fromisoformat(w["DateUtc"].replace("Z", "+00:00"))) for w in data]


def premier_league():
    return parse_pl(http.get_json(PL))


def nhl(vandaag):
    begin = vandaag - dt.timedelta(days=1)  # Amerikaanse datum: de nacht hoort bij de dag ervoor
    return [w for i in (0, 7, 14)
            for w in parse_nhl(http.get_json(NHL.format(dag=(begin + dt.timedelta(days=i)).isoformat())))]


def eredivisie(vandaag):
    jaar = vandaag.year if vandaag.month >= 7 else vandaag.year - 1
    return parse_eredivisie(http.get_json(EREDIVISIE.format(jaar=jaar)))
