"""NOS: het eigen schema van de NOS-livestreams (officieel)."""
import datetime as dt
import xml.etree.ElementTree as ET

from . import http

URL = "https://nos.nl/sitemap/livestreams.xml"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9",
      "v": "http://www.google.com/schemas/sitemap-video/1.1"}


def parse(xml):
    # Alleen titel en tijd: de stream-URL in de sitemap bevat een sleutel en blijft hier weg.
    items = []
    for url in ET.fromstring(xml).findall("s:url", NS):
        titel = url.findtext("v:video/v:title", "", NS).strip()
        start = url.findtext("v:video/v:publication_date", "", NS).strip()
        if not titel or not start:
            continue
        items.append({
            "bron": "nos",
            "zender": "NOS Live",
            "start": dt.datetime.fromisoformat(start.replace("Z", "+00:00")),
            "eind": None,
            "titel": titel,
            "sub": "",
            "live": True,
            "eerste": True,
            "herhaling": False,
        })
    return items


def haal():
    return parse(http.get(URL))
