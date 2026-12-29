"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const kr = n => n.toLocaleString("da-DK", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " kr.";
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const kortDato = s => new Date(s + "T12:00").toLocaleDateString("da-DK", { weekday: "short", day: "numeric", month: "short" });
const IDAG = iso(new Date());
const dagEfter = (s, n) => { const d = new Date(s + "T12:00"); d.setDate(d.getDate() + n); return iso(d); };
const ENH = { g: "kg", ml: "liter", stk: "stk." };
const TYPE = { okse: "Okse", gris: "Gris", kylling: "Kylling", fisk: "Fisk", vegetar: "Vegetarisk" };
const AABC = new Intl.Collator("da");
const tal = n => n.toLocaleString("da-DK");
const liste = l => l.join(" og ").replace(/ og (?=.* og )/g, ", ");

// Butikkernes logoer: fil, bredde i forhold til højde, og den bund logoet er tegnet til. Uden logo vises navnet.
const LOGO = { "365discount": ["365.png", 2.04], Bilka: ["bilka.svg", 3.74, "hvid"], Brugsen: ["brugsen.png", 2.05], Føtex: ["foetex.svg", 2.8, "hvid"], Kvickly: ["kvickly.png", 2.09],
  "Let-Køb": ["letkob.svg", 4.32], Lidl: ["lidl.svg", 1], Løvbjerg: ["loevbjerg.svg", 3.38], Meny: ["meny.svg", 2.38], "Min Købmand": ["minkobmand.svg", 5.99, "sort"],
  Nemlig: ["nemlig.svg", 2.71, "hvid"], Netto: ["netto.svg", 3.06, "sort"], "REMA 1000": ["rema.svg", 6.76, "hvid"], Spar: ["spar.svg", 6.29, "hvid"], SuperBrugsen: ["superbrugsen.png", 2.09] };
// Alle logoer fylder lige meget, så et bredt navn ikke ser mindre ud end et kvadrat.
const logo = b => { const [fil, f, bund = ""] = LOGO[b] || [], h = Math.min(1.9, Math.sqrt(5.6 / f)); return fil ? `<img class="logo ${bund}" src="logoer/${fil}" alt="${esc(b)}" style="height:${h.toFixed(2)}em;width:${(h * f).toFixed(2)}em">` : `<b class="logo">${esc(b).replace(/[a-zæøå](?=[A-ZÆØÅ])|\d(?=[a-z])/g, "$&&shy;")}</b>`; };
const tegning = n => `<svg aria-hidden="true"><use href="grafik.svg#${n}"/></svg>`;
const KAT = { "Brød & kager": "broed", Drikkevarer: "flaske", Frost: "frost", "Frugt & grønt": "gulerod", Kolonial: "daase", "Kød & fisk": "koed", "Mejeri & køl": "maelk", "Slik & snacks": "slik" };
const RET = { okse: "koed", gris: "gris", kylling: "kylling", fisk: "fisk", vegetar: "broccoli" };
let D, vare = {}, tilbud = [], plan = [], startdag = IDAG, har = new Set(), vist = 60, overVedLav = false, soeger = null, kunEmne = null, egenSort = false;

// Den pris, der gælder i dag. Tilbud går forud for normalpris; udløbne priser bruges aldrig.
function pris(v) {
  const g = v.priser.filter(p => p.fra <= IDAG && IDAG <= p.til);
  return g.find(p => p.tilbud) || g[0] || null;
}
const normal = v => (v.priser.find(p => !p.tilbud) || {}).pris || v.foer;

