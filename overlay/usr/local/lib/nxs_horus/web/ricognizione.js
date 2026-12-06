// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
//
// RICOGNIZIONE PROFONDA (A4). Un obiettivo (dominio, IP, email, username,
// URL, ASN): HORUS dice PRIMA quali fonti usera' (gratuite / con chiave /
// a pagamento attivate dall'utente), le lancia tutte e mostra i risultati a
// gruppi, ognuno con le sue prove (A1). Poi: tutto nel grafo o nel fascicolo.
"use strict";
(function () {
  const T = (s) => (window._t ? window._t(s) : s);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (id) => document.getElementById(id);

  function tipo(v) {
    v = (v || "").trim();
    if (/^https?:\/\//i.test(v)) return "url";
    if (/^(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)$/.test(v)) return "ip";
    if (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)) return "email";
    if (/^AS\d{1,10}$/i.test(v)) return "asn";
    if (/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/i.test(v)) return "domain";
    if (/^[A-Za-z0-9._-]{2,64}$/.test(v)) return "username";
    return "";
  }
  const NOMI_TIPO = { ip: "IP", domain: "dominio", email: "email", username: "username", url: "URL", asn: "ASN" };

  let canali = [];
  let menu = [];
  let risultati = [];

  async function caricaCanali() {
    try { canali = (await (await fetch("api/fonti")).json()).canali || []; } catch (e) { canali = []; }
  }

  async function aggiornaFonti() {
    const v = $("rp-target").value.trim();
    const k = tipo(v);
    const box = $("rp-fonti");
    $("rp-tipo").textContent = k ? T(NOMI_TIPO[k]) : "";
    if (!k) { box.innerHTML = '<p class="hint">' + esc(T("Scrivi un dominio, un IP, un'email, un username, un indirizzo web o un ASN.")) + "</p>"; menu = []; return; }
    try { menu = (await (await fetch("api/pivot/menu?kind=" + k)).json()).menu || []; } catch (e) { menu = []; }
    if (!canali.length) await caricaCanali();
    const libere = menu.filter(m => (m.fonte || "gratuita") === "gratuita");
    const chiave = menu.filter(m => m.fonte === "chiave");
    const pagam = menu.filter(m => m.fonte === "pagamento");
    // fonti con chiave che servirebbero a questo tipo ma non sono attive
    const mancano = canali.filter(c => c.gruppo === "chiave" && !c.attivo && c.pivot && c.pivot[k]);
    const pagNonAttive = canali.filter(c => c.gruppo === "pagamento" && !c.attivo && c.pivot && c.pivot[k]);
    let h = '<div class="rp-g"><b>' + esc(T("Gratuite, senza chiave")) + "</b><div>" +
      libere.map(m => "&#10004; " + esc(T(m.label))).join(" · ") + "</div></div>";
    h += '<div class="rp-g"><b>' + esc(T("Gratuite con chiave personale")) + "</b><div>" +
      (chiave.map(m => "&#10004; " + esc(T(m.label))).concat(
        mancano.map(c => '<span class="rp-off">&#9675; ' + esc(c.nome) + " (" + esc(T("manca la chiave")) + ")</span>"))
        .join(" · ") || esc(T("nessuna per questo tipo"))) + "</div></div>";
    h += '<div class="rp-g rp-pay"><b>&#128179; ' + esc(T("A pagamento (attive da te)")) + "</b><div>" +
      (pagam.length ? pagam.map(m => "&#10004; " + esc(T(m.label))).join(" · ") : "— " + esc(T("nessuna attiva")) + " —") +
      (pagNonAttive.length ? '<div class="rp-off">' + esc(T("Disponibili se le attivi")) + ": " + pagNonAttive.map(c => esc(c.nome)).join(", ") + "</div>" : "") +
      '</div><div class="rp-cc">' + esc(T("Chiavi e fonti a pagamento si gestiscono nel Centro di Controllo → Canali dati di HORUS.")) +
      ' <button class="mini-btn" id="rp-apri-cc">' + esc(T("Apri")) + "</button></div></div>";
    // una riga sola; l'elenco delle fonti si apre solo se interessa
    box.innerHTML = '<details class="rp-dett"><summary>' + esc(T("Userò {0} fonti gratuite · {1} con chiave · {2} a pagamento", libere.length, chiave.length, pagam.length)) +
      ' <span class="hint">(' + esc(T("dettagli")) + ")</span></summary>" + h + "</details>";
    const b = $("rp-apri-cc");
    if (b) b.addEventListener("click", apriCC);
  }

  async function apriCC() {
    const r = await fetch("api/fonti/apri-cc", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })
      .then(x => x.json()).catch(() => ({ error: "rete" }));
    if (r.error) $("rp-note").textContent = T(r.error);
  }

  async function avvia() {
    const v = $("rp-target").value.trim();
    const k = tipo(v);
    if (!k || !menu.length) { await aggiornaFonti(); if (!menu.length) return; }
    const out = $("rp-out");
    risultati = [];
    out.innerHTML = "";
    $("rp-azioni").hidden = true;
    const coda = menu.slice();
    const card = {};
    coda.forEach(m => {
      const d = document.createElement("div");
      d.className = "rp-card";
      d.innerHTML = '<div class="rp-h"><b>' + esc(T(m.label)) + '</b> <span class="rp-st">&#8987; ' + esc(T("in corso…")) + "</span></div>";
      out.appendChild(d);
      card[m.id] = d;
    });
    $("rp-go").disabled = true;
    const lavora = async () => {
      while (coda.length) {
        const m = coda.shift();
        let r;
        try {
          r = await (await fetch("api/pivot", { method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ kind: k, value: v, pivot: m.id }) })).json();
        } catch (e) { r = { error: String(e) }; }
        r.label = m.label; r.pivot = m.id; r.kind = k; r.value = v;
        risultati.push(r);
        const d = card[m.id];
        if (r.error) {
          d.querySelector(".rp-st").innerHTML = '<span class="ko">' + esc(T(r.error)) + "</span>";
          continue;
        }
        const np = (r._prove || []).length;
        d.querySelector(".rp-st").innerHTML = (np ? '<span class="pv-pill">&#128274; ' + np + "</span>" : "");
        const nodi = (r.nodi || []).map(n => esc(n.label)).slice(0, 25);
        d.insertAdjacentHTML("beforeend",
          ((r.righe || []).length ? '<div class="rp-r">' + r.righe.slice(0, 12).map(esc).join("<br>") + "</div>" : "") +
          (nodi.length ? '<div class="rp-n">' + nodi.join(" · ") + ((r.nodi || []).length > 25 ? " …" : "") + "</div>" : "") +
          (!nodi.length && !(r.righe || []).length ? '<div class="rp-r">' + esc(T("nessun risultato")) + "</div>" : ""));
      }
    };
    await Promise.all([lavora(), lavora(), lavora()]);
    $("rp-go").disabled = false;
    $("rp-azioni").hidden = !risultati.some(r => !r.error);
  }

  function nelGrafo() {
    let n = 0;
    risultati.filter(r => !r.error).forEach(r => {
      if (window.HORUS_grafoIntegra) n += HORUS_grafoIntegra(r.kind, r.value, r, r.pivot);
    });
    nelFascicolo(true);
    $("rp-note").textContent = n + " " + T("nuovi nodi nel grafo") + ".";
  }
  function nelFascicolo(silenzioso) {
    let n = 0;
    risultati.filter(r => !r.error && !r._inFascicolo).forEach(r => {
      addDossier("pivot", T(r.label) + ": " + r.value, r.testo || "", { target: r.value, tags: ["ricognizione", r.pivot], prove: r._prove || [] });
      r._inFascicolo = true; n++;
    });
    if (silenzioso !== true) $("rp-note").textContent = n + " " + T("voci aggiunte al fascicolo, con le loro prove") + ".";
  }

  function init() {
    if (!$("rp-target")) return;
    let tm = null;
    $("rp-target").addEventListener("input", () => { clearTimeout(tm); tm = setTimeout(aggiornaFonti, 350); });
    $("rp-target").addEventListener("keydown", (e) => { if (e.key === "Enter") avvia(); });
    $("rp-go").addEventListener("click", avvia);
    $("rp-grafo").addEventListener("click", nelGrafo);
    $("rp-fascicolo").addEventListener("click", nelFascicolo);
    caricaCanali().then(aggiornaFonti);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
  window.HORUS_ricognizione = { avvia: avvia, tipo: tipo };
})();
