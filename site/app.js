"use strict";

const TZ = "Europe/Amsterdam";
const OPSLAG = "sportdashboard.v1";
const fmt = (opties) => new Intl.DateTimeFormat("nl-NL", { timeZone: TZ, ...opties });
const fTijd = fmt({ hour: "2-digit", minute: "2-digit" });
const fDag = fmt({ weekday: "short", day: "numeric", month: "short" });
const fDatum = fmt({ day: "numeric", month: "short" });
const fSleutel = fmt({ year: "numeric", month: "2-digit", day: "2-digit" });

let data = null, filters = null, zenders = null, st = null;
const openToernooien = new Set(); // blijft open bij het verversen van elke minuut

// ---- opslag -------------------------------------------------------------
function laadStand() {
  try { return JSON.parse(localStorage.getItem(OPSLAG)) || {}; } catch { return {}; }
}
function bewaar() {
  try { localStorage.setItem(OPSLAG, JSON.stringify(st)); } catch { /* privémodus: dan niet onthouden */ }
}
function beginStand() {
  const s = laadStand();
  s.tab ??= "vandaag";
  s.sport ??= {};
  s.extra ??= {};
  s.diensten ??= {};
  s.atp ??= true;
  s.biljart ??= true;
  s.pool ??= true;
  s.kijkbaar ??= false;
  s.dicht ??= {};
  for (const k of Object.keys(filters.sporten)) s.sport[k] ??= true;
  for (const [k, v] of Object.entries(zenders.diensten)) s.diensten[k] ??= v.heb_ik;
  return s;
}

// ---- hulpjes ------------------------------------------------------------
const dagSleutel = (d) => fSleutel.format(d).split("-").join("");
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const sportNaam = (k) => filters.sporten[k]?.naam ?? k;
const isExtra = (k) => !!filters.sporten[k]?.extra;
const sportAan = (k) => (!isExtra(k) || st.extra[k]) && st.sport[k];
const eind = (u) => u.eind ? new Date(u.eind) : new Date(new Date(u.start).getTime() + 3 * 3600e3);

