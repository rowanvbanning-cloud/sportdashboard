"""World Nineball Tour (Matchroom pool): officiële kalender. Alleen data, geen zender."""
import datetime as dt
import html
import re

from . import http
from ._datum import maand

WNT = "https://worldnineballtour.com/schedule"
KAART = re.compile(r'<strong>([^<]+)</strong>.*?class="title">([^<]+)</div>\s*'
                   r'(?:<div class="venue">([^<]*)</div>)?', re.S)
WNT_DATUM = re.compile(r"([A-Za-z]+)\s+(\d{1,2})(?:\s+(\d{4}))?\s*-\s*(?:([A-Za-z]+)\s+)?(\d{1,2})\s+(\d{4})")


def parse_wnt(pagina):
    lijst, gezien = [], set()
    for datum, naam, plaats in KAART.findall(pagina):
        m = WNT_DATUM.search(datum)
        if not m:
            continue
        jaar_eind = int(m[6])
        m_start = maand(m[1])
        m_eind = maand(m[4]) if m[4] else m_start
        jaar_start = int(m[3]) if m[3] else (jaar_eind - 1 if m_start > m_eind else jaar_eind)
        sleutel = (html.unescape(naam).strip(), m[0])
        if sleutel in gezien:
            continue
        gezien.add(sleutel)
        lijst.append({"bron": "wnt", "sport": "biljart", "sub": "pool", "naam": sleutel[0],
                      "start": dt.date(jaar_start, m_start, int(m[2])),
                      "eind": dt.date(jaar_eind, m_eind, int(m[5])),
                      "plaats": html.unescape(plaats or "").strip(), "zenders": []})
    return lijst


def wnt():
    return parse_wnt(http.get_text(WNT))
