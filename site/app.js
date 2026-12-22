"use strict";
/* Ontwerp 1, het vertrekbord (22-12-2026). Eén lijst op tijd: links de tijd, rechts waar je het ziet.
   Geen klok (die staat op de telefoon), één zender per regel, geen "gratis". Alle zenders staan in het detailvel. */
const TZ = "Europe/Amsterdam";
const OPSLAG = "sportdashboard.bord.v1";
const DAGEN = 14;
const VERVERS = 10 * 60e3;
const OUD = 12 * 3600e3;   // daarna is de app niet meer up-to-date
const fmt = (o) => new Intl.DateTimeFormat("nl-NL", { timeZone: TZ, ...o });
const fTijd = fmt({ hour: "2-digit", minute: "2-digit" });
const fKort = fmt({ weekday: "short", day: "numeric", month: "short" });
const fLang = fmt({ weekday: "long", day: "numeric", month: "long" });
const fWd = fmt({ weekday: "short" });
const fTitel = fmt({ weekday: "long", day: "numeric", month: "short" });   // past zo op één regel naast de drie iconen
const fWeekdag = fmt({ weekday: "long" });
const fDagNr = fmt({ day: "numeric" });
const fSleutel = fmt({ year: "numeric", month: "2-digit", day: "2-digit" });

let data, filters, zenders, st;
const $ = (s) => document.querySelector(s);
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const hoofd = (t) => t.charAt(0).toUpperCase() + t.slice(1);

/* ---------- opslag ---------- */
function laadStand() {
  let s = {};
  try { s = JSON.parse(localStorage.getItem(OPSLAG)) || {}; } catch { /* privémodus */ }
  s.tab ??= "gids"; s.dag ??= null;
  s.sport ??= {}; s.diensten ??= {}; s.volg ??= { team: [], comp: [] };
  s.voetbalTop ??= false; s.kijkbaar ??= false; s.atp ??= true; s.biljart ??= true; s.pool ??= true;
  if (!Object.keys(s.sport).length) for (const oud of ["sportdashboard.proef.v1", "sportdashboard.v1"]) {   // eerdere sportkeuze overnemen
    try { const o = JSON.parse(localStorage.getItem(oud)); if (o?.sport) { s.sport = { ...o.sport }; if (o.volg) s.volg = o.volg; break; } } catch { /* niets */ }
  }
  for (const [k, v] of Object.entries(filters.sporten)) s.sport[k] ??= !!v.standaard;
  for (const [k, v] of Object.entries(zenders.diensten)) s.diensten[k] ??= v.heb_ik;
  return s;
}
const bewaar = () => { try { localStorage.setItem(OPSLAG, JSON.stringify(st)); } catch { /* niet onthouden */ } };