// Billigste måde at købe mindst `behov` af en ingrediens i hele pakker.
function bedste(noegle, behov, butikker) {
  let b = null;
  for (const c of D.ingredienser[noegle].varer) {
    const v = vare[c.id], p = pris(v);
    if (!p || (butikker === "rema" && v.butik !== "REMA 1000")) continue;
    const antal = Math.max(1, Math.ceil(behov / c.maengde - 0.05));
    const dyre = p.maks && antal > p.maks ? antal - p.maks : 0;
    const total = (antal - dyre) * p.pris + dyre * (p.over_maks || p.pris);
    if (!b || total < b.total - 0.001 || (Math.abs(total - b.total) < 0.001 && antal * c.maengde > b.antal * b.maengde))
      b = { v, p, antal, total, maengde: c.maengde };
  }
  return b;
}
function kurv(retter, o) {
  const behov = {};
  for (const r of retter) for (const [k, m] of Object.entries(r.ing)) behov[k] = (behov[k] || 0) + m * o.personer;
  const linjer = [], mangler = [];
  for (const [k, m] of Object.entries(behov)) {
    const b = bedste(k, m, o.butikker);
    b ? linjer.push({ k, behov: m, ...b }) : mangler.push(k);
  }
  return { linjer, mangler, total: linjer.reduce((s, l) => s + (har.has(l.k) ? 0 : l.total), 0) };
}
const valg = () => ({
  personer: Math.min(10, Math.max(1, +$("personer").value || 2)), dage: Math.min(7, Math.max(1, +$("dage").value || 5)),
  budget: +$("budget").value || 0, kost: $("kost").value, tid: +$("tid").value, butikker: document.querySelector("#handl :checked").value });
const mulige = o => D.opskrifter.filter(r => r.tid <= o.tid && (o.kost === "alt" || (o.kost === "vegetar" ? r.type === "vegetar" : r.type !== o.kost)) &&
  Object.keys(r.ing).every(k => bedste(k, 1, o.butikker)));

// Bygger en plan fra hver mulig startret ved at tilføje den bedste næste ret ad gangen.
// Uden budget: billig og varieret. Med budget: den mest varierede plan, der holder beløbet,
// ellers den billigste, der blev fundet.
function lavPlan(o) {
  const m = mulige(o), fundet = [];
  const ens = rr => { const n = {}; rr.forEach(r => n[r.type] = (n[r.type] || 0) + 1); return o.kost === "vegetar" ? 0 : Object.values(n).reduce((s, x) => s + x * (x - 1), 0) * 8 * o.personer; };
  const soeg = (vaegt, tilf) => {
    for (const start of m) {
      const rr = [start];
      while (rr.length < Math.min(o.dage, m.length)) {
        let n = null;
        for (const r of m) if (!rr.includes(r)) { const t = [...rr, r], s = kurv(t, o).total + ens(t) * vaegt + Math.random() * tilf; if (!n || s < n.s) n = { r, s }; }
        rr.push(n.r);
      }
      const total = kurv(rr, o).total;
      fundet.push({ rr, total, s: total + ens(rr) + Math.random() * 25 });
    }
  };
  const mindst = (l, f) => l.reduce((x, y) => !x || f(y) < f(x) ? y : x, null);
  const holder = () => fundet.filter(x => !o.budget || x.total <= o.budget);
  soeg(1, 12);
  if (!holder().length) { soeg(0.3, 0); soeg(0, 0); }
  const valgt = mindst(holder(), x => x.s) || mindst(fundet, x => x.total);
  return valgt ? valgt.rr : [];
}
function lav() {
  const o = valg(); plan = lavPlan(o); startdag = IDAG;
  overVedLav = o.budget > 0 && kurv(plan, o).total > o.budget;
}
function skift(i) {
  overVedLav = false;
  const o = valg(), rest = mulige(o).filter(r => !plan.includes(r));
  if (!rest.length) return;
  const rang = rest.map(r => ({ r, t: kurv(plan.map((x, j) => j === i ? r : x), o).total })).sort((a, b) => a.t - b.t);
  const inden = o.budget ? rang.filter(x => x.t <= o.budget) : [];
  const bedste5 = (inden.length ? inden : rang).slice(0, 5);
  plan[i] = bedste5[Math.floor(Math.random() * bedste5.length)].r; tegn();
}
const retter = n => n + (n === 1 ? " ret" : " retter");
const mgd = (n, e) => e === "stk" ? n.toLocaleString("da-DK", { maximumFractionDigits: 1 }) + " stk." : n >= 1000 ? (n / 1000).toLocaleString("da-DK", { maximumFractionDigits: 2 }) + (e === "g" ? " kg" : " l") : Math.round(n) + " " + e;