function zichtbaar(u) {
  if (!sportAan(u.sport)) return false;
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
function zenderTekst(u) {
  const t = u.zenders.join(", ");
  return u.gratis ? `${esc(t)} · <span class="gratis">gratis</span>` : esc(t);
}

// ---- rijen --------------------------------------------------------------
// Darts: Viaplay noemt per sessie de partijen in speelvolgorde, zonder tijd per partij.
function partijen(u) {
  if (!u.partijen?.length) return "";
  return `<ol class="partijen">${u.partijen.map((p) => `<li>${esc(p)}</li>`).join("")}</ol>
    <div class="partijen-uitleg">Speelvolgorde. De eerste partij begint om ${fTijd.format(new Date(u.start))}, de rest volgt na elkaar.</div>`;
}
function rij(u, nu) {
  const start = new Date(u.start);
  const bezig = !u.tijd_volgt && u.soort === "live" && start <= nu && nu < eind(u);
  const uit = st.kijkbaar && !kijkbaar(u.zenders);
  const hoofd = u.titel || u.competitie;
  const comp = u.titel ? u.competitie : "";
  const label = bezig ? '<span class="label live">nu live</span>'
    : u.soort === "live" ? '<span class="label live">live</span>'
    : '<span class="label">samenvatting</span>';
  const kleur = `style="--kleur:var(--${u.sport})"`;
  const waarschuwing = u.status === "onzeker"
    ? `<div class="waarschuwing">⚠️ Onzeker${u.afwijking ? ` (${esc(u.afwijking)})` : ""}</div>` : "";
  return `<div class="rij${bezig ? " nu" : ""}${uit ? " uit" : ""}">
    <div class="tijd${u.tijd_volgt ? " volgt" : ""}">${u.tijd_volgt ? "tijd volgt" : fTijd.format(start)}</div>
    <div class="sport" ${kleur}>${esc(sportNaam(u.sport))}</div>
    <div class="wat">
      <div class="titel">${esc(hoofd)}${label}</div>
      <div class="onder">${comp ? `<span>${esc(comp)}</span>` : ""}<span class="sport" ${kleur}>${esc(sportNaam(u.sport))}</span><span class="waar-klein">${zenderTekst(u)}</span></div>
      ${partijen(u)}
      ${waarschuwing}
    </div>
    <div class="waar">${zenderTekst(u)}</div>
  </div>`;
}

function lopend(nu) {
  return data.uitzendingen.filter((u) => zichtbaar(u) && (u.tijd_volgt || eind(u) > nu));
}

// ---- schermen -----------------------------------------------------------
function vandaag(nu) {
  const vandaagS = dagSleutel(nu);
  const lijst = lopend(nu).filter((u) => dagSleutel(new Date(u.start)) === vandaagS);
  if (!lijst.length) return '<p class="leeg">Vandaag niets gevonden voor deze filters.</p>';
  const isNu = (u) => !u.tijd_volgt && u.soort === "live" && new Date(u.start) <= nu;
  const nuBezig = lijst.filter(isNu);
  const straks = lijst.filter((u) => !isNu(u)).sort((a, b) => a.tijd_volgt - b.tijd_volgt || a.start.localeCompare(b.start));
  let html = "";
  if (nuBezig.length) html += `<h2 class="dag nu-kop">Nu bezig</h2>${nuBezig.map((u) => rij(u, nu)).join("")}`;
  if (straks.length) html += `<h2 class="dag">${nuBezig.length ? "Straks" : "Vandaag"}</h2>${straks.map((u) => rij(u, nu)).join("")}`;
  return html;
}

function week(nu) {
  const lijst = lopend(nu);
  let html = "";
  for (let i = 0; i < 7; i++) {
    const dag = new Date(nu.getTime() + i * 864e5);
    const s = dagSleutel(dag);
    const items = lijst.filter((u) => dagSleutel(new Date(u.start)) === s)
      .sort((a, b) => a.tijd_volgt - b.tijd_volgt || a.start.localeCompare(b.start));
    const naam = i === 0 ? "Vandaag" : i === 1 ? "Morgen" : fDag.format(dag);
    const open = !st.dicht[s];
    html += `<details data-dag="${s}" ${open ? "open" : ""}>
      <summary class="dag"><span>${esc(naam)}${i > 1 ? "" : ` · ${esc(fDag.format(dag))}`} <span class="aantal">· ${items.length}</span></span></summary>
      ${items.length ? items.map((u) => rij(u, nu)).join("") : '<p class="leeg">Niets voor deze filters.</p>'}
    </details>`;
  }
  return html;
}

function periode(t) {
  const a = new Date(t.start + "T12:00:00Z"), b = new Date(t.eind + "T12:00:00Z");
  if (t.eind_onbekend) return `vanaf ${fDatum.format(a)}, loopt door`;
  return t.start === t.eind ? fDatum.format(a) : `${fDatum.format(a)} – ${fDatum.format(b)}`;
}

function toernooien(nu) {
  const perId = new Map(data.uitzendingen.map((u) => [u.id, u]));
  const lijst = data.toernooien.filter((t) => zichtbaar({ sport: t.sport, sub: t.sub }));
  if (!lijst.length) return '<p class="leeg">Geen toernooien voor deze filters.</p>';
  return lijst.map((t) => {
    const uitz = t.uitzendingen.map((id) => perId.get(id)).filter((u) => u && (u.tijd_volgt || eind(u) > nu));
    const info = [periode(t), t.plaats, t.zenders.length ? t.zenders.join(", ") : "zender nog onbekend"]
      .filter(Boolean).map(esc).join(" · ");
    const binnen = uitz.length
      ? uitz.map((u) => rij({ ...u, titel: u.titel || u.competitie, competitie: fDag.format(new Date(u.start)) }, nu)).join("")
      : '<p class="leeg">Nog geen uitzendingen in de gids.</p>';
    return `<details class="toernooi" data-toernooi="${esc(t.id)}" ${openToernooien.has(t.id) ? "open" : ""}>
      <summary><span class="naam">${esc(t.naam)}${t.lopend ? '<span class="lopend">bezig</span>' : ""}</span>
      <span class="info"><span class="sport" style="--kleur:var(--${t.sport})">${esc(sportNaam(t.sport))}</span> · ${info}</span></summary>
      <div class="uitz">${binnen}</div>
    </details>`;
  }).join("");
}

// ---- filters en instellingen -------------------------------------------
function chip(tekst, aan, actie, klein = false) {
  return `<button type="button" class="chip${klein ? " klein" : ""}" aria-pressed="${aan}" data-actie="${actie}">${esc(tekst)}</button>`;
}
function tekenFilters() {
  let html = "";
  for (const k of Object.keys(filters.sporten)) {
    if (isExtra(k) && !st.extra[k]) continue;
    html += chip(sportNaam(k), st.sport[k], `sport:${k}`);
  }
  const subs = [];
  if (sportAan("tennis")) subs.push(chip("ATP", st.atp, "atp", true));
  if (sportAan("biljart")) subs.push(chip("Biljart", st.biljart, "biljart", true), chip("Pool", st.pool, "pool", true));
  if (subs.length) html += `<span class="scheiding"></span>${subs.join("")}`;
  html += `<span class="scheiding"></span><label class="schakel"><input type="checkbox" data-actie="kijkbaar" ${st.kijkbaar ? "checked" : ""}>Alleen wat ik kan kijken</label>`;
  document.getElementById("filters").innerHTML = html;
}
function tekenInstellingen() {
  const schakel = (tekst, aan, actie) =>
    `<label class="schakel"><span>${esc(tekst)}</span><input type="checkbox" data-actie="${actie}" ${aan ? "checked" : ""}></label>`;
  document.getElementById("extra-sporten").innerHTML = Object.keys(filters.sporten).filter(isExtra)
    .map((k) => schakel(sportNaam(k), st.extra[k], `extra:${k}`)).join("");
  document.getElementById("diensten").innerHTML = Object.entries(zenders.diensten)
    .map(([k, d]) => schakel(d.naam + (d.gratis ? " (gratis)" : ""), st.diensten[k], `dienst:${k}`)).join("");
}

function bijgewerkt(nu) {
  const el = document.getElementById("bijgewerkt");
  const melding = document.getElementById("melding");
  if (!data.bijgewerkt) { el.textContent = ""; return; }
  const b = new Date(data.bijgewerkt);
  const dagen = { [dagSleutel(nu)]: "vandaag", [dagSleutel(new Date(nu - 864e5))]: "gisteren" };
  el.textContent = `Bijgewerkt: ${dagen[dagSleutel(b)] ?? fDatum.format(b)} ${fTijd.format(b)}`;
  let tekst = "";
  if (data.update_mislukt) tekst = `Update mislukt. Je ziet de stand van ${fDatum.format(b)} ${fTijd.format(b)}.`;
  else if (nu - b > 24 * 3600e3) tekst = "De gegevens zijn ouder dan 24 uur. De dagelijkse update is waarschijnlijk niet gelukt.";
  melding.hidden = !tekst;
  melding.textContent = tekst;
}

function teken() {
  const nu = new Date();
  bijgewerkt(nu);
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === st.tab));
  tekenFilters();
  const scherm = { vandaag, week, toernooien }[st.tab] ?? vandaag;
  document.getElementById("inhoud").innerHTML = scherm(nu);
}

