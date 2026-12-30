"""Controle na het samenvoegen: officiële bronnen bevestigen, corrigeren of spreken tegen.

Niets hier verzint een tijd of zender. Klopt iets niet met een officiële bron, dan wordt de
uitzending onzeker en staat in 'afwijking' wat de andere bron zegt.
"""
import datetime as dt

from .teams import zelfde_wedstrijd

TOL = dt.timedelta(minutes=15)
OMTREK = dt.timedelta(hours=2)
DAG = dt.timedelta(hours=12)
VOORBESCHOUWING = dt.timedelta(minutes=75)


def _onzeker(u, tekst):
    u["status"] = "onzeker"
    u["afwijking"] = "; ".join(filter(None, [u["afwijking"], tekst]))


def _bron(u, naam):
    if naam not in u["bronnen"]:
        u["bronnen"].append(naam)


def ziggosport(uitz, gids, tz):
    """Vergelijk de live uitzendingen op Ziggo Sport met de gids van ziggosport.nl. Geeft
    meldingen terug over live wedstrijden die alleen daar staan."""
    gebruikt = set()
    for u in uitz:
        if u["soort"] != "live" or not u["start"]:
            continue
        zelfde_zender = [g for g in gids if g["zender"] in u["zenders"]]
        raak = [g for g in zelfde_zender if abs(g["start"] - u["start"]) <= TOL]
        if raak:
            gebruikt.update(id(g) for g in raak)
            _bron(u, "ziggosport")
            u["status"], u["afwijking"] = "bevestigd", None
            continue
        ploegen = u["ploegen"]
        anders = [g for g in zelfde_zender if abs(g["start"] - u["start"]) <= OMTREK
                  and zelfde_wedstrijd(ploegen, g["titel"].split(": ")[-1].split(" - "))]
        if anders:
            gebruikt.add(id(anders[0]))
            _bron(u, "ziggosport")
            _onzeker(u, f"ziggosport.nl: {anders[0]['start'].astimezone(tz):%H:%M}")
    laatste = max((u["start"] for u in uitz if u["start"]), default=None)

    def bekend(g):  # staat al in de lijst, bv. omdat het kanaal later instapt
        return any(u["start"] and abs(u["start"] - g["start"]) <= OMTREK
                   and zelfde_wedstrijd(u["ploegen"], g["titel"].split(": ")[-1].split(" - ")) for u in uitz)
    los = {(g["start"], g["zender"], g["titel"]): g for g in gids
           if id(g) not in gebruikt and laatste and g["start"] <= laatste and not bekend(g)}
    return [f"alleen op ziggosport.nl: {g['start'].astimezone(tz):%d-%m %H:%M} {g['zender']} {g['titel']}"
            for g in los.values()]


def aftrap(uitz, wedstrijden, bron, tz):
    """Zet de officiële aanvangstijd bij de uitzending. Geeft de wedstrijden zonder uitzending."""
    over = []
    for w in wedstrijden:
        raak = [u for u in uitz if u["sport"] == w["sport"] and u["start"] and u["soort"] == "live"
                and abs(u["start"] - w["start"]) <= DAG
                and zelfde_wedstrijd(u["ploegen"], [w["thuis"], w["uit"]])]
        if not raak:
            over.append(w)
        for u in raak:
            u["aftrap"] = w["start"]
            if u["bronnen"][0] == "viaplay":  # 'Man United' -> de naam uit het officiële schema
                u["titel"] = f"{w['thuis']} - {w['uit']}"
            _bron(u, bron)
            if not -TOL <= w["start"] - u["start"] <= VOORBESCHOUWING:
                _onzeker(u, f"aanvang volgens het speelschema: {w['start'].astimezone(tz):%H:%M}")
    return over


def zonder_herhaling(uitz, bron="premierleague"):
    """Haal Premier League-duels weg die alleen de tv-gids live noemt. Het officiële schema en de
    stream van Viaplay kennen ze dan niet: het is de herhaling van de dag erna (30-12: Everton -
    Aston Villa, gespeeld op 5 januari, op 6 januari om 18:25 opnieuw als live in Ziggo GO)."""
    return [u for u in uitz if not (u["sport"] == "voetbal" and u["competitie"] == "Premier League"
                                    and u["soort"] == "live" and len(u["ploegen"]) == 2
                                    and not {bron, "viaplay"} & set(u["bronnen"]))]


def zonder_zender(w, bron):
    """Een officieel ingeplande wedstrijd waarvan geen bron de zender noemt."""
    return {"sport": w["sport"], "sub": None, "competitie": w["competitie"],
            "titel": f"{w['thuis']} - {w['uit']}", "start": w["start"], "eind": None, "datum": None,
            "zenders": [], "soort": "live", "status": "onzeker", "afwijking": "zender nog onbekend",
            "bronnen": [bron], "teams": [], "ploegen": [w["thuis"], w["uit"]], "aftrap": w["start"]}