function tegn() {
  const o = valg(), k = kurv(plan, o), antalMulige = mulige(o).length, paa = new Map(k.linjer.filter(l => l.p.tilbud).map(l => [l.k, l]));
  localStorage.setItem("kurv", JSON.stringify({ o, startdag, plan: plan.map(r => r.id), har: [...har] }));
  const spar = k.linjer.filter(l => !har.has(l.k) && l.p.tilbud && normal(l.v) > l.p.pris).reduce((s, l) => s + (normal(l.v) * l.antal - l.total), 0);
  const port = plan.length * o.personer;
  const smaat = x => esc(D.ingredienser[x].navn.toLowerCase());
  $("sum").innerHTML = !plan.length ? "<p>Ingen retter passer til dine valg. Prøv en længere tilberedningstid eller en anden kost.</p>" :
    `<p class="total">${kr(k.total)}</p><div><p>${retter(plan.length)} til ${o.personer}, cirka ${kr(k.total / port)} pr. portion for hele pakker. Olie og krydderier er ikke med.</p>` +
    (spar > 0 ? `<p><span class="maerke">Du sparer mindst ${kr(spar)}</span></p>` : "") +
    (o.budget ? `<div class="maaler"><i${k.total > o.budget ? ' class="fuld"' : ""} style="width:${Math.min(100, 100 * k.total / o.budget)}%"></i></div>` : "") +
    (o.budget && k.total > o.budget ? `<p class="over">Planen er ${kr(k.total - o.budget)} over budgettet${overVedLav ? ". Jeg fandt ingen plan, der holder beløbet med dine valg. Prøv færre aftener eller et højere budget." : ". Tryk på Lav madplan for at lede efter en billigere."}</p>` : "") +
    (o.budget && k.total <= o.budget ? `<p class="svag">${kr(o.budget - k.total)} tilbage af budgettet på ${kr(o.budget)}</p>` : "") +
    (k.mangler.length ? `<p class="svag">Har ingen pris i dag og er ikke regnet med: ${k.mangler.map(smaat).join(", ")}.</p>` : "") +
    (antalMulige < o.dage ? `<p class="svag">Der er kun ${retter(antalMulige)}, der passer til dine valg.</p>` : "") + "</div>";
  $("retter").innerHTML = plan.map((r, i) => {
    const dag = dagEfter(startdag, i), ugedag = new Date(dag + "T12:00").toLocaleDateString("da-DK", { weekday: "long" }), t = Object.keys(r.ing).filter(x => paa.has(x)).map(smaat);
    return `<li><div class="felt"><b>${dag === IDAG ? "I dag" : ugedag.replace(/^./, c => c.toUpperCase())}</b>${tegning(RET[r.type])}</div>
      <div class="ret"><h3>${esc(r.navn)}</h3><p class="svag">${TYPE[r.type]}, ${r.tid} min.</p><p>${t.length ? `<span class="maerke">På tilbud</span> ${liste(t)}` : ""}</p>
      <button class="lille" data-vis="${i}" aria-label="Opskrift på ${esc(r.navn)}">Opskrift</button><button class="lille" data-skift="${i}" aria-label="Skift ${esc(r.navn)}">Skift</button></div></li>`; }).join("");
  $("antal").textContent = k.linjer.filter(l => !har.has(l.k)).length || "";
  const but = [...new Set(k.linjer.map(l => l.v.butik))].sort().reverse();
  $("indkoeb").innerHTML = `<p class="total">${kr(k.total)}</p><p class="svag">Sæt flueben ved det, du allerede har. Så trækkes det fra prisen.</p><div class="boner">` + but.map(b => {
    const l = k.linjer.filter(x => x.v.butik === b).sort((x, y) => x.v.kat.localeCompare(y.v.kat, "da"));
    return `<section class="bon"><h2>${logo(b)}<span>${kr(l.reduce((s, x) => s + (har.has(x.k) ? 0 : x.total), 0))}</span></h2>` + l.map(x => `<label class="koeb"><input type="checkbox" data-har="${x.k}" ${har.has(x.k) ? "checked" : ""}>
      <span class="tekst">${x.antal} × ${esc(x.v.navn)}<br><span class="svag">${esc(x.v.info.replace(/\.+$/, ""))}. Du skal bruge ${mgd(x.behov, D.ingredienser[x.k].enhed).replace(/\.$/, "")}${x.p.tilbud ? `. Tilbud til og med ${kortDato(x.p.til).replace(/\.$/, "")}` : ""}${x.p.maks ? `. Maks. ${x.p.maks} til tilbudspris` : ""}${x.v.note ? ". " + esc(x.v.note) : ""}</span></span>
      <span class="pris">${kr(x.total)}</span></label>`).join("") + "</section>"; }).join("") + "</div>" +
    (k.mangler.length ? `<h2>Uden pris</h2><p>${k.mangler.map(x => esc(D.ingredienser[x].navn)).join(", ")}</p>` : "");
}
function visOpskrift(r) {
  const n = valg().personer;
  $("opskrift").innerHTML = `<div class="felt"><h2 id="retnavn">${esc(r.navn)}</h2>${tegning(RET[r.type])}</div><div class="opskrift"><p class="svag">Til ${n} ${n === 1 ? "person" : "personer"}, ${r.tid} min.</p>
    <ul>${Object.entries(r.ing).map(([x, m]) => `<li><span>${esc(D.ingredienser[x].navn)}</span><b>${mgd(m * n, D.ingredienser[x].enhed)}</b></li>`).join("")}</ul><ol>${r.trin.map(x => `<li>${esc(x)}</li>`).join("")}</ol>
    <form method="dialog"><button class="primaer">Luk</button></form></div>`;
  $("opskrift").showModal();
}
// Aktuelt tilbud, ellers et der starter inden for en uge.
const OM_EN_UGE = dagEfter(IDAG, 7);
function tilbudspris(v) {
  const p = pris(v);
  return p && p.tilbud ? p : v.priser.filter(x => x.tilbud && x.fra > IDAG && x.fra <= OM_EN_UGE).sort((a, b) => a.fra < b.fra ? -1 : 1)[0] || null;
}
const valgteButikker = () => [...document.querySelectorAll("#fbutik input:checked")].map(x => x.value);
const spart = x => Math.max(0, (normal(x.v) || 0) - x.p.pris);
// Varer med en anden enhed kan ikke sammenlignes på kilo- eller literpris og kommer derfor sidst.
const efterEnhed = (e, retning) => (a, b) => (b.v.enhed === e) - (a.v.enhed === e) || (a.v.enhed === e ? retning * (a.p.enhedspris - b.p.enhedspris) : 0);
const SORT = {
  match: (a, b) => b.trin - a.trin || SORT.rabat(a, b),
  rabat: (a, b) => spart(b) / (normal(b.v) || 1) - spart(a) / (normal(a.v) || 1), kroner: (a, b) => spart(b) - spart(a),
  kilo: efterEnhed("g", 1), kilohoej: efterEnhed("g", -1), liter: efterEnhed("ml", 1),
  pris: (a, b) => a.p.pris - b.p.pris, prishoej: (a, b) => b.p.pris - a.p.pris,
  udloeb: (a, b) => a.p.til < b.p.til ? -1 : a.p.til > b.p.til ? 1 : 0, navn: () => 0 };
