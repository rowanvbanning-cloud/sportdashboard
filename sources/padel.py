"""Premier Padel: kalender en speelschema uit de API van de eigen site (officieel)."""
import datetime as dt

from . import http

API = "https://api-prod.premierpadel.com/api/tournament/"
STREAMS = {"youtube": "YouTube (Premier Padel)", "redbull": "Red Bull TV"}
RONDES = {"Q": "Kwalificatie", "R64": "Eerste ronde", "R32": "Tweede ronde",
          "R16": "Achtste finales", "QF": "Kwartfinales", "SF": "Halve finales",
          "F": "Finale", "RR": "Groepsfase"}


def _dag(s):
    return dt.date.fromisoformat(s[:10])


def _titel(t):
    naam = t["naam"]
    return naam if naam.lower().startswith("premier padel") else f"Premier Padel {naam}"


def toernooien(jaren):
    lijst = []
    for jaar in jaren:
        for t in http.get_json(API + "getTournaments", {"type": "all", "year": jaar})["data"]:
            stream = STREAMS.get(t.get("broadcast_type"))
            lijst.append({
                "bron": "padel", "sport": "padel", "sub": None,
                "slug": t["slug"],
                "naam": (t.get("display_name") or t.get("name") or t["slug"]).title(),
                "start": _dag(t["start_date_utc"]), "eind": _dag(t["end_date_utc"]),
                "plaats": ", ".join(x.title() for x in (t.get("city"), t.get("country")) if x),
                "zenders": [stream] if stream else [],
            })
    return lijst


def parse_dag(data, toernooi, datum):
    """Eén uitzending per stream per dag; begintijd = eerste wedstrijd op die stream."""
    per_stream = {}
    for baan in data.get("courts") or []:
        for lijst in (v for v in baan.values() if isinstance(v, list)):
            for w in lijst:
                stream = STREAMS.get(w.get("broadcast_type"))
                if not stream or w.get("date") != datum.isoformat():
                    continue
                s = per_stream.setdefault(stream, {"starts": [], "rondes": []})
                if w.get("start_date_time"):
                    s["starts"].append(dt.datetime.fromisoformat(w["start_date_time"])
                                       .replace(tzinfo=dt.timezone.utc))
                ronde = RONDES.get(w.get("round_name"), w.get("round_name"))
                if ronde and ronde not in s["rondes"]:
                    s["rondes"].append(ronde)
    items = []
    for stream, s in per_stream.items():
        items.append({
            "bron": "padel", "zender": stream,
            "start": min(s["starts"]) if s["starts"] else None,
            "eind": None,
            "titel": _titel(toernooi),
            "sub": ", ".join(s["rondes"]),
            "live": True, "eerste": True, "herhaling": False,
            "datum": datum,
        })
    return items


def uitzendingen(lijst, van, tot):
    items = []
    for t in lijst:
        if t["eind"] < van or t["start"] > tot:
            continue
        info = http.get_json(API + "getTournamentMatches", {"slug": t["slug"]})["data"]
        for d in info.get("date") or []:
            datum = dt.date.fromisoformat(d)
            if van <= datum <= tot:
                data = http.get_json(API + "getTournamentMatches",
                                     {"slug": t["slug"], "date": d})["data"]
                dag = parse_dag(data, t, datum)
                if not dag and t["zenders"]:
                    # speelschema nog niet bekend: wel de dag en de stream, tijd volgt
                    dag = [{"bron": "padel", "zender": t["zenders"][0], "start": None, "eind": None,
                            "titel": _titel(t), "sub": "",
                            "live": True, "eerste": True, "herhaling": False, "datum": datum}]
                items += dag
    return items
