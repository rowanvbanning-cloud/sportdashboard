"use strict";

const TZ = "Europe/Amsterdam";
const OPSLAG = "sportdashboard.v1";
// Versie 2 (11-12-2026): standaard alleen padel, darts, voetbal en tennis; alle sporten als chip.
// Een oudere opgeslagen sportkeuze gaat één keer terug naar die standaard.
const VERSIE = 2;
const VERVERS = 10 * 60e3; // zo vaak kijkt de app of er nieuwe data is
const OUD = 4 * 3600e3; // GitHub probeert elk half uur (19-12); vier uur is ruim speling
const fmt = (opties) => new Intl.DateTimeFormat("nl-NL", { timeZone: TZ, ...opties });
const fTijd = fmt({ hour: "2-digit", minute: "2-digit" });
const fDag = fmt({ weekday: "short", day: "numeric", month: "short" });
const fDagLang = fmt({ weekday: "long", day: "numeric", month: "long" });
const fDatum = fmt({ day: "numeric", month: "short" });
const fSleutel = fmt({ year: "numeric", month: "2-digit", day: "2-digit" });

let data = null, filters = null, zenders = null, st = null;
const openToernooien = new Set(); // blijft open bij het opnieuw tekenen

// ---- opslag -------------------------------------------------------------
function laadStand() {
  try { return JSON.parse(localStorage.getItem(OPSLAG)) || {}; } catch { return {}; }
}
function bewaar() {
  try { localStorage.setItem(OPSLAG, JSON.stringify(st)); } catch { /* privémodus: dan niet onthouden */ }
}
function beginStand() {
  const s = laadStand();
  if ((s.versie ?? 1) < VERSIE) {
    s.sport = {};
    delete s.extra;
    s.versie = VERSIE;
  }
  s.tab ??= "vandaag";
  s.sport ??= {};
  s.diensten ??= {};
  s.atp ??= true;
  s.biljart ??= true;
  s.pool ??= true;
  s.kijkbaar ??= false;
  s.voetbalTop ??= false; // 19-12: standaard alle live voetbal, dit zet het terug naar de belangrijke
  s.dicht ??= {};
  for (const [k, v] of Object.entries(filters.sporten)) s.sport[k] ??= !!v.standaard;
  for (const [k, v] of Object.entries(zenders.diensten)) s.diensten[k] ??= v.heb_ik;
  const vandaagS = dagSleutel(new Date());
  for (const k of Object.keys(s.dicht)) if (k < vandaagS) delete s.dicht[k];
  return s;
}

// ---- hulpjes ------------------------------------------------------------
function dagSleutel(d) { // "20261211": sorteerbaar
  const p = Object.fromEntries(fSleutel.formatToParts(d).map((x) => [x.type, x.value]));
  return p.year + p.month + p.day;
}
function dagenVanaf(nu, n) { // middag als anker, zodat zomer- en wintertijd geen dag overslaan
  const s = dagSleutel(nu);
  return Array.from({ length: n }, (_, i) => new Date(Date.UTC(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6) + i, 11)));
}
const hoofdletter = (t) => t.charAt(0).toUpperCase() + t.slice(1);
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const kort = (t) => String(t ?? "").replace(/^20\d\d\s+/, ""); // "2027 PDC World Darts Championship"
const kortZender = (z) => z.replace(/\s*\(.*\)$/, ""); // "YouTube (Premier Padel)" -> "YouTube"
const sportNaam = (k) => filters.sporten[k]?.naam ?? k;
const sportAan = (k) => !!st.sport[k];
const eind = (u) => u.eind ? new Date(u.eind) : new Date(new Date(u.start).getTime() + 3 * 3600e3);
const opStart = (a, b) => a.tijd_volgt - b.tijd_volgt || a.start.localeCompare(b.start);
const bezig = (u, nu) => !u.tijd_volgt && new Date(u.start) <= nu && nu < eind(u);

function volgorde() {
  const alle = Object.keys(filters.sporten);
  const vast = (filters.volgorde ?? []).filter((k) => alle.includes(k));
  return [...vast, ...alle.filter((k) => !vast.includes(k))];
}
function zichtbaar(u) {
  if (!sportAan(u.sport)) return false;
  if (u.sport === "voetbal" && st.voetbalTop && u.sub !== "belangrijk") return false;
  if (u.sport === "tennis" && u.sub === "atp" && !st.atp) return false;
  if (u.sport === "biljart" && u.sub === "pool" && !st.pool) return false;
  if (u.sport === "biljart" && u.sub !== "pool" && !st.biljart) return false;
  return true;
}
function kijkbaar(lijstZenders) {
  return lijstZenders.some((z) => {
    const d = zenders.zenders[z]?.dienst;
    return !d || st.diensten[d];
  });
}
function lopend(nu) {
  return data.uitzendingen.filter((u) => zichtbaar(u) && (u.tijd_volgt || eind(u) > nu));
}

