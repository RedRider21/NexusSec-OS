// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
//
// HORUS PIU' SEMPLICE (2026-12):
//   - pulsante «?» con la GUIDA (pagine HTML in guida/<lingua>/index.html:
//     percorsi passo passo, glossario delle sigle, prove, rapporto, squadra)
//   - «DA DOVE COMINCIO?» alla prima apertura: quattro strade, un clic porta
//     alla scheda giusta col primo passo acceso
//   - PASSI NUMERATI in cima alle schede: il passo da fare e' acceso, quelli
//     fatti diventano verdi, i successivi restano attenuati. Cliccando un
//     passo si va al punto giusto.
"use strict";
(function () {
  const T = (s, ...a) => (window._t ? window._t(s, ...a) : s);
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const QS = new URLSearchParams(location.search);
  const LINGUE = ["it", "en", "fr", "es", "de"];

  function scheda(id) {
    const b = document.querySelector('.tab[data-panel="' + id + '"]');
    if (b) b.click();
  }
  const pieno = (id) => { const e = $(id); return !!(e && e.value && e.value.trim()); };
  const contenuto = (id) => { const e = $(id); return !!(e && (e.children.length || e.textContent.trim())); };

  // ------------------------------------------------------------------ guida
  function apriGuida(argomento) {
    let m = $("guida-modal");
    if (!m) {
      m = document.createElement("div");
      m.id = "guida-modal";
      m.innerHTML = '<div class="gd-card"><div class="gd-head"><b>' + esc(T("Guida di HORUS")) + "</b>" +
        '<button class="btn btn-alt" id="gd-inizio">' + esc(T("Da dove comincio?")) + "</button>" +
        '<button class="ac-btn" id="gd-chiudi" title="' + esc(T("Chiudi")) + '">&#10005;</button></div>' +
        '<iframe id="gd-frame" title="Guida"></iframe></div>';
      document.body.appendChild(m);
      $("gd-chiudi").onclick = () => { m.hidden = true; };
      $("gd-inizio").onclick = () => { m.hidden = true; apriInizio(true); };
      m.addEventListener("click", (e) => { if (e.target === m) m.hidden = true; });
      document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !m.hidden) m.hidden = true; });
    }
    const L = (window.HorusLang && LINGUE.includes(HorusLang.lang)) ? HorusLang.lang : "it";
    $("gd-frame").src = "guida/" + L + "/index.html" + (argomento ? "#" + encodeURIComponent(argomento) : "");
    m.hidden = false;
  }
  window.HORUS_guida = { apri: apriGuida };

  // ------------------------------------------------------- da dove comincio
  const STRADE = [
    { ic: "&#127760;", t: "Un sito o un indirizzo IP", d: "Chi c'è dietro, dove sta, cosa espone, se è pericoloso",
      vai() { scheda("recon"); setTimeout(() => $("rp-target") && $("rp-target").focus(), 150); } },
    { ic: "&#128100;", t: "Una persona, un gruppo o un'azienda", d: "Profili social, email, telefono, foto, registri delle imprese, notizie",
      vai() { scheda("socmint"); setTimeout(() => $("sg-nome") && $("sg-nome").focus(), 150); } },
    { ic: "&#128205;", t: "Un luogo o una zona", d: "Cosa succede lì: conflitti, disastri, navi, aerei, telecamere",
      vai() { scheda("feeds"); } },
    { ic: "&#128101;", t: "Lavorare in squadra", d: "Più postazioni, ruoli, un fascicolo comune",
      vai() { if (window.HORUS_sala) HORUS_sala.apri("rete"); } },
  ];
  async function apriInizio(forza) {
    if (!forza && (localStorage.getItem("horus-inizio-visto") || QS.get("parete") ||
        (QS.get("vista") && QS.get("vista") !== "completa") || QS.has("sala"))) return;
    if (!forza) {
      const st = await fetch("api/inizio").then(r => r.json()).catch(() => ({}));
      if (st.visto) { localStorage.setItem("horus-inizio-visto", "1"); return; }
    }
    let m = $("inizio-modal");
    if (m) m.remove();
    m = document.createElement("div");
    m.id = "inizio-modal";
    m.innerHTML = '<div class="in-card"><h2>' + esc(T("Da dove comincio?")) + "</h2>" +
      '<p class="hint">' + esc(T("Scegli cosa vuoi fare: HORUS ti porta nel posto giusto e ti mostra i passi, uno alla volta.")) + "</p>" +
      '<div class="in-grid">' + STRADE.map((s, i) => '<button class="in-scelta" data-i="' + i + '"><span class="in-ic">' + s.ic +
        "</span><b>" + esc(T(s.t)) + "</b><small>" + esc(T(s.d)) + "</small></button>").join("") + "</div>" +
      '<div class="in-piede"><button class="mini-btn" id="in-cti">' + esc(T("Ho un file di indicatori del SOC (STIX, MISP, elenco)")) + "</button>" +
      '<button class="mini-btn" id="in-guida">' + esc(T("Leggi la guida e il glossario")) + "</button>" +
      '<button class="mini-btn" id="in-chiudi">' + esc(T("So già cosa fare, chiudi")) + "</button></div></div>";
    document.body.appendChild(m);
    const chiudi = () => {
      localStorage.setItem("horus-inizio-visto", "1");
      fetch("api/inizio", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
      m.remove();
    };
    m.querySelectorAll(".in-scelta").forEach(b => b.onclick = () => { chiudi(); STRADE[+b.dataset.i].vai(); });
    $("in-cti").onclick = () => { chiudi(); scheda("minacce"); const c = $("cti-box"); if (c) { c.open = true; c.scrollIntoView({ block: "start" }); } };
    $("in-guida").onclick = () => { chiudi(); apriGuida("percorsi"); };
    $("in-chiudi").onclick = chiudi;
    m.addEventListener("click", (e) => { if (e.target === m) chiudi(); });
  }
  window.HORUS_inizio = { apri: () => apriInizio(true) };

  // ---------------------------------------------------------- passi numerati
  // fatto(): il passo e' compiuto. vai: id dell'elemento da mettere in vista
  // (un <details> si apre) oppure tab: scheda da aprire.
  const PASSI = {
    "panel-feeds": [
      { t: "Scegli una vista", d: "in alto: Completa, Geopolitica, Cyber, Disastri…", vai: "view-sel", fatto: () => true },
      { t: "Accendi i livelli che ti servono", d: "l'interruttore accanto a ogni voce", vai: "feed-list",
        fatto: () => !!document.querySelector("#feed-list .on") },
      { t: "Clicca un punto sulla mappa", d: "si apre la scheda con i dettagli e la fonte", fatto: () => false },
    ],
    "panel-recon": [
      { t: "Scrivi cosa cerchi", d: "un dominio, un IP, un'email, un nickname, un indirizzo web o un ASN", vai: "rp-target", fatto: () => pieno("rp-target") },
      { t: "Premi «Avvia la ricognizione»", d: "HORUS interroga tutte le fonti attive e salva le prove", vai: "rp-go", fatto: () => contenuto("rp-out") },
      { t: "Tieni quello che serve", d: "«Tutto nel grafo» o «Tutto nel fascicolo»", vai: "rp-azioni", fatto: () => contenuto("rp-note") },
      { t: "Fai il rapporto", d: "scheda Report → «Rapporto PDF»", tab: "report", fatto: () => false },
    ],
    "panel-geoint": [
      { t: "Scrivi un IP o un dominio", d: "per esempio 1.1.1.1 o esempio.it", vai: "geoint-target", fatto: () => pieno("geoint-target") },
      { t: "Premi «Localizza e analizza»", d: "il punto compare sulla mappa", vai: "geoint-run", fatto: () => contenuto("geoint-out") },
      { t: "Lo trovi già nel fascicolo", d: "con le prove: scheda Report", tab: "report", fatto: () => false },
    ],
    "panel-socmint": [
      { t: "Scegli: una persona o un gruppo", d: "un gruppo può essere anche un'azienda o un'associazione", vai: "sg-tipo", fatto: () => true },
      { t: "Scrivi quello che sai", d: "anche un solo dato: nome, nickname, email, telefono, sito, foto", vai: "sg-nome",
        fatto: () => ["sg-nome", "sg-nick", "sg-email", "sg-tel", "sg-dom", "sg-img"].some(pieno) },
      { t: "Scrivi il motivo e premi «Cerca tutto»", d: "il motivo è obbligatorio e resta nel registro", vai: "sg-motivo", fatto: () => contenuto("sg-out") },
      { t: "Controlla e tieni quello che serve", d: "«Tutto nel grafo» o «Tutto nel fascicolo»", vai: "sg-azioni", fatto: () => false },
    ],
    "panel-minacce": [
      { t: "Scrivi un gruppo o tocca una domanda pronta", d: "per esempio APT28 o «Chi colpisce l'Italia?»", vai: "thr-q",
        fatto: () => pieno("thr-q") || contenuto("thr-list") },
      { t: "Apri la scheda del gruppo", d: "chi è, chi colpisce, come lavora", vai: "thr-list", fatto: () => false },
      { t: "Hai indicatori del tuo SOC?", d: "«Scambio CTI» qui sotto: importa, guarda sulla mappa, sorveglia", vai: "cti-box", fatto: () => false },
    ],
    "panel-report": [
      { t: "Dai un titolo all'indagine", d: "e il tuo nome", vai: "report-title", fatto: () => pieno("report-title") },
      { t: "Raccogli le voci", d: "dalle altre schede: compaiono qui sotto, con le prove", vai: "report-list",
        fatto: () => typeof dossier !== "undefined" && dossier.length > 0 },
      { t: "Controlla il voto di ogni voce", d: "la lettera (fonte) e il numero (informazione): clicca per cambiarlo", vai: "report-list",
        fatto: () => !!($("rap-box") && $("rap-box").open) },
      { t: "Scarica il rapporto", d: "«Rapporto professionale» → «Rapporto PDF»", vai: "rap-box", fatto: () => contenuto("rap-note") },
    ],
  };

  function vaiA(p) {
    if (p.tab) { scheda(p.tab); return; }
    const e = $(p.vai);
    if (!e) return;
    if (e.tagName === "DETAILS") e.open = true;
    e.scrollIntoView({ behavior: "smooth", block: "center" });
    if (/^(INPUT|TEXTAREA|SELECT|BUTTON)$/.test(e.tagName)) setTimeout(() => e.focus(), 300);
    e.classList.remove("ps-lampo"); void e.offsetWidth; e.classList.add("ps-lampo");
  }

  function disegna(pid) {
    const pan = $(pid);
    const lista = PASSI[pid];
    if (!pan || !lista) return;
    let ol = pan.querySelector(":scope > ol.passi");
    if (!ol) {
      ol = document.createElement("ol");
      ol.className = "passi";
      pan.insertBefore(ol, pan.firstChild);
      ol.addEventListener("click", (e) => {
        const li = e.target.closest("li");
        if (li) vaiA(lista[+li.dataset.i]);
      });
    }
    let attivo = lista.findIndex(p => { try { return !p.fatto(); } catch (e) { return true; } });
    if (attivo < 0) attivo = lista.length - 1;
    const h = lista.map((p, i) => '<li data-i="' + i + '" class="' + (i < attivo ? "fatto" : i === attivo ? "ora" : "dopo") + '">' +
      '<span class="ps-n">' + (i < attivo ? "&#10003;" : i + 1) + '</span><span class="ps-t"><b>' + esc(T(p.t)) + "</b> " +
      '<small>' + esc(T(p.d)) + "</small></span></li>").join("");
    if (ol.__h !== h) { ol.innerHTML = h; ol.__h = h; }
  }

  let timer = null;
  function aggiorna() {
    clearTimeout(timer);
    timer = setTimeout(() => Object.keys(PASSI).forEach(disegna), 120);
  }

  function init() {
    // pulsante «?» discreto accanto a lingua e impostazioni
    const lb = $("lang-pick") || $("lang-btn");
    if (lb && !$("guida-btn")) {
      const b = document.createElement("button");
      b.id = "guida-btn";
      b.title = T("Guida e glossario");
      b.setAttribute("aria-label", T("Guida e glossario"));
      b.textContent = "?";
      lb.parentNode.insertBefore(b, lb);
      b.onclick = () => apriGuida("");
    }
    Object.keys(PASSI).forEach(disegna);
    ["input", "click", "change"].forEach(ev => document.addEventListener(ev, aggiorna, true));
    const side = document.querySelector("#side") || document.body;
    new MutationObserver(aggiorna).observe(side, { childList: true, subtree: true });
    setTimeout(() => apriInizio(false), 900);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