/* ---------- tijd ---------- */
const fUur = fmt({ hour: "2-digit", hourCycle: "h23" });
const sleutel = (d) => { const p = Object.fromEntries(fSleutel.formatToParts(d).map((x) => [x.type, x.value])); return p.year + p.month + p.day; };
function dagenVanaf(nu, n) {   // middag als anker: zomer- en wintertijd slaan geen dag over
  const s = sleutel(nu);
  return Array.from({ length: n }, (_, i) => new Date(Date.UTC(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6) + i, 11)));
}
const begin = (u) => new Date(u.start);
const eind = (u) => u.eind ? new Date(u.eind) : new Date(begin(u).getTime() + 2 * 3600e3);
const bezig = (u, nu) => !u.tijd_volgt && begin(u) <= nu && nu < eind(u);
const opStart = (a, b) => a.tijd_volgt - b.tijd_volgt || a.start.localeCompare(b.start);
// Een sportdag loopt van 7 tot 7 uur: de NBA om 02:00 hoort bij de avond ervoor.
const uur = (d) => parseInt(fUur.format(d), 10);
const isNacht = (u) => !u.tijd_volgt && uur(begin(u)) < 7;
const sportdag = (u) => sleutel(isNacht(u) ? new Date(begin(u).getTime() - 12 * 3600e3) : begin(u));
function duur(ms) {
  const m = Math.max(1, Math.round(ms / 60e3));
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} u${m % 60 ? " " + (m % 60) : ""}`;
}

/* ---------- namen ---------- */
// De gids levert Engelse namen ("Spanish Primera Division Soccer"). Kort en Nederlands; het blijft dezelfde competitie.
const COMP = [
  [/^(spanish )?primera division( soccer)?$/i, "LaLiga"], [/^laliga( highlights)?$/i, "LaLiga"],
  [/^dutch eerste divisie( soccer)?$/i, "Eerste Divisie"], [/^(vriendenloterij )?eredivisie( soccer| hoogtepunten)?$/i, "Eredivisie"],
  [/^uefa (champions|europa|conference) league$/i, (m, a) => hoofd(a.toLowerCase()) + " League"],
  [/^efl championship$/i, "Championship"], [/^pdc world darts championship$/i, "WK darts"],
  [/^uci cyclo-cross world cup$/i, "Wereldbeker veldrijden"], [/^fis alpine ski world cup$/i, "Alpineskiën"],
  [/^fis ski jumping$/i, "Schansspringen"], [/^fis nordic combined world cup$/i, "Noordse combinatie"],
  [/^fil world cup luge$/i, "Rodelen"], [/^fis snowboard world cup$/i, "Wereldbeker snowboard"],
  [/^fis freestyle skiing world cup$/i, "Wereldbeker freestyle"],
  [/^(ehf )?european women's handball championship( highlights)?$/i, "EK handbal vrouwen"],
  [/^italian super cup$/i, "Italiaanse Supercup"], [/^turkish super cup$/i, "Turkse Supercup"],
  [/^afc champions league elite$/i, "Aziatische Champions League"], [/^primeira liga$/i, "Liga Portugal"],
  [/^wereldbeker .+ \([mv]\)$/i, "Wereldbeker veldrijden"], [/^fis alpine skiing$/i, "Alpineskiën"], [/^fis cross-country skiing world cup$/i, "Langlaufen"], [/^ibu biathlon world cup$/i, "Biatlon"],
  [/^speed skating$/i, "Schaatsen"], [/^(live: )?college football$/i, "College football"], [/^college basketball$/i, "College basketbal"],
  [/^w?tgl golf$/i, "TGL golf"], [/^cfp quarterfinal at the (vrbo |goodyear |chick-fil-a )?(.*?)( classic)?$/i, "College football, kwartfinale $2"],
  [/^schaatsen (?=.)/i, ""], [/^(.*) international tennis$/i, "$1 International"], [/^nfl$/i, "NFL"], [/^nhl$/i, "NHL"],
];
function compNaam(c) {
  let t = String(c || "").replace(/^20\d\d\s+/, "").replace(/\s+soccer$/i, "").trim();
  for (const [re, n] of COMP) if (re.test(t)) return t.replace(re, n);
  return t;
}
const isWedstrijd = (u) => /\s[-–]\s/.test(u.titel || "") && !["wielrennen", "wintersport"].includes(u.sport);
const klein = (t) => t.replace(/\b(Mannen|Vrouwen|Run|Ronde|Kwalificaties?|Afdaling|Finale|Finales|Kwartfinales|Sprint|Massastart|Klassiek)\b/g, (w) => w.toLowerCase());
function splits(u) {   // "Halve finale: A - B" -> ["A - B", "Halve finale"]; ESPN zet er soms NL of Christmas voor
  const m = /^(.*?): (.*\s[-–]\s.*)$/.exec(u.titel || "");
  return m ? [m[2], /^(NL|Christmas)$/.test(m[1]) ? "" : m[1]] : [u.titel || "", ""];
}
function ski(u) {   // "Courchevel: Slalom: Run 1: Vrouwen" -> "Slalom, run 1, vrouwen" met Courchevel eronder
  const [plaats, ...rest] = u.titel.split(/:\s*|\s-\s/).map((x) => x.trim());
  const wat = klein(rest.join(", ").replace(/\bHS ?\d+\b[, ]*/g, "").replace(/(Run \d) /g, "$1, ").replace(/\s+(Mannen|Vrouwen)(?=,|$)/g, ", $1")).replace(/^[, ]+/, "").replace(/(,\s*)+/g, ", ");
  const comp = compNaam(u.competitie);
  // alleen "Mannen" of "Vrouwen, kwalificatie" zegt niet welke sport het is
  return !wat || /^(mannen|vrouwen)\b/.test(wat) ? [[comp, wat].filter(Boolean).join(", "), plaats] : [hoofd(wat), `${comp}, ${plaats}`];
}
function koppen(u) {   // [groot, klein]
  const comp = compNaam(u.competitie);
  if (u.sport === "wintersport" && /:/.test(u.titel)) return ski(u);
  if (u.sport === "wielrennen") {
    const t = `${u.competitie} ${u.titel}`, wie = /\(v\)|vrouwen/i.test(t) ? "vrouwen" : /\(m\)|mannen/i.test(t) ? "mannen" : "";
    const plaats = (/^Wereldbeker (.+?) \([mv]\)/.exec(u.competitie) || /cyclo-?cross/i.test(u.competitie) && /^(.+?)(?::| -) /.exec(u.titel) || [])[1];
    if (plaats) return [`Veldrijden ${plaats}${wie ? ", " + wie : ""}`, "Wereldbeker"];
  }
  if (u.sport === "handbal" && isWedstrijd(u)) return [u.titel, `Handbal, ${comp}`];
  if (isWedstrijd(u)) { const [w, voor] = splits(u); return [w, voor ? `${comp}, ${voor.charAt(0).toLowerCase() === voor.charAt(0) || /Bowl/.test(voor) ? voor : klein(voor).replace(/^./, (x) => x.toLowerCase())}` : comp]; }
  if (u.sport === "schaatsen" && comp === "Schaatsen" && u.titel) return [u.titel.replace(/^OK (?=NK)/, ""), "Schaatsen"];
  if (!comp || (comp === "NOS Sport" && u.titel)) return [u.titel, ""];
  return [comp.replace(/^OK (?=NK)/, ""), u.titel && compNaam(u.titel) !== comp ? hoofd(klein(u.titel.replace(/^Dag \d+: /, ""))) : ""];
}
// "Raymond van Barneveld" -> "Van Barneveld"; de volle namen staan in het detailvel
const achternaam = (n) => { const d = n.trim().split(/\s+/); return hoofd(d.length > 1 ? d.slice(1).join(" ") : n); };
const partijKort = (p) => p.split(" – ").map(achternaam).join(" - ");
const teams = (u) => isWedstrijd(u) ? splits(u)[0].split(/\s+[-–]\s+/).map((t) => t.trim()).filter(Boolean) : [];
const sportNaam = (k) => filters.sporten[k]?.naam ?? k;
const kortZender = (z) => z.replace(/\s*\(.*\)$/, "");
const kanaal = (z) => zenders.zenders[z]?.kanaal;
const BRON = { ziggogo: "Ziggo GO", tvgids: "tvgids.nl", nos: "NOS", padel: "Premier Padel", viaplay: "Viaplay",
  ziggosport: "ziggosport.nl", premierleague: "de Premier League", eredivisie: "het eredivisieschema", nhl: "de NHL" };
// Viaplay TV en TV+ zenden meestal hetzelfde uit: samen één zender, "Viaplay".
const zenderNaam = (z) => kortZender(z).replace(/^Viaplay TV\+?$/, "Viaplay").replace("NOS Live", "NOS");
function zenderKeus(u) {   // één zender: eerst wat je zelf hebt, dan wat een kanaalnummer heeft
  const p = (z) => (st.diensten[zenders.zenders[z]?.dienst] === false ? 2 : 0) + (kanaal(z) ? 0 : 1);
  return [...u.zenders].sort((a, b) => p(a) - p(b))[0];
}
const alleZenders = (u) => u.zenders.filter((z) => !(z === "Viaplay TV+" && u.zenders.includes("Viaplay TV")));

/* ---------- filters ---------- */
function volgorde() {
  const alle = Object.keys(filters.sporten), vast = (filters.volgorde ?? []).filter((k) => alle.includes(k));
  return [...vast, ...alle.filter((k) => !vast.includes(k))];
}
const gevolgd = (u) => teams(u).some((t) => st.volg.team.includes(t)) || st.volg.comp.includes(compNaam(u.competitie));
const isTop = (u) => u.sub === "belangrijk";
function zichtbaar(u) {
  if (!st.sport[u.sport] && !gevolgd(u)) return false;
  if (u.sport === "voetbal" && st.voetbalTop && !isTop(u) && !gevolgd(u)) return false;
  if (u.sport === "tennis" && u.sub === "atp" && !st.atp) return false;
  if (u.sport === "biljart" && (u.sub === "pool" ? !st.pool : !st.biljart)) return false;
  return true;
}
const kijkbaar = (u) => u.zenders.some((z) => { const d = zenders.zenders[z]?.dienst; return !d || st.diensten[d]; });
const lopend = (nu) => data.uitzendingen.filter((u) => u.tijd_volgt || eind(u) > nu);

/* ---------- rijen ---------- */
function bordje(u) {
  const z = zenderKeus(u);
  if (!z) return '<span class="kan open">?</span><small>onbekend</small>';
  const nr = kanaal(z);
  return nr ? `<span class="kan">${nr}</span><small>${esc(zenderNaam(z))}</small>` : `<span class="kan open">${esc(zenderNaam(z))}</span>`;
}
function rij(u, nu, metDag = false) {
  const live = u.soort === "live" && bezig(u, nu);
  const [boven, onder] = koppen(u);
  const regel = [onder || (boven === sportNaam(u.sport) ? "" : sportNaam(u.sport))];
  if (u.aftrap && new Date(u.aftrap) - begin(u) >= 5 * 60e3) regel.push(`${u.sport === "voetbal" ? "aftrap" : "begint"} ${fTijd.format(new Date(u.aftrap))}`);
  if (u.soort === "samenvatting") regel.push("samenvatting");
  const partijen = u.partijen?.length ? u.partijen.map(partijKort).join(", ") : u.sport === "darts" && u.soort === "live" ? "Partijen nog niet bekend" : "";
  return `<button type="button" class="rij${live ? " live" : ""}${st.kijkbaar && u.zenders.length && !kijkbaar(u) ? " uit" : ""}" data-id="${esc(u.id)}">
    <span class="tijd">${metDag ? `<small>${esc(fWd.format(begin(u)))}</small>` : ""}${u.tijd_volgt ? "volgt" : fTijd.format(begin(u))}</span>
    <span class="wat"><b>${esc(boven)}${gevolgd(u) ? '<i class="ster" aria-label="gevolgd"> ★</i>' : ""}</b>
      <small>${esc(regel.filter(Boolean).join(", "))}${live ? `<em>${regel.filter(Boolean).length ? ", " : ""}nog ${duur(eind(u) - nu)}</em>` : ""}</small>
      ${partijen ? `<small class="partijen-kort">${esc(partijen)}</small>` : ""}
      ${u.status === "onzeker" ? `<small class="onzeker">${esc(twijfel(u))}</small>` : ""}</span>
    <span class="waar">${bordje(u)}</span>
  </button>`;
}
const twijfel = (u) => u.afwijking === "zender nog onbekend" ? "Zender nog onbekend" : `Onzeker: ${u.afwijking || "bronnen verschillen"}`;

/* ---------- schermen ---------- */
const blok = (naam, l, nu, klas = "") => l.length ? `<section class="blok ${klas}"><h2>${esc(naam)}</h2>${l.map((u) => rij(u, nu)).join("")}</section>` : "";
function gids(nu) {
  const vandaagS = sleutel(nu), dagS = st.dag && st.dag >= vandaagS ? st.dag : vandaagS, vandaag = dagS === vandaagS;
  const alle = lopend(nu).filter(zichtbaar).sort(opStart), items = alle.filter((u) => sportdag(u) === dagS);
  const datum = dagenVanaf(nu, DAGEN + 1), i = datum.findIndex((d) => sleutel(d) === dagS);
  const kort = (d) => fWd.format(d).replace(".", "");
  // wat gisteren begon en nog loopt, of vannacht nog komt
  const eerder = vandaag ? alle.filter((u) => sportdag(u) < vandaagS) : [];
  const live = vandaag ? [...eerder, ...items].filter((u) => u.soort === "live" && bezig(u, nu)) : [];
  const rest = items.filter((u) => !live.includes(u));
  const overdag = rest.filter((u) => u.tijd_volgt || (!isNacht(u) && uur(begin(u)) < 18));
  const avond = rest.filter((u) => !u.tijd_volgt && uur(begin(u)) >= 18), nacht = rest.filter(isNacht);
  const h = blok("Nu bezig", live, nu, "nu") + blok("Vannacht", eerder.filter((u) => !live.includes(u)), nu)
    + blok("Overdag", overdag, nu) + blok(vandaag ? "Vanavond" : "Avond", avond, nu)
    + blok(`Nacht van ${kort(datum[i])} op ${kort(datum[i + 1])}`, nacht, nu);
  return (h ? `<div class="blokken">${h}</div>` : `<p class="leeg-tekst">${vandaag ? "Vandaag niets meer" : "Niets"} voor deze sporten. Tik op Alles of kies een andere dag.</p>`) + dagKnoppen(nu, dagS);
}
function dagKnoppen(nu, dagS) {   // onderaan: links terug, rechts verder
  const d = dagenVanaf(nu, DAGEN), i = d.findIndex((x) => sleutel(x) === dagS);
  const knop = (j, kant) => d[j] && i >= 0 ? `<button type="button" class="verder ${kant}" data-dag="${sleutel(d[j])}">${kant === "terug" ? "‹ " : ""}${j ? esc(hoofd(fWeekdag.format(d[j])) + " " + fDagNr.format(d[j])) : "Vandaag"}${kant === "terug" ? "" : " ›"}</button>` : "";
  return `<nav class="bladeren" aria-label="Vorige en volgende dag">${knop(i - 1, "terug")}${knop(i + 1, "heen")}</nav>`;
}

function perDag(items, nu, leeg) {
  if (!items.length) return `<p class="leeg-tekst">${leeg}</p>`;
  const dagen = new Map();
  for (const u of items.sort(opStart)) { const k = sleutel(begin(u)); if (!dagen.has(k)) dagen.set(k, []); dagen.get(k).push(u); }
  const vandaagS = sleutel(nu), morgenS = sleutel(dagenVanaf(nu, 2)[1]);
  return [...dagen.entries()].map(([k, l]) => {
    const naam = k === vandaagS ? "Vandaag" : k === morgenS ? "Morgen" : hoofd(fLang.format(begin(l[0])));
    return blok(naam, l, nu);
  }).join("");
}

function mijn(nu) {
  const items = lopend(nu).filter((u) => gevolgd(u) || isTop(u));
  const volg = [...st.volg.team.map((t) => ["team", t]), ...st.volg.comp.map((c) => ["comp", c])];
  const lijstVolg = volg.length
    ? `<div class="chips-raster">${volg.map(([s, n]) => `<button type="button" class="chip" aria-pressed="true" data-ontvolg="${s}|${esc(n)}">★ ${esc(n)} ✕</button>`).join("")}</div>`
    : '<p class="uitleg">Tik op een uitzending en kies Volg. Ajax, de klassiekers, Oranje en Europees voetbal staan hier altijd.</p>';
  return `${lijstVolg}
    ${perDag(items, nu, "Niets van wat je volgt in de komende 14 dagen.")}`;
}

function zoekResultaat(nu, q) {
  const w = q.toLowerCase().split(/\s+/).filter(Boolean);
  const hit = (u) => { const t = [u.titel, u.competitie, compNaam(u.competitie), ...koppen(u), sportNaam(u.sport), ...(u.partijen || []), ...u.zenders].join(" ").toLowerCase(); return w.every((x) => t.includes(x)); };
  return perDag(lopend(nu).filter(hit), nu, `Niets gevonden voor “${esc(q)}” in de komende 14 dagen.`);
}

function periode(t) {
  const a = new Date(t.start + "T12:00:00Z"), b = new Date(t.eind + "T12:00:00Z"), f = fmt({ day: "numeric", month: "short" });
  if (t.eind_onbekend) return `vanaf ${f.format(a)}`;
  return t.start === t.eind ? f.format(a) : `${f.format(a)} – ${f.format(b)}`;
}
function toernooien(nu) {
  const l = data.toernooien.filter((t) => st.sport[t.sport]);
  if (!l.length) return '<p class="leeg-tekst">Geen toernooien voor deze sporten.</p>';
  return l.map((t) => {
    const a = new Date(t.start + "T00:00:00"), b = new Date(t.eind + "T23:59:59");
    let verloop = "";
    if (t.lopend && !t.eind_onbekend && b > a) {
      const dagen = Math.round((b - a) / 864e5), nr = Math.min(dagen, Math.floor((nu - a) / 864e5) + 1);
      verloop = `<div class="verloop"><span>dag ${nr} van ${dagen}</span><span class="balk" style="--p:${Math.round(nr / dagen * 100)}%"><i></i></span></div>`;
    }
    const z = t.zenders.length ? [...new Set(t.zenders.map(zenderNaam))].join(", ") : "zender nog onbekend";
    return `<button type="button" class="tn" data-tn="${esc(t.id)}">
      <span class="naam">${esc(compNaam(t.naam))}${t.lopend ? '<span class="label">bezig</span>' : ""}</span>
      <span class="info">${esc([sportNaam(t.sport), periode(t), t.plaats, z].filter(Boolean).join(", "))}</span>
      ${verloop}</button>`;
  }).join("");
}

/* ---------- kop, dagen en sporten ---------- */
const GIDSNAAM = { ziggogo: "Ziggo GO", tvgids: "tvgids.nl", nos: "NOS", viaplay: "Viaplay", ziggosport: "ziggosport.nl", "padel-schema": "Premier Padel" };
const moment = (d, nu) => sleutel(d) === sleutel(nu) ? fTijd.format(d) : `${fKort.format(d)} ${fTijd.format(d)}`;
// Eén klein icoon naast zoeken (22-12-2026): groen vinkje, of oranje uitroepteken na 12 uur. Tikken geeft de uitleg.
function versheid(nu) {
  const b = data.bijgewerkt ? new Date(data.bijgewerkt) : null;
  const goed = (x) => data.laatst_goed?.[x] ? new Date(data.laatst_goed[x]) : null;
  const uit = (data.bronnen_uitgevallen || []).filter((x) => GIDSNAAM[x]).map((x) => ({ naam: GIDSNAAM[x], sinds: goed(x) }));
  const oud = (d) => !d || nu - d > OUD;
  return { b, uit, ok: !oud(b) && !uit.some((x) => oud(x.sinds)) };
}
const IKOON_OK = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="m8.3 12.3 2.6 2.6 4.8-5.3"/></svg>';
const IKOON_OUD = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.8v5M12 16v.1"/></svg>';
function standVel() {
  const nu = new Date(), v = versheid(nu);
  openVel(`<h2 id="vel-titel">${v.ok ? "Up-to-date" : "Niet up-to-date"}</h2>
    <div class="regel"><span>Laatst goed bijgewerkt</span><span>${v.b ? moment(v.b, nu) : "onbekend"}</span></div>
    ${v.uit.map((x) => `<div class="regel"><span>${esc(x.naam)} niet bereikbaar</span><span>${x.sinds ? `stand van ${moment(x.sinds, nu)}` : "geen gegevens"}</span></div>`).join("")}
    ${v.uit.length ? '<p class="uitleg">Van deze bron zie je de laatste goede gegevens.</p>' : ""}
    ${v.ok ? "" : '<p class="uitleg">Tijden en zenders kunnen intussen veranderd zijn.</p>'}`);
}
function tekenKop(nu) {
  const tab = st.tab, vandaagS = sleutel(nu), dagS = st.dag && st.dag >= vandaagS ? st.dag : vandaagS;
  const dagD = dagenVanaf(nu, DAGEN).find((d) => sleutel(d) === dagS) || nu;
  $("#titel").textContent = st.zoek ? "Zoeken" : tab === "mijn" ? "Wat je volgt" : tab === "toernooien" ? "Toernooien" : hoofd(fTitel.format(dagD));
  const v = versheid(nu), k = $("#stand-knop");
  k.hidden = false; k.classList.toggle("oud", !v.ok); k.innerHTML = v.ok ? IKOON_OK : IKOON_OUD;
  k.setAttribute("aria-label", v.ok ? "Up-to-date" : "Niet up-to-date");
  document.querySelectorAll(".tabbalk button").forEach((x) => x.setAttribute("aria-selected", x.dataset.tab === tab && !st.zoek));

  const dagen = $("#dagen");
  dagen.hidden = tab !== "gids" || !!st.zoek;
  if (!dagen.hidden) {
    const items = lopend(nu).filter(zichtbaar);
    dagen.innerHTML = dagenVanaf(nu, DAGEN).map((d, i) => {
      const s = sleutel(d), n = items.filter((u) => sportdag(u) === s).length;
      const naam = fWd.format(d).replace(".", "");
      return `<button type="button" class="dag${n ? "" : " leeg"}" data-dag="${s}" aria-pressed="${s === dagS}"><b>${naam}</b><span>${fDagNr.format(d)}</span></button>`;
    }).join("");
    const gekozen = dagen.querySelector('[aria-pressed="true"]');
    if (gekozen) dagen.scrollLeft = Math.max(0, gekozen.offsetLeft - dagen.clientWidth / 2 + gekozen.offsetWidth / 2);
  }

  const f = $("#filters");
  f.hidden = tab === "mijn" || !!st.zoek;
  if (!f.hidden) {
    const metIets = new Set((tab === "toernooien" ? data.toernooien : lopend(nu)).map((u) => u.sport));
    const sporten = volgorde().filter((k) => metIets.has(k));   // een sport zonder uitzendingen verdwijnt vanzelf
    const alles = sporten.every((k) => st.sport[k]);
    f.innerHTML = `<button type="button" class="chip" aria-pressed="${alles}" data-actie="alles">Alles</button>`
      + sporten.map((k) => `<button type="button" class="chip" aria-pressed="${!!st.sport[k]}" data-sport="${k}">${esc(sportNaam(k))}</button>`).join("");
  }
}

function teken() {
  const nu = new Date();
  tekenKop(nu);
  const scherm = st.zoek ? () => zoekResultaat(nu, st.zoek) : { gids, mijn, toernooien }[st.tab] ?? gids;
  $("#inhoud").innerHTML = st.zoek && st.zoek.length < 2 ? '<p class="leeg-tekst">Typ een team, speler, competitie of zender.</p>' : scherm(nu);
}

/* ---------- vel: details en instellingen ---------- */
const vel = $("#vel");
function openVel(html) { $("#vel-inhoud").innerHTML = html; if (!vel.open) vel.showModal(); }
vel.addEventListener("click", (e) => { if (e.target === vel) vel.close(); });

function detail(u) {
  const nu = new Date(), [boven, onder] = koppen(u);
  const tijd = u.tijd_volgt ? "tijd volgt" : `${fTijd.format(begin(u))}${u.eind ? " tot " + fTijd.format(eind(u)) : ""}`;
  const zRegels = alleZenders(u).map((z) => `<div class="regel"><span>${esc(zenderNaam(z))}${u.vanaf?.[z] ? `, vanaf ${esc(u.vanaf[z])}` : ""}</span><span>${kanaal(z) ? `kanaal ${kanaal(z)}` : z === "Viaplay" ? "in de app" : "online"}</span></div>`).join("")
    || '<p class="uitleg">Nog geen bron noemt de zender.</p>';
  const status = u.status === "onzeker" ? `${esc(twijfel(u))}. Gevonden bij ${esc(u.bronnen.map((b) => BRON[b] || b).join(", ").replace(/, ([^,]*)$/, " en $1"))}.` : `Bevestigd door ${u.bronnen.map((b) => BRON[b] || b).join(", ").replace(/, ([^,]*)$/, " en $1")}.`;
  const tms = teams(u), comp = compNaam(u.competitie);
  const volgKnop = (soort, naam) => { const aan = st.volg[soort].includes(naam);
    return `<button type="button" class="knop" aria-pressed="${aan}" data-volg="${soort}|${esc(naam)}">${aan ? "★ Je volgt" : "☆ Volg"} ${esc(naam)}</button>`; };
  openVel(`<h2 id="vel-titel">${esc(boven)}</h2>
    <p class="sub">${esc([sportNaam(u.sport), onder].filter(Boolean).join(", "))}</p>
    <div class="regel"><span>${esc(hoofd(fLang.format(begin(u))))}</span><span>${tijd}</span></div>
    ${u.soort === "live" && bezig(u, nu) ? `<div class="regel"><span><span class="live-stip"></span>Nu live</span><span>nog ${duur(eind(u) - nu)}</span></div>` : ""}
    ${u.aftrap && u.aftrap !== u.start ? `<div class="regel"><span>${u.sport === "voetbal" ? "Aftrap" : "Begin"}</span><span>${fTijd.format(new Date(u.aftrap))}</span></div>` : ""}
    <h3>Waar te zien</h3>${zRegels}
    ${!u.partijen?.length && u.sport === "darts" ? '<p class="uitleg">De partijen zet Viaplay online zodra het speelschema bekend is, meestal twee tot drie dagen vooruit.</p>' : ""}
    ${u.partijen?.length ? `<h3>Partijen, in deze volgorde</h3><ol class="partijen">${u.partijen.map((p) => `<li>${esc(p)}</li>`).join("")}</ol>` : ""}
    <p class="uitleg">${status}${u.bewaard ? ` Uit de laatste goede stand, van ${moment(new Date(u.bewaard), nu)}.` : ""}</p>
    <div class="knoppen">
      ${u.tijd_volgt ? "" : `<button type="button" class="knop vol" data-agenda="${esc(u.id)}">Zet in agenda</button>`}
      ${tms.map((t) => volgKnop("team", t)).join("")}
      ${comp ? volgKnop("comp", comp) : ""}
    </div>`);
}

function toernooiVel(t) {
  const nu = new Date(), perId = new Map(data.uitzendingen.map((u) => [u.id, u]));
  const uitz = t.uitzendingen.map((id) => perId.get(id)).filter((u) => u && (u.tijd_volgt || eind(u) > nu));
  openVel(`<h2 id="vel-titel">${esc(compNaam(t.naam))}</h2>
    <p class="sub">${esc([sportNaam(t.sport), periode(t), t.plaats].filter(Boolean).join(", "))}</p>
    ${uitz.length ? uitz.sort(opStart).map((u) => rij(u, nu, true)).join("") : '<p class="leeg-tekst">Nog geen uitzendingen in de gids.</p>'}`);
}

function instellingen() {
  const schakel = (tekst, aan, actie) => `<label class="schakel"><span>${esc(tekst)}</span><input type="checkbox" data-zet="${actie}" ${aan ? "checked" : ""}></label>`;
  const b = data.bijgewerkt && new Date(data.bijgewerkt);
  openVel(`<h2 id="vel-titel">Instellingen</h2>
    <h3>Sporten</h3>
    <div class="chips-raster">${volgorde().map((k) => `<button type="button" class="chip" aria-pressed="${!!st.sport[k]}" data-sport="${k}">${esc(sportNaam(k))}</button>`).join("")}</div>
    <h3>Binnen een sport</h3>
    ${schakel("Voetbal: alleen belangrijke wedstrijden", st.voetbalTop, "voetbalTop")}
    ${schakel("Tennis: ATP", st.atp, "atp")}
    ${schakel("Biljart: driebanden", st.biljart, "biljart")}
    ${schakel("Biljart: pool", st.pool, "pool")}
    <h3>Wat ik kan kijken</h3>
    ${schakel("Maak grijs wat ik niet kan kijken", st.kijkbaar, "kijkbaar")}
    ${Object.entries(zenders.diensten).map(([k, d]) => schakel(d.naam, st.diensten[k], "dienst:" + k)).join("")}
    <h3>Als app op je iPhone</h3>
    <p class="uitleg">Open deze pagina in Safari, tik op Deel en kies Zet op beginscherm. Dan opent hij als eigen app, zonder adresbalk.</p>
    <h3>Gegevens</h3>
    <p class="uitleg">${b ? `Bijgewerkt ${esc(fLang.format(b))} om ${fTijd.format(b)}. ` : ""}Ongeveer elk uur nieuwe gegevens, 14 dagen vooruit.</p>`);
}

/* ---------- agenda ---------- */
const icsTijd = (d) => d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
const icsTekst = (t) => String(t).replace(/\\/g, "\\\\").replace(/[,;]/g, (c) => "\\" + c).replace(/\n/g, "\\n");
function agenda(u) {
  const [boven, onder] = koppen(u);
  const waar = alleZenders(u).map((z) => zenderNaam(z) + (kanaal(z) ? " " + kanaal(z) : "")).join(", ");
  const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//sportdashboard//NL", "CALSCALE:GREGORIAN", "BEGIN:VEVENT",
    `UID:${u.id}@sportdashboard`, `DTSTAMP:${icsTijd(new Date())}`, `DTSTART:${icsTijd(begin(u))}`, `DTEND:${icsTijd(eind(u))}`,
    `SUMMARY:${icsTekst(boven)}`, `LOCATION:${icsTekst(waar)}`, `DESCRIPTION:${icsTekst([sportNaam(u.sport), onder].filter(Boolean).join(", "))}`,
    "BEGIN:VALARM", "TRIGGER:-PT15M", "ACTION:DISPLAY", `DESCRIPTION:${icsTekst(boven)}`, "END:VALARM",
    "END:VEVENT", "END:VCALENDAR"].join("\r\n");
  // iPhone: een data-link met text/calendar opent "Voeg toe aan agenda"; elders een download.
  if (/iPhone|iPad/.test(navigator.userAgent)) { location.href = "data:text/calendar;charset=utf-8," + encodeURIComponent(ics); return; }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([ics], { type: "text/calendar" }));
  a.download = (boven || "sport").replace(/[^\w\- ]+/g, "").slice(0, 60) + ".ics";
  document.body.append(a); a.click(); a.remove();
}

/* ---------- interactie ---------- */
function zetDag(s) { st.dag = s; bewaar(); teken(); scrollTo(0, 0); }
document.addEventListener("click", (e) => {
  const t = e.target.closest("[data-tab],[data-dag],[data-sport],[data-actie],[data-id],[data-tn],[data-volg],[data-ontvolg],[data-agenda]");
  if (!t) return;
  const d = t.dataset;
  if (d.tab) { if (d.tab === "gids" && st.tab === "gids") st.dag = null;   // nog eens op Gids: terug naar vandaag
    st.tab = d.tab; st.zoek = ""; $("#zoekbalk").hidden = true; bewaar(); teken(); scrollTo(0, 0); }
  else if (d.dag) zetDag(d.dag);
  else if (d.sport) { st.sport[d.sport] = !st.sport[d.sport]; bewaar(); teken(); if (vel.open && $("#vel-titel")?.textContent === "Instellingen") instellingen(); }
  else if (d.actie === "alles") { const aan = !volgorde().every((k) => st.sport[k]); volgorde().forEach((k) => (st.sport[k] = aan)); bewaar(); teken(); }
  else if (d.actie === "instellingen") instellingen();
  else if (d.id) { const u = data.uitzendingen.find((x) => x.id === d.id); if (u) detail(u); }
  else if (d.tn) { const tn = data.toernooien.find((x) => x.id === d.tn); if (tn) toernooiVel(tn); }
  else if (d.volg || d.ontvolg) {
    const [soort, naam] = (d.volg || d.ontvolg).split("|"), l = st.volg[soort];
    const i = l.indexOf(naam); i >= 0 ? l.splice(i, 1) : l.push(naam);
    bewaar(); teken();
    if (d.volg) { t.setAttribute("aria-pressed", i < 0); t.textContent = `${i < 0 ? "★ Je volgt" : "☆ Volg"} ${naam}`; }
  } else if (d.agenda) { const u = data.uitzendingen.find((x) => x.id === d.agenda); if (u) agenda(u); }
});
vel.addEventListener("change", (e) => {
  const z = e.target.dataset.zet; if (!z) return;
  if (z.startsWith("dienst:")) st.diensten[z.slice(7)] = e.target.checked; else st[z] = e.target.checked;
  bewaar(); teken();
});
$("#instellingen-knop").addEventListener("click", instellingen);
$("#stand-knop").addEventListener("click", standVel);
$("#zoek-knop").addEventListener("click", () => { $("#zoekbalk").hidden = false; st.zoek = st.zoek || " "; teken(); $("#zoekveld").focus(); });
$("#zoek-sluit").addEventListener("click", () => { $("#zoekbalk").hidden = true; $("#zoekveld").value = ""; st.zoek = ""; teken(); });
$("#zoekveld").addEventListener("input", (e) => { st.zoek = e.target.value.trim() || " "; teken(); });

// vegen over de lijst: volgende of vorige dag (zoals door de dagen schuiven bij FotMob)
let veeg = null;
$("#inhoud").addEventListener("touchstart", (e) => { if (st.tab === "gids" && !st.zoek) veeg = { x: e.touches[0].clientX, y: e.touches[0].clientY }; }, { passive: true });
$("#inhoud").addEventListener("touchend", (e) => {
  if (!veeg) return;
  const dx = e.changedTouches[0].clientX - veeg.x, dy = e.changedTouches[0].clientY - veeg.y; veeg = null;
  if (Math.abs(dx) < 70 || Math.abs(dy) > Math.abs(dx) * 0.6) return;
  const nu = new Date(), d = dagenVanaf(nu, DAGEN).map(sleutel), s = st.dag && st.dag >= d[0] ? st.dag : d[0], i = d.indexOf(s) + (dx < 0 ? 1 : -1);
  if (i >= 0 && i < d.length) zetDag(d[i]);
});

/* ---------- gegevens ---------- */
// De gegevens komen van andere sites. sport, id, soort en status belanden in de opmaak, dus daar mogen alleen letters, cijfers en
// streepjes in; alle andere tekst gaat bij het tekenen door esc().
const code = (t) => (t == null ? t : String(t).replace(/[^\w-]/g, ""));
const veilig = (d) => {
  for (const u of [...(d.uitzendingen ?? []), ...(d.toernooien ?? [])]) for (const k of ["sport", "id", "soort", "status"]) if (k in u) u[k] = code(u[k]);
  return d;
};
const haal = (p) => fetch(p, { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(p); return r.json(); }).then(veilig);
let laatst = 0;
async function ververs() {
  if (Date.now() - laatst < 60e3) return;
  laatst = Date.now();
  try { const n = await haal("data/schedule.json"); if (n.bijgewerkt !== data.bijgewerkt) { data = n; teken(); } } catch { /* offline */ }
}
(async function start() {
  try { [data, filters, zenders] = await Promise.all([haal("data/schedule.json"), haal("config/filters.json"), haal("config/zenders.json")]); }
  catch { $("#inhoud").innerHTML = '<p class="leeg-tekst">De gegevens konden niet worden geladen.</p>'; return; }
  st = laadStand(); st.zoek = ""; st.dag = null; bewaar();   // openen is altijd vandaag
  laatst = Date.now();
  teken();
  setInterval(teken, 30e3);
  setInterval(ververs, VERVERS);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { teken(); ververs(); } });
})();
