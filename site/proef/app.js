"use strict";
/* Proef 19-12-2026: mooier, duidelijker en verder vooruit kijken. Zelfde data als de app (../data, ../config). */

const TZ = "Europe/Amsterdam";
const OPSLAG = "sportdashboard.proef.v1";
const DAGEN = 14;
const VERVERS = 10 * 60e3;
const OUD = 4 * 3600e3;
const fmt = (o) => new Intl.DateTimeFormat("nl-NL", { timeZone: TZ, ...o });
const fTijd = fmt({ hour: "2-digit", minute: "2-digit" });
const fKort = fmt({ weekday: "short", day: "numeric", month: "short" });
const fLang = fmt({ weekday: "long", day: "numeric", month: "long" });
const fWd = fmt({ weekday: "short" });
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
  s.tab ??= "gids"; s.dag ??= null; s.groep ??= "tijd";
  s.sport ??= {}; s.diensten ??= {}; s.volg ??= { team: [], comp: [] };
  s.voetbalTop ??= false; s.kijkbaar ??= false; s.atp ??= true; s.biljart ??= true; s.pool ??= true;
  for (const [k, v] of Object.entries(filters.sporten)) s.sport[k] ??= !!v.standaard;
  for (const [k, v] of Object.entries(zenders.diensten)) s.diensten[k] ??= v.heb_ik;
  return s;
}
const bewaar = () => { try { localStorage.setItem(OPSLAG, JSON.stringify(st)); } catch { /* niet onthouden */ } };

/* ---------- tijd ---------- */
const sleutel = (d) => { const p = Object.fromEntries(fSleutel.formatToParts(d).map((x) => [x.type, x.value])); return p.year + p.month + p.day; };
function dagenVanaf(nu, n) {   // middag als anker: zomer- en wintertijd slaan geen dag over
  const s = sleutel(nu);
  return Array.from({ length: n }, (_, i) => new Date(Date.UTC(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6) + i, 11)));
}
const begin = (u) => new Date(u.start);
const eind = (u) => u.eind ? new Date(u.eind) : new Date(begin(u).getTime() + 2 * 3600e3);
const bezig = (u, nu) => !u.tijd_volgt && begin(u) <= nu && nu < eind(u);
const opStart = (a, b) => a.tijd_volgt - b.tijd_volgt || a.start.localeCompare(b.start);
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
  [/^uci cyclo-cross world cup$/i, "Wereldbeker veldrijden"], [/^fis alpine ski world cup$/i, "Wereldbeker alpineskiën"],
  [/^fis ski jumping$/i, "Schansspringen"], [/^fis nordic combined world cup$/i, "Noordse combinatie"],
  [/^fil world cup luge$/i, "Wereldbeker rodelen"], [/^fis snowboard world cup$/i, "Wereldbeker snowboard"],
  [/^fis freestyle skiing world cup$/i, "Wereldbeker freestyle"],
  [/^(ehf )?european women's handball championship( highlights)?$/i, "EK handbal vrouwen"],
  [/^wtgl golf$/i, "TGL golf"], [/^nfl$/i, "NFL"], [/^nhl$/i, "NHL"],
];
function compNaam(c) {
  let t = String(c || "").replace(/^20\d\d\s+/, "").replace(/\s+soccer$/i, "").trim();
  for (const [re, n] of COMP) if (re.test(t)) return t.replace(re, n);
  return t;
}
const isWedstrijd = (u) => /\s[-–]\s/.test(u.titel || "");
function koppen(u) {
  const comp = compNaam(u.competitie);
  if (isWedstrijd(u) || !comp) return [u.titel || comp, comp];
  return [comp, u.titel && compNaam(u.titel) !== comp ? u.titel : ""];
}
const teams = (u) => isWedstrijd(u) ? u.titel.split(/\s+[-–]\s+/).map((t) => t.trim()).filter(Boolean) : [];
const sportNaam = (k) => filters.sporten[k]?.naam ?? k;
const kortZender = (z) => z.replace(/\s*\(.*\)$/, "");
const kanaal = (z) => zenders.zenders[z]?.kanaal;
const BRON = { ziggogo: "Ziggo GO", tvgids: "tvgids.nl", nos: "NOS", padel: "Premier Padel", viaplay: "Viaplay" };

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
const opDag = (s) => (u) => sleutel(begin(u)) === s;