// ---- rijen --------------------------------------------------------------
// Darts: Viaplay noemt per sessie de partijen in speelvolgorde, zonder tijd per partij.
function partijen(u) {
  // Viaplay zet de partijen pas online als de loting en het speelschema bekend zijn (meestal twee à drie dagen vooruit)
  if (!u.partijen?.length) return u.sport === "darts" && u.soort === "live" ? '<div class="partijen-uitleg">Partijen nog niet bekend.</div>' : "";
  return `<ol class="partijen">${u.partijen.map((p) => `<li>${esc(p)}</li>`).join("")}</ol>
    <div class="partijen-uitleg">In deze volgorde, vanaf ${fTijd.format(new Date(u.start))}.</div>`;
}
function rij(u, nu) {
  const nuLive = u.soort === "live" && bezig(u, nu);
  const uit = st.kijkbaar && !kijkbaar(u.zenders);
  // Een wedstrijd ("STVV - Ajax") bovenaan; anders het toernooi bovenaan en de ronde eronder.
  const wedstrijd = /\s[-–]\s/.test(u.titel);
  const [boven, onder] = wedstrijd || !u.competitie ? [u.titel, u.competitie] : [u.competitie, u.titel];
  const hoofd = hoofdletter(kort(boven || onder));
  const comp = boven ? hoofdletter(kort(onder)) : "";
  const label = nuLive ? '<span class="label live">nu live</span>'
    : u.soort === "samenvatting" ? '<span class="label">samenvatting</span>' : "";
  const waarschuwing = u.status === "onzeker"
    ? `<div class="waarschuwing">⚠️ Onzeker${u.afwijking ? ` (${esc(u.afwijking)})` : ""}</div>` : "";
  return `<div class="rij${nuLive ? " nu" : ""}${uit ? " uit" : ""}">
    <div class="tijd${u.tijd_volgt ? " volgt" : ""}">${u.tijd_volgt ? "tijd volgt" : fTijd.format(new Date(u.start))}</div>
    <div class="wat">
      <div class="titel">${esc(hoofd)}${label}</div>
      <div class="onder"><span class="sport" style="--kleur:var(--${u.sport})">${esc(sportNaam(u.sport))}</span>${comp ? `<span class="comp">${esc(comp)}</span>` : ""}</div>
      ${partijen(u)}
      ${waarschuwing}
    </div>
    <div class="waar">${u.zenders.map((z) => `<span>${esc(kortZender(z))}${u.vanaf?.[z] ? ` <small>vanaf ${esc(u.vanaf[z])}</small>` : ""}</span>`).join("")}${u.gratis ? '<span class="gratis">gratis</span>' : ""}</div>
  </div>`;
}
const rijen = (lijst, nu) => lijst.map((u) => rij(u, nu)).join("");

// ---- schermen -----------------------------------------------------------
function vandaag(nu) {
  const [vandaagS, morgenS] = dagenVanaf(nu, 2).map(dagSleutel);
  const lijst = lopend(nu);
  const opDag = (s) => (u) => dagSleutel(new Date(u.start)) === s;
  // Wat nu live is staat bovenaan, ook als het gisteravond begon.
  const nuLive = lijst.filter((u) => u.soort === "live" && bezig(u, nu)).sort(opStart);
  const straks = lijst.filter((u) => opDag(vandaagS)(u) && !nuLive.includes(u)).sort(opStart);
  const morgen = lijst.filter(opDag(morgenS)).sort(opStart);
  let html = "";
  if (nuLive.length) html += `<h2 class="dag nu-kop">Nu live</h2>${rijen(nuLive, nu)}`;
  html += `<h2 class="dag">${nuLive.length ? "Straks" : "Vandaag"}</h2>`;
  html += straks.length ? rijen(straks, nu) : `<p class="leeg">${nuLive.length ? "Verder niets meer vandaag." : "Vandaag niets voor deze sporten."}</p>`;
  html += `<h2 class="dag">Morgen <span class="aantal">· ${esc(fDag.format(dagenVanaf(nu, 2)[1]))}</span></h2>`;
  html += morgen.length ? rijen(morgen, nu) : '<p class="leeg">Morgen niets voor deze sporten.</p>';
  html += '<button type="button" class="verder" data-tab="week">Komende 14 dagen bekijken</button>';
  return html;
}

