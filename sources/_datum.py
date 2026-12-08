"""Hulpjes voor de HTML-kalenders."""
import html
import re

MAANDEN = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def maand(s):
    return MAANDEN[s[:3].lower()]


def tekst(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()