/* ---------- rijen ---------- */
function rij(u, nu, metDag = false, inGroep = "") {
  const live = u.soort === "live" && bezig(u, nu);
  const [boven, onder] = koppen(u);
  const top = isTop(u) || gevolgd(u);
  const t = u.tijd_volgt ? "volgt" : fTijd.format(begin(u));
  const tot = u.eind && !u.tijd_volgt ? fTijd.format(eind(u)) : "";
  const label = u.soort === "samenvatting" ? " · samenvatting" : "";
  const z = u.zenders.slice(0, 2).map((x) => `<span class="zender">${esc(kortZender(x))}${kanaal(x) ? `<span class="nr">${kanaal(x)}</span>` : ""}</span>`).join("");
  const meer = u.zenders.length > 2 ? `<span class="extra">+${u.zenders.length - 2}</span>` : "";
  let vg = "";
  if (live) {
    const p = Math.min(100, Math.max(2, (nu - begin(u)) / (eind(u) - begin(u)) * 100));
    vg = `<div class="voortgang"><span><span class="live-stip"></span>live</span><span class="balk" style="--p:${p.toFixed(0)}%"><i></i></span><span>nog ${duur(eind(u) - nu)}</span></div>`;
  }
  return `<button type="button" class="rij${live ? " live" : ""}${top ? " top" : ""}${st.kijkbaar && !kijkbaar(u) ? " uit" : ""}" data-id="${esc(u.id)}">
    <div class="tijd">${metDag ? `<small>${esc(fWd.format(begin(u)))}</small>` : ""}${t}${tot ? `<small>${tot}</small>` : ""}</div>
    <div class="wat">
      <div class="titel">${esc(boven)}${gevolgd(u) ? '<span class="ster" aria-label="gevolgd">★</span>' : ""}</div>
      ${inGroep && (!onder || onder === inGroep) && !label ? "" : `<div class="onder"><i class="stip" style="--kleur:var(--${u.sport})"></i><span>${esc(onder && onder !== inGroep ? onder : sportNaam(u.sport))}${label}</span></div>`}
      ${u.partijen?.length ? `<div class="partijen-kort">${esc(u.partijen.slice(0, 2).join(" · "))}${u.partijen.length > 2 ? ` +${u.partijen.length - 2}` : ""}</div>` : u.sport === "darts" && u.soort === "live" ? '<div class="partijen-kort leeg">partijen nog niet bekend</div>' : ""}
      ${u.status === "onzeker" ? '<div class="onzeker">⚠️ onzeker</div>' : ""}
    </div>
    <div class="waar">${z}${meer}${u.gratis ? '<span class="gratis">gratis</span>' : ""}</div>
    ${vg}
  </button>`;
}

function lijst(items, nu) {
  if (st.groep === "tijd") return items.map((u) => rij(u, nu)).join("");
  // per competitie, in de volgorde van de eerste uitzending (zoals Apple Sports per competitie groepeert)
  const groepen = new Map();
  for (const u of items) {
    const k = u.sport + "|" + (compNaam(u.competitie) || sportNaam(u.sport));
    if (!groepen.has(k)) groepen.set(k, []);
    groepen.get(k).push(u);
  }
  return [...groepen.entries()].map(([k, l]) => {
    const [sport, naam] = k.split("|");
    return `<section class="groep"><div class="groep-kop"><i class="stip" style="--kleur:var(--${sport})"></i>${esc(naam)}<small>${l.length}</small></div>${l.map((u) => rij(u, nu, false, naam)).join("")}</section>`;
  }).join("");
}

