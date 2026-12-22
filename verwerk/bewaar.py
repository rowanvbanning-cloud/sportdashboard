"""Valt een bron uit, dan blijft staan wat die bron de laatste keer leverde.

Zonder dit verdwenen de uitzendingen van een kapotte bron zonder melding uit de app. Bewaarde
uitzendingen krijgen 'bewaard' met het moment waarop de bron het laatst werkte.
"""
import datetime as dt
import re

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
    return a["sport"] == b["sport"] and a["soort"] == b["soort"] and abs(_start(a) - _start(b)) <= NABIJ \
        and (a["titel"].lower() == b["titel"].lower() or bool(set(a["zenders"]) & set(b["zenders"])))


def uitzendingen(nieuw, vorig, uit, laatst_goed, nu):
    """nieuw/vorig: items zoals in schedule.json. uit: {bron: None (alles) of set dagen}."""
    lijst = list(nieuw)
    for oud in vorig:
        dag = oud["start"][:10]
        weg = [b for b in oud["bronnen"] if b in uit and (uit[b] is None or dag in uit[b])]
        eind = dt.datetime.fromisoformat(oud["eind"]) if oud.get("eind") else _start(oud) + dt.timedelta(hours=3)
        if oud["tijd_volgt"]:
            voorbij = dag < nu.date().isoformat()
        else:
            voorbij = eind <= nu
        if not weg or voorbij:
            continue
        gelijk = next((i for i in lijst if _zelfde(i, oud)), None)
        if gelijk:
            for veld in ("partijen", "aftrap", "sub"):
                if oud.get(veld) and not gelijk.get(veld):
                    gelijk[veld] = oud[veld]
            gelijk["zenders"] += [z for z in oud["zenders"] if z not in gelijk["zenders"]]
            if gelijk["status"] == "onzeker" and oud["status"] == "bevestigd":
                gelijk["status"], gelijk["afwijking"] = "bevestigd", None
                gelijk["bewaard"] = laatst_goed.get(weg[0])
            continue
        lijst.append({**oud, "bewaard": oud.get("bewaard") or laatst_goed.get(weg[0])})
    lijst.sort(key=lambda i: (i["start"], i["sport"], i["titel"]))
    return lijst


def kalender(vorig, uit):
    """Toernooien uit een uitgevallen kalenderbron, terug in de vorm van de bronmodules."""
    return [{"bron": t["bron"], "sport": t["sport"], "sub": t["sub"], "naam": t["naam"],
             "start": dt.date.fromisoformat(t["start"]), "eind": dt.date.fromisoformat(t["eind"]),
             "plaats": t["plaats"], "zenders": [], "niveau": t.get("niveau")}
            for t in vorig if t["bron"] in uit]
