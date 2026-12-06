// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
//
// SCAMBIO CTI (A5): importa indicatori da file STIX/MISP/elenco, TAXII 2.1,
// MISP e OpenCTI; li porta su mappa, grafo, sorveglianze e fascicolo.
// Esporta il fascicolo in STIX 2.1 (file) e lo invia a MISP SOLO con un clic
// esplicito e una conferma (riquadro nella pagina, nessuna finestra modale).
"use strict";
(function () {
  const T = (s, ...a) => (window._t ? window._t(s, ...a) : s.replace(/\{(\d)\}/g, (_m, i) => a[i]));
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (id) => document.getElementById(id);
  const NOMI = { ip: "IP", domain: "domini", url: "URL", email: "email", hash: "hash", cve: "CVE",
    asn: "ASN", attore: "attori", place: "luoghi" };
  let ultimo = null;          // ultimo risultato importato
  let strato = null;          // livello della mappa
  let stato = {};

  async function post(path, body) {
    try {
      const r = await fetch("api/cti/" + path, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}) });
      return await r.json();
    } catch (e) { return { error: String(e) }; }
  }
  function nota(t, ko) { const n = $("cti-note"); n.textContent = t; n.classList.toggle("ko", !!ko); }

  async function caricaStato() {
    try { stato = await (await fetch("api/cti/stato")).json(); } catch (e) { stato = {}; }
    ["misp", "opencti", "taxii"].forEach(p => {
      const b = $("cti-" + p);
      if (!b) return;
      b.classList.toggle("cti-spento", !stato[p]);
      b.title = stato[p] ? "" : T("Non configurato: Centro di Controllo → Canali dati di HORUS");
    });
    $("cti-invia").disabled = !stato.misp;
  }

  function mostra(r) {
    if (r.error) { nota(T(r.error), true); return; }
    if (r.raccolte) { sceltaRaccolta(r.raccolte); return; }
    ultimo = r;
    const c = r.conta || {};
    const tot = (r.indicatori || []).length;
    let h = '<div class="cti-sum"><b>' + tot + "</b> " + esc(T("indicatori da")) + " <b>" + esc(r.fonte) + "</b>" +
      (r.tlp_max ? ' <span class="cti-tlp cti-' + esc(r.tlp_max.split(":")[1].split("+")[0].toLowerCase()) + '">' + esc(r.tlp_max) + "</span>" : "") +
      (r.troncato ? ' <span class="hint">(' + esc(T("solo i primi 5000")) + ")</span>" : "") + "</div>";
    h += '<div class="cti-conta">' + Object.keys(c).map(k => esc(T(NOMI[k] || k)) + " " + c[k]).join(" · ") + "</div>";
    if ((r.attori || []).length) h += '<div class="cti-x">' + esc(T("Attori")) + ": " + r.attori.slice(0, 20).map(esc).join(", ") + "</div>";
    if ((r.malware || []).length) h += '<div class="cti-x">' + esc(T("Malware")) + ": " + r.malware.slice(0, 20).map(esc).join(", ") + "</div>";
    if ((r.rapporti || []).length) h += '<div class="cti-x">' + esc(T("Eventi/rapporti")) + ": " + r.rapporti.slice(0, 8).map(esc).join(" · ") + "</div>";
    h += '<ul class="cti-list">' + (r.indicatori || []).slice(0, 150).map(i =>
      '<li><span class="cti-k">' + esc(T(NOMI[i.kind] || i.kind)) + "</span> " + esc(i.label) +
      (i.contesto ? ' <span class="hint">' + esc(i.contesto.slice(0, 80)) + "</span>" : "") + "</li>").join("") +
      (tot > 150 ? '<li class="hint">… ' + esc(T("e altri {0}", tot - 150)) + "</li>" : "") + "</ul>";
    if (r.tlp_max === "TLP:RED" || (r.tlp_max || "").startsWith("TLP:AMBER"))
      h += '<p class="cti-avviso">' + esc(T("Attenzione: indicatori con condivisione limitata ({0}). Non pubblicarli fuori dai destinatari previsti.", r.tlp_max)) + "</p>";
    $("cti-out").innerHTML = h;
    $("cti-azioni").hidden = !tot;
    nota(tot ? "" : T("Nessun indicatore riconosciuto."));
  }

  function sceltaRaccolta(lista) {
    if (!lista.length) { nota(T("Il server TAXII non ha raccolte leggibili."), true); return; }
    $("cti-out").innerHTML = '<p class="hint">' + esc(T("Scegli la raccolta da importare:")) + "</p>" +
      lista.map((x, i) => '<button class="btn btn-alt cti-racc" data-i="' + i + '"' + (x.leggibile === false ? " disabled" : "") + ">" +
        esc(x.titolo) + "</button>" + (x.descrizione ? '<div class="hint">' + esc(x.descrizione) + "</div>" : "")).join("");
    $("cti-out").querySelectorAll(".cti-racc").forEach(b => b.addEventListener("click", async () => {
      nota(T("Scarico la raccolta…"));
      mostra(await post("taxii", { collezione: lista[+b.dataset.i].url }));
    }));
  }

  async function daPiattaforma(p) {
    if (!stato[p]) { nota(T("Non configurato: Centro di Controllo → Canali dati di HORUS"), true); apriCC(); return; }
    nota(T("Interrogo {0}…", p.toUpperCase()));
    const body = p === "misp" ? { giorni: +$("cti-giorni").value, tag: $("cti-tag").value.trim() }
      : p === "opencti" ? { giorni: +$("cti-giorni").value } : {};
    mostra(await post(p, body));
  }

  function apriCC() {
    fetch("api/fonti/apri-cc", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
  }

  function leggiFile(f) {
    if (!f) return;
    if (f.size > 60 * 1024 * 1024) { nota(T("file troppo grande (massimo 60 MB)"), true); return; }
    const rd = new FileReader();
    rd.onload = async () => { nota(T("Leggo {0}…", f.name)); mostra(await post("file", { nome: f.name, contenuto: String(rd.result) })); };
    rd.readAsText(f);
  }

  // ---- azioni sul risultato
  async function sullaMappa() {
    if (!ultimo) return;
    if (strato) strato.remove();
    strato = L.layerGroup().addTo(map);
    let n = 0;
    const punti = [];
    ultimo.indicatori.filter(i => i.lat != null).forEach(i => {
      L.circleMarker([i.lat, i.lon], dot("#ff8c42", 7)).bindPopup("<b>" + esc(i.label) + "</b><br>" + esc(i.fonte)).addTo(strato);
      punti.push([i.lat, i.lon]); n++;
    });
    const ips = ultimo.indicatori.filter(i => i.kind === "ip").slice(0, 25);
    nota(T("Localizzo {0} IP sulla mappa…", ips.length));
    for (const i of ips) {
      try {
        const g = await (await fetch("api/geoint", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ target: i.value }) })).json();
        if (g.lat != null) {
          L.circleMarker([g.lat, g.lon], dot("#ff5a8a", 6)).bindPopup("<b>" + esc(i.value) + "</b><br>" +
            esc([g.city, g.country, g.org].filter(Boolean).join(" · ")) + "<br>" + esc(i.contesto || "")).addTo(strato);
          punti.push([g.lat, g.lon]); n++;
        }
      } catch (e) { /* un IP non localizzabile non ferma gli altri */ }
    }
    if (punti.length) map.fitBounds(punti, { padding: [40, 40], maxZoom: 6 });
    nota(T("{0} punti sulla mappa", n) + (ultimo.indicatori.filter(i => i.kind === "ip").length > 25 ? " " + T("(solo i primi 25 IP)") : "") + ".");
  }

  function nelGrafo() {
    if (!ultimo || !window.HORUS_grafoIntegra) return;
    const nodi = ultimo.indicatori.filter(i => i.kind !== "cve").slice(0, 300).map(i => ({
      kind: i.kind === "attore" ? "org" : i.kind === "hash" ? "url" : i.kind, value: i.value,
      label: i.label, extra: i.lat != null ? { lat: i.lat, lon: i.lon } : {} }));
    const r = { nodi: nodi, archi: nodi.map(() => ({ label: "CTI" })) };
    const n = HORUS_grafoIntegra("org", ultimo.fonte, r, "cti");
    nota(T("{0} nuovi nodi nel grafo", n) + ".");
  }

  async function sorveglia() {
    if (!ultimo) return;
    const lista = ultimo.indicatori.filter(i => i.kind === "ip" || i.kind === "domain").slice(0, 20);
    let ok = 0;
    for (const i of lista) {
      try {
        const r = await (await fetch("api/sala/watch-add", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ type: "ioc", q: i.value, label: T("{0} nei feed delle minacce", i.value) + " (" + ultimo.fonte + ")" }) })).json();
        if (r.ok) ok++;
      } catch (e) { /* continua */ }
    }
    nota(ok ? T("{0} sorveglianze create: avviso se compaiono nei feed delle minacce.", ok) : T("Nessun IP o dominio da sorvegliare."), !ok);
  }

  function nelFascicolo() {
    if (!ultimo) return;
    const testo = ultimo.indicatori.slice(0, 500).map(i => (NOMI[i.kind] || i.kind) + "\t" + i.value + (i.contesto ? "\t" + i.contesto : "")).join("\n");
    addDossier("cti", T("Indicatori importati da {0}", ultimo.fonte) + " (" + ultimo.indicatori.length + ")", testo,
      { target: ultimo.fonte, tags: ["cti"].concat(ultimo.tlp_max ? [ultimo.tlp_max] : []), prove: ultimo._prove || [] });
    nota(T("Aggiunto al fascicolo, con le prove."));
  }

  // ---- uscita
  function indicatoriFascicolo() {
    const out = [];
    const visti = new Set();
    const rx = [["ip", /\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b/g],
      ["url", /\bhttps?:\/\/[^\s<>"']+/g], ["email", /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g],
      ["hash", /\b(?:[a-fA-F0-9]{64}|[a-fA-F0-9]{40}|[a-fA-F0-9]{32})\b/g], ["cve", /\bCVE-\d{4}-\d{4,7}\b/gi],
      ["domain", /\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:[a-z]{2,24})\b/gi]];
    (typeof dossier !== "undefined" ? dossier : []).forEach(e => {
      // il testo delle prove (impronte sha256) non contiene indicatori
      const t = [e.title, e.detail, e.target].join(" ").replace(/sha256[:=]\s*[a-f0-9]{64}/gi, "");
      rx.forEach(([k, r]) => (t.match(r) || []).forEach(v => {
        v = v.replace(/[.,;)]+$/, "");
        if (k === "domain" && (/\.(png|jpe?g|gif|json|html?|txt|js|css|py|sh)$/i.test(v) || [...visti].some(x => x.includes("@" + v) || x.includes("//" + v)))) return;
        if (!visti.has(v)) { visti.add(v); out.push({ kind: k, value: v, contesto: e.title || "" }); }
      }));
    });
    return out;
  }

  async function esportaStix() {
    const ind = indicatoriFascicolo();
    if (!ind.length) { nota(T("Nel fascicolo non ci sono indicatori esportabili."), true); return; }
    const r = await post("stix", { titolo: (document.getElementById("report-title").value.trim()) || "Fascicolo HORUS",
      indicatori: ind, tlp: $("cti-tlp").value });
    if (r.error) { nota(T(r.error), true); return; }
    const blob = new Blob([JSON.stringify(r.bundle, null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "horus-fascicolo-stix.json";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    nota(T("Esportati {0} indicatori in STIX 2.1.", ind.length));
  }

  function preparaInvio() {
    const ind = indicatoriFascicolo();
    const box = $("cti-conferma");
    if (!ind.length) { nota(T("Nel fascicolo non ci sono indicatori esportabili."), true); return; }
    box.hidden = false;
    box.innerHTML = '<p>' + esc(T("Stai per creare un NUOVO evento nel MISP della tua organizzazione con {0} indicatori del fascicolo.", ind.length)) + "</p>" +
      '<label class="fld"><span>' + esc(T("Chi lo vede")) + '</span><select id="cti-distr"><option value="0">' +
      esc(T("Solo la mia organizzazione")) + '</option><option value="1">' + esc(T("Questa comunità")) + "</option></select></label>" +
      '<div class="cti-bott"><button class="btn" id="cti-ok">' + esc(T("Conferma l'invio")) + '</button> <button class="btn btn-alt" id="cti-annulla">' +
      esc(T("Annulla")) + "</button></div>";
    $("cti-annulla").addEventListener("click", () => { box.hidden = true; });
    $("cti-ok").addEventListener("click", async () => {
      $("cti-ok").disabled = true;
      nota(T("Invio a MISP…"));
      const r = await post("misp-invia", { conferma: true, indicatori: ind, tlp: $("cti-tlp").value.toLowerCase(),
        distribuzione: +$("cti-distr").value, titolo: (document.getElementById("report-title").value.trim()) || "Fascicolo HORUS" });
      box.hidden = true;
      if (r.error) { nota(T(r.error), true); return; }
      nota(T("Evento MISP creato (n. {0}) con {1} indicatori.", r.id, r.attributi));
      addDossier("cti", T("Inviato a MISP: evento {0}", r.id), r.url || "", { target: r.url || "", tags: ["cti", "misp"], prove: r._prove || [] });
    });
  }

  function init() {
    if (!$("cti-box")) return;
    $("cti-file").addEventListener("click", () => $("cti-input").click());
    $("cti-input").addEventListener("change", (e) => { leggiFile(e.target.files[0]); e.target.value = ""; });
    const drop = $("cti-box");
    drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("cti-drop"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("cti-drop"));
    drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("cti-drop"); leggiFile(e.dataTransfer.files[0]); });
    ["misp", "opencti", "taxii"].forEach(p => $("cti-" + p).addEventListener("click", () => daPiattaforma(p)));
    $("cti-cc").addEventListener("click", apriCC);
    $("cti-mappa").addEventListener("click", sullaMappa);
    $("cti-grafo").addEventListener("click", nelGrafo);
    $("cti-sorveglia").addEventListener("click", sorveglia);
    $("cti-fascicolo").addEventListener("click", nelFascicolo);
    $("cti-stix").addEventListener("click", esportaStix);
    $("cti-invia").addEventListener("click", preparaInvio);
    $("cti-box").addEventListener("toggle", caricaStato);
    caricaStato();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
  window.HORUS_cti = { importa: mostra };
})();