/* ---------- schermen ---------- */
function gids(nu) {
  const vandaagS = sleutel(nu), dagS = st.dag && st.dag >= vandaagS ? st.dag : vandaagS;
  const items = lopend(nu).filter(zichtbaar).filter(opDag(dagS)).sort(opStart);
  const wissel = `<button type="button" class="tekst-knop" data-actie="groep">${st.groep === "tijd" ? "Per competitie" : "Op tijd"}</button>`;
  if (!items.length) return `<p class="leeg-tekst">${dagS === vandaagS ? "Vandaag niets meer" : "Niets"} voor deze sporten. Tik op Alles of kies een andere dag.</p>${volgendeKnop(nu, dagS)}`;
  if (dagS !== vandaagS) return `<div class="blok-kop"><span>${items.length} uitzendingen</span>${wissel}</div>${lijst(items, nu)}${volgendeKnop(nu, dagS)}`;
  const live = items.filter((u) => u.soort === "live" && bezig(u, nu));
  const straks = items.filter((u) => !live.includes(u));
  let h = "";
  if (live.length) h += `<div class="blok-kop"><span class="live-kop">Nu live</span><small>${live.length}</small></div>${live.map((u) => rij(u, nu)).join("")}`;
  h += `<div class="blok-kop"><span>${live.length ? "Straks" : "Vandaag"}</span>${wissel}</div>`;
  h += straks.length ? lijst(straks, nu) : '<p class="leeg-tekst">Verder niets meer vandaag.</p>';
  return h + volgendeKnop(nu, dagS);
}
function volgendeKnop(nu, dagS) {
  const d = dagenVanaf(nu, DAGEN).map(sleutel), i = d.indexOf(dagS);
  return i >= 0 && i < d.length - 1 ? `<button type="button" class="verder" data-dag="${d[i + 1]}">${esc(hoofd(fLang.format(dagenVanaf(nu, DAGEN)[i + 1])))} ›</button>` : "";
}

function perDag(items, nu, leeg) {
  if (!items.length) return `<p class="leeg-tekst">${leeg}</p>`;
  const dagen = new Map();
  for (const u of items.sort(opStart)) { const k = sleutel(begin(u)); if (!dagen.has(k)) dagen.set(k, []); dagen.get(k).push(u); }
  const vandaagS = sleutel(nu), morgenS = sleutel(dagenVanaf(nu, 2)[1]);
  return [...dagen.entries()].map(([k, l]) => {
    const naam = k === vandaagS ? "Vandaag" : k === morgenS ? "Morgen" : hoofd(fLang.format(begin(l[0])));
    return `<div class="blok-kop"><span>${esc(naam)}</span><small>${l.length}</small></div>${l.map((u) => rij(u, nu)).join("")}`;
  }).join("");
}

function mijn(nu) {
  const items = lopend(nu).filter((u) => gevolgd(u) || isTop(u));
  const volg = [...st.volg.team.map((t) => ["team", t]), ...st.volg.comp.map((c) => ["comp", c])];
  const lijstVolg = volg.length
    ? `<div class="chips-raster">${volg.map(([s, n]) => `<button type="button" class="chip" aria-pressed="true" data-ontvolg="${s}|${esc(n)}">★ ${esc(n)} ✕</button>`).join("")}</div>`
    : '<p class="uitleg">Tik op een uitzending en kies Volg. Ajax, de klassiekers, Oranje en Europees voetbal staan hier altijd.</p>';
  return `<div class="blok-kop"><span>Wat je volgt</span></div>${lijstVolg}
    ${perDag(items, nu, "Niets van wat je volgt in de komende 14 dagen.")}`;
}

function zoekResultaat(nu, q) {
  const w = q.toLowerCase().split(/\s+/).filter(Boolean);
  const hit = (u) => { const t = [u.titel, u.competitie, compNaam(u.competitie), sportNaam(u.sport), ...(u.partijen || []), ...u.zenders].join(" ").toLowerCase(); return w.every((x) => t.includes(x)); };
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
    const z = t.zenders.length ? t.zenders.map(kortZender).join(", ") : "zender nog onbekend";
    return `<button type="button" class="tn" data-tn="${esc(t.id)}">
      <span class="naam">${esc(compNaam(t.naam))}${t.lopend ? '<span class="label">bezig</span>' : ""}</span>
      <span class="info"><i class="stip" style="--kleur:var(--${t.sport})"></i> ${esc(sportNaam(t.sport))} · ${esc(periode(t))}${t.plaats ? " · " + esc(t.plaats) : ""} · ${esc(z)}</span>
      ${verloop}</button>`;
  }).join("");
}