function week(nu) {
  const lijst = lopend(nu);
  return dagenVanaf(nu, 14).map((dag, i) => {   // 14 dagen vooruit (Rowan 21-12); Ziggo GO levert dat
    const s = dagSleutel(dag);
    const items = lijst.filter((u) => dagSleutel(new Date(u.start)) === s).sort(opStart);
    const naam = i === 0 ? `Vandaag · ${fDag.format(dag)}` : i === 1 ? `Morgen · ${fDag.format(dag)}` : fDag.format(dag);
    return `<details data-dag="${s}" ${st.dicht[s] ? "" : "open"}>
      <summary class="dag"><span>${esc(naam)} <span class="aantal">· ${items.length}</span></span></summary>
      ${items.length ? rijen(items, nu) : '<p class="leeg">Niets voor deze sporten.</p>'}
    </details>`;
  }).join("");
}

function periode(t) {
  const a = new Date(t.start + "T12:00:00Z"), b = new Date(t.eind + "T12:00:00Z");
  if (t.eind_onbekend) return `vanaf ${fDatum.format(a)}, loopt door`;
  return t.start === t.eind ? fDatum.format(a) : `${fDatum.format(a)} – ${fDatum.format(b)}`;
}

function toernooien(nu) {
  const perId = new Map(data.uitzendingen.map((u) => [u.id, u]));
  const lijst = data.toernooien.filter((t) => zichtbaar({ sport: t.sport, sub: t.sub }));
  if (!lijst.length) return '<p class="leeg">Geen toernooien voor deze sporten.</p>';
  return lijst.map((t) => {
    const uitz = t.uitzendingen.map((id) => perId.get(id)).filter((u) => u && (u.tijd_volgt || eind(u) > nu));
    const info = [periode(t), t.plaats, t.zenders.length ? t.zenders.map(kortZender).join(", ") : "zender nog onbekend"]
      .filter(Boolean).map(esc).join(" · ");
    const binnen = uitz.length
      ? uitz.map((u) => rij({ ...u, titel: u.titel || u.competitie, competitie: fDag.format(new Date(u.start)) }, nu)).join("")
      : '<p class="leeg">Nog geen uitzendingen in de gids.</p>';
    return `<details class="toernooi" data-toernooi="${esc(t.id)}" ${openToernooien.has(t.id) ? "open" : ""}>
      <summary><span class="naam">${esc(kort(t.naam))}${t.lopend ? '<span class="lopend">bezig</span>' : ""}</span>
      <span class="info"><span class="sport" style="--kleur:var(--${t.sport})">${esc(sportNaam(t.sport))}</span> · ${info}</span></summary>
      <div class="uitz">${binnen}</div>
    </details>`;
  }).join("");
}

// ---- filters en instellingen -------------------------------------------
function tekenFilters() {
  const alles = volgorde().every(sportAan);
  document.getElementById("filters").innerHTML =
    `<button type="button" class="chip" aria-pressed="${alles}" data-actie="alles">Alles</button>` + volgorde().map((k) =>
    `<button type="button" class="chip" aria-pressed="${sportAan(k)}" data-actie="sport:${k}">${esc(sportNaam(k))}</button>`).join("");
}
function tekenInstellingen() {
  const schakel = (tekst, aan, actie) =>
    `<label class="schakel"><span>${esc(tekst)}</span><input type="checkbox" data-actie="${actie}" ${aan ? "checked" : ""}></label>`;
  const diensten = Object.entries(zenders.diensten)
    .map(([k, d]) => schakel(d.naam + (d.gratis ? " (gratis)" : ""), st.diensten[k], `dienst:${k}`)).join("");
  const b = data.bijgewerkt ? new Date(data.bijgewerkt) : null;
  document.getElementById("instellingen-inhoud").innerHTML = `
    <section>
      <h3>Wat ik kan kijken</h3>
      <div class="schakel-lijst">${schakel("Alleen wat ik kan kijken", st.kijkbaar, "kijkbaar")}</div>
      <p class="uitleg">Staat dit aan, dan wordt wat je niet kunt kijken grijs. Dit heb je:</p>
      <div class="schakel-lijst">${diensten}</div>
    </section>
    <section>
      <h3>Binnen een sport</h3>
      <div class="schakel-lijst">
        ${schakel("Voetbal: alleen belangrijke wedstrijden", st.voetbalTop, "voetbalTop")}
        ${schakel("Tennis: ATP", st.atp, "atp")}
        ${schakel("Biljart: driebanden", st.biljart, "biljart")}
        ${schakel("Biljart: pool", st.pool, "pool")}
      </div>
    </section>
    <section>
      <h3>Gegevens</h3>
      <p class="uitleg">${b ? `Bijgewerkt ${esc(fDagLang.format(b))} om ${esc(fTijd.format(b))}. ` : ""}Elk uur komt er nieuwe data, 14 dagen vooruit; de app haalt die zelf op.</p>
    </section>`;
}

