# Sport op tv

Laat zien welke sport er vandaag en de komende week op tv of op een stream is: dag, tijd en zender. GitHub werkt het elke twee uur bij (GitHub start geplande runs soms later), en de app haalt nieuwe data zelf op zodra je hem opent. De site is statisch (HTML, CSS en een beetje JS) en draait op GitHub Pages.

## Waar de gegevens vandaan komen

| Bron | Waarvoor | Telt als |
|---|---|---|
| Ziggo GO (programmagids van Ziggo) | alle sport op tv, met live-markering | officieel |
| tvgids.nl | dezelfde zenders, los van Ziggo | controle |
| NOS-livestreams (sitemap) | NOS Live-streams | officieel |
| Premier Padel (API van de site) | speelschema en stream per dag | officieel |
| UEFA | knock-outfase Champions League | wat en wanneer |
| WTA, UMB, World Nineball Tour, Formule 1 | Toernooien-scherm | wat en wanneer |

**Bevestigd:** het staat in Ziggo GO (of de NOS/Premier Padel voor hun eigen stream), en tvgids.nl spreekt het niet tegen. **⚠️ Onzeker:** tvgids.nl noemt een andere tijd, of het staat alleen in tvgids.nl. Ontbreekt een tijd, dan staat er "tijd volgt". Er wordt nooit iets ingevuld.

## Aanpassen

- `config/filters.json`: welke sporten (`standaard` = chip standaard aan, `volgorde` = volgorde van de chips), trefwoorden, wat eruit moet (geen snooker), en de voetbalregels (Ajax, klassiekers, Oranje, Europees, beker). Clubs en schrijfwijzen staan onder `voetbal.clubs`.
- `config/zenders.json`: zenders, bij welke dienst ze horen, wat gratis is en wat je standaard hebt (`heb_ik`). Op de site zelf kun je dit ook per apparaat wijzigen via het tandwieltje.

Na een wijziging in `config/` of `site/` publiceert GitHub de site vanzelf opnieuw.

## Handmatig bijwerken

- **Op GitHub:** tab *Actions* → *Bijwerken* → *Run workflow*.
- **Op de Mac:** `python3 run.py` in deze map. Dat schrijft `data/schedule.json` en `data/rapport.json`.
- **Tests:** `python3 -m unittest discover -s tests -t .`

## Als er iets misgaat

`data/rapport.json` laat per bron zien of hij werkte, hoeveel items hij gaf, en hoeveel conflicten er waren. Valt één bron uit, dan gaat de run door. Vallen alle gidsen uit, dan blijft de data van gisteren staan en toont de site "update mislukt". Is de data ouder dan 8 uur, dan zie je bovenaan een melding.

## Bekende gaten

- De tijden van Kozoom, biljart.tv en de Matchroom-streams staan niet in een bron die op te halen is. Die toernooien staan wel onder Toernooien, met "zender nog onbekend".
- Bij tv-toernooien zonder officiële kalender (zoals het WK darts) is de einddatum onbekend voorbij de horizon van de gids. De site toont dan "loopt door".
- KNVB Beker vanaf de kwartfinales werkt alleen als de ronde in de titel van de gids staat. Ajax en de klassiekers komen er altijd in.
