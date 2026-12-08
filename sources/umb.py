"""UMB: officiële kalender driebanden. Alleen data, geen zender."""
import datetime as dt
import re

from . import http
from ._datum import maand, tekst

UMB = "https://www.umb-carom.org/Calendar"  # zonder www klopt het certificaat niet
RIJ = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
CEL = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
UMB_DATUM = re.compile(r"(\d{1,2})(?:\s+([A-Za-z]{3}))?\s*-\s*(\d{1,2})\s+([A-Za-z]{3})")


KAART = re.compile(r'<h2[^>]*>\s*[A-Za-z]+ (\d{4})\s*</h2>'
                   r'|<p class="text-xl[^"]*">([^<]+)</p>\s*<a href="/events/\d+"[^>]*>([^<]+)</a>\s*<p[^>]*>([^<]+)</p>')


def _maak(jaar, datum, naam, plaats):
    m = UMB_DATUM.search(datum)
    if not m:
        return None
    m_eind = maand(m[4])
    m_start = maand(m[2]) if m[2] else m_eind
    return {"bron": "umb", "sport": "biljart", "sub": "biljart", "naam": tekst(naam),
            "start": dt.date(jaar, m_start, int(m[1])),
            "eind": dt.date(jaar + (1 if m_eind < m_start else 0), m_eind, int(m[3])),
            "plaats": tekst(plaats), "zenders": []}


def parse_kaarten(pagina):
    """De site toont de kalender soms als kaartjes in plaats van als tabel."""
    lijst, jaar = [], None
    for m in KAART.finditer(pagina):
        if m[1]:
            jaar = int(m[1])
        elif jaar and (t := _maak(jaar, m[2], m[3], m[4])):
            lijst.append(t)
    return lijst


def parse_umb(pagina):
    if "<tbody" not in pagina:
        return parse_kaarten(pagina)
    lijst, jaar = [], None
    for rij in RIJ.findall(pagina):
        cellen = [tekst(c) for c in CEL.findall(rij)]
        if len(cellen) == 1:
            m = re.search(r"(\d{4})", cellen[0])
            jaar = int(m[1]) if m else jaar
            continue
        if len(cellen) < 3 or not jaar:
            continue
        t = _maak(jaar, cellen[0], cellen[1], cellen[2])
        if t:
            lijst.append(t)
    return lijst


def umb():
    return parse_umb(http.get_text(UMB))
