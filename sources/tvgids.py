"""tvgids.nl: volledige tv-gids, de onafhankelijke controle naast Ziggo GO."""
import datetime as dt
import html
import re

from . import http

URL = "https://www.tvgids.nl/gids/{datum}{zenders}"
TOKEN = re.compile(r'data-chidx="(\d+)"|data-episode="\d+"')
TITEL = re.compile(r'program__title">\s*(.*?)\s*</h3>', re.S)
TIJD = re.compile(r'data-start="(\d+)" data-eind="(\d+)"')
LABEL = re.compile(r'label--(live|rerun)\b')


class VerkeerdeDag(Exception):
    """tvgids.nl geeft voorbij zijn horizon stil de pagina van vandaag terug."""


def parse(pagina, namen, datum, tz):
    """namen: zendernamen in de volgorde van de URL. datum: de gevraagde dag (NL-tijd)."""
    items = []
    kanaal = None
    tokens = list(TOKEN.finditer(pagina))
    for i, m in enumerate(tokens):
        if m.group(1):
            kanaal = int(m.group(1))
            continue
        einde = tokens[i + 1].start() if i + 1 < len(tokens) else len(pagina)
        blok = pagina[m.start():einde]
        blok = blok[:blok.find("</a>")] if "</a>" in blok else blok
        titel, tijd = TITEL.search(blok), TIJD.search(blok)
        if not (titel and tijd and kanaal and kanaal <= len(namen)):
            continue
        labels = set(LABEL.findall(blok))
        items.append({
            "bron": "tvgids",
            "zender": namen[kanaal - 1],
            "start": dt.datetime.fromtimestamp(int(tijd[1]), dt.timezone.utc),
            "eind": dt.datetime.fromtimestamp(int(tijd[2]), dt.timezone.utc),
            "titel": html.unescape(re.sub(r"<[^>]+>", "", titel[1])).strip(),
            "sub": "",
            "live": "live" in labels,
            "eerste": "rerun" not in labels,
            "herhaling": "rerun" in labels,
        })
    if items and not any(x["start"].astimezone(tz).date() == datum for x in items):
        raise VerkeerdeDag(f"tvgids.nl gaf niet de pagina van {datum}")
    return items


def haal(datums, zenders, tz, per_pagina=3):
    vandaag = datums[0]
    """zenders: {tvgids-id: zendernaam}. Drie zenders per pagina scheelt verzoeken."""
    ids = list(zenders)
    groepen = [ids[i:i + per_pagina] for i in range(0, len(ids), per_pagina)]
    items, fouten = [], []
    for datum in datums:
        for groep in groepen:
            # de pagina van vandaag heeft geen datum in het adres
            dag = "" if datum == vandaag else datum.strftime("%d-%m-%Y/")
            url = URL.format(datum=dag, zenders="-".join(groep))
            try:
                items += parse(http.get_text(url), [zenders[g] for g in groep], datum, tz)
            except VerkeerdeDag as e:
                fouten.append(str(e))
                break  # verder vooruit heeft geen zin
            except Exception as e:
                fouten.append(f"{url}: {type(e).__name__}: {e}"[:200])
    if not items:
        raise RuntimeError("; ".join(fouten) or "tvgids.nl leverde niets")
    return items, fouten
