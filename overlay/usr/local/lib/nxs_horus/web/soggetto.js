// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
//
// SCHEDA PERSONA / GRUPPO (punto A8, 2026-12). Si scrive quello che si sa
// (anche un solo dato) + il MOTIVO della ricerca (obbligatorio: GDPR, finisce
// nel registro e nel fascicolo). HORUS lancia insieme tutte le ricerche
// adatte (POST api/soggetto) e mostra una sezione per fonte. Da qui:
// «Tutto nel grafo», «Tutto nel fascicolo», nickname suggeriti da controllare,
// ricerche pronte e ricerca inversa della foto (si aprono nel browser).
"use strict";
(function () {
  const T = (s, ...a) => (window._t ? window._t(s, ...a) : s);
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let ultimo = null;
  let tipo = "persona";

  const CAMPI = {
    persona: ["sg-nome", "sg-nick", "sg-email", "sg-tel", "sg-dom", "sg-img"],
    gruppo: ["sg-nome", "sg-paese", "sg-dom", "sg-email"],
  };
  const TUTTI = ["sg-nome", "sg-nick", "sg-email", "sg-tel", "sg-dom", "sg-img", "sg-paese"];

  function scegliTipo(t) {
    tipo = t;
    document.querySelectorAll("#sg-tipo button").forEach(b => b.classList.toggle("on", b.dataset.t === t));
    TUTTI.forEach(id => { const l = $(id) && $(id).closest("label"); if (l) l.hidden = !CAMPI[t].includes(id); });
    $("sg-nome").placeholder = t === "persona" ? T("es. Mario Rossi") : T("es. nome dell'azienda, del gruppo o dell'associazione");
    $("sg-nome-lbl").textContent = t === "persona" ? T("Nome e cognome") : T("Nome del gruppo o dell'azienda");
  }

  async function avvia() {
    const v = (id) => ($(id) && !$(id).closest("label").hidden ? $(id).value.trim() : "");
    const body = { tipo, motivo: $("sg-motivo").value.trim(), nome: v("sg-nome"), nick: v("sg-nick"), email: v("sg-email"),
      telefono: v("sg-tel"), dominio: v("sg-dom"), immagine: v("sg-img"), paese: v("sg-paese") };
    const note = $("sg-note");
    if (body.motivo.length < 5) {
      note.textContent = T("Scrivi prima il motivo della ricerca: è obbligatorio e resta nel registro.");
      $("sg-motivo").focus(); return;
    }
    const btn = $("sg-go");
    btn.disabled = true;
    note.textContent = T("Ricerca in corso su tutte le fonti adatte… (di solito 10-40 secondi)");
    $("sg-out").innerHTML = "";
    let r;
    try {
      r = await fetch("api/soggetto", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
        .then(x => x.json());
    } catch (e) { r = { error: T("HORUS non risponde") }; }
    btn.disabled = false;
    if (r.error) { note.textContent = T(r.error); return; }
    ultimo = r;
    disegna(r);
    note.textContent = T("Fatto. Controlla ogni sezione: un nome uguale non vuol dire la stessa persona.");
    $("sg-azioni").hidden = false;
  }

  function disegna(r) {
    let h = "";
    r.sezioni.forEach((z, i) => {
      const vuota = !z.righe.length && !z.link.length && !z.errore;
      if (vuota) return;
      h += '<div class="sg-sez' + (z.errore ? " ko" : "") + '"><div class="sg-tit">' + esc(T(z.titolo)) +
        (z.fonte ? ' <span class="hint"><span class="notr">· </span>' + esc(z.fonte) + "</span>" : "") + "</div>";
      if (z.errore) h += '<p class="sg-err">' + esc(T(z.errore)) + "</p>";
      const unoAUno = (z.id === "wikidata" || z.id === "notizie") && z.link.length === z.righe.length;
      const max = z.id === "notizie" ? 8 : 12;
      if (unoAUno) {
        h += "<ul>" + z.righe.slice(0, max).map((x, k) => '<li><a href="' + esc(z.link[k][1]) +
          '" target="_blank" rel="noopener noreferrer">' + esc(x) + ' <span class="notr">&#8599;</span></a></li>').join("") + "</ul>";
      } else if (z.righe.length) h += "<ul>" + z.righe.slice(0, max).map(x => "<li>" + esc(T(x)) + "</li>").join("") + "</ul>";
      if (z.righe.length > max) h += '<p class="hint">' + esc(T("e altre {0}: tutte nel fascicolo", z.righe.length - max)) + "</p>";
      if (z.varianti) h += '<div class="sg-var">' + z.varianti.map(n =>
        '<button class="mini-btn" data-nick="' + esc(n) + '">' + esc(n) + "</button>").join("") +
        ' <span class="hint">' + esc(T("clicca per cercarlo sui social")) + "</span></div>";
      if (z.link.length && !unoAUno) h += '<div class="sg-link">' + z.link.slice(0, 25).map(l =>
        '<a href="' + esc(l[1]) + '" target="_blank" rel="noopener noreferrer">' + esc(T(l[0])) + ' <span class="notr">&#8599;</span></a>').join("") + "</div>";
      h += "</div>";
    });
    $("sg-out").innerHTML = h;
    $("sg-out").querySelectorAll("[data-nick]").forEach(b => b.onclick = () => {
      scegliTipo("persona");
      $("sg-nick").value = b.dataset.nick;
      $("sg-nome").value = "";
      avvia();
    });
  }

  function radice() {
    return { kind: ultimo.tipo === "gruppo" ? "org" : "person", value: ultimo.radice };
  }

  function nelGrafo() {
    if (!ultimo || !window.HORUS_grafoIntegra) return;
    const R = radice();
    let n = 0;
    ultimo.sezioni.forEach(z => {
      if (!z.nodi.length) return;
      n += HORUS_grafoIntegra(R.kind, R.value, { nodi: z.nodi, archi: z.nodi.map(x => ({ label: x.etichetta || z.fonte })) }, z.fonte);
    });
    nelFascicolo(true);
    $("sg-note").textContent = n + " " + T("nuovi nodi nel grafo") + ".";
  }

  function nelFascicolo(silenzioso) {
    if (!ultimo || ultimo._inFascicolo) {
      if (silenzioso !== true) $("sg-note").textContent = T("È già nel fascicolo.");
      return;
    }
    const righe = [T("Motivo della ricerca") + ": " + ultimo.motivo, ""];
    ultimo.sezioni.forEach(z => {
      if (!z.righe.length && !z.link.length && !z.errore) return;
      righe.push("== " + T(z.titolo) + (z.fonte ? " (" + z.fonte + ")" : ""));
      if (z.errore) righe.push("  " + T(z.errore));
      z.righe.forEach(x => righe.push("  " + x));
      z.link.forEach(l => righe.push("  " + l[0] + ": " + l[1]));
      righe.push("");
    });
    const tit = (ultimo.tipo === "gruppo" ? T("Scheda gruppo") : T("Scheda persona")) + ": " + ultimo.radice;
    addDossier("soggetto", tit, righe.join("\n"),
      { target: ultimo.radice, tags: ["scheda " + ultimo.tipo, "motivo: " + ultimo.motivo], prove: ultimo._prove || [] });
    ultimo._inFascicolo = true;
    if (silenzioso !== true) $("sg-note").textContent = T("Nel fascicolo, con il motivo e le prove.");
  }

  function init() {
    if (!$("sg-box")) return;
    document.querySelectorAll("#sg-tipo button").forEach(b => b.onclick = () => scegliTipo(b.dataset.t));
    $("sg-go").onclick = avvia;
    $("sg-grafo").onclick = nelGrafo;
    $("sg-fasc").onclick = () => nelFascicolo(false);
    $("sg-box").addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.tagName === "INPUT") avvia(); });
    scegliTipo("persona");
  }
  window.HORUS_soggetto = { tipo: scegliTipo };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
