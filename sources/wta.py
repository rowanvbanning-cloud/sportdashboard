"""WTA: officiële toernooikalender (tennis dames, inclusief grand slams). Alleen data, geen zender."""
import datetime as dt

from . import http

WTA = ("https://api.wtatennis.com/tennis/tournaments/?page=0&pageSize=100"
       "&excludeLevels=ITF&from={van}&to={tot}")


def parse_wta(data):
    lijst = []
    for t in data.get("content", []):
        naam, _, plaats = (t.get("title") or "").partition(" - ")
        lijst.append({
            "bron": "wta", "sport": "tennis", "sub": "wta", "naam": naam,
            "start": dt.date.fromisoformat(t["startDate"]),
            "eind": dt.date.fromisoformat(t["endDate"]),
            "plaats": plaats, "zenders": [], "niveau": t.get("level"),
        })
    return lijst


def wta(van, tot):
    return parse_wta(http.get_json(WTA.format(van=van, tot=tot)))