const avisside = v => v.link ? `<a href="${esc(v.link)}" target="_blank" rel="noopener">side ${v.side}</a>` : "side " + v.side;
// Prisen som på et skilt i butikken: 10,- eller 29 med 95 hævet. Gult betyder, at normalprisen er kendt, så besparelsen er regnet ud.
const skilt = (pris, spar) => {
  const [hele, oere] = pris.toFixed(2).split(".");
  return `<p class="skilt${spar ? " spar" : ""}"><span aria-hidden="true">${tal(+hele)}${oere === "00" ? ",-" : `<sup>${oere}</sup>`}</span><span class="skjult">${kr(pris)}</span>${spar ? `<span class="pct">−${spar} %</span>` : ""}</p>`;
};
const kort = ({ v, p }) => {
  const foer = normal(v) > p.pris && normal(v), noter = [v.app && `${kr(v.app)} med Netto+ appen`, v.plus && `${kr(v.plus)} med Lidl Plus`, p.maks && `Maks. ${p.maks} til tilbudspris`, v.note && esc(v.note),
    v.side && `Læst i avisen, ${avisside(v)}`, p.til >= "2099" ? "Slutdato ikke oplyst" : "Til og med " + kortDato(p.til)].filter(Boolean).map(x => x.replace(/\.$/, "") + ".").join(" ");
  return `<li class="vare" data-b="${esc(v.butik)}">${logo(v.butik)}${KAT[v.kat] ? tegning(KAT[v.kat]) : ""}<h3>${esc(v.navn)}</h3><p class="info svag">${esc(v.info)}</p>${skilt(p.pris, foer && Math.round(100 * (1 - p.pris / foer)))}
    <p class="enhed">${p.enhedspris ? `<span>${v.interval ? "Højst " : ""}${kr(p.enhedspris)} pr. ${ENH[v.enhed]}</span>` : ""}${foer ? `<span class="svag">Før ${kr(foer)}</span>` : ""}</p>
    <p class="noter svag">${p.fra > IDAG ? `<b class="nyt">Starter ${kortDato(p.fra)}</b><br>` : ""}${v.usikker ? `<b class="nyt">Avisens kilopris stemmer ikke</b><br>` : ""}${noter}</p></li>`;
};
// Selve søgningen ligger i soeg.js. Ordene i varerne læses først, når der søges.
const soegning = t => t.trim() ? (soeger ||= lavSoeger(tilbud.map(x => x.v), D.soegeord || {}))(t) : null;
function tegnTilbud() {
  const s = soegning($("soeg").value), but = valgteButikker(), kat = document.querySelector("#fkat :checked").value, voksen = $("alkohol").checked;
  $("sort").options[0].disabled = !s;
  if (!egenSort || !s && $("sort").value === "match") $("sort").value = s ? "match" : "rabat";
  const sorteret = l => l.sort((a, b) => SORT[$("sort").value](a, b) || AABC.compare(a.v.navn, b.v.navn));
  const iButik = x => !but.length || but.includes(x.v.butik), passer = x => (!kat || x.v.kat === kat) && (voksen || !x.v.alder);
  // Deler varerne i dem, der er søgt efter, og dem, der kun minder om det. Uden søgning er alle varer med.
  const del = trin => {
    const r = { fundet: [], naer: [], skjulte: 0 };
    tilbud.forEach((x, i) => {
      x.trin = trin ? trin.get(i) : 3;
      if (!x.trin) return;
      if (passer(x)) x.trin >= 3 ? r.fundet.push(x) : iButik(x) && r.naer.push(x);
      else if (x.trin >= 3 && iButik(x) && (!kat || x.v.kat === kat)) r.skjulte++;
    });
    r.traef = sorteret(r.fundet.filter(iButik)); sorteret(r.naer);
    return r;
  };
  let r = del(s && s.trin);
  // Passer næsten intet på det hele, vises det bedste for hvert ord for sig.
  const hver = s && r.traef.length < 4 && r.naer.length < 10 ? s.hver : [];
  const knapper = !s ? [] : (hver.length > 1 ? hver : s.under).filter(k => [...k.trin.keys()].some(i => passer(tilbud[i]) && iButik(tilbud[i]))), valgt = knapper.find(k => k.navn === kunEmne);
  if (valgt) r = del(valgt.trin);
  const l = [...r.traef], set = new Set(r.traef), taelles = new Set(r.fundet);
  if (r.naer.length) l.push({ navn: "Minder om det, du søger" }, ...r.naer);
  let skjulte = r.skjulte;
  const grupper = (valgt ? [] : hver).map(h => {
    const g = del(h.trin), kun = g.traef.length || g.skjulte;
    g.fundet.forEach(x => taelles.add(x));
    if (!r.traef.length) skjulte += g.skjulte;
    return { navn: `${kun ? "Kun" : "Minder om"} ${h.navn}`, varer: kun ? g.traef : g.naer };
  }).filter(g => g.varer.length);
  for (const g of grupper) {
    const nye = g.varer.filter(x => !set.has(x)).slice(0, grupper.length > 1 ? 12 : undefined);
    if (nye.length) l.push({ navn: g.navn }, ...nye);
    nye.forEach(x => set.add(x));
  }
  const antal = {};
  taelles.forEach(x => antal[x.v.butik] = (antal[x.v.butik] || 0) + 1);
  document.querySelectorAll("#fbutik input").forEach(i => { const n = antal[i.value] || 0; i.parentElement.lastElementChild.textContent = tal(n); i.parentElement.classList.toggle("tom", !n); });
  $("alle").setAttribute("aria-pressed", !but.length); $("alle").lastElementChild.textContent = tal(taelles.size);
  $("traf").textContent = [r.traef.length ? `${tal(r.traef.length)} tilbud fra ${but.length ? liste(but) : "alle butikker"}.` : grupper.length && !r.naer.length ? "Intet passer på det hele. Her er det bedste for hvert ord." : skjulte ? "" : `Ingen ${r.naer.length ? "direkte træf" : "tilbud"}${but.length ? " fra " + liste(but) : ""}.`,
    skjulte && `${tal(skjulte)} ${r.traef.length ? "" : "tilbud "}med aldersgrænse er skjult.`, r.naer.length && `${tal(r.naer.length)} ${r.naer.length > 1 ? "varer" : "vare"} minder om det.`].filter(Boolean).join(" ");
  const citat = o => o.map(x => `"${x}"`);
  $("tolket").textContent = !s ? "" : [s.tolket && `Søger på ${liste(s.tolket)}.`, s.uden.length && `Uden varer med ${liste(s.uden)} i navnet.`, s.ukendte.length && `Fandt intet om ${liste(citat(s.ukendte))}.`,
    s.krav && "Søgningen ser kun på varens navn, så læs altid pakken."].filter(Boolean).join(" ");
  $("tolket").hidden = !$("tolket").textContent;
  $("under").hidden = knapper.length < 2;
  $("under").innerHTML = knapper.length < 2 ? "" : "<span>Vis kun</span>" + knapper.map(k => `<button type="button" data-emne="${esc(k.navn)}" aria-pressed="${k === valgt}">${esc(k.navn)}</button>`).join("");
  $("nulstil").hidden = !(s || but.length || kat || voksen);
  $("varer").innerHTML = l.slice(0, vist).map(x => x.navn ? `<li class="skel"><h3>${esc(x.navn)}</h3></li>` : kort(x)).join("") || `<li>${s && s.besked ? esc(s.besked) : skjulte ? "De varer, der passer, har aldersgrænse. Sæt flueben ved Vis varer med aldersgrænse for at se dem."
    : s ? "Ingen tilbud passer lige nu. Prøv et andet ord eller et emne som bagning, grill, morgenmad eller fredagshygge." : "Ingen tilbud passer. Prøv at nulstille filtrene."}</li>`;
  $("flere").hidden = l.length <= vist;
}
function visSide(n) {
  for (const s of ["plan", "liste", "tilbud"]) $(s).hidden = s !== n;
  document.querySelectorAll("nav button").forEach(b => b.dataset.side === n ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  scrollTo(0, 0);
}
async function start() {
  try { const r = await fetch("data.json", { cache: "no-cache" }); if (!r.ok) throw Error(r.status); D = await r.json(); }
  catch { $("status").textContent = ""; $("advarsel").hidden = false; $("advarsel").textContent = "Priserne kunne ikke hentes. Genindlæs siden om lidt."; document.querySelector("nav").hidden = $("plan").hidden = true; return; }
  D.varer.forEach(v => vare[v.id] = v);
  tilbud = D.varer.filter(v => !v.skjul).map(v => ({ v, p: tilbudspris(v) })).filter(x => x.p);
  const h = new Date(D.hentet);
  $("status").textContent = "Priser hentet " + h.toLocaleString("da-DK", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
  if (Date.now() - h > 3 * 864e5) { $("advarsel").hidden = false; $("advarsel").textContent = "Priserne er mere end 3 dage gamle. Tjek dem i butikken."; }
  else if (!Object.values(D.ingredienser).some(i => i.varer.some(c => vare[c.id].butik === "Netto" && pris(vare[c.id])))) { $("advarsel").hidden = false; $("advarsel").textContent = "Nettos nye tilbud er ikke hentet endnu, så madplanen bruger kun REMA 1000."; }
  $("handl").insertAdjacentHTML("beforeend", `<div>${[["begge", logo("REMA 1000") + logo("Netto")], ["rema", "Kun " + logo("REMA 1000")]].map(([x, l], i) => `<label class="valgknap"><input type="radio" name="handl" value="${x}"${i ? "" : " checked"}>${l}</label>`).join("")}</div>`);
  $("fbutik").insertAdjacentHTML("beforeend", `<button type="button" class="butik" id="alle"><span class="plads"><b>Alle</b></span><span></span></button>` +
    [...D.butikker].sort(AABC.compare).map(b => `<label class="butik ${(LOGO[b] || [])[2] || ""}"><input type="checkbox" value="${esc(b)}"><span class="plads">${logo(b)}</span><span></span></label>`).join(""));
  $("fkat").insertAdjacentHTML("beforeend", ["", ...[...new Set(tilbud.map(x => x.v.kat))].sort(AABC.compare)].map((x, i) => `<label class="kat"><input type="radio" name="kat" value="${esc(x)}"${i ? "" : " checked"}>${tegning(x ? KAT[x] || "daase" : "kurv")}<span>${x === "Drikkevarer" ? "Drikke" : esc(x) || "Alt"}</span></label>`).join(""));
  try {
    const g = JSON.parse(localStorage.getItem("kurv"));
    if (g) { for (const k of ["personer", "dage", "kost", "tid"]) $(k).value = g.o[k]; document.querySelector(`#handl [value="${g.o.butikker}"]`).checked = true; if (g.o.budget) $("budget").value = g.o.budget;
      har = new Set(g.har); plan = g.plan.map(i => D.opskrifter.find(r => r.id === i)).filter(Boolean); startdag = g.startdag || IDAG;
      if (dagEfter(startdag, plan.length) <= IDAG) plan = []; /* planens sidste dag er gået, så der laves en ny */ }
  } catch { plan = []; }
  if (!plan.length) lav();
  try { const valgt = JSON.parse(localStorage.getItem("butikker")) || []; document.querySelectorAll("#fbutik input").forEach(i => i.checked = valgt.includes(i.value)); } catch { /* intet gemt */ }
  $("prejtekst").hidden = !D.prej;
  if (D.prej) $("prejdato").textContent = ", hentet " + [...new Set(D.prej)].map(d => new Date(d + "T12:00").toLocaleDateString("da-DK", { day: "numeric", month: "long" })).join(" til ");
  $("aviser").innerHTML = Object.entries(D.aviser).map(([b, u], i, a) => `${!i ? " Der er også læst tilbud i aviserne fra" : i === a.length - 1 ? " og" : ","} <a href="${esc(u)}">${esc(b)}</a>`).join("") + (Object.keys(D.aviser).length ? "." : "");
  tegn(); tegnTilbud();
  $("valg").addEventListener("click", e => { const b = e.target.closest("[data-op]"); if (b) { const f = b.parentElement.querySelector("input"); b.dataset.op > 0 ? f.stepUp() : f.stepDown(); } });
  $("valg").addEventListener("submit", e => { e.preventDefault(); lav(); tegn(); });
  $("retter").addEventListener("click", e => { const b = e.target.closest("button"); if (b) b.dataset.vis ? visOpskrift(plan[b.dataset.vis]) : skift(+b.dataset.skift); });
  $("opskrift").addEventListener("click", e => { if (e.target === $("opskrift")) $("opskrift").close(); });
  $("indkoeb").addEventListener("change", e => { const k = e.target.dataset.har; if (!k) return; e.target.checked ? har.add(k) : har.delete(k); tegn(); document.querySelector(`[data-har="${k}"]`)?.focus(); });
  const ryd = () => document.querySelectorAll("#fbutik input").forEach(i => i.checked = false);
  $("alle").addEventListener("click", () => { ryd(); vist = 60; localStorage.removeItem("butikker"); tegnTilbud(); });
  for (const i of ["soeg", "fbutik", "fkat", "sort", "alkohol"]) $(i).addEventListener("input", () => {
    if (i === "soeg") {
      kunEmne = null;
      const top = document.querySelector("header").offsetHeight;   // rul forbi toppen, så resultaterne kan ses, mens der skrives
      if ($("soeg").value && scrollY < top) scrollTo(0, top);
    }
    if (i === "sort") egenSort = $("sort").value !== "match";
    vist = 60; localStorage.setItem("butikker", JSON.stringify(valgteButikker())); tegnTilbud();
  });
  $("under").addEventListener("click", e => { const n = e.target.dataset.emne; if (!n) return; kunEmne = kunEmne === n ? null : n; vist = 60; tegnTilbud(); $("under").querySelector(`[data-emne="${n}"]`)?.focus(); });
  $("nulstil").addEventListener("click", () => {
    $("soeg").value = ""; $("alkohol").checked = false; kunEmne = null; document.querySelector("#fkat input").checked = true; ryd(); vist = 60; localStorage.removeItem("butikker"); tegnTilbud(); $("soeg").focus();
  });
  $("flere").addEventListener("click", () => { vist += 60; tegnTilbud(); });
  document.querySelector("nav").addEventListener("click", e => { const b = e.target.closest("[data-side]"); if (b) visSide(b.dataset.side); });
}
start();