function actie(a, waarde) {
  const [soort, sleutel] = a.split(":");
  if (soort === "sport") st.sport[sleutel] = !st.sport[sleutel];
  else if (soort === "extra") { st.extra[sleutel] = waarde; st.sport[sleutel] = waarde; }
  else if (soort === "dienst") st.diensten[sleutel] = waarde;
  else if (soort === "kijkbaar") st.kijkbaar = waarde;
  else if (soort in st) st[soort] = !st[soort];
  bewaar();
  teken();
}

// ---- start --------------------------------------------------------------
async function start() {
  try {
    const haal = (pad) => fetch(pad, { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(pad); return r.json(); });
    [data, filters, zenders] = await Promise.all([haal("data/schedule.json"), haal("config/filters.json"), haal("config/zenders.json")]);
  } catch (e) {
    document.getElementById("inhoud").innerHTML = '<p class="leeg">De gegevens konden niet worden geladen. Probeer het later opnieuw.</p>';
    return;
  }
  st = beginStand();

  document.querySelector(".tabs").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-tab]");
    if (b) { st.tab = b.dataset.tab; bewaar(); teken(); }
  });
  document.getElementById("filters").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-actie]");
    if (b) actie(b.dataset.actie);
  });
  document.getElementById("filters").addEventListener("change", (e) => {
    if (e.target.dataset.actie) actie(e.target.dataset.actie, e.target.checked);
  });
  const paneel = document.getElementById("instellingen");
  document.getElementById("instellingen-knop").addEventListener("click", () => { tekenInstellingen(); paneel.showModal(); });
  paneel.addEventListener("change", (e) => { if (e.target.dataset.actie) actie(e.target.dataset.actie, e.target.checked); });
  paneel.addEventListener("click", (e) => { if (e.target === paneel) paneel.close(); });
  document.getElementById("inhoud").addEventListener("toggle", (e) => {
    const d = e.target.closest("details[data-dag]");
    if (d) { st.dicht[d.dataset.dag] = !d.open; bewaar(); }
    const t = e.target.closest("details[data-toernooi]");
    if (t) t.open ? openToernooien.add(t.dataset.toernooi) : openToernooien.delete(t.dataset.toernooi);
  }, true);

  teken();
  setInterval(teken, 60e3);
}

start();
