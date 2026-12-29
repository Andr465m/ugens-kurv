"use strict";
// Søgning i tilbuddene. Ordbogen fra data/soegeord.json oversætter emner som "bagning" til varer.
// Bøjninger, sammensatte ord, særskrivning og stavefejl klares her. Alt sker i browseren.
//
// Hver vare får et trin for hvert ord, der søges på:
//   4 emnet passer, og ordet står i navnet      3 emnet passer, eller varen hedder ordet
//   2.5 ordet indgår i navnet på noget andet    2 varen hænger sammen med emnet
// 3 og 4 vises som træf. Resten vises for sig selv nedenunder.
function lavSoeger(varer, ordbog) {
  const gem = f => { const husk = new Map(); return k => { if (!husk.has(k)) husk.set(k, f(k)); return husk.get(k); }; };

  // Samme skrivemåde overalt: små bogstaver, ingen accenter, aa som å, ae som æ og oe som ø.
  const ens = s => s.toLowerCase().normalize("NFD").replace(/a\u030a/g, "å").replace(/[\u0300-\u036f'’´`]/g, "").replace(/ß/g, "ss")
    .replace(/aa/g, "å").replace(/ae/g, "æ").replace(/oe/g, "ø").replace(/(\d)\s+%/g, "$1%").replace(/(\d),(\d)/g, "$1.$2");
  const ordI = s => ens(s).match(/\d+(?:\.\d+)*%?[a-zæøå]*|[a-zæøå][a-zæøå0-9]*/g) || [];
  // Fælles stamme for bøjningerne: "kartofler" og "kartoffel", "mandel" og "mandler".
  const HELE = new Set(["fersken", "lager", "porter"]);
  const stamme = gem(w => {
    if (HELE.has(w) || /\d/.test(w)) return w;
    w = w.replace(/^(.{3,})s$/, "$1");
    for (let i = 0; i < 2; i++) w = w.replace(/^(.{3,}?)(?:erne|ede|ene|er|en|et|e)$/, "$1");
    return w.replace(/^(.{3,})s$/, "$1").replace(/ph/g, "f").replace(/(.)\1/g, "$1").replace(/(..)el$/, "$1l");
  });
  const ENDELSE = /^(?:e|r|er|n|en|t|et|ne|rne|erne|ene|s|es|ns|ens|ets|ers)?$/;
  const boejning = (ord, rest) => ENDELSE.test(rest) || rest.length > 1 && rest[0] === ord.at(-1) && ENDELSE.test(rest.slice(1));   // også "bøf" og "bøffer"
  // "Laksefilet" er laks, mens "laksesalat" er noget andet.
  const UDSKAERING = /^[es]?(?:filet|stykke|side|portion|skive|bryst|lår|haps|strim|tern|medaljon|steg|bøf|kød|inderfilet|overlår|underlår|vinge|loin|ryg|blok|kotelet|mørbrad|hak)/;
  // "Kernefri" er uden kerner, og et granatæble er ikke et æble.
  const FRI = /^[es]?fri(?:e|t)?$/, EGET = /^granatæble/;
  // Ord, der ikke siger noget om varen.
  const FYLD = new Set(ordI(`til med og eller i på for fra af en et den det de der som at man kan vil skal har have gerne noget nogle nogen lidt jeg vi du min mit mine os mig
    god gode godt bedste billig billige billigt billigst billigste tilbud tilbuddet køb købe køber find finde finder søg søge søger vis se mad ret retter opskrift opskrifter vare varer ting produkt produkter ingrediens ingredienser
    aften dag mandag tirsdag onsdag torsdag fredag lørdag søndag weekend weekenden person personer mand voksne studerende familie familien
    kold koldt kolde varm varmt varme frisk friskt friske lækker lækkert lækre dejlig dejligt hjemmelavet hjemmelavede ny nyt nye spise spiser smage smager ønske
    liter kilo kg gram stk pakke pakker pose poser dåse dåser flaske flasker slags type idag dag uge ugens hvad hvor er brug bruge bruges ønsker mangler lave laver alle alt hele`));
  // Ord, der beskriver en vare. Findes "danske æbler" ikke, vises æbler.
  const BESKRIVER = new Set(ordI(`dansk danske spansk spanske fransk franske italiensk italienske svensk svenske norsk norske tysk tyske irsk irske amerikansk amerikanske fed fede blød bløde let lette
    dyr dyrt dyre luksus fin fint fine stor stort store lille små ekstra ren rene hurtig hurtigt hurtige nem nemt nemme grov groft grove tynd tynde tyk tykke ung unge gammel gamle rå moden modne ægte original
    klassisk klassiske traditionel traditionelle hjemmebagt hjemmebagte røget røgede fersk ferskt ferske stegt stegte kogt kogte tørret tørrede frossen frossent frosne rød rødt røde grøn grønne gul gule hvid hvidt hvide sort sorte blå mørk mørkt mørke lys lyst lyse sød sødt søde tør tørt tørre smag`));

  // Indeks: hvert ord i varernes navne og hvilke varer det står på.
  const indeks = new Map();
  varer.forEach((v, i) => { for (const o of new Set(ordI(`${v.navn} ${v.info}`))) indeks.has(o) ? indeks.get(o).push(i) : indeks.set(o, [i]); });
  const ORD = [...indeks.keys()].sort(), STAMMER = new Set(ORD.map(stamme));
  const butikker = new Map([...new Set(varer.map(v => v.butik))].map(b => [b, ordI(b).filter(o => o.length > 3)]));
  const butiksnavne = new Map([...butikker.keys()].map(b => [ordI(b).join(""), b]));
  const kat = (i, k) => varer[i].kat.startsWith(k);

  // Ordbogens mønstre: "laks" er ordet med bøjninger, "laks*" starter med, "*laks" ender på og "*laks*" indeholder.
  const moenster = gem(m => {
    const k = ens(m.replaceAll("*", "")), foran = m[0] === "*", bagefter = m.endsWith("*"), ud = new Set();
    let i = 0;
    if (!foran) for (let b = ORD.length; i < b;) { const c = (i + b) >> 1; ORD[c] < k ? i = c + 1 : b = c; }
    for (; i < ORD.length && (foran || ORD[i].startsWith(k)); i++) {
      const p = ORD[i].lastIndexOf(k);
      if (p >= 0 && !(p + k.length < ORD[i].length && FRI.test(ORD[i].slice(p + k.length))) && (bagefter || boejning(k, ORD[i].slice(p + k.length)) && (!p || helt(ORD[i], p)))) indeks.get(ORD[i]).forEach(x => ud.add(x));
    }
    return ud;
  });
  const dele = s => (s || "").split(",").map(x => x.trim()).filter(Boolean);
  const erEmne = n => Object.hasOwn(ordbog, n);
  // Et punkt, der er navnet på et andet emne, henter det emnes egne varer.
  const igang = new Set();
  const hent = (navn, tekst, kategorier) => {
    const med = new Set(), uden = new Set();
    for (const del of dele(tekst)) {
      const [, minus, k, m] = /^(-?)(?:([A-ZÆØÅ][a-zæøå]+):)?(.+)$/.exec(del);
      let s;
      if (!k && m !== navn && erEmne(m)) s = igang.has(m) ? [] : egne(m);
      else {
        const [foerste, ...resten] = m.split(/[\s-]+/).map(moenster).sort((a, b) => a.size - b.size), i = minus ? [] : k ? [k] : kategorier;
        s = [...foerste].filter(x => resten.every(r => r.has(x)) && (!i.length || i.some(y => kat(x, y))));
      }
      s.forEach(x => (minus ? uden : med).add(x));
    }
    return { med, uden };
  };
  const egne = gem(navn => {
    igang.add(navn);
    const { med, uden } = hent(navn, ordbog[navn].varer, dele(ordbog[navn].kat));
    igang.delete(navn);
    return new Set([...med].filter(x => !uden.has(x)));
  });
  const naere = gem(navn => {
    const e = ordbog[navn], ikke = hent(navn, e.varer, []).uden, { med, uden } = hent(navn, e.ogsaa, []);
    return new Set([...med].filter(x => !ikke.has(x) && !uden.has(x)));
  });

  // Hvilke ord og vendinger fører til hvilket emne? Først præcis skrivemåde, så stammen.
  const praecis = new Map(), boejet = new Map(), hjemme = new Map();
  for (const [navn, e] of Object.entries(ordbog)) for (const t of [navn, ...dele(e.ord)]) {
    const o = ordI(t), p = o.join(" "), b = o.map(stamme).join(" ");
    if (!praecis.has(p)) praecis.set(p, navn);
    if (!boejet.has(b)) boejet.set(b, navn);
  }
  // Emnet, som en madvare hører til. Bruges, når varen ikke er på tilbud: "popcorn" viser så andre snacks.
  for (const [navn, e] of Object.entries(ordbog)) for (const m of dele(e.varer)) {
    const o = ordI(m.replace(/^[A-ZÆØÅ][a-zæøå]+:/, "")).map(stamme);
    if (m[0] !== "-" && o.length === 1 && !hjemme.has(o[0])) hjemme.set(o[0], navn);
  }
  const emneFor = o => praecis.get(o.join(" ")) || boejet.get(o.map(stamme).join(" "));
  const FORSLAG = [...praecis.keys()].sort((a, b) => a.length - b.length);

  // I "skæreost" er der et helt ord før "ost". Men "tærte" er ikke ærter, "tørrede" er ikke ørred, og "paradis" er ikke radiser.
  const findes = o => indeks.has(o) || praecis.has(o);
  const helt = (o, p) => {
    const foran = o.slice(0, p);
    if (foran.length < 3) return ["is", "øl", "te", "æg", "ko", "bi"].includes(foran);
    return findes(foran) || findes(foran.replace(/[es]$/, "")) || ![1, 2].map(n => o.slice(p - n)).some(x => findes(x) || x[0] !== x[1] && hjemme.has(stamme(x)));
  };
  // Varer, hvor ordet står i navnet.
  const iNavnet = gem(w => {
    const ud = new Map(), s = stamme(w), fri = [];
    const former = w.length < 4 ? [] : [w, ...["erne", "ene", "rne", "ne", "er", "en", "et", "e", "r", "n", "s"].filter(e => w.endsWith(e) && w.length - e.length > 3).map(e => w.slice(0, -e.length))];
    for (const o of ORD) {
      let n = o === w || stamme(o) === s ? 3 : w.length < 4 && o.startsWith(w) ? 2.5 : 0;
      if (!n && !HELE.has(o)) for (const f of former) {
        const p = o.lastIndexOf(f), rest = o.slice(p + f.length);
        if (p >= 0 && FRI.test(rest)) { fri.push(...indeks.get(o)); n = 0; break; }
        if (p > 0 && EGET.test(o)) break;
        if (p > 0 && boejning(f, rest) && helt(o, p) || o.startsWith(f) && UDSKAERING.test(o.slice(f.length))) n = 3;
        else if (o.startsWith(f)) n = Math.max(n, 2.5);
        else if (p > 0 && f.length > 4 && helt(o, p)) n = Math.max(n, 2);
      }
      if (n) for (const i of indeks.get(o)) if (!(ud.get(i) >= n)) ud.set(i, n);
    }
    if (!ud.size) for (const i of fri) ud.set(i, 2.5);
    // Findes det som frisk frugt eller grønt, er det nok det, der søges. Juice og marmelade kommer nedenunder.
    if ([...ud].some(([i, n]) => n === 3 && kat(i, "Frugt"))) for (const [i, n] of ud) if (n === 3 && !kat(i, "Frugt")) ud.set(i, 2.5);
    return ud;
  });
  const alle = kort => {   // varer, der er med i alle kortene, med det laveste trin
    const [lille, ...resten] = [...kort].sort((a, b) => a.size - b.size), ud = new Map();
    for (const [i, n] of lille) { const t = resten.map(k => k.get(i)); if (t.every(Boolean)) ud.set(i, Math.min(n, ...t)); }
    return ud;
  };
  const emne = (navn, skrevet) => {
    const mine = egne(navn), trin = new Map(), kun = ordbog[navn].kun || skrevet.join("").length < 4;
    naere(navn).forEach(i => trin.set(i, 2)); mine.forEach(i => trin.set(i, 3));
    for (const [i, n] of alle(skrevet.map(iNavnet))) if (n === 3 && mine.has(i)) trin.set(i, 4); else if (!mine.has(i) && !kun) trin.set(i, 2.5);
    return { navn, emne: navn, krav: ordbog[navn].krav, trin };
  };
  const iOrdforraadet = w => indeks.has(w) || STAMMER.has(stamme(w));
  const kendt = w => w.length > 1 && (emneFor([w]) || w.length > 3 && iOrdforraadet(w));

  // Stavefejl: færrest rettelser vinder. Bogstaver, der let forveksles, tæller kun halvt.
  const LIGNER = ["oø", "aå", "eæ", "aæ", "ck", "sz", "iy", "vw", "jy"], ligner = (a, b) => LIGNER.some(p => p.includes(a) && p.includes(b));
  const afstand = (a, b) => {
    const r = [[...Array(b.length + 1).keys()]];
    for (let i = 1; i <= a.length; i++) {
      r[i] = [i];
      for (let j = 1; j <= b.length; j++) {
        r[i][j] = Math.min(r[i - 1][j] + 1, r[i][j - 1] + 1, r[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : ligner(a[i - 1], b[j - 1]) ? 0.5 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) r[i][j] = Math.min(r[i][j], r[i - 2][j - 2] + 1);
      }
    }
    return r[a.length][b.length];
  };
  const enkel = w => w.replace(/(.)\1/g, "$1");
  const KANDIDATER = [...FORSLAG.map(o => [o, 1e6]), ...[...butikker.values()].flat().map(o => [o, 1e6]), ...ORD.map(o => [o, indeks.get(o).length])]
    .filter(([o]) => o.length > 3 && !/[\d ]/.test(o)).map(([ord, antal]) => ({ ord, antal, enkelt: enkel(ord) }));
  const rettet = gem(w => {
    if (w.length < 4 || /\d/.test(w)) return null;
    const a = enkel(w), maks = a.length < 6 ? 1 : a.length < 9 ? 1.5 : 2;
    let bedst = null;
    for (const { ord, antal, enkelt: b } of KANDIDATER) {
      if (w.length < 5 && antal < 1e6) continue;   // korte ord ligner for meget, så de rettes kun til emner og butikker
      if (Math.abs(a.length - b.length) > maks || !(a[0] === b[0] || ligner(a[0], b[0]))) continue;
      const d = afstand(a, b), l = Math.abs(w.length - ord.length);   // Er to ord lige tæt på, vinder det, der er lige så langt.
      if (d <= maks && (d < 2 || a.slice(0, 2) === b.slice(0, 2)) && (!bedst || (d - bedst.d || l - bedst.l || bedst.antal - antal) < 0)) bedst = { ord, d, l, antal };
    }
    return bedst && bedst.ord;
  });
  // Kendes ordet slet ikke, kan enden af det tit placere det: "spidskål" er kål. Ellers begyndelsen: "ostehaps" er ost.
  const slaegt = gem(w => {
    for (const ende of [true, false]) for (const [navn, e] of Object.entries(ordbog)) for (const m of dele(e.varer)) {
      const x = m.replace(/^[A-ZÆØÅ][a-zæøå]+:/, ""), k = ens(x.replaceAll("*", "")), p = w.lastIndexOf(k);
      if (x[0] === "-" || /\s/.test(k) || k.length < (ende ? 3 : 4)) continue;
      if (ende ? x[0] === "*" && p > 0 && boejning(k, w.slice(p + k.length)) : x.endsWith("*") && w.startsWith(k)) return navn;
    }
    return null;
  });
  // "Uden nødder" er også uden alt, der har ordet et sted i navnet. "Usaltet" og "sukkerfri" er netop uden.
  const indeholder = w => {
    const former = [w, stamme(w), w.replace(/l(?:er|erne)$/, "el")].map(enkel).filter(f => f.length > 2), ud = [];
    for (const o of ORD) {
      const e = enkel(o);
      if (former.some(f => { const p = e.indexOf(f); return (w.length > 3 ? p >= 0 : p === 0) && !(p === 1 && e[0] === "u") && !e.startsWith("fri", p + f.length); })) ud.push(...indeks.get(o));
    }
    return ud;
  };
  // Lange ord deles i to kendte: "chokoladeis" er chokolade og is.
  const delt = gem(w => {
    if (w.length > 6) for (let p = 3; p < w.length - 1; p++) {
      const a = w.slice(0, p), b = w.slice(p);
      if (kendt(b)) for (const x of /[es]$/.test(a) ? [a, a.slice(0, -1)] : [a]) if (kendt(x)) return [x, b];
    }
    return null;
  });

  const butik = w => { const b = w.length > 2 ? [...butikker].filter(([, o]) => o.some(x => x.startsWith(w) || w.length > 4 && x.includes(w))).map(x => x[0]) : []; return b.length && (w.length > 3 || /\d/.test(w)) ? b : null; };
  const butiksled = (navn, b) => ({ navn, trin: new Map(varer.flatMap((v, i) => b.includes(v.butik) ? [[i, 3]] : [])) });
  const ordet = (w, sidst) => {   // et enkelt ord bliver til et eller flere led
    const e = emneFor([w]);
    if (e) return [emne(e, [w])];
    const b = butik(w);
    if (b) return [butiksled(b.length > 1 ? w : b[0], b)];
    const hjem = n => [{ navn: w, trin: new Map([...egne(n)].map(i => [i, 2])) }], h = hjemme.get(stamme(w));
    if (sidst && w.length > 3 && !iOrdforraadet(w) && !h) { const f = FORSLAG.find(o => o.startsWith(w)); if (f) return [emne(praecis.get(f), [w])]; }
    const trin = iNavnet(w), d = delt(w);
    if ([...trin.values()].some(n => n >= 3)) return [d ? sammensat(w, d) : { navn: w, trin }];
    const led = d && d.flatMap(x => ordet(x));
    if (led && [...alle(led.map(l => l.trin)).values()].some(n => n >= 2.5)) return led;
    if (trin.size) return [{ navn: w, trin }];
    if (h) return hjem(h);
    const r = rettet(w);
    if (r) return ordet(r).map(l => ({ ...l, rettet: true }));
    const n = d && emneFor([d[1]]) || slaegt(w);   // sidst i et sammensat ord står det, varen er: "sodavandsis" er is
    return n ? hjem(n) : led;
  };
  // Et sammensat ord rammer også varer, hvor delene står hver for sig: "æblejuice" finder "Juice med æble og pære".
  const sammensat = (w, to) => {
    const hver = to.map(x => ordet(x)), led = hver.every(Boolean) ? hver.flat() : [], trin = new Map([...iNavnet(w)].map(([i, n]) => [i, n === 3 ? 4 : n]));
    if (led.length) for (const [i, n] of alle(led.map(l => l.trin))) if (n >= 2.5 && !(trin.get(i) >= 3)) trin.set(i, 3);
    return { navn: w, trin, dele: led };
  };
  // To ord, der hører sammen: "hvid vin", "rug brød" og "kylling salat". Et kort andet ord skal passe helt, ellers bliver "grøn te" til "grønt".
  const samlet = (a, b) => {
    const m = [a + b, a + "e" + b, a + "s" + b, a.replace(/e$/, "") + b];
    return { emne: m.find(x => praecis.has(x) || b.length > 3 && emneFor([x])), ord: m.find(x => indeks.has(x)) };
  };

  // Deler det skrevne i led. Den længste kendte vending vinder, så "chili con carne" ikke bliver til chili.
  function forstaa(tekst) {
    const t = ordI(tekst.replace(/[+&/]|,(?!\d)/g, " og ")), kunFyld = w => FYLD.has(w) || /^(?:[\d.]+|[a-zæøå])$/.test(w) && !butik(w);
    // Er der kun fyldord, tæller emnerne blandt dem: "mad" er aftensmad, mens "ugens bedste tilbud" er det hele.
    const alt = t.every(kunFyld), fyld = t.map(w => kunFyld(w) && !(alt && emneFor([w]))), led = [], uden = [], ukendte = [];
    let minus = false, bag = false;
    for (let i = 0; i < t.length;) {
      const naeste = i + 1 < t.length && !fyld[i] && !fyld[i + 1] ? samlet(t[i], t[i + 1]) : {};
      let fundet = null, n = 1;
      for (let k = Math.min(5, t.length - i); k > 0 && !fundet; k--) {
        const r = t.slice(i, i + k), kort = r.filter((_, j) => !fyld[i + j]);
        if (k === 1 && (fyld[i] || naeste.emne || naeste.ord)) break;
        const e = emneFor(r) || !fyld[i] && kort.length > 1 && kort.length < k && emneFor(kort), b = butiksnavne.get(r.join(""));
        if (e) fundet = [emne(e, r.filter(w => !FYLD.has(w)).length ? r.filter(w => !FYLD.has(w)) : r)];
        else if (b) fundet = [butiksled(b, [b])];
        if (fundet) n = k;
      }
      if (!fundet && ["uden", "ikke", "undtagen"].includes(t[i]) && i + 1 < t.length) { minus = true; i++; continue; }
      if (!fundet && fyld[i]) { bag ||= led.length > 0 && ["til", "på", "i", "for"].includes(t[i]); i++; continue; }
      if (!fundet && (naeste.emne || naeste.ord)) { fundet = [naeste.emne ? emne(emneFor([naeste.emne]), [naeste.emne]) : sammensat(naeste.ord, [t[i], t[i + 1]])]; n = 2; }
      if (!fundet) fundet = ordet(t[i], i === t.length - 1);
      const ord = t.slice(i, i + n).join(" ");
      if (!fundet) ukendte.push(ord);
      else if (minus) uden.push({ navn: ord, varer: [...fundet.flatMap(l => [...[...l.trin].filter(x => x[1] > 2).map(x => x[0]), ...l.emne ? hent(l.emne, ordbog[l.emne].uden, []).med : []]), ...indeholder(ord.replace(/ /g, ""))] });
      else led.push(...fundet.map(l => ({ ...l, skrevet: ord, bag: bag || BESKRIVER.has(ord) })));
      i += n;
      minus = minus && ["og", "eller"].includes(t[i]);   // "uden nødder og chokolade" er uden begge dele
    }
    return { led: led.filter((l, i) => led.findIndex(x => x.navn === l.navn) === i), uden, ukendte };
  }

  return tekst => {
    const { led, uden, ukendte } = forstaa(tekst);
    if (!led.length && !uden.length && !ukendte.length) return null;
    const vaek = new Set(uden.flatMap(u => u.varer));
    const rens = m => new Map([...m].filter(([i]) => !vaek.has(i)));
    // Kun begyndelsen af et ord er skrevet, eller varen findes kun i sammensatte navne. Så er de træffene.
    const direkte = m => [...m.values()].some(n => n >= 3);
    const loeft = m => { if (!direkte(m)) for (const [i, n] of m) if (n === 2.5) m.set(i, 3); return m; };
    const saml = l => l.length === 1 ? loeft(rens(l[0].trin))   // varer, der passer på alle led
      : new Map([...rens(alle(l.map(x => x.trin)))].map(([i, n]) => [i, n >= 2.5 ? 3 + l.reduce((s, x) => s + x.trin.get(i), 0) / 100 : n]));
    let trin = led.length ? saml(led) : new Map(uden.length ? varer.flatMap((_, i) => vaek.has(i) ? [] : [[i, 3]]) : []), vigtige = led;
    // Passer intet på det hele, afgør det vigtigste ord: "sovs til bøf" er sovs, og "danske æbler" er æbler. Det, der også har med resten at gøre, kommer først.
    const v = led.filter(l => !l.bag || l.krav), kerne = v.some(l => !l.krav) ? v : led;
    if (kerne.length < led.length && !direkte(trin)) {
      const m = saml(kerne);
      if (direkte(m)) { m.forEach((n, i) => { if (trin.has(i)) m.set(i, n >= 3 ? n + 1 : 2.4); }); trin = m; vigtige = kerne; }
    }
    // Hvert led for sig, til når ingen eller kun få varer passer på det hele. Krav som glutenfri skal stadig være opfyldt.
    const enkelte = vigtige.length > 1 ? kerne : vigtige.length && vigtige[0].dele || [], krav = enkelte.filter(l => l.krav);
    const hver = enkelte.map(l => ({ navn: l.navn, trin: loeft(rens(alle([...new Set([l, ...krav])].map(x => x.trin)))) })).filter(l => l.trin.size);
    const e = vigtige.length === 1 && vigtige[0].emne, glat = s => stamme(ordI(s).join("")), besked = led.map(l => l.emne && ordbog[l.emne].besked).find(Boolean);
    return { trin, hver, led, besked, uden: uden.map(u => u.navn), ukendte, krav: krav.length > 0 || uden.length > 0 || led.some(l => l.krav),
      // Hvad der søges på, når det er noget andet end det skrevne.
      tolket: !besked && (vigtige !== led || led.some(l => l.rettet || glat(l.navn) !== glat(l.skrevet))) ? [...new Set(vigtige.map(l => l.navn))] : null,
      // Emnets underemner, så der kan vælges et af dem.
      under: (e ? dele(ordbog[e].varer) : []).filter(n => n !== e && erEmne(n)).map(n => ({ navn: n, trin: new Map([...trin].filter(([i]) => egne(n).has(i))) })).filter(x => x.trin.size) };
  };
}
