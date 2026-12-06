// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
//
// PROVE DIFENDIBILI (A1). Ogni voce del fascicolo porta con se' le sue prove:
// i file ORIGINALI ricevuti dalle fonti, con fonte, ora UTC, uscita (Tor/IP),
// impronta SHA-256 e anello della catena di custodia (tutto lato server, in
// ~/NexusSec-loot/horus/prove/). Qui: conferma, scheda della prova, verifica,
// pacchetto ZIP, cattura completa di una pagina, impostazioni.
"use strict";
(function () {
  const T = (s) => (window._t ? window._t(s) : s);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const post = (path, body) => fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  }).then(r => r.json());
  const utc = (s) => (s || "").replace("T", " ").replace("Z", " UTC");
  const caseId = () => {
    try { return (typeof currentCase !== "undefined" && currentCase && currentCase.id) || ""; }
    catch (e) { return ""; }
  };
  const allIds = () => {
    const out = [];
    try { (dossier || []).forEach(e => (e.prove || []).forEach(p => p.id && out.push(p.id))); }
    catch (e) { /* niente fascicolo */ }
    return out;
  };
  const statoTxt = {
    integra: "&#10004; " + "integra", alterata: "&#10006; ALTERATA", mancante: "&#9888; mancante",
  };

  // ---- conferma: le prove in sospeso diventano file + anello della catena ----
  async function conferma(entry) {
    const ids = (entry.prove || []).map(p => p.id).filter(Boolean);
    if (!ids.length) return;
    try {
      const r = await post("api/prove/conferma", { ids: ids, caso: caseId() });
      const by = {};
      (r.prove || []).forEach(p => { by[p.id] = p; });
      entry.prove = ids.filter(id => by[id]).map(id => by[id]);
      if (!entry.prove.length) delete entry.prove;
      if (typeof renderDossier === "function") renderDossier();
    } catch (e) { /* resta il solo id: la scheda lo dira' */ }
  }

  // ---- finestre (dentro #stage, trascinabili) ----
  function finestra(id, titolo) {
    let w = document.getElementById(id);
    if (w) { w.hidden = false; return w; }
    w = document.createElement("div");
    w.id = id;
    w.className = "pv-win";
    w.innerHTML = '<div class="pv-head" id="' + id + '-head"><span class="pv-title"></span>' +
      '<button class="pv-x" aria-label="Chiudi">&times;</button></div><div class="pv-body"></div>';
    (document.getElementById("stage") || document.body).appendChild(w);
    w.querySelector(".pv-x").addEventListener("click", () => { w.hidden = true; });
    if (typeof makeDraggable === "function") makeDraggable(id, id + "-head");
    w.querySelector(".pv-title").textContent = titolo;
    return w;
  }

  // ---- scheda della prova ----
  async function apriVoce(entry) {
    if (!entry) return;
    const w = finestra("pv-scheda", T("Scheda della prova"));
    w.querySelector(".pv-title").innerHTML = "&#128274; " + esc(T("Prove della voce")) + ": " + esc(entry.title || "");
    const b = w.querySelector(".pv-body");
    b.innerHTML = '<p class="pv-hint">' + esc(T("Verifica in corso…")) + "</p>";
    const ids = (entry.prove || []).map(p => p.id);
    let v = { prove: [], catena: {} };
    try { v = await post("api/prove/verifica", { ids: ids }); } catch (e) { /* offline */ }
    const st = {};
    (v.prove || []).forEach(x => { st[x.id] = x; });
    let h = "";
    for (const p of entry.prove || []) {
      let m = null;
      try { m = (await (await fetch("api/prove/info?id=" + encodeURIComponent(p.id))).json()).meta; }
      catch (e) { m = null; }
      m = m || p;
      const s = st[p.id] || {};
      const cl = s.stato === "integra" ? "ok" : "ko";
      h += '<div class="pv-card">' +
        '<div class="pv-top"><span class="pv-st ' + cl + '">' + (statoTxt[s.stato] || "?") + "</span>" +
        '<span class="pv-id">' + esc(p.id) + "</span></div>" +
        row(T("Fonte"), '<span class="mono">' + esc(m.fonte) + "</span>") +
        row(T("Recuperata"), esc(utc(m.recuperata))) +
        row(T("Uscita"), esc(m.uscita) + (m.http ? " · HTTP " + esc(m.http) : "")) +
        row(T("Tipo di dato"), esc(m.content_type || "") + " · " + esc(m.byte) + " byte") +
        row("SHA-256", '<span class="mono">' + esc(m.sha256) + "</span>") +
        row(T("Catena"), m.anello ? T("anello n.") + " " + esc(m.anello) : "—") +
        (m.marca ? row(T("Marca temporale"), esc(m.marca.ente) + " · " + esc(m.marca.ora) +
          (m.marca.impronta_ok ? ' <span class="ok">&#10004;</span>' : ' <span class="ko">&#10006;</span>')) : "") +
        (m.nota ? row(T("Nota"), esc(T(m.nota))) : "") +
        (s.motivo ? row(T("Esito"), '<span class="ko">' + esc(T(s.motivo)) + "</span>") : "") +
        '<div class="pv-act">' +
        '<a class="mini-btn" target="_blank" rel="noopener" href="api/prove/file?id=' + encodeURIComponent(p.id) + '">' + esc(T("Apri l'originale")) + "</a>" +
        '<a class="mini-btn" href="api/prove/file?dl=1&id=' + encodeURIComponent(p.id) + '">' + esc(T("Scarica")) + "</a>" +
        '<button class="mini-btn pv-copy" data-h="' + esc(m.sha256) + '">' + esc(T("Copia impronta")) + "</button>" +
        (!m.marca ? '<button class="mini-btn pv-marca" data-id="' + esc(p.id) + '">' + esc(T("Marca temporale")) + "</button>" : "") +
        "</div></div>";
    }
    const c = v.catena || {};
    h += '<p class="pv-hint">' + esc(T("Catena di custodia")) + ": " +
      (c.ok ? '<span class="ok">&#10004; ' + esc(T("integra")) + "</span>" : '<span class="ko">&#10006; ' + esc(T(c.motivo || "non verificabile")) + "</span>") +
      " · " + esc(c.anelli || 0) + " " + esc(T("anelli")) + ". " +
      esc(T("Se un file viene cambiato anche di un solo carattere la prova risulta ALTERATA.")) + "</p>";
    b.innerHTML = h;
    b.querySelectorAll(".pv-copy").forEach(x => x.addEventListener("click", () => {
      try { navigator.clipboard.writeText(x.dataset.h); x.textContent = T("Copiata"); } catch (e) { /* niente */ }
    }));
    b.querySelectorAll(".pv-marca").forEach(x => x.addEventListener("click", async () => {
      x.disabled = true; x.textContent = T("Richiesta in corso…");
      const r = await post("api/prove/marca", { id: x.dataset.id }).catch(() => ({ error: "rete" }));
      if (r.error) { x.textContent = T("Non riuscita") + ": " + r.error; return; }
      apriVoce(entry);
    }));
  }
  function row(k, v) { return '<div class="pv-row"><span class="pv-k">' + esc(k) + "</span><span>" + v + "</span></div>"; }

  // ---- verifica di tutto il fascicolo ----
  async function verificaTutto() {
    const note = document.getElementById("report-note");
    const ids = allIds();
    if (!ids.length) { note.textContent = T("Nessuna prova in questo fascicolo."); return; }
    note.textContent = T("Verifica in corso…");
    const v = await post("api/prove/verifica", { ids: ids }).catch(() => null);
    if (!v) { note.textContent = T("Verifica non riuscita."); return; }
    const bad = (v.prove || []).filter(p => p.stato !== "integra");
    const c = v.catena || {};
    if (!bad.length && c.ok)
      note.innerHTML = '<span class="ok">&#10004; ' + esc(T("Tutte le prove sono integre")) + "</span> (" +
        ids.length + ") · " + esc(T("catena di custodia integra"));
    else
      note.innerHTML = '<span class="ko">&#10006; ' + esc(bad.length + " " + T("prove non integre")) + "</span>" +
        (c.ok ? "" : " · " + esc(T("catena di custodia")) + ": " + esc(T(c.motivo || ""))) +
        " — " + bad.map(p => esc(p.id) + " (" + esc(T(p.stato)) + ")").join(", ");
  }

  // ---- pacchetto prove (ZIP verificabile anche senza HORUS) ----
  async function pacchetto() {
    const note = document.getElementById("report-note");
    const ids = allIds();
    if (!ids.length) { note.textContent = T("Nessuna prova in questo fascicolo."); return; }
    note.textContent = T("Preparo il pacchetto…");
    const title = (document.getElementById("report-title") || {}).value || "";
    const r = await post("api/prove/pacchetto", { ids: ids, title: title, case_id: caseId() }).catch(() => ({ error: "rete" }));
    if (r.error) { note.textContent = T("Pacchetto non riuscito") + ": " + T(r.error); return; }
    note.innerHTML = "&#128230; " + esc(T("Pacchetto salvato")) + ': <code>' + esc(r.path) + "</code> · " +
      '<a href="api/prove/zip?name=' + encodeURIComponent(r.name) + '">' + esc(T("scarica")) + "</a>";
  }

  // ---- cattura completa di una pagina ----
  function apriCattura(urlIniziale) {
    const w = finestra("pv-cattura", "");
    w.querySelector(".pv-title").innerHTML = "&#128248; " + esc(T("Cattura pagina"));
    const b = w.querySelector(".pv-body");
    b.innerHTML =
      '<p class="pv-hint">' + esc(T("Salva la pagina come prova: HTML originale, archivio WARC, intestazioni del server, testo, elenco delle risorse e schermata dell'intera pagina, ognuno con la sua impronta.")) + "</p>" +
      '<div class="pv-urlrow"><input id="pv-url" type="text" placeholder="https://…" autocomplete="off">' +
      '<button id="pv-go" class="btn">' + esc(T("Cattura adesso")) + "</button></div>" +
      '<div id="pv-res"></div>';
    const inp = b.querySelector("#pv-url");
    inp.value = urlIniziale || "";
    b.querySelector("#pv-go").addEventListener("click", () => cattura(inp.value.trim(), b.querySelector("#pv-res")));
    inp.addEventListener("keydown", (e) => { if (e.key === "Enter") b.querySelector("#pv-go").click(); });
    inp.focus();
  }
  const TIPI = {
    "pagina-html": "HTML originale", "pagina-warc": "WARC (richiesta + risposta)",
    "pagina-intestazioni": "Intestazioni HTTP", "pagina-testo": "Testo leggibile",
    "pagina-risorse": "Elenco delle risorse", "pagina-schermata": "Schermata intera (PNG)",
  };
  async function cattura(url, out, silenziosa) {
    if (!/^https?:\/\//i.test(url || "")) { if (out) out.innerHTML = '<p class="ko">' + esc(T("Serve un indirizzo che inizia con http:// o https://")) + "</p>"; return null; }
    if (out) out.innerHTML = '<p class="pv-hint">' + esc(T("Cattura in corso (fino a un minuto)…")) + "</p>";
    const r = await post("api/prove/cattura", { url: url, caso: caseId() }).catch(e => ({ error: String(e) }));
    if (r.error) { if (out) out.innerHTML = '<p class="ko">' + esc(T(r.error)) + "</p>"; return null; }
    const voce = () => {
      const det = [r.finale, "HTTP " + r.status + (r.server ? " · " + r.server : ""),
        T("Uscita") + ": " + r.uscita,
        r.cert ? (T("Certificato") + ": " + (r.cert.emittente || "") + " · " + T("dal") + " " + (r.cert.dal || "")) : "",
        T("Risorse collegate") + ": " + r.risorse].filter(Boolean).join("\n");
      addDossier("pagina", r.titolo || r.finale, det, { target: r.finale, tags: ["cattura"], prove: r.prove });
    };
    if (silenziosa) { voce(); return r; }
    let h = '<div class="pv-card"><div class="pv-top"><b>' + esc(r.titolo || r.finale) + "</b></div>" +
      row(T("Catturata"), esc(utc(r.quando))) +
      row(T("Server"), "HTTP " + esc(r.status) + (r.server ? " · " + esc(r.server) : "")) +
      row(T("Uscita"), esc(r.uscita)) +
      (r.cert ? row(T("Certificato"), esc(r.cert.emittente) + "<br>" + esc(T("valido dal")) + " " + esc(r.cert.dal) + " " + esc(T("al")) + " " + esc(r.cert.al)) : "") +
      '<table class="pv-tbl">';
    (r.prove || []).forEach(p => {
      h += "<tr><td>" + esc(T(TIPI[p.tipo] || p.tipo)) + '</td><td class="mono">' + esc((p.sha256 || "").slice(0, 16)) + "…</td>" +
        '<td><a class="mini-btn" target="_blank" rel="noopener" href="api/prove/file?id=' + encodeURIComponent(p.id) + '">' + esc(T("apri")) + "</a></td></tr>";
    });
    h += "</table>" + (r.schermata ? "" : '<p class="pv-hint">' + esc(T("Schermata non disponibile qui (serve la finestra di HORUS; con Tor attivo la schermata passa anch'essa da Tor, altrimenti non viene fatta).")) + "</p>") +
      '<button class="btn pv-add">&#128204; ' + esc(T("Nel fascicolo")) + "</button></div>";
    out.innerHTML = h;
    out.querySelector(".pv-add").addEventListener("click", (ev) => {
      voce(); ev.target.disabled = true; ev.target.innerHTML = "&#10003; " + esc(T("Aggiunta"));
    });
    return r;
  }

  // ---- impostazioni ----
  let conf = { originali: true, marca: false, autocattura: false };
  async function caricaConf() {
    try { conf = await (await fetch("api/prove/settings")).json(); } catch (e) { /* default */ }
    ["originali", "marca", "autocattura"].forEach(k => {
      const c = document.getElementById("pv-set-" + k);
      if (c) c.checked = !!conf[k];
    });
  }
  function agganciaConf() {
    ["originali", "marca", "autocattura"].forEach(k => {
      const c = document.getElementById("pv-set-" + k);
      if (!c) return;
      c.addEventListener("change", async () => {
        const b = {}; b[k] = c.checked;
        try { conf = await post("api/prove/settings", b); } catch (e) { /* niente */ }
      });
    });
    caricaConf();
  }

  // Cattura automatica: le pagine aperte nel lettore mentre c'e' un fascicolo
  const giaCatturate = new Set();
  function autoCattura(url) {
    if (!conf.autocattura || !url || giaCatturate.has(url)) return;
    let aperto = false;
    try { aperto = (dossier && dossier.length > 0) || !!caseId(); } catch (e) { aperto = false; }
    if (!aperto) return;
    giaCatturate.add(url);
    cattura(url, null, true);
  }

  function init() {
    const on = (id, f) => { const x = document.getElementById(id); if (x) x.addEventListener("click", f); };
    on("report-verify", verificaTutto);
    on("report-pack", pacchetto);
    on("report-capture", () => {
      let u = "";
      try { u = (readerState && readerState.url) || ""; } catch (e) { u = ""; }
      apriCattura(u);
    });
    on("reader-capture", () => {
      let u = "";
      try { u = (readerState && readerState.url) || document.getElementById("reader-ext").href || ""; } catch (e) { u = ""; }
      apriCattura(u);
    });
    agganciaConf();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  window.HORUS_prove = { conferma: conferma, apriVoce: apriVoce, verificaTutto: verificaTutto,
    pacchetto: pacchetto, apriCattura: apriCattura, cattura: cattura, autoCattura: autoCattura };
})();
