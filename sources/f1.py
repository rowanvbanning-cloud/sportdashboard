"""Formule 1: alle sessies per raceweekend (iCal van f1calendar.com)."""
import datetime as dt
import re

from . import http

F1 = "https://f1calendar.com/download/f1-calendar_p1_p2_p3_qualifying_sprint_gp.ics"


def parse_f1(ics):
    weekenden = {}
    for blok in ics.split("BEGIN:VEVENT")[1:]:
        naam = re.search(r"SUMMARY:.*?\((.+?)\)", blok)
        start = re.search(r"DTSTART:(\d{8})", blok)
        if not (naam and start):
            continue
        dag = dt.datetime.strptime(start[1], "%Y%m%d").date()
        w = weekenden.setdefault(naam[1], {"bron": "f1", "sport": "f1", "sub": None,
                                           "naam": naam[1], "start": dag, "eind": dag,
                                           "plaats": "", "zenders": []})
        w["start"], w["eind"] = min(w["start"], dag), max(w["eind"], dag)
    return list(weekenden.values())


def f1():
    return parse_f1(http.get_text(F1))