function kop(nu) {
  document.getElementById("datum").textContent = hoofdletter(fDagLang.format(nu));
  document.getElementById("klok").textContent = fTijd.format(nu);
  const melding = document.getElementById("melding");
  let tekst = "";
  if (data.bijgewerkt) {
    const b = new Date(data.bijgewerkt);
    const wanneer = `${fDag.format(b)} ${fTijd.format(b)}`;
    if (data.update_mislukt) tekst = `Bijwerken lukte niet. Je ziet de stand van ${wanneer}.`;
    else if (nu - b > OUD) tekst = `Deze gegevens zijn van ${wanneer}. Het bijwerken loopt achter.`;
  }
  melding.hidden = !tekst;
  melding.textContent = tekst;
}

function teken() {
  const nu = new Date();
  kop(nu);
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === st.tab));
  tekenFilters();
  const scherm = { vandaag, week, toernooien }[st.tab] ?? vandaag;
  document.getElementById("inhoud").innerHTML = scherm(nu);
}

function actie(a, waarde) {
  const [soort, sleutel] = a.split(":");
  if (soort === "alles") {
    const aan = !volgorde().every(sportAan);
    for (const k of volgorde()) st.sport[k] = aan;
  } else if (soort === "sport") st.sport[sleutel] = !st.sport[sleutel];
  else if (soort === "dienst") st.diensten[sleutel] = waarde;
  else if (soort in st) st[soort] = waarde ?? !st[soort];
  bewaar();
  teken();
}
function naarTab(tab) {
  st.tab = tab;
  bewaar();
  teken();
  window.scrollTo(0, 0);
}

// ---- gegevens ophalen ---------------------------------------------------
const haal = (pad) => fetch(pad, { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(pad); return r.json(); });
let laatstGehaald = Date.now();
async function ververs() {
  // Een app op het beginscherm blijft in het geheugen staan: zelf nieuwe data ophalen.
  if (Date.now() - laatstGehaald < 60e3) return;
  laatstGehaald = Date.now();
  try {
    const nieuw = await haal("data/schedule.json");
    if (nieuw.bijgewerkt !== data.bijgewerkt) { data = nieuw; teken(); }
  } catch { /* geen verbinding: de vorige gegevens blijven staan */ }
}

// ---- start --------------------------------------------------------------
async function start() {
  try {
    [data, filters, zenders] = await Promise.all([haal("data/schedule.json"), haal("config/filters.json"), haal("config/zenders.json")]);
  } catch (e) {
    document.getElementById("inhoud").innerHTML = '<p class="leeg">De gegevens konden niet worden geladen. Probeer het later opnieuw.</p>';
    return;
  }
  st = beginStand();
  bewaar();

  document.querySelector(".tabs").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-tab]");
    if (b) naarTab(b.dataset.tab);
  });
  document.getElementById("filters").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-actie]");
    if (b) actie(b.dataset.actie);
  });
  const paneel = document.getElementById("instellingen");
  document.getElementById("instellingen-knop").addEventListener("click", () => { tekenInstellingen(); paneel.showModal(); });
  paneel.addEventListener("change", (e) => { if (e.target.dataset.actie) actie(e.target.dataset.actie, e.target.checked); });
  paneel.addEventListener("click", (e) => { if (e.target === paneel) paneel.close(); });
  const inhoud = document.getElementById("inhoud");
  inhoud.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-tab]");
    if (b) naarTab(b.dataset.tab);
  });
  inhoud.addEventListener("toggle", (e) => {
    const d = e.target.closest("details[data-dag]");
    if (d) { st.dicht[d.dataset.dag] = !d.open; bewaar(); }
    const t = e.target.closest("details[data-toernooi]");
    if (t) t.open ? openToernooien.add(t.dataset.toernooi) : openToernooien.delete(t.dataset.toernooi);
  }, true);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") { teken(); ververs(); }
  });

  teken();
  setInterval(teken, 30e3);
  setInterval(ververs, VERVERS);
}

start();
