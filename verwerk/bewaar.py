"""Valt een bron uit, dan blijft staan wat die bron de laatste keer leverde.

Zonder dit verdwenen de uitzendingen van een kapotte bron zonder melding uit de app. Bewaarde
uitzendingen krijgen 'bewaard' met het moment waarop de bron het laatst werkte.
"""
import datetime as dt
import re

from .herken import teams
from .teams import zelfde_wedstrijd

NABIJ = dt.timedelta(minutes=15)
DATUM = re.compile(r"(?<!\d)(20\d\d)-?(\d\d)-?(\d\d)|(?<!\d)(\d\d)-(\d\d)-(20\d\d)")


def dagen_uit(fouten, vandaag):
    """Welke dagen mislukten, uit de adressen in de foutregels. tvgids.nl zet er vandaag geen datum bij."""
    dagen = set()
    for f in fouten:
        m = DATUM.search(f)
        if not m:
            dagen.add(vandaag.isoformat())
        elif m[1]:
            dagen.add(f"{m[1]}-{m[2]}-{m[3]}")
        else:
            dagen.add(f"{m[6]}-{m[5]}-{m[4]}")
    return dagen


def _start(i):
    return dt.datetime.fromisoformat(i["start"])


def _zelfde(a, b):
    if a["sport"] != b["sport"] or a["soort"] != b["soort"] or abs(_start(a) - _start(b)) > NABIJ:
        return False
    x, y = teams(a["titel"]), teams(b["titel"])
    if x and y:  # Viaplay toont meer wedstrijden tegelijk: dan telt alleen of het dezelfde ploegen zijn
        return zelfde_wedstrijd(x, y)
    return a["titel"].lower() == b["titel"].lower() or bool(set(a["zenders"]) & set(b["zenders"]))


def uitzendingen(nieuw, vorig, uit, laatst_goed, nu):
    """nieuw/vorig: items zoals in schedule.json. uit: {bron: None (alles) of set dagen}.

    Kwam een uitzending in de eerste plaats van de kapotte bron, dan blijft die staan zoals hij was.
    Was de bron alleen een aanvulling, dan geldt de nieuwe en vullen we aan wat nu ontbreekt."""
    def mist(bron, dag):
        return bron in uit and (uit[bron] is None or dag in uit[bron])

    lijst = list(nieuw)
    if vorig and "ziggogo" in uit:
        # tvgids.nl alleen zet ook herhalingen op "live": niet toevoegen op dagen die we al kenden
        tot = max(o["start"][:10] for o in vorig)
        lijst = [i for i in lijst if i["bronnen"][0] != "tvgids"
                 or not mist("ziggogo", i["start"][:10]) or i["start"][:10] > tot
                 or any(_zelfde(i, o) for o in vorig)]
    for oud in vorig:
        dag = oud["start"][:10]
        weg = [b for b in oud["bronnen"] if mist(b, dag)]
        if not oud["zenders"] and mist("viaplay", dag):  # zender onbekend: Viaplay kan het nu niet zeggen
            weg.append("viaplay")
        eind = dt.datetime.fromisoformat(oud["eind"]) if oud.get("eind") else _start(oud) + dt.timedelta(hours=3)
        voorbij = dag < nu.date().isoformat() if oud["tijd_volgt"] else eind <= nu
        if not weg or voorbij:
            continue
        gelijk = [i for i in lijst if _zelfde(i, oud)]
        if gelijk and oud["bronnen"][0] not in weg:
            i = gelijk[0]
            for veld in ("partijen", "aftrap", "sub"):
                if oud.get(veld) and not i.get(veld):
                    i[veld] = oud[veld]
            i["zenders"] += [z for z in oud["zenders"] if z not in i["zenders"]]
            if i["status"] == "onzeker" and oud["status"] == "bevestigd":
                i["status"], i["afwijking"] = "bevestigd", None
            continue
        lijst = [i for i in lijst if i not in gelijk]
        lijst.append({**oud, "bewaard": oud.get("bewaard") or laatst_goed.get(weg[0])})
    lijst.sort(key=lambda i: (i["start"], i["sport"], i["titel"]))
    return lijst


def kalender(vorig, uit):
    """Toernooien uit een uitgevallen kalenderbron, terug in de vorm van de bronmodules."""
    return [{"bron": t["bron"], "sport": t["sport"], "sub": t["sub"], "naam": t["naam"],
             "start": dt.date.fromisoformat(t["start"]), "eind": dt.date.fromisoformat(t["eind"]),
             "plaats": t["plaats"], "zenders": [], "niveau": t.get("niveau")}
            for t in vorig if t["bron"] in uit]
