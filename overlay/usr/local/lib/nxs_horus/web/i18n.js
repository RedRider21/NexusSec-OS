/* SPDX-License-Identifier: AGPL-3.0-or-later
   Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.

   HORUS - lingua dell'interfaccia (it/en/fr/es/de), 2026-12.

   Stile gettext: la CHIAVE e' il testo italiano stesso. i18n/<lingua>.json
   contiene { "testo italiano": "traduzione" }; le chiavi con {0}, {1}...
   sono modelli per i testi con numeri o nomi dentro ("{0} gruppi").
   Un osservatore traduce sia l'HTML di partenza sia tutto quello che il
   codice aggiunge dopo (liste, schede, fumetti della mappa), senza toccare
   ogni riga di app.js. L'originale italiano resta salvato su ogni nodo: si
   puo' cambiare lingua al volo, avanti e indietro.

   Lingua: quella di NexusSec (pannello / Centro di Controllo), seguita anche
   al volo; il selettore 🌐 in HORUS la cambia solo per HORUS.
   Nel codice: _t("Testo con {0}", valore) per avvisi, conferme e testi su
   canvas. Elementi con class="notr" (o translate="no") non si traducono:
   contenuti dell'utente, notizie, nomi propri. */
"use strict";
(function () {
  const ATTRS = ["title", "placeholder", "aria-label", "alt", "data-tip"];
  const NAMES = { it: "Italiano", en: "English", fr: "Français", es: "Español", de: "Deutsch" };
  const FLAGS = { it: "🇮🇹", en: "🇬🇧", fr: "🇫🇷", es: "🇪🇸", de: "🇩🇪" };
  const ORIG = "__hIt";            // testo italiano originale su nodo di testo
  const ORIG_A = "__hItA";         // attributi originali su elemento
  const DONE = "__hOut";           // ultimo valore scritto da noi (evita cicli)
  const GEN = "__hGen";            // lingua (generazione) con cui il nodo e' stato tradotto
  let gen = 0;                     // cresce a ogni load(): forza la ritraduzione
  const MISS = new Set();
  let rev = {}, rpats = [];        // al contrario: traduzione -> frase italiana
  let dict = {}, pats = [], lang = "it", status = { lang: "it", system: "it", override: "" };

  function getJSON(url) {
    // Sincrono di proposito: serve PRIMA che app.js costruisca l'interfaccia,
    // e il server e' locale (pochi millisecondi).
    try {
      const x = new XMLHttpRequest();
      x.open("GET", url, false);
      x.send(null);
      if (x.status === 200) return JSON.parse(x.responseText);
    } catch (e) { /* lingua di riserva: italiano */ }
    return null;
  }

  function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }

  function compile(d) {
    dict = d || {};
    pats = [];
    rev = {}; rpats = [];
    Object.keys(dict).forEach(k => {
      const v = dict[k];
      if (typeof v !== "string" || !v) return;
      if (k.indexOf("{0}") < 0) { if (rev[v] === undefined) rev[v] = k; return; }
      // modello al contrario: dalla frase tradotta si risale a quella italiana
      const vp = v.split(/\{(\d)\}/);
      let rre = "^";
      const rorder = [];
      vp.forEach((p, i) => { if (i % 2) { rre += "(.+?)"; rorder.push(+p); } else rre += esc(p); });
      if (rorder.length) rpats.push({ re: new RegExp(rre + "$"), out: k, order: rorder, lit: vp[0] });
      const parts = k.split(/\{(\d)\}/);
      let re = "^";
      const order = [];
      parts.forEach((p, i) => {
        if (i % 2) { re += "(.+?)"; order.push(+p); } else re += esc(p);
      });
      pats.push({ re: new RegExp(re + "$"), out: dict[k], order: order, lit: parts[0] });
    });
    pats.sort((a, b) => b.lit.length - a.lit.length);
    rpats.sort((a, b) => b.lit.length - a.lit.length);
  }

  // Il codice delle schede scrive spesso testi GIA' tradotti (HorusLang.tr, _t):
  // per poterli ritradurre al cambio di lingua serve la frase italiana di
  // partenza. null = non e' una nostra traduzione (testo italiano o dati).
  function toIt(s) {
    if (lang === "it" || !s) return null;
    s = s.replace(/\s+/g, " ");
    if (rev[s] !== undefined) return rev[s] === s ? null : rev[s];
    for (const p of rpats) {
      if (p.lit && s.indexOf(p.lit) !== 0) continue;
      const m = p.re.exec(s);
      if (m) {
        const args = [];
        p.order.forEach((n, i) => { const x = m[i + 1]; args[n] = rev[x] !== undefined ? rev[x] : x; });
        return fill(p.out, args);
      }
    }
    return null;
  }
  function itOf(cur) {
    const t = cur.trim();
    const it = toIt(t);
    return it === null ? cur : cur.replace(t, it);
  }

  function fill(tpl, args) {
    return tpl.replace(/\{(\d)\}/g, (m, n) => (args[+n] !== undefined ? args[+n] : m));
  }

  // Traduce un testo (gia' senza spazi ai bordi). null = nessuna traduzione.
  function tr(s) {
    if (lang === "it" || !s) return null;
    s = s.replace(/\s+/g, " ");               // l'HTML va a capo dentro le frasi
    const v = dict[s];
    if (typeof v === "string" && v) return v;
    for (const p of pats) {
      if (p.lit && s.indexOf(p.lit) !== 0) continue;
      const m = p.re.exec(s);
      if (m) {
        const args = [];
        p.order.forEach((n, i) => { args[n] = trPiece(m[i + 1]); });
        return fill(p.out, args);
      }
    }
    // frasi senza traduzione: HorusLang.missing() le elenca (per completare i dizionari)
    if (/[a-zà-ÿ]{3}/i.test(s) && MISS.size < 3000) MISS.add(s);
    return null;
  }
  // Un pezzo variabile dentro un modello puo' essere a sua volta un testo noto
  function trPiece(s) { const t = dict[s]; return typeof t === "string" && t ? t : s; }

  function skip(el) {
    for (let e = el; e && e.nodeType === 1; e = e.parentNode) {
      if (e.__hSkip !== undefined) return e.__hSkip;
      const tag = e.tagName;
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "TEXTAREA" || tag === "CODE" || tag === "PRE" ||
          (e.classList && e.classList.contains("notr")) || e.getAttribute("translate") === "no") {
        return true;
      }
    }
    return false;
  }

  function doText(n) {
    const cur = n.nodeValue;
    // scritto da noi: se la lingua non e' cambiata non c'e' nulla da fare,
    // altrimenti si ritraduce dall'italiano originale (bug 2026-12-06: dopo il
    // primo cambio di lingua i testi restavano nella lingua precedente)
    if (n[DONE] !== undefined && cur === n[DONE] && n[GEN] === gen) return;
    if (n[DONE] === undefined || cur !== n[DONE]) n[ORIG] = itOf(cur);   // nuovo testo dal codice
    n[GEN] = gen;
    const orig = n[ORIG];
    const t = orig.trim();
    if (!t || !/[A-Za-zÀ-ÿ]/.test(t)) return;
    if (n.parentNode && skip(n.parentNode)) return;
    const x = tr(t);
    const out = x === null ? orig : orig.replace(t, x);
    n[DONE] = out;
    if (cur !== out) n.nodeValue = out;
  }

  function doAttrs(el) {
    if (!el.getAttribute || skip(el)) return;
    let o = el[ORIG_A];
    ATTRS.forEach(a => {
      if (!el.hasAttribute(a)) return;
      const cur = el.getAttribute(a);
      if (!o) o = el[ORIG_A] = {};
      if (o[a] === undefined || (o["_" + a] !== cur)) o[a] = itOf(cur);   // cambiato dal codice
      const x = tr(o[a].trim());
      const out = x === null ? o[a] : x;
      o["_" + a] = out;
      if (cur !== out) el.setAttribute(a, out);
    });
    // pulsanti <input type=button value="...">
    if (el.tagName === "INPUT" && (el.type === "button" || el.type === "submit") && el.value) {
      if (!o) o = el[ORIG_A] = {};
      if (o.value === undefined || o._value !== el.value) o.value = itOf(el.value);
      const x = tr(o.value.trim());
      o._value = x === null ? o.value : x;
      el.value = o._value;
    }
  }

  function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) { doText(root); return; }
    if (root.nodeType !== 1 && root.nodeType !== 9 && root.nodeType !== 11) return;
    if (root.nodeType === 1) {
      if (skip(root)) return;
      doAttrs(root);
    }
    const w = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
      acceptNode(n) {
        if (n.nodeType === 1) {
          const tag = n.tagName;
          if (tag === "SCRIPT" || tag === "STYLE" || tag === "TEXTAREA" || tag === "CODE" || tag === "PRE" ||
              n.classList.contains("notr") || n.getAttribute("translate") === "no") return NodeFilter.FILTER_REJECT;
        }
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    let n;
    while ((n = w.nextNode())) {
      if (n.nodeType === 3) doText(n); else doAttrs(n);
    }
  }

  let titleOrig = null;
  function doTitle() {
    if (titleOrig === null || (document.title !== doTitle.out)) titleOrig = itOf(document.title);
    const x = tr(titleOrig.trim());
    doTitle.out = x === null ? titleOrig : x;
    if (document.title !== doTitle.out) document.title = doTitle.out;
  }

  function load(code) {
    lang = NAMES[code] ? code : "it";
    gen++;
    MISS.clear();                  // missing() riguarda la lingua attiva
    compile(lang === "it" ? {} : getJSON("i18n/" + lang + ".json"));
    document.documentElement.lang = lang;
  }

  // ---- API pubblica ----
  window._t = function (s) {
    const args = Array.prototype.slice.call(arguments, 1);
    const x = lang === "it" ? null : (dict[s] || null);
    return fill(typeof x === "string" && x ? x : s, args);
  };
  window.HorusLang = {
    get lang() { return lang; },
    get status() { return status; },
    names: NAMES, flags: FLAGS,
    missing() { return Array.from(MISS).sort(); },
    tr: s => { const x = tr(String(s).trim()); return x === null ? s : x; },
    translate: walk,
    // Cambia lingua: "" = segui la lingua di NexusSec
    set: async function (code) {
      try {
        const r = await fetch("api/lang", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ lang: code || "" }) });
        status = await r.json();
      } catch (e) { status = { lang: code || "it", system: status.system, override: code || "" }; }
      apply(status.lang);
    },
  };

  function apply(code) {
    if (code === lang && document.body.__hDone) return;
    load(code);
    walk(document.body);
    doTitle();
    document.body.__hDone = true;
    document.dispatchEvent(new CustomEvent("horus-lang", { detail: { lang: lang } }));
  }

  // Lingua iniziale (prima di app.js)
  status = getJSON("api/lang") || status;
  load(status.lang);

  // Selettore 🌐 nella testata di HORUS: "Segui NexusSec" + le 5 lingue
  function picker() {
    const btn = document.getElementById("lang-btn"), menu = document.getElementById("lang-menu");
    if (!btn || !menu) return;
    const cur = document.getElementById("lang-cur");
    function render() {
      if (cur) cur.textContent = lang.toUpperCase();
      const follow = !status.override;
      let h = '<li data-l="" class="notr' + (follow ? " sel" : "") + '">' + (follow ? "✓ " : "") +
        window._t("Segui la lingua di NexusSec") + ' <span class="small">(' + NAMES[status.system || "it"] + ")</span></li>";
      Object.keys(NAMES).forEach((k, i) => {
        const on = !follow && status.override === k;
        h += '<li data-l="' + k + '" class="notr' + (on ? " sel" : "") + (i === 0 ? " sep" : "") + '">' +
          (on ? "✓ " : "") + FLAGS[k] + " " + NAMES[k] + "</li>";
      });
      menu.innerHTML = h;
    }
    btn.addEventListener("click", ev => { ev.stopPropagation(); render(); menu.hidden = !menu.hidden; });
    menu.addEventListener("click", ev => {
      const li = ev.target.closest("li"); if (!li) return;
      menu.hidden = true;
      window.HorusLang.set(li.dataset.l).then(render);
    });
    document.addEventListener("click", () => { menu.hidden = true; });
    document.addEventListener("horus-lang", render);
    render();
  }

  function start() {
    picker();
    walk(document.body);
    doTitle();
    document.body.__hDone = true;
    new MutationObserver(muts => {
      if (lang === "it") {
        // In italiano i testi restano quelli del codice: basta ricordare
        // l'originale dei nodi nuovi, che si fa comunque al cambio lingua.
        return;
      }
      for (const m of muts) {
        if (m.type === "characterData") doText(m.target);
        else if (m.type === "attributes") doAttrs(m.target);
        else m.addedNodes.forEach(walk);
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true,
      attributes: true, attributeFilter: ATTRS });
    new MutationObserver(doTitle).observe(document.querySelector("title"), { childList: true });
    // Segue al volo la lingua scelta dal pannello di NexusSec
    setInterval(async () => {
      try {
        const s = await (await fetch("api/lang")).json();
        status = s;
        if (s.lang !== lang) apply(s.lang);
      } catch (e) { /* server momentaneamente occupato */ }
    }, 4000);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
