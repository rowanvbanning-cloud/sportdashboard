"""Schemacontrole vóór het wegschrijven. Ongeldige items gaan naar het rapport, niet naar de site."""
import datetime as dt

VERPLICHT = {"id": str, "sport": str, "competitie": str, "titel": str, "start": str,
             "zenders": list, "soort": str, "gratis": bool, "status": str, "bronnen": list}
SOORTEN = {"live", "samenvatting"}
STATUSSEN = {"bevestigd", "onzeker"}


def fouten(item, sporten, zenders):
    f = []
    for veld, type_ in VERPLICHT.items():
        if not isinstance(item.get(veld), type_):
            f.append(f"{veld} ontbreekt of is geen {type_.__name__}")
    if f:
        return f
    if item["sport"] not in sporten:
        f.append(f"onbekende sport {item['sport']}")
    if item["soort"] not in SOORTEN:
        f.append(f"onbekende soort {item['soort']}")
    if item["status"] not in STATUSSEN:
        f.append(f"onbekende status {item['status']}")
    # zonder zender mag alleen als dat er eerlijk bij staat (status onzeker)
    if (not item["zenders"] and item["status"] != "onzeker") or any(z not in zenders for z in item["zenders"]):
        f.append(f"onbekende of lege zender {item['zenders']}")
    if not item["bronnen"]:
        f.append("geen bron")
    try:
        start = dt.datetime.fromisoformat(item["start"])
        if item.get("eind") and dt.datetime.fromisoformat(item["eind"]) < start:
            f.append("eind voor start")
    except ValueError:
        f.append(f"ongeldige tijd {item['start']}")
    if not item["titel"] and not item["competitie"]:
        f.append("geen titel")
    return f


def splits(items, sporten, zenders):
    goed, fout = [], []
    for i in items:
        f = fouten(i, sporten, zenders)
        if f:
            fout.append({"item": i.get("id") or i.get("titel"), "fouten": f})
        else:
            goed.append(i)
    return goed, fout
