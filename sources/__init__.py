"""Bronmodules. Elke module levert ruwe items in één vorm:

uitzending: {bron, zender, start, eind, titel, sub, live, eerste, herhaling}
  start/eind zijn datetime in UTC (eind mag None zijn).
toernooi:   {bron, sport, sub, naam, start, eind, plaats, zenders}
  start/eind zijn datetime.date.
"""
