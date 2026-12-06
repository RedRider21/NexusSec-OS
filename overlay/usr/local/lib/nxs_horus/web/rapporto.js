// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
//
// RAPPORTO PROFESSIONALE (A3). Codice dell'Ammiragliato su ogni voce
// (affidabilita' della fonte A-F, credibilita' dell'informazione 1-6): HORUS
// lo propone secondo il tipo di fonte, l'analista lo conferma o lo cambia.
// Campi del rapporto (numero, classificazione, modello, lingua, sommario,
// limiti, conclusioni) e esportazione in PDF/HTML (lato server, rapporto.py).
"use strict";
(function () {
  const T = (s) => (window._t ? window._t(s) : s);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const FONTE = {
    A: "Completamente affidabile", B: "Di solito affidabile", C: "Abbastanza affidabile",
    D: "Di solito non affidabile", E: "Non affidabile", F: "Affidabilità non valutabile",
  };
  const CRED = {
    1: "Confermata da altre fonti", 2: "Probabilmente vera", 3: "Possibilmente vera",
    4: "Dubbia", 5: "Improbabile", 6: "Veridicità non valutabile",
  };
  // Proposta per tipo di voce: [fonte, informazione, motivo]
  const PROPOSTA = {
    recon:        ["B", "2", "registri tecnici (DNS, WHOIS) e strumenti di ricognizione"],
    geoint:       ["C", "3", "la posizione di un IP è approssimativa (città del fornitore)"],
    socmint:      ["C", "3", "profilo trovato dallo stato della pagina: possibili omonimi"],
    email:        ["C", "2", "banche dati di violazioni raccolte da terzi"],
    news:         ["C", "3", "testata giornalistica: da confrontare con altre fonti"],
    exif:         ["C", "2", "i metadati di una foto si possono modificare"],
    pagina:       ["B", "2", "copia originale della pagina, catturata con impronta"],
    attore:       ["B", "2", "MISP Galaxy e MITRE ATT&CK, comunità di analisti"],
    correlazione: ["C", "3", "legame dedotto da HORUS, da confermare"],
    area:         ["B", "2", "dati di sensori ufficiali (voli, terremoti)"],
  };

  function proponi(e) {
    if (!e || e.val) return;
    const p = PROPOSTA[e.type];
    if (!p) return;                         // note e schermate: niente voto
    // conferme incrociate: se un'altra voce ha lo stesso obiettivo, la
    // credibilita' sale di un gradino (minimo 1)
    let cred = parseInt(p[1], 10);
    try {
      if (e.target && (dossier || []).some(x => x !== e && x.target === e.target)) cred = Math.max(1, cred - 1);
    } catch (err) { /* niente */ }
    e.val = { fonte: p[0], cred: String(cred), proposto: true, motivo: p[2] };
  }

  function badge(e, i) {
    if (!e.val) return ' <button class="adm adm-no" data-i="' + i + '" title="' + esc(T("Valuta fonte e informazione")) + '">?</button>';
    const v = e.val.fonte + e.val.cred;
    return ' <button class="adm' + (e.val.proposto ? " adm-prop" : "") + '" data-i="' + i + '" title="' +
      esc(T(FONTE[e.val.fonte] || "") + " · " + T(CRED[e.val.cred] || "") + (e.val.proposto ? " · " + T("proposto da HORUS") : "")) +
      '">' + esc(v) + "</button>";
  }

  // ---- scelta del voto (riquadro sotto la voce) ----
  let pop = null;
  function scegli(e, anchor) {
    if (pop) pop.remove();
    pop = document.createElement("div");
    pop.className = "adm-pop";
    const v = e.val || {};
    let h = '<div class="adm-h">' + esc(T("Affidabilità della fonte")) + "</div><div class='adm-row'>";
    Object.keys(FONTE).forEach(k => {
      h += '<button class="adm-b' + (v.fonte === k ? " on" : "") + '" data-f="' + k + '" title="' + esc(T(FONTE[k])) + '">' + k + "</button>";
    });
    h += '</div><div class="adm-d" id="adm-df">' + esc(T(FONTE[v.fonte] || "")) + "</div>";
    h += '<div class="adm-h">' + esc(T("Credibilità dell'informazione")) + "</div><div class='adm-row'>";
    Object.keys(CRED).forEach(k => {
      h += '<button class="adm-b' + (v.cred === k ? " on" : "") + '" data-c="' + k + '" title="' + esc(T(CRED[k])) + '">' + k + "</button>";
    });
    h += '</div><div class="adm-d" id="adm-dc">' + esc(T(CRED[v.cred] || "")) + "</div>";
    if (v.proposto && v.motivo)
      h += '<div class="adm-why">' + esc(T("Proposto da HORUS")) + ": " + esc(T(v.motivo)) + "</div>";
    h += '<div class="adm-act"><button class="mini-btn adm-ok">' + esc(T("Conferma")) + "</button>" +
      '<button class="mini-btn adm-clear">' + esc(T("Togli il voto")) + "</button>" +
      '<button class="mini-btn adm-help">' + esc(T("Cos'è?")) + "</button></div>";
    pop.innerHTML = h;
    const li = anchor.closest("li") || anchor.parentNode;
    li.appendChild(pop);
    const sel = { fonte: v.fonte || "", cred: v.cred || "" };
    pop.addEventListener("click", ev => ev.stopPropagation());
    pop.querySelectorAll("[data-f]").forEach(b => b.addEventListener("click", () => {
      sel.fonte = b.dataset.f;
      pop.querySelectorAll("[data-f]").forEach(x => x.classList.toggle("on", x === b));
      pop.querySelector("#adm-df").textContent = T(FONTE[sel.fonte]);
    }));
    pop.querySelectorAll("[data-c]").forEach(b => b.addEventListener("click", () => {
      sel.cred = b.dataset.c;
      pop.querySelectorAll("[data-c]").forEach(x => x.classList.toggle("on", x === b));
      pop.querySelector("#adm-dc").textContent = T(CRED[sel.cred]);
    }));
    pop.querySelector(".adm-ok").addEventListener("click", () => {
      if (sel.fonte && sel.cred) e.val = { fonte: sel.fonte, cred: sel.cred, proposto: false };
      pop.remove(); pop = null; renderDossier();
    });
    pop.querySelector(".adm-clear").addEventListener("click", () => {
      delete e.val; pop.remove(); pop = null; renderDossier();
    });
    pop.querySelector(".adm-help").addEventListener("click", () => {
      if (window.HORUS_guida) HORUS_guida.apri("ammiragliato");
    });
  }

  // ---- campi del rapporto ----
  const CAMPI = ["numero", "classificazione", "modello", "lingua", "sommario", "limiti", "conclusioni"];
  function campi() {
    const o = {};
    CAMPI.forEach(k => { const x = document.getElementById("rap-" + k); if (x) o[k] = x.value.trim(); });
    return o;
  }
  function carica(c) {
    CAMPI.forEach(k => {
      const x = document.getElementById("rap-" + k);
      if (!x) return;
      if (x.tagName === "SELECT") { if (c[k]) x.value = c[k]; else if (k === "lingua") x.value = (window.HorusLang && HorusLang.lang) || "it"; }
      else x.value = c[k] || "";
    });
  }

  async function esporta(formato) {
    const note = document.getElementById("rap-note");
    if (!dossier.length) { note.textContent = T("Il dossier è vuoto."); return; }
    note.textContent = formato === "pdf" ? T("Preparo il PDF…") : T("Preparo il rapporto…");
    const meta = reportMeta();
    Object.assign(meta, meta.rapporto || {});
    if (formato !== "pdf") meta.nopdf = true;
    let r;
    try {
      r = await (await fetch("api/rapporto", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(meta),
      })).json();
    } catch (e) { note.textContent = T("Errore") + ": " + (e.message || e); return; }
    if (r.error) { note.textContent = T(r.error); return; }
    const nome = (formato === "pdf" && r.pdf) ? r.pdf : r.html;
    const url = "api/report/file?name=" + encodeURIComponent(nome);
    note.innerHTML = "&#128196; " + esc(T("Salvato in")) + " <code>~/NexusSec-loot/horus/" + esc(nome) + "</code> · " +
      '<a href="' + url + '" target="_blank" rel="noopener">' + esc(T("apri")) + "</a>" +
      (formato === "pdf" && !r.pdf ? "<br>" + esc(T("Il PDF diretto si fa dalla finestra di HORUS: qui apri il rapporto e usa Stampa → Salva come PDF.")) : "");
    window.open(url, "_blank", "noopener");
  }

  function init() {
    const on = (id, f) => { const x = document.getElementById(id); if (x) x.addEventListener("click", f); };
    on("rap-pdf", () => esporta("pdf"));
    on("rap-html", () => esporta("html"));
    carica({});
    document.addEventListener("click", () => { if (pop) { pop.remove(); pop = null; } });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  window.HORUS_rapporto = { proponi: proponi, badge: badge, scegli: scegli, campi: campi, carica: carica, esporta: esporta };
})();
