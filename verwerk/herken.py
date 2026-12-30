"""Herkennen: welke sport is een tv-programma, en telt het mee volgens config/filters.json."""
import re
import unicodedata

WEG = {"fc", "afc", "sc", "sbv", "cf", "bv", "sv"}


def _zoek(patronen, tekst):
    return any(re.search(p, tekst, re.I) for p in patronen)


def norm(naam):
    """'N.E.C.' -> 'nec', 'AFC Ajax' -> 'ajax', 'FC Twente '65' -> 'twente'."""
    s = unicodedata.normalize("NFKD", naam).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'’]", "", s)
    woorden = [w for w in re.split(r"[^a-z0-9]+", s) if w and w not in WEG and not w.isdigit()]
    return " ".join(woorden)


def teams(tekst):
    """'Serie A: Cagliari - Venezia FC' -> ['Cagliari', 'Venezia FC']."""
    deel = tekst.split(": ", 1)[-1].split(" · ")[-1]  # tvgids: 'Voetbal: LaLiga · A - B'
    stukken = re.split(r"\s+[-–]\s+|\s+vs\.?\s+", deel)
    return [s.strip() for s in stukken] if len(stukken) == 2 else []


ALLEEN_SPORT = {"schaatsen", "marathonschaatsen", "shorttrack", "tennis", "darts", "biljart",
                "pool", "padel", "hockey", "veldrijden", "wielrennen", "formule 1", "voetbal",
                "handbal", "golf", "skiën", "schansspringen", "biathlon", "langlaufen"}


def splits(item):
    """Competitie en titel voor in beeld. 'Schaatsen: wereldbeker Stavanger' wordt
    competitie 'wereldbeker Stavanger' (de sport staat al in een eigen kolom)."""
    if item["sub"]:
        if re.match(r"NOS Studio Sport", item["titel"]):
            return item["sub"], ""
        return item["titel"], item["sub"]
    comp, _, rest = item["titel"].partition(": ")
    if not rest:
        return item["titel"], ""
    if comp.lower() in ALLEEN_SPORT:
        # tvgids: 'Tennis: Next Gen ATP Finals · Dag 3' -> toernooi en ronde apart
        toernooi, _, ronde = rest.partition(" · ")
        return toernooi[:1].upper() + toernooi[1:], ronde
    return comp, rest


class Herkenner:
    def __init__(self, filters, cl_knockout=()):
        self.sporten = filters["sporten"]
        self.vb = filters["voetbal"]
        self.samenvatting = filters["samenvatting"]
        self.clubs = {club: {norm(a) for a in namen} for club, namen in self.vb["clubs"].items()}
        self.oranje = {norm(n) for n in self.vb["oranje"]}
        # knock-outwedstrijden CL: (thuis, uit, datum)
        self.cl_ko = {(norm(w["thuis"]), norm(w["uit"]), w["start"].date()) for w in cl_knockout}

    def club(self, team):
        n = norm(team)
        for club, namen in self.clubs.items():
            if n in namen:
                return club
        return None

    def _cl_knockout(self, thuis, uit, start):
        a, b = norm(thuis), norm(uit)
        for x, y, d in self.cl_ko:
            if abs((d - start.date()).days) <= 1 and (x in a or a in x) and (y in b or b in y):
                return True
        return False

    def belangrijk(self, tekst, ploegen, start):
        """De voetbalregels uit OPDRACHT §2: Ajax, klassiekers, Oranje, Europees, eindtoernooi, beker."""
        vb = self.vb
        clubs = [self.club(t) for t in ploegen]
        if any(c in vb["altijd"] for c in clubs):
            return True
        if any(set(paar) == set(clubs) for paar in vb["klassiekers"]):
            return True
        if any(norm(t) in self.oranje for t in ploegen):
            return True
        if re.search(vb["europees"], tekst, re.I) and any(clubs):
            return True
        if ploegen and re.search(vb["champions_league"], tekst, re.I) \
                and self._cl_knockout(ploegen[0], ploegen[1], start):
            return True
        if re.search(vb["eindtoernooi"], tekst, re.I) and not re.search(vb["geen_eindtoernooi"], tekst, re.I):
            return True
        if re.search(vb["beker"], tekst, re.I) and re.search(vb["beker_vanaf"], tekst, re.I):
            return True
        return False

    def sport(self, item):
        """Geeft (sport, sub) of None."""
        tekst = f"{item['titel']} | {item['sub']}"
        if item.get("sport") in self.sporten:  # de bron noemt de sport zelf (Viaplay)
            sleutel = item["sport"]
            if _zoek(self.sporten[sleutel].get("uit", []), tekst):
                return None
            top = sleutel == "voetbal" and self.belangrijk(tekst, teams(item["sub"]), item["start"])
            return sleutel, "belangrijk" if top else None
        geraakt = False  # een sport herkende de titel: dan nooit alsnog in het vangnet (snooker blijft eruit)
        for sleutel, s in self.sporten.items():
            if s.get("vangnet") and geraakt:
                return None
            if not _zoek(s["zoek"], tekst):
                continue
            geraakt = True
            if _zoek(s.get("uit", []), tekst):
                continue
            if "alleen_als" in s and not _zoek(s["alleen_als"], tekst):
                return None
            if "alleen_zenders" in s and not _zoek(s["alleen_zenders"], item["zender"]):
                continue
            if sleutel == "voetbal":
                # Sinds 19-12 alle live wedstrijden;
                # de belangrijke krijgen sub "belangrijk", zodat de app daarop kan filteren.
                ploegen = teams(item["sub"] or item["titel"])
                if self.belangrijk(tekst, ploegen, item["start"]):
                    return sleutel, "belangrijk"
                return (sleutel, None) if ploegen else None
            sub = next((k for k, p in s.get("sub", {}).items() if _zoek(p, tekst)), None)
            return sleutel, sub
        return None

    def herken(self, item):
        """Voegt sport, sub, soort, competitie en weergavetitel toe; None als het er niet in hoort."""
        gevonden = self.sport(item)
        if not gevonden:
            return None
        if item["live"]:
            soort = "live"
        elif item["eerste"] and re.search(self.samenvatting, f"{item['titel']} {item['sub']}", re.I):
            soort = "samenvatting"
        else:
            soort = None  # herhaling of onduidelijk: telt alleen mee als controle
        if soort == "samenvatting" and (self.sporten[gevonden[0]].get("samenvatting") is False
                                        or (gevonden[0] == "voetbal" and gevonden[1] != "belangrijk")):
            soort = None  # 19-12: anders tientallen samenvattingen van gewone wedstrijden
        comp, titel = splits(item)
        if re.fullmatch(r"\s*vs\.?\s*", titel, re.I):
            return None  # tvgids.nl: 'CBB: vs', de ploegen zijn nog niet ingevuld (30-12)
        ploegen = teams(item["sub"] or item["titel"])
        return {**item, "sport": gevonden[0], "sub_sport": gevonden[1], "soort": soort,
                "competitie": comp, "weergave": titel, "teams": [norm(t) for t in ploegen], "ploegen": ploegen}
