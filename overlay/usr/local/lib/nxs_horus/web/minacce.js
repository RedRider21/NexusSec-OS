/* SPDX-License-Identifier: AGPL-3.0-or-later
   Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.

   HORUS - vista "Minacce": attori delle minacce (2026-12).
   Dati: istantanea offline MISP Galaxy + MITRE ATT&CK (nxs_horus/attori.py),
   servita da /api/actors*. Pensata per essere facile: una casella di ricerca,
   quattro domande pronte, filtri facoltativi; la mappa mostra origine e Paesi
   colpiti; la scheda ha pulsanti con un verbo chiaro.
   Usa le funzioni globali di app.js: map, esc, addDossier, loadNews. */
"use strict";
(function () {
  const $ = id => document.getElementById(id);
  const SECTOR = {
    government: "Governi", military: "Difesa e forze armate", diplomacy: "Diplomazia e think tank",
    politics: "Politica ed elezioni", civil: "Società civile e giornalisti", energy: "Energia",
    finance: "Finanza e banche", crypto: "Criptovalute", health: "Sanità e farmaceutica",
    education: "Università e ricerca", telecom: "Telecomunicazioni", technology: "Tecnologia e software",
    media: "Media", manufacturing: "Industria", transport: "Trasporti e logistica",
    aerospace: "Aerospazio", retail: "Commercio", gaming: "Giochi e scommesse", legal: "Studi legali",
    religion: "Organizzazioni religiose", agri: "Agricoltura e alimentare",
  };
  const TYPE = {
    espionage: "Spionaggio", crime: "Criminalità finanziaria", ransomware: "Ransomware",
    hacktivism: "Hacktivismo", sabotage: "Sabotaggio", unknown: "Non classificato",
  };
  const TYPE_CLS = { espionage: "y", ransomware: "r", crime: "r", sabotage: "r", hacktivism: "v" };
  const TACTIC = {
    "reconnaissance": "Ricognizione", "resource-development": "Preparazione delle risorse",
    "initial-access": "Accesso iniziale", "execution": "Esecuzione", "persistence": "Persistenza",
    "privilege-escalation": "Aumento dei privilegi", "defense-evasion": "Elusione delle difese",
    "credential-access": "Furto di credenziali", "discovery": "Esplorazione",
    "lateral-movement": "Movimento laterale", "collection": "Raccolta dati",
    "command-and-control": "Comando e controllo", "exfiltration": "Esfiltrazione", "impact": "Impatto",
  };

  let META = null;              // { date, countries, ... }
  let current = null;           // scheda aperta
  let lastQuery = null;         // per ridisegnare al cambio lingua
  const actLayer = L.layerGroup().addTo(map);

  // ---- utilita' ----
  function cname(iso) {
    const c = META && META.countries[iso];
    if (!c) return iso || "";
    const n = c[2], l = (window.HorusLang && HorusLang.lang) || "it";
    return n[l] || n.en || iso;
  }
  function flag(iso) {
    if (!iso || iso.length !== 2) return "";
    return String.fromCodePoint(...[...iso.toUpperCase()].map(c => 127397 + c.charCodeAt(0)));
  }
  function ll(iso) {
    const c = META && META.countries[iso];
    return c ? [c[1], c[0]] : null;
  }
  async function j(url, opt) {
    const r = await fetch(url, opt);
    return r.json();
  }
  function originTxt(a) {
    return a.origin ? '<span class="notr">' + flag(a.origin) + " " + esc(cname(a.origin)) + "</span>"
      : (a.type === "ransomware" || a.type === "crime" ? "criminale" : "origine non dichiarata");
  }

  // ---- metadati (Paesi, data dei dati) ----
  async function loadMeta() {
    try { META = await j("api/actors/meta"); } catch (e) { META = null; }
    if (!META || META.error) {
      $("thr-count").textContent = "Dati degli attori non disponibili: premi «Aggiorna i dati».";
      return false;
    }
    $("thr-date").textContent = _t("dati del {0} · funziona offline", fmtDate(META.date));
    fillSelects();
    return true;
  }
  function fmtDate(d) {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(d || "");
    return m ? m[3] + "/" + m[2] + "/" + m[1] : (d || "");
  }
  function fillSelects() {
    const keep = id => $(id).value;
    const opt = (v, t, notr) => '<option value="' + esc(v) + '"' + (notr ? ' class="notr"' : "") + ">" + esc(t) + "</option>";
    const cs = Object.keys(META.countries).map(k => [k, cname(k)]).sort((a, b) => a[1].localeCompare(b[1]));
    ["thr-country", "thr-origin"].forEach(id => {
      const v = keep(id);
      $(id).innerHTML = opt("", id === "thr-origin" ? "Tutte" : "Tutti") +
        cs.map(c => opt(c[0], flag(c[0]) + " " + c[1], true)).join("");
      $(id).value = v;
    });
    let v = keep("thr-sector");
    $("thr-sector").innerHTML = opt("", "Tutti") +
      Object.keys(SECTOR).map(k => [k, _t(SECTOR[k])]).sort((a, b) => a[1].localeCompare(b[1]))
        .map(s => opt(s[0], SECTOR[s[0]])).join("");
    $("thr-sector").value = v;
    v = keep("thr-type");
    $("thr-type").innerHTML = opt("", "Tutti") + Object.keys(TYPE).map(k => opt(k, TYPE[k])).join("");
    $("thr-type").value = v;
  }

  // ---- ricerca ed elenco ----
  let timer = null;
  function params() {
    return { q: $("thr-q").value.trim(), country: $("thr-country").value, sector: $("thr-sector").value,
      type: $("thr-type").value, origin: $("thr-origin").value };
  }
  async function search(p, label) {
    lastQuery = { p: p, label: label };
    const qs = new URLSearchParams();
    Object.keys(p).forEach(k => { if (p[k]) qs.set(k, p[k]); });
    $("thr-count").textContent = "Cerco…";
    let d;
    try { d = await j("api/actors?" + qs.toString()); } catch (e) { d = { error: String(e) }; }
    if (d.error) { $("thr-count").textContent = "Dati degli attori non disponibili: premi «Aggiorna i dati»."; return; }
    const what = p.recent ? "ordinati per aggiornamento recente" : "ordinati per completezza della scheda";
    $("thr-count").textContent = d.total === 1 ? _t("1 gruppo") : _t("{0} gruppi · {1}", d.total, _t(what));
    renderList(d.items, p);
    drawOverview(d.items, p);
  }
  function renderList(items, p) {
    const ul = $("thr-list");
    if (!items.length) {
      ul.innerHTML = '<li class="thr-empty">Nessun gruppo trovato. Prova un altro nome o azzera i filtri.</li>';
      return;
    }
    ul.innerHTML = items.slice(0, 200).map(a => {
      const sect = (a.sectors || []).slice(0, 3).map(s => '<span class="pill">' + esc(SECTOR[s] || s) + "</span>").join("");
      const extra = a._recent ? '<span class="pill r">' + esc(_t("{0} vittime recenti", a._recent)) + "</span>" : "";
      return '<li class="thr-item' + (current && current.id === a.id ? " sel" : "") + '" data-id="' + esc(a.id) + '">' +
        '<div class="n"><span class="notr">' + esc(a.name) + '</span> <span class="o"><span class="notr">· </span><span>' + originTxt(a) + "</span></span></div>" +
        (a.aka && a.aka.length ? '<div class="a notr">' + esc(a.aka.slice(0, 4).join(", ")) + "</div>" : "") +
        '<div class="t"><span class="pill ' + (TYPE_CLS[a.type] || "") + '">' + esc(TYPE[a.type] || a.type) + "</span>" +
        sect + extra + "</div></li>";
    }).join("");
  }

  // ---- mappa ----
  function arc(a, b) {
    // arco quadratico (punti), curvato verso nord
    const pts = [], mx = (a[0] + b[0]) / 2 + Math.abs(a[1] - b[1]) * 0.18 + 6, my = (a[1] + b[1]) / 2;
    for (let t = 0; t <= 1.0001; t += 0.05) {
      pts.push([(1 - t) * (1 - t) * a[0] + 2 * (1 - t) * t * mx + t * t * b[0],
        (1 - t) * (1 - t) * a[1] + 2 * (1 - t) * t * my + t * t * b[1]]);
    }
    return pts;
  }
  // Clic su un cerchio: fumetto con azioni (prima il clic filtrava solo
  // l'elenco laterale, spesso non visibile: sembrava che non succedesse nulla).
  function mostraScheda() {
    const t = document.querySelector('.tab[data-panel="minacce"]');
    if (t && !t.classList.contains("is-active")) t.click();
  }
  function filtra(campo, iso) {
    current = null; $("actor-card").hidden = true;
    $("thr-q").value = ""; ["thr-sector", "thr-type", "thr-origin", "thr-country"].forEach(id => $(id).value = "");
    $(campo).value = iso;
    map.closePopup(); mostraScheda(); search(params());
  }
  function fumetto(iso, sotto, gruppi, azioni) {
    const box = document.createElement("div");
    box.className = "thr-pop";
    box.innerHTML = '<b class="notr">' + flag(iso) + " " + esc(cname(iso)) + "</b>" +
      (sotto ? '<div class="hint">' + esc(sotto) + "</div>" : "") +
      (gruppi.length ? "<ul>" + gruppi.map(a => '<li><a href="#" class="notr" data-id="' + esc(a.id) + '">' +
        esc(a.name) + "</a></li>").join("") + "</ul>" : "") +
      azioni.map((x, i) => '<button type="button" class="btn btn-alt" data-az="' + i + '">' + esc(x[0]) + "</button>").join("");
    box.addEventListener("click", ev => {
      const g = ev.target.closest("[data-id]");
      if (g) { ev.preventDefault(); map.closePopup(); mostraScheda(); openActor(g.dataset.id); return; }
      const b = ev.target.closest("[data-az]");
      if (b) azioni[+b.dataset.az][1]();
    });
    return box;
  }
  function drawOverview(items, p) {
    actLayer.clearLayers();
    if (current) return drawActor(current);
    // Panoramica: Paesi d'origine dei gruppi trovati (piu' gruppi = cerchio piu' grande)
    const cnt = {};
    items.forEach(a => { if (a.origin) cnt[a.origin] = (cnt[a.origin] || 0) + 1; });
    Object.keys(cnt).forEach(iso => {
      const c = ll(iso); if (!c) return;
      L.circleMarker(c, { radius: Math.min(26, 5 + Math.sqrt(cnt[iso]) * 3), color: "#00e5ff", weight: 1.5,
        fillColor: "#00e5ff", fillOpacity: 0.28 })
        .bindTooltip('<span class="notr">' + flag(iso) + " " + esc(cname(iso)) + "</span>: " +
          esc(_t("{0} gruppi", cnt[iso])))
        .bindPopup(() => fumetto(iso, _t("{0} gruppi", cnt[iso]), items.filter(a => a.origin === iso).slice(0, 8),
          [[_t("Mostra tutti nell'elenco"), () => filtra("thr-origin", iso)]]), { maxWidth: 280 })
        .addTo(actLayer);
    });
    if (p && p.country) {
      const c = ll(p.country);
      if (c) L.circleMarker(c, { radius: 9, color: "#ff5a8a", weight: 2, fillColor: "#ff5a8a", fillOpacity: 0.5 })
        .bindTooltip('<span class="notr">' + esc(cname(p.country)) + "</span>").addTo(actLayer);
    }
  }
  function drawActor(a) {
    actLayer.clearLayers();
    const o = a.origin && ll(a.origin);
    const pts = [];
    (a.victims || []).forEach(iso => {
      const c = ll(iso); if (!c) return;
      pts.push(c);
      L.circleMarker(c, { radius: 6, color: "#ff5a8a", weight: 1.5, fillColor: "#ff5a8a", fillOpacity: 0.45 })
        .bindTooltip('<span class="notr">' + flag(iso) + " " + esc(cname(iso)) + "</span>")
        .bindPopup(() => fumetto(iso, _t("Paese colpito da {0}", a.name), [],
          [[_t("Altri gruppi che colpiscono questo Paese"), () => filtra("thr-country", iso)]]), { maxWidth: 280 })
        .addTo(actLayer);
      if (o) L.polyline(arc(o, c), { color: "#ff5a8a", weight: 1.3, opacity: 0.7, dashArray: "5 5",
        interactive: false }).addTo(actLayer);
    });
    if (o) {
      pts.push(o);
      L.circleMarker(o, { radius: 10, color: "#00e5ff", weight: 2, fillColor: "#00e5ff", fillOpacity: 0.45 })
        .bindTooltip('<span class="notr">' + flag(a.origin) + " " + esc(cname(a.origin)) + "</span> — " +
          esc(_t("origine attribuita")))
        .bindPopup(() => fumetto(a.origin, _t("origine attribuita"), [],
          [[_t("Altri gruppi da questo Paese"), () => filtra("thr-origin", a.origin)]]), { maxWidth: 280 })
        .addTo(actLayer);
    }
    // la scheda copre la destra della mappa: si inquadra nello spazio libero
    const card = $("actor-card"), padR = card && !card.hidden ? card.offsetWidth + 30 : 30;
    if (pts.length > 1) map.fitBounds(L.latLngBounds(pts), { maxZoom: 4, paddingTopLeft: [40, 40], paddingBottomRight: [padR, 60] });
    else if (pts.length === 1) map.setView(pts[0], 4);
  }

  // ---- scheda ----
  async function openActor(id) {
    let a;
    try { a = await j("api/actor?id=" + encodeURIComponent(id)); } catch (e) { return; }
    if (!a || a.error) return;
    current = a;
    document.querySelectorAll("#thr-list .thr-item").forEach(li => li.classList.toggle("sel", li.dataset.id === id));
    renderCard();
    drawActor(a);
    if (window.HORUS_share) HORUS_share({ kind: "actor", id: a.id, name: a.name });
  }
  function techUrl(t) { return "https://attack.mitre.org/techniques/" + t.replace(".", "/") + "/"; }
  function renderCard() {
    const a = current, el = $("actor-card");
    if (!a) { el.hidden = true; return; }
    const vic = (a.victims || []).map(iso => flag(iso) + " " + cname(iso));
    const sect = (a.sectors || []).map(s => esc(SECTOR[s] || s));
    let tech = "";
    (a.tech_by_tactic || []).forEach(t => {
      const list = t[3] || [];
      tech += '<div class="tt' + (list.length ? " on" : "") + '"><div class="tn">' + esc(TACTIC[t[0]] || t[2]) +
        ' <b>' + list.length + "</b></div>" +
        list.map(x => '<a class="tc notr" href="' + esc(techUrl(x[0])) + '" target="_blank" rel="noopener" title="' +
          esc(x[0]) + '">' + esc(x[1]) + "</a>").join("") + "</div>";
    });
    const nTech = (a.tech || []).length;
    el.innerHTML =
      '<div class="ac-head" id="ac-head"><div><h2 class="notr">' + esc(a.name) + "</h2>" +
      '<div class="ac-sub"><span class="pill ' + (TYPE_CLS[a.type] || "") + '">' + esc(TYPE[a.type] || a.type) + "</span> " +
      (a.g ? '<a class="pill notr" href="https://attack.mitre.org/groups/' + esc(a.g) + '/" target="_blank" rel="noopener">ATT&amp;CK ' + esc(a.g) + "</a>" : "") +
      "</div></div>" +
      '<button class="ac-btn" id="ac-wide" title="Allarga">&#10064;</button>' +
      '<button class="ac-btn" id="ac-close" title="Chiudi">&#10005;</button></div>' +
      '<div class="ac-body">' +
      (a.aka && a.aka.length ? '<div class="ac-aka"><span>Conosciuto anche come</span> <span class="notr">' + esc(a.aka.join(" · ")) + "</span></div>" : "") +
      '<h3>In breve</h3><p class="ac-desc notr" id="ac-desc">' + esc(a.desc || "—") + "</p>" +
      (a.desc ? '<button class="ac-link" id="ac-tr">Traduci</button>' : "") +
      '<table class="ac-kv">' +
      "<tr><td>Origine</td><td>" + (a.origin ? originTxt(a) : esc(_t(originTxt(a)))) +
      (a.sponsor ? ' <span class="small notr">(' + esc(a.sponsor) + ")</span>" : "") + "</td></tr>" +
      (a.conf ? "<tr><td>Fiducia nell'attribuzione</td><td>" + esc(a.conf) + "%</td></tr>" : "") +
      (a.since ? "<tr><td>Attivo dal</td><td>" + esc(a.since) + "</td></tr>" : "") +
      (a.mod ? "<tr><td>Scheda ATT&CK aggiornata</td><td>" + esc(fmtDate(a.mod)) + "</td></tr>" : "") +
      "<tr><td>Settori colpiti</td><td>" + (sect.length ? sect.map(s => '<span class="pill">' + s + "</span>").join(" ") : "—") + "</td></tr>" +
      "<tr><td>Paesi colpiti</td><td><span class=\"notr\">" + (vic.length ? esc(vic.join(", ")) : "—") + "</span>" +
      ((a.victims_other || []).length ? '<div class="small notr">' + esc(a.victims_other.join(" · ")) + "</div>" : "") +
      "</td></tr></table>" +
      (nTech ? '<h3>' + esc(_t("Come attacca (MITRE ATT&CK) · {0} tecniche", nTech)) + "</h3>" +
        '<p class="hint">Tocca una tecnica per la descrizione ufficiale.</p><div class="ac-tech">' + tech + "</div>" : "") +
      ((a.sw || []).length ? "<h3>Malware e strumenti</h3><div class=\"ac-sw\">" +
        a.sw.map(s => '<button class="thr-chip notr" data-sw="' + esc(s) + '">' + esc(s) + "</button>").join("") + "</div>" : "") +
      '<h3>Collegamenti con quello che vedi in HORUS</h3><div id="ac-links" class="small">…</div>' +
      '<div class="ac-actions">' +
      '<button class="btn" id="ac-dossier">&#128204; Aggiungi al fascicolo</button>' +
      '<button class="btn btn-alt" id="ac-graph">&#128376; Mostra nel grafo</button>' +
      '<button class="btn btn-alt" id="ac-news">&#128240; Notizie su questo gruppo</button>' +
      '<button class="btn btn-alt" id="ac-watch">&#128276; Avvisami se torna nelle notizie</button>' +
      '<button class="btn btn-alt pass-analyst" data-t="' + esc(a.name) + '" data-d="' + esc(_t(TYPE[a.type] || "")) +
      '" data-actor="' + esc(a.name) + '">&#10140; Passa all\'analista</button>' +
      "</div>" +
      ((a.refs || []).length ? '<h3>Fonti</h3><ul class="ac-refs">' + a.refs.map(r =>
        '<li><a class="notr" href="' + esc(r) + '" target="_blank" rel="noopener">' + esc(r.replace(/^https?:\/\//, "").slice(0, 70)) + "</a></li>").join("") + "</ul>" : "") +
      '<p class="ac-src">Fonti: MISP Galaxy (CC0) · MITRE ATT&amp;CK® (© The MITRE Corporation). ' +
      "Le attribuzioni sono quelle dichiarate dalle fonti, non di HORUS.</p></div>";
    el.hidden = false;
    $("ac-close").onclick = closeCard;
    $("ac-wide").onclick = () => el.classList.toggle("wide");
    if ($("ac-tr")) $("ac-tr").onclick = translateDesc;
    $("ac-dossier").onclick = () => addToCase(false);
    $("ac-graph").onclick = () => addToCase(true);
    $("ac-news").onclick = () => newsAbout(a.name);
    $("ac-watch").onclick = () => {
      if (window.HORUS_watchAdd) HORUS_watchAdd({ kind: "news", q: a.name, label: _t("«{0}» torna nelle notizie", a.name) });
      else toast(_t("Le sorveglianze arrivano con la sala operativa."));
    };
    el.querySelectorAll("[data-sw]").forEach(b => b.onclick = () => { $("thr-q").value = b.dataset.sw; search(params()); });
    if (typeof makeDraggable === "function" && !el.__drag) { makeDraggable("actor-card", "ac-head"); el.__drag = 1; }
    links(a);
  }
  function closeCard() {
    current = null;
    $("actor-card").hidden = true;
    document.querySelectorAll("#thr-list .thr-item").forEach(li => li.classList.remove("sel"));
    if (lastQuery) search(lastQuery.p); else actLayer.clearLayers();
  }
  async function translateDesc() {
    const b = $("ac-tr"), d = $("ac-desc");
    if (d.dataset.tr) {            // torna all'originale
      d.textContent = current.desc; delete d.dataset.tr; b.textContent = _t("Traduci"); return;
    }
    b.textContent = _t("Traduco…");
    try {
      const r = await j("api/translate", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ q: [current.desc], tl: (window.HorusLang && HorusLang.lang) || "it" }) });
      if (r.t && r.t[0]) { d.textContent = r.t[0]; d.dataset.tr = "1"; b.textContent = _t("Testo originale"); return; }
      throw new Error(r.error || "");
    } catch (e) { b.textContent = _t("Traduzione non disponibile (serve la rete)"); }
  }
  async function links(a) {
    // C2 attivi (Feodo) il cui malware compare tra gli strumenti del gruppo
    const out = [];
    const sw = (a.sw || []).map(s => s.toLowerCase());
    try {
      const c2 = await j("api/feed/c2");
      const hit = (c2.features || []).filter(f => {
        const m = ((f.properties || {}).actor_q || "").toLowerCase();
        return m && sw.some(s => s === m || s.indexOf(m) >= 0 || m.indexOf(s) >= 0);
      });
      if (hit.length) out.push(_t("⚡ {0} server di comando (C2) attivi usano un malware di questo gruppo", hit.length));
    } catch (e) { /* offline */ }
    try {
      const rw = await j("api/feed/ransomware");
      const names = [a.name].concat(a.aka || []).map(s => s.toLowerCase());
      const hit = (rw.features || []).filter(f => names.indexOf(((f.properties || {}).actor || "").toLowerCase()) >= 0);
      if (hit.length) out.push(_t("⚡ {0} vittime ransomware recenti rivendicate da questo gruppo", hit.length));
    } catch (e) { /* offline */ }
    const box = $("ac-links");
    if (box && current === a) box.textContent = out.length ? out.join(" · ") :
      _t("Nessun collegamento con i dati in tempo reale di questo momento.");
  }
  function addToCase(graph) {
    const a = current; if (!a) return;
    const det = [TYPE[a.type] ? _t(TYPE[a.type]) : "", a.origin ? cname(a.origin) : "",
      (a.aka || []).slice(0, 4).join(", "), a.g ? "ATT&CK " + a.g : ""].filter(Boolean).join(" · ");
    const c = a.origin && ll(a.origin);
    addDossier("attore", a.name, det, { target: a.name, tags: ["minaccia", a.type].concat(a.sectors || []).slice(0, 8),
      lat: c ? c[0] : undefined, lon: c ? c[1] : undefined });
    toast(_t("«{0}» aggiunto al fascicolo", a.name));
    if (graph && window.HORUS_openGraph) HORUS_openGraph();
  }
  function newsAbout(name) {
    const q = $("ticker-q");
    if (q) q.value = name;
    if (typeof loadNews === "function") loadNews(name);
    const t = $("ticker"); if (t) t.classList.remove("min");
  }
  function toast(msg) {
    let t = $("thr-toast");
    if (!t) { t = document.createElement("div"); t.id = "thr-toast"; document.body.appendChild(t); }
    t.textContent = msg; t.classList.add("on");
    clearTimeout(t.__t); t.__t = setTimeout(() => t.classList.remove("on"), 2600);
  }

  // ---- domande pronte ----
  async function ask(kind) {
    document.querySelectorAll(".thr-chip[data-ask]").forEach(c => c.classList.toggle("on", c.dataset.ask === kind));
    current = null; $("actor-card").hidden = true;
    $("thr-q").value = ""; ["thr-sector", "thr-type", "thr-origin", "thr-country"].forEach(id => $(id).value = "");
    if (kind === "country") { $("thr-country").value = "IT"; return search(params()); }
    if (kind === "health") { $("thr-sector").value = "health"; return search(params()); }
    if (kind === "recent") return search(Object.assign(params(), { recent: "1" }));
    if (kind === "rw") return activeRansomware();
  }
  async function activeRansomware() {
    $("thr-count").textContent = "Leggo le rivendicazioni recenti (ransomware.live)…";
    let feats = [];
    try { feats = (await j("api/feed/ransomware")).features || []; } catch (e) { /* offline */ }
    const cnt = {};
    feats.forEach(f => { const g = (f.properties || {}).actor; if (g) cnt[g] = (cnt[g] || 0) + 1; });
    const names = Object.keys(cnt).sort((a, b) => cnt[b] - cnt[a]).slice(0, 30);
    if (!names.length) {            // offline: tutti i gruppi ransomware noti
      $("thr-type").value = "ransomware";
      return search(params());
    }
    const items = [];
    for (const n of names) {
      let a = null;
      try { a = (await j("api/actors/byname?n=" + encodeURIComponent(n))).actor; } catch (e) { /* */ }
      items.push(a ? Object.assign({}, a, { _recent: cnt[n] }) :
        { id: "", name: n, aka: [], type: "ransomware", sectors: [], _recent: cnt[n], _nocard: true });
    }
    lastQuery = { p: {}, label: "rw" };
    $("thr-count").textContent = _t("{0} gruppi con vittime rivendicate di recente", items.length);
    renderList(items, {});
    actLayer.clearLayers();
  }

  // ---- aggiornamento dei dati ----
  async function update() {
    const mb = (META && META.download_mb) || 59;
    const ok = typeof hConfirm === "function"
      ? await hConfirm(_t("Scarico circa {0} MB da GitHub (MISP Galaxy e MITRE ATT&CK) e rigenero i dati. Continuo?", mb),
        { title: _t("Aggiorna i dati"), ok: _t("Scarica") })
      : true;
    if (!ok) return;
    try { await j("api/actors/update", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); }
    catch (e) { /* */ }
    const STEP = { misp: "MISP Galaxy", ransomware: "ransomware", attack: "MITRE ATT&CK", countries: "Paesi", build: "elaborazione" };
    const poll = setInterval(async () => {
      let s = {};
      try { s = await j("api/actors/update"); } catch (e) { return; }
      if (s.running) { $("thr-date").textContent = _t("Aggiorno: {0} ({1}%)", _t(STEP[s.step] || s.step), s.done); return; }
      clearInterval(poll);
      if (s.error) { $("thr-date").textContent = _t("Aggiornamento non riuscito: {0}", s.error); return; }
      await loadMeta();
      toast(_t("Dati aggiornati"));
      if (lastQuery) search(lastQuery.p);
    }, 1500);
  }

  // ---- eventi ----
  $("thr-q").addEventListener("input", () => {
    clearTimeout(timer);
    document.querySelectorAll(".thr-chip[data-ask]").forEach(c => c.classList.remove("on"));
    timer = setTimeout(() => search(params()), 250);
  });
  ["thr-country", "thr-sector", "thr-type", "thr-origin"].forEach(id => $(id).addEventListener("change", () => search(params())));
  $("thr-reset").addEventListener("click", () => {
    ["thr-sector", "thr-type", "thr-origin", "thr-country"].forEach(id => $(id).value = "");
    $("thr-q").value = ""; search(params());
  });
  document.querySelectorAll(".thr-chip[data-ask]").forEach(c => c.addEventListener("click", () => ask(c.dataset.ask)));
  $("thr-list").addEventListener("click", ev => {
    const li = ev.target.closest(".thr-item");
    if (!li) return;
    if (li.dataset.id) openActor(li.dataset.id);
    else newsAbout(li.querySelector(".n .notr").textContent);
  });
  $("thr-update").addEventListener("click", update);
  // Collegamenti dai fumetti della mappa (ransomware -> gruppo, C2 -> malware)
  document.addEventListener("click", async ev => {
    const b = ev.target.closest(".actor-link");
    if (!b) return;
    ev.preventDefault();
    showPanel();
    if (b.dataset.n) {
      let a = null;
      try { a = (await j("api/actors/byname?n=" + encodeURIComponent(b.dataset.n))).actor; } catch (e) { /* */ }
      if (a) return openActor(a.id);
      $("thr-q").value = b.dataset.n; return search(params());
    }
    $("thr-q").value = b.dataset.q; search(params());
  });
  function showPanel() {
    const t = document.querySelector('.tab[data-panel="minacce"]');
    if (t && !t.classList.contains("is-active")) t.click();
  }
  // Al cambio lingua: nomi dei Paesi e testi composti si ridisegnano
  document.addEventListener("horus-lang", () => {
    if (!META) return;
    fillSelects();
    $("thr-date").textContent = _t("dati del {0} · funziona offline", fmtDate(META.date));
    if (current) renderCard();
    if (lastQuery && lastQuery.label !== "rw") search(lastQuery.p);
  });

  // API per la sala operativa e le altre pareti
  window.HORUS_actors = { open: openActor, search: q => { showPanel(); $("thr-q").value = q; search(params()); },
    ask: kind => { showPanel(); ask(kind); }, get current() { return current; } };

  // Avvio: dati pronti appena si apre la scheda (o subito nella vista Minacce)
  let started = null;
  function start() {
    if (!started) started = loadMeta().then(ok => { if (ok) search(params()); return ok; });
    return started;
  }
  const tab = document.querySelector('.tab[data-panel="minacce"]');
  if (tab) tab.addEventListener("click", start);
  if (typeof VISTA !== "undefined" && VISTA === "minacce") { showPanel(); start(); }
  // ?attore=<id> (per le pareti e i collegamenti)
  const pa = new URLSearchParams(location.search).get("attore");
  if (pa) { showPanel(); start().then(() => openActor(pa)); }
})();