/* ---------- kop, dagen en sporten ---------- */
function tekenKop(nu) {
  const tab = st.tab, live = lopend(nu).filter((u) => zichtbaar(u) && u.soort === "live" && bezig(u, nu)).length;
  const vandaagS = sleutel(nu), dagS = st.dag && st.dag >= vandaagS ? st.dag : vandaagS;
  const dagD = dagenVanaf(nu, DAGEN).find((d) => sleutel(d) === dagS) || nu;
  const titel = st.zoek ? "Zoeken" : tab === "mijn" ? "Mijn" : tab === "toernooien" ? "Toernooien"
    : dagS === vandaagS ? "Vandaag" : dagS === sleutel(dagenVanaf(nu, 2)[1]) ? "Morgen" : hoofd(fWd.format(dagD)) + " " + fDagNr.format(dagD);
  $("#titel").textContent = titel;
  $("#ondertitel").innerHTML = `${esc(fKort.format(nu))} · ${fTijd.format(nu)}${live ? ` · <b>${live} live</b>` : ""}`;
  const m = $("#melding"), b = data.bijgewerkt && new Date(data.bijgewerkt);
  const tekst = !b ? "" : data.update_mislukt ? `Bijwerken lukte niet. Stand van ${fKort.format(b)} ${fTijd.format(b)}.`
    : nu - b > OUD ? `Gegevens van ${fKort.format(b)} ${fTijd.format(b)}. Bijwerken loopt achter.` : "";
  m.hidden = !tekst; m.textContent = tekst;
  document.querySelectorAll(".tabbalk button").forEach((x) => x.setAttribute("aria-selected", x.dataset.tab === tab && !st.zoek));

  const dagen = $("#dagen");
  dagen.hidden = tab !== "gids" || !!st.zoek;
  if (!dagen.hidden) {
    const items = lopend(nu).filter(zichtbaar);
    dagen.innerHTML = dagenVanaf(nu, DAGEN).map((d, i) => {
      const s = sleutel(d), n = items.filter(opDag(s)).length;
      const naam = i === 0 ? "vandaag" : i === 1 ? "morgen" : fWd.format(d).replace(".", "");
      return `<button type="button" class="dag${n ? "" : " leeg"}" data-dag="${s}" aria-pressed="${s === dagS}"><b>${naam}</b><span>${fDagNr.format(d)}</span><small>${n || ""}</small></button>`;
    }).join("");
    const gekozen = dagen.querySelector('[aria-pressed="true"]');
    if (gekozen) dagen.scrollLeft = Math.max(0, gekozen.offsetLeft - dagen.clientWidth / 2 + gekozen.offsetWidth / 2);
  }

  const f = $("#filters");
  f.hidden = tab === "mijn" || !!st.zoek;
  if (!f.hidden) {
    const metIets = new Set(data.uitzendingen.map((u) => u.sport));
    const sporten = volgorde().filter((k) => metIets.has(k) || st.sport[k]);
    const alles = sporten.every((k) => st.sport[k]);
    f.innerHTML = `<button type="button" class="chip" aria-pressed="${alles}" data-actie="alles">Alles</button>`
      + sporten.map((k) => `<button type="button" class="chip" aria-pressed="${!!st.sport[k]}" data-sport="${k}"><i style="--kleur:var(--${k})"></i>${esc(sportNaam(k))}</button>`).join("")
      + '<button type="button" class="chip meer" data-actie="instellingen">Meer…</button>';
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
  const tijd = u.tijd_volgt ? "tijd volgt" : `${fTijd.format(begin(u))}${u.eind ? " – " + fTijd.format(eind(u)) : ""}`;
  const zRegels = u.zenders.map((z) => {
    const info = zenders.zenders[z] || {}, d = zenders.diensten[info.dienst] || {};
    const gratis = info.gratis ?? d.gratis;
    return `<div class="regel"><span>${esc(kortZender(z))}${info.kanaal ? ` · kanaal ${info.kanaal}` : ""}${u.vanaf?.[z] ? ` · vanaf ${esc(u.vanaf[z])}` : ""}</span><span>${esc(d.naam || "")}${gratis ? " · gratis" : ""}</span></div>`;
  }).join("");
  const status = u.status === "onzeker" ? `⚠️ Onzeker${u.afwijking ? ": " + esc(u.afwijking) : ""}` : `Bevestigd door ${u.bronnen.map((b) => BRON[b] || b).join(" en ")}`;
  const tms = teams(u), comp = compNaam(u.competitie);
  const volgKnop = (soort, naam) => { const aan = st.volg[soort].includes(naam);
    return `<button type="button" class="knop" aria-pressed="${aan}" data-volg="${soort}|${esc(naam)}">${aan ? "★ Je volgt" : "☆ Volg"} ${esc(naam)}</button>`; };
  openVel(`<h2 id="vel-titel">${esc(boven)}</h2>
    <p class="sub"><i class="stip" style="--kleur:var(--${u.sport})"></i>${esc(sportNaam(u.sport))}${onder ? " · " + esc(onder) : ""}</p>
    <div class="regel"><span>${esc(hoofd(fLang.format(begin(u))))}</span><span>${tijd}</span></div>
    ${u.soort === "live" && bezig(u, nu) ? `<div class="regel"><span><span class="live-stip"></span>Nu live</span><span>nog ${duur(eind(u) - nu)}</span></div>` : ""}
    <h3>Waar te zien</h3>${zRegels}
    ${!u.partijen?.length && u.sport === "darts" ? '<p class="uitleg">De partijen zet Viaplay online zodra het speelschema bekend is, meestal twee tot drie dagen vooruit.</p>' : ""}
    ${u.partijen?.length ? `<h3>Partijen, in deze volgorde</h3><ol class="partijen">${u.partijen.map((p) => `<li>${esc(p)}</li>`).join("")}</ol>` : ""}
    <p class="uitleg">${status}</p>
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
    <p class="sub"><i class="stip" style="--kleur:var(--${t.sport})"></i>${esc(sportNaam(t.sport))} · ${esc(periode(t))}${t.plaats ? " · " + esc(t.plaats) : ""}</p>
    ${uitz.length ? uitz.sort(opStart).map((u) => rij(u, nu, true)).join("") : '<p class="leeg-tekst">Nog geen uitzendingen in de gids.</p>'}`);
}

function instellingen() {
  const schakel = (tekst, aan, actie) => `<label class="schakel"><span>${esc(tekst)}</span><input type="checkbox" data-zet="${actie}" ${aan ? "checked" : ""}></label>`;
  const b = data.bijgewerkt && new Date(data.bijgewerkt);
  openVel(`<h2 id="vel-titel">Instellingen</h2>
    <h3>Sporten</h3>
    <div class="chips-raster">${volgorde().map((k) => `<button type="button" class="chip" aria-pressed="${!!st.sport[k]}" data-sport="${k}"><i style="--kleur:var(--${k})"></i>${esc(sportNaam(k))}</button>`).join("")}</div>
    <h3>Binnen een sport</h3>
    ${schakel("Voetbal: alleen belangrijke wedstrijden", st.voetbalTop, "voetbalTop")}
    ${schakel("Tennis: ATP", st.atp, "atp")}
    ${schakel("Biljart: driebanden", st.biljart, "biljart")}
    ${schakel("Biljart: pool", st.pool, "pool")}
    <h3>Wat ik kan kijken</h3>
    ${schakel("Maak grijs wat ik niet kan kijken", st.kijkbaar, "kijkbaar")}
    ${Object.entries(zenders.diensten).map(([k, d]) => schakel(d.naam + (d.gratis ? " (gratis)" : ""), st.diensten[k], "dienst:" + k)).join("")}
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
  const waar = u.zenders.map((z) => kortZender(z) + (kanaal(z) ? " " + kanaal(z) : "")).join(", ");
  const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//sportdashboard//NL", "CALSCALE:GREGORIAN", "BEGIN:VEVENT",
    `UID:${u.id}@sportdashboard`, `DTSTAMP:${icsTijd(new Date())}`, `DTSTART:${icsTijd(begin(u))}`, `DTEND:${icsTijd(eind(u))}`,
    `SUMMARY:${icsTekst(boven)}`, `LOCATION:${icsTekst(waar)}`, `DESCRIPTION:${icsTekst([sportNaam(u.sport), onder].filter(Boolean).join(" · "))}`,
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
  else if (d.actie === "groep") { st.groep = st.groep === "tijd" ? "comp" : "tijd"; bewaar(); teken(); }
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
  try { const n = await haal("../data/schedule.json"); if (n.bijgewerkt !== data.bijgewerkt) { data = n; teken(); } } catch { /* offline */ }
}
(async function start() {
  try { [data, filters, zenders] = await Promise.all([haal("../data/schedule.json"), haal("../config/filters.json"), haal("../config/zenders.json")]); }
  catch { $("#inhoud").innerHTML = '<p class="leeg-tekst">De gegevens konden niet worden geladen.</p>'; return; }
  st = laadStand(); st.zoek = ""; bewaar();
  laatst = Date.now();
  teken();
  setInterval(teken, 30e3);
  setInterval(ververs, VERVERS);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { teken(); ververs(); } });
})();
