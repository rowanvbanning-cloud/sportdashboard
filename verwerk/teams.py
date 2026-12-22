"""Zijn dit dezelfde ploegen? 'Man City' en 'Manchester City', 'Hull' en 'Hull City'."""
from .herken import norm

ALIAS = {"man": "manchester", "utd": "united", "psg": "paris saint germain", "inter": "internazionale",
         "spurs": "tottenham", "wolves": "wolverhampton", "st": "saint", "ny": "new york"}


def _woorden(naam):
    return {w for deel in norm(naam).split() for w in ALIAS.get(deel, deel).split()}


def zelfde(a, b):
    a, b = _woorden(a), _woorden(b)
    return bool(a and b) and (a <= b or b <= a)


def zelfde_wedstrijd(x, y):
    """x en y: [thuis, uit]. De volgorde mag omgekeerd zijn (Amerikaanse gidsen)."""
    if len(x) != 2 or len(y) != 2:
        return False
    return (zelfde(x[0], y[0]) and zelfde(x[1], y[1])) or (zelfde(x[0], y[1]) and zelfde(x[1], y[0]))


def andere_ploeg(x, y):
    """Eén ploeg klopt, de andere is echt een ander: geef die uit y. Afkortingen (UTSA) en namen
    met een gedeeld woord tellen niet als tegenspraak."""
    if len(x) != 2 or len(y) != 2 or zelfde_wedstrijd(x, y):
        return None
    for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)):
        a, b = x[1 - i], y[1 - j]
        if zelfde(x[i], y[j]) and not _woorden(a) & _woorden(b) and not (a.isupper() or b.isupper()):
            return b
    return None
