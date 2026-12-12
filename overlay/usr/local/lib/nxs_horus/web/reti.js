// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
//
// RETI WI-FI E CELLE (GEOINT, 2026-12-12): finestra A PARTE (la stessa di
// notizie e bollettini), aperta dal pulsante della scheda GEOINT. Sulla mappa
// le reti e le celle compaiono solo se l'utente accende i due livelli
// (Feed -> "Reti radio") o preme "Sulla mappa" su un risultato.
// Backend: reti.py (/api/reti/*).
"use strict";
(function () {
  const T = (s, ...a) => (window._t ? window._t(s, ...a) : s.replace(/\{(\d)\}/g, (_m, i) => a[i]));
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (id) => document.getElementById(id);
  const post = async (az, body) => {
    try {
      const r = await fetch("api/reti/" + az, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body || {}) });
      return await r.json();
    } catch (e) { return { error: String(e) }; }
  };
  const PASSI = [["Fonte", "da dove"], ["Cerca", "rete o cella"], ["Mappa", "dove si trova"], ["Fascicolo", "con le prove"]];
  let passo = 0, fatto = 0;             // passo mostrato, passi completati
  let stato = {};
  let ultimo = null;                     // ultima ricerca
  let strato = null;                     // risultati sulla mappa
  let pollDl = null;

  function passi() {
    return '<div class="wf-steps">' + PASSI.map((p, i) =>
      '<button type="button" class="wf-st' + (i < fatto ? " ok" : "") + (i === passo ? " do" : "") + '" data-p="' + i + '">' +
      '<b><span class="notr">' + (i < fatto ? "✓" : i + 1) + "</span> <span>" + esc(T(p[0])) + "</span></b>" +
      "<span>" + esc(T(p[1])) + "</span></button>").join("") + "</div>";
  }

  function finestra(html) {
    $("reader-title").textContent = T("Reti Wi-Fi e celle");
    $("reader-src").textContent = "GEOINT";
    $("reader-ext").href = "https://wigle.net/";
    readerContent.hidden = false; readerBlock.hidden = true;
    if (reader.hidden) reader.classList.remove("expanded");
    reader.hidden = false;
    readerState = null; updateTrButton();
    readerContent.innerHTML = "<h1>" + esc(T("Reti Wi-Fi e celle")) + "</h1>" + passi() + html;
    readerContent.querySelectorAll(".wf-st").forEach(b => b.addEventListener("click", () => {
      const p = +b.dataset.p;
      if (p <= 1) apri(p); else if (ultimo) apri(1);
    }));
  }

  function kb(n) {
    if (!n) return T("dimensione non comunicata dal servizio");
    return n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.ceil(n / 1024) + " KB";
  }

  async function caricaStato() {
    try { stato = await (await fetch("api/reti/stato")).json(); } catch (e) { stato = {}; }
  }

  // ---------------------------------------------------------------- passo 1
  async function fonti() {
    await caricaStato();
    const mt = stato.montaggi || [];
    const paesi = stato.elenco_paesi || {};
    let h = '<p class="hint">' + esc(T("Scegli da dove prendere le reti. Le prime due restano tutte sul tuo computer.")) + "</p>";
    // disco
    h += '<details class="wf-src" open><summary><b><span class="notr">&#128190;</span> <span>' +
      esc(T("Reti salvate in un disco o in un'immagine")) + "</span></b></summary>" +
      '<p class="hint">' + esc(T("Analisi forense: profili Wi-Fi di Windows, Linux, Android e macOS. Monta prima il disco in sola lettura (Gestione dischi). Le password salvate non vengono lette.")) + "</p>";
    if (mt.length) h += '<div class="wf-mnt">' + mt.map(m => '<button type="button" class="wf-chip" data-m="' + esc(m.percorso) + '">' +
      '<span class="notr">' + esc(m.percorso) + "</span>" + (m.sola_lettura ? "" : ' <span class="wf-rw">' + esc(T("scrivibile")) + "</span>") + "</button>").join("") + "</div>";
    h += '<div class="wf-row"><input id="wf-disco" placeholder="' + esc(T("cartella del disco montato, es. /media/sdb2")) + '">' +
      '<button class="btn btn-alt" id="wf-disco-go">' + esc(T("Leggi i profili Wi-Fi")) + "</button></div><div id=\"wf-disco-out\"></div></details>";
    // scansioni
    h += '<details class="wf-src" id="wf-scan-box"><summary><b><span class="notr">&#128225;</span> <span>' + esc(T("Le mie scansioni")) +
      "</span></b></summary>" + '<p class="hint">' + esc(T("File del gadget NexusSec ESP32 (WARDRIVE.csv), CSV di WiGLE o di Kismet, database .kismet: trascinalo qui o sceglilo.")) + "</p>" +
      '<div class="wf-row"><input type="file" id="wf-file" accept=".csv,.gz,.kismet,.txt"></div><div id="wf-file-out"></div></details>';
    // WiGLE
    h += '<details class="wf-src"><summary><b><span class="notr">&#127760;</span> <span>' + esc(T("Cerca su WiGLE")) + "</span></b></summary>" +
      '<p class="hint">' + esc(T("Banca dati mondiale delle reti, con la tua chiave gratuita. Si usa solo se lo scegli nella ricerca.")) + "</p>" +
      (stato.wigle ? '<p class="wf-ok">' + esc(T("Chiave WiGLE presente.")) + "</p>"
        : '<p class="hint">' + esc(T("Chiave non ancora inserita.")) + ' <button class="btn btn-alt" data-cc="wigle">' + esc(T("Apri il Centro di Controllo")) + "</button></p>") +
      "</details>";
    // celle
    h += '<hr class="wf-sep"><h3 class="wf-h3">' + esc(T("Celle telefoniche")) + "</h3>" +
      '<p class="hint">' + esc(T("OpenCelliD (CC BY-SA 4.0): posizione delle antenne 2G-5G. Si scarica un Paese alla volta, solo quando lo chiedi.")) + "</p>";
    if ((stato.paesi || []).length) h += '<p class="hint">' + esc(T("Già scaricati:")) + " " + stato.paesi.map(p =>
      '<span class="notr">' + esc(p.nome) + " (" + esc(p.n) + ", " + esc(p.quando) + ")</span>").join(" · ") + "</p>";
    if (!stato.opencellid) h += '<p class="hint">' + esc(T("Serve la chiave gratuita di OpenCelliD.")) +
      ' <button class="btn btn-alt" data-cc="opencellid">' + esc(T("Apri il Centro di Controllo")) + "</button></p>";
    h += '<div class="wf-row"><select id="wf-mcc">' + Object.keys(paesi).map(m => '<option value="' + m + '"' + (m === "222" ? " selected" : "") +
      ">" + esc(T(paesi[m])) + " (" + m + ")</option>").join("") + "</select>" +
      '<button class="btn btn-alt" id="wf-dim"' + (stato.opencellid ? "" : " disabled") + ">" + esc(T("Controlla la dimensione")) + "</button></div>" +
      '<div id="wf-dl"></div>';
    // archivio
    if ((stato.importazioni || []).length) {
      h += '<details class="wf-src"><summary><b>' + esc(T("Archivio delle reti")) + ' <span class="notr">(' + esc(stato.reti) + ")</span></b></summary><table class=\"cve-tab\">" +
        stato.importazioni.map(i => '<tr><td class="notr">' + esc(i.fonte) + '</td><td class="notr">' + esc(i.n) + " · " + esc(i.quando) +
          '</td><td><button class="ac-link" data-dim="' + esc(i.fonte) + '">' + esc(T("Togli")) + "</button></td></tr>").join("") + "</table></details>";
    }
    h += '<button class="btn wf-avanti" id="wf-avanti">' + esc(T("Avanti: cerca una rete")) + ' <span class="notr">&rsaquo;</span></button>';
    finestra(h);
    collegaFonti();
    if (stato.download && stato.download.stato === "in corso") seguiDownload();
  }

  function collegaFonti() {
    readerContent.querySelectorAll(".wf-mnt [data-m]").forEach(b => b.addEventListener("click", () => { $("wf-disco").value = b.dataset.m; }));
    $("wf-disco-go").addEventListener("click", async () => {
      const out = $("wf-disco-out");
      out.innerHTML = '<p class="hint">' + esc(T("Leggo i profili...")) + "</p>";
      const r = await post("importa-disco", { percorso: $("wf-disco").value.trim() });
      if (r.error) { out.innerHTML = '<p class="wf-err">' + esc(T(r.error)) + "</p>"; return; }
      fatto = Math.max(fatto, 1);
      out.innerHTML = '<p class="wf-ok"><span class="notr">' + esc(r.n) + "</span> <span>" + esc(T("reti trovate")) + "</span>" +
        (r.dispositivi.length ? ' <span class="notr">(' + esc(r.dispositivi.join(", ")) + ")</span>" : "") + "</p>" +
        '<ul class="wf-lista">' + (r.voci || []).slice(0, 60).map(v => '<li><span class="notr"><b>' + esc(v.ssid || "?") + "</b> " + esc(v.bssid || "") +
          " · " + esc(v.enc || "") + (v.ultima ? " · " + esc(v.ultima) : "") + "</span>" +
          (v.extra && v.extra.password_salvata ? ' <span class="wf-pw">' + esc(T("password salvata")) + "</span>" : "") + "</li>").join("") + "</ul>";
      if (r._prove && r._prove.length) disco_prove = r._prove;
    });
    const leggi = f => {
      if (!f) return;
      const out = $("wf-file-out");
      if (f.size > 60 * 1048576) { out.innerHTML = '<p class="wf-err">' + esc(T("file troppo grande (massimo 60 MB)")) + "</p>"; return; }
      out.innerHTML = '<p class="hint">' + esc(T("Importo il file...")) + "</p>";
      const fr = new FileReader();
      fr.onload = async () => {
        const r = await post("importa-file", { nome: f.name, dati: String(fr.result).split(",")[1] || "" });
        if (r.error) { out.innerHTML = '<p class="wf-err">' + esc(T(r.error)) + "</p>"; return; }
        fatto = Math.max(fatto, 1);
        out.innerHTML = '<p class="wf-ok"><span class="notr">' + esc(r.n) + "</span> <span>" + esc(T("reti importate")) + "</span>, " +
          '<span class="notr">' + esc(r.con_posizione) + "</span> <span>" + esc(T("con posizione")) + "</span>.</p>" +
          '<p class="hint">' + esc(T("Accendi il livello «Reti Wi-Fi» (scheda Feed) per vederle sulla mappa.")) + "</p>";
      };
      fr.readAsDataURL(f);
    };
    $("wf-file").addEventListener("change", e => leggi(e.target.files[0]));
    const box = $("wf-scan-box");
    box.addEventListener("dragover", e => { e.preventDefault(); box.classList.add("cti-drop"); });
    box.addEventListener("dragleave", () => box.classList.remove("cti-drop"));
    box.addEventListener("drop", e => { e.preventDefault(); box.classList.remove("cti-drop"); box.open = true; leggi(e.dataTransfer.files[0]); });
    readerContent.querySelectorAll("[data-cc]").forEach(b => b.addEventListener("click", () =>
      fetch("api/fonti/apri-cc", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ canale: b.dataset.cc }) })));
    readerContent.querySelectorAll("[data-dim]").forEach(b => b.addEventListener("click", async () => {
      await post("dimentica", { fonte: b.dataset.dim }); fonti();
    }));
    $("wf-dim").addEventListener("click", async () => {
      const dl = $("wf-dl"), mcc = $("wf-mcc").value;
      dl.innerHTML = '<p class="hint">' + esc(T("Chiedo la dimensione a OpenCelliD...")) + "</p>";
      const r = await post("celle-info", { mcc: mcc });
      if (r.error) { dl.innerHTML = '<p class="wf-err">' + esc(T(r.error)) + "</p>"; return; }
      dl.innerHTML = '<div class="wf-warn">' + esc(T("Download di {0}: {1}. Resta sul disco e poi funziona senza rete.", T(r.nome), kb(r.byte))) +
        '<div class="wf-row"><button class="btn" id="wf-scarica">' + esc(T("Scarica")) + '</button><button class="btn btn-alt" id="wf-annulla">' +
        esc(T("Annulla")) + "</button></div></div>";
      $("wf-annulla").onclick = () => { dl.innerHTML = ""; };
      $("wf-scarica").onclick = async () => {
        const s = await post("celle-scarica", { mcc: mcc, conferma: true });
        if (s.error) { dl.innerHTML = '<p class="wf-err">' + esc(T(s.error)) + "</p>"; return; }
        seguiDownload();
      };
    });
    $("wf-avanti").addEventListener("click", () => apri(1));
  }
  let disco_prove = [];

  function seguiDownload() {
    clearInterval(pollDl);
    pollDl = setInterval(async () => {
      let d;
      try { d = (await (await fetch("api/reti/stato")).json()).download || {}; } catch (e) { return; }
      const el = $("wf-dl");
      if (!el) { clearInterval(pollDl); return; }
      if (d.stato === "in corso") {
        el.innerHTML = '<p class="hint">' + esc(T("Scarico le celle...")) + ' <span class="notr">' + kb(d.fatto) +
          (d.totale ? " / " + kb(d.totale) : "") + "</span></p>";
      } else {
        clearInterval(pollDl);
        el.innerHTML = d.stato === "fatto"
          ? '<p class="wf-ok"><span class="notr">' + esc(d.n) + "</span> <span>" + esc(T("celle pronte. Accendi il livello «Celle telefoniche» (scheda Feed).")) + "</span></p>"
          : '<p class="wf-err">' + esc(T("Download non riuscito:")) + ' <span class="notr">' + esc(d.errore) + "</span></p>";
      }
    }, 1500);
  }

  // ---------------------------------------------------------------- passo 2
  function cercaHtml() {
    return '<div class="wf-row"><input id="wf-q" placeholder="' + esc(T("nome della rete (SSID) o indirizzo (BSSID)")) + '" value="' +
      esc(ultimo ? ultimo.q : "") + '"><button class="btn" id="wf-cerca">' + esc(T("Cerca")) + "</button></div>" +
      '<label class="fld wf-motivo"><span>' + esc(T("Motivo della ricerca (obbligatorio): finisce nel registro degli incarichi")) + "</span>" +
      '<input id="wf-motivo" placeholder="' + esc(T("es. incarico 2026-014, verifica luoghi")) + '" value="' + esc(ultimo ? ultimo.motivo : "") + '"></label>' +
      '<label class="wf-chk"><input type="checkbox" id="wf-wigle"' + (stato.wigle ? "" : " disabled") + "> <span>" +
      esc(T("Cerca anche su WiGLE (usa una delle tue ricerche giornaliere)")) + "</span></label>" +
      '<div class="wf-warn"><span class="notr">&#9878;</span> <span>' + esc(T("Una rete di casa con la sua posizione è un dato personale: usala solo per lo scopo dichiarato.")) + "</span></div>" +
      '<div id="wf-ris"></div>' +
      '<details class="wf-src"><summary><b><span class="notr">&#128246;</span> <span>' + esc(T("Cerca una cella telefonica")) + "</span></b></summary>" +
      '<p class="hint">' + esc(T("I quattro numeri si leggono in un tabulato o in un'app di misura del segnale.")) + "</p>" +
      '<div class="wf-row wf-cella"><input id="wf-mcc2" placeholder="MCC" value="222"><input id="wf-mnc" placeholder="MNC"><input id="wf-lac" placeholder="LAC/TAC"><input id="wf-cid" placeholder="ID"></div>' +
      '<button class="btn btn-alt" id="wf-cella-go">' + esc(T("Trova la cella")) + '</button><div id="wf-cella-out"></div></details>';
  }

  async function cerca() {
    const q = $("wf-q").value.trim(), motivo = $("wf-motivo").value.trim();
    const out = $("wf-ris");
    if (q.length < 2) { $("wf-q").focus(); return; }
    if (motivo.length < 4) { $("wf-motivo").focus(); out.innerHTML = '<p class="wf-err">' + esc(T("il motivo della ricerca è obbligatorio")) + "</p>"; return; }
    out.innerHTML = '<p class="hint">' + esc(T("Cerco...")) + "</p>";
    const r = await post("cerca", { q: q, motivo: motivo, wigle: $("wf-wigle").checked });
    if (r.error) { out.innerHTML = '<p class="wf-err">' + esc(T(r.error)) + "</p>"; return; }
    ultimo = r;
    fatto = Math.max(fatto, 2);
    mostra(r);
  }

  function mostra(r) {
    const out = $("wf-ris");
    let h = (r.note || []).map(n => '<p class="hint notr">' + esc(n) + "</p>").join("");
    if (!r.reti.length) {
      h += '<p class="hint">' + esc(T("Nessuna rete con questo nome nell'archivio. Importa un disco o una scansione, oppure cerca su WiGLE.")) + "</p>";
    }
    r.reti.slice(0, 40).forEach((g, k) => {
      const pos = g.lat != null;
      h += '<div class="wf-card' + (pos ? "" : " nopos") + '"><div class="h"><span>Wi-Fi</span> · <span class="notr">' +
        esc(g.fonti.length) + "</span> <span>" + esc(T("fonti")) + "</span></div>" +
        '<div class="t notr">«' + esc(g.ssid || "?") + "»" + (g.bssid ? " · " + esc(g.bssid) : "") + "</div>" +
        '<table class="cve-tab">' +
        "<tr><td>" + esc(T("Posizione")) + "</td><td>" + (pos ? '<span class="notr">' + g.lat.toFixed(5) + ", " + g.lon.toFixed(5) + "</span>" +
          (g.acc ? " · " + esc(T("precisione circa {0} m", Math.round(g.acc))) : "") : esc(T("non nota"))) + "</td></tr>" +
        (g.ultima ? "<tr><td>" + esc(T("Vista l'ultima volta")) + '</td><td class="notr">' + esc(g.ultima) + "</td></tr>" : "") +
        (g.enc ? "<tr><td>" + esc(T("Cifratura")) + '</td><td class="notr">' + esc(g.enc) + "</td></tr>" : "") +
        "<tr><td>" + esc(T("Fonti")) + '</td><td class="notr">' + esc(g.fonti.join(", ")) + "</td></tr>" +
        (g.celle && g.celle.length ? "<tr><td>" + esc(T("Celle vicine")) + '</td><td class="notr">' + esc(g.celle.length) + " (" +
          esc([...new Set(g.celle.map(c => c.radio))].join(", ")) + ")</td></tr>" : "") +
        "</table><div class=\"wf-az\">" +
        (pos ? '<button class="btn btn-alt" data-a="mappa" data-k="' + k + '">' + esc(T("Sulla mappa")) + "</button>" : "") +
        '<button class="btn btn-alt" data-a="fasc" data-k="' + k + '">' + esc(T("Nel fascicolo")) + "</button>" +
        '<button class="btn btn-alt" data-a="grafo" data-k="' + k + '">' + esc(T("Nel grafo")) + "</button>" +
        '<button class="btn btn-alt" data-a="sorv" data-k="' + k + '">' + esc(T("Sorveglia")) + "</button></div></div>";
    });
    out.innerHTML = h;
    out.querySelectorAll("[data-a]").forEach(b => b.addEventListener("click", () => azione(b.dataset.a, r.reti[+b.dataset.k], b)));
    const primo = r.reti.find(g => g.lat != null);
    if (primo) sullaMappa(primo);
  }

  function sullaMappa(g) {
    if (!strato) strato = L.layerGroup().addTo(map);
    strato.clearLayers();
    const c = [g.lat, g.lon];
    if (g.acc) L.circle(c, { radius: g.acc, color: "#ffd166", weight: 2, fillOpacity: 0.15 }).addTo(strato);
    L.circleMarker(c, { radius: 8, color: "#ffd166", weight: 3, fillColor: "#ffd166", fillOpacity: 0.9 })
      .bindPopup(popup("«" + (g.ssid || "?") + "»", [["BSSID", esc(g.bssid)], [T("Fonti"), esc(g.fonti.join(", "))],
        [T("Vista l'ultima volta"), esc(g.ultima)]], [])).addTo(strato);
    (g.celle || []).forEach(x => {
      L.circle([x.lat, x.lon], { radius: x.raggio || 300, color: "#b77cff", weight: 1, dashArray: "4 4", fillOpacity: 0.05 }).addTo(strato);
      L.marker([x.lat, x.lon], { icon: L.divIcon({ className: "", html: '<div class="wf-tri">&#9650;</div>', iconSize: [18, 18], iconAnchor: [9, 9] }) })
        .bindPopup(popup(T("Cella {0}", x.radio), [[T("Rete"), x.mcc + "-" + x.mnc], ["LAC/TAC", x.lac], ["ID", x.cid],
          [T("Raggio stimato"), (x.raggio || "?") + " m"]], [])).addTo(strato);
    });
    map.setView(c, Math.max(map.getZoom(), 15));
    fatto = Math.max(fatto, 3);
  }

  async function azione(a, g, btn) {
    const nome = (g.ssid || "?") + (g.bssid ? " " + g.bssid : "");
    if (a === "mappa") sullaMappa(g);
    else if (a === "fasc") {
      const righe = g.avvistamenti.map(x => [x.fonte, x.bssid, x.ssid, x.enc, x.ultima, x.lat != null ? x.lat + "," + x.lon : "", x.origine].join("\t"));
      addDossier("wifi", T("Rete Wi-Fi {0}", nome), T("Motivo: {0}", ultimo.motivo) + "\n" + righe.join("\n"),
        { target: g.bssid || g.ssid, lat: g.lat, lon: g.lon, tags: ["wifi", "geoint"], prove: (ultimo._prove || []).concat(disco_prove) });
      fatto = 4; btn.textContent = T("Nel fascicolo ✓");
    } else if (a === "grafo" && window.HORUS_grafoIntegra) {
      const nodi = (g.celle || []).slice(0, 20).map(x => ({ kind: "cella", value: x.mcc + "-" + x.mnc + "-" + x.lac + "-" + x.cid,
        label: T("Cella {0}", x.radio) + " " + x.cid, extra: { lat: x.lat, lon: x.lon } }));
      if (g.lat != null) nodi.push({ kind: "place", value: g.lat.toFixed(5) + "," + g.lon.toFixed(5), label: g.lat.toFixed(4) + ", " + g.lon.toFixed(4),
        extra: { lat: g.lat, lon: g.lon } });
      HORUS_grafoIntegra("wifi", g.bssid || g.ssid, { nodi: nodi, archi: nodi.map(n => ({ label: n.kind === "place" ? T("vista qui") : T("cella vicina") })) }, "reti");
    } else if (a === "sorv") {
      const r = await (await fetch("api/sala/watch-add", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ type: "wifi", q: g.bssid || g.ssid, label: T("Rete Wi-Fi {0} vista di nuovo", nome) }) })).json();
      btn.textContent = r.ok ? T("Sorvegliata ✓") : T("Non riuscito");
    }
    readerContent.querySelectorAll(".wf-st").forEach((b, i) => b.classList.toggle("ok", i < fatto));
  }

  async function cella() {
    const out = $("wf-cella-out");
    const q = ["mcc2", "mnc", "lac", "cid"].map(k => $("wf-" + k).value.trim());
    const d = await (await fetch("api/reti/cella?mcc=" + encodeURIComponent(q[0]) + "&mnc=" + encodeURIComponent(q[1]) +
      "&lac=" + encodeURIComponent(q[2]) + "&cid=" + encodeURIComponent(q[3]))).json();
    if (d.error) { out.innerHTML = '<p class="wf-err">' + esc(T(d.error)) + "</p>"; return; }
    out.innerHTML = '<div class="wf-card"><div class="t notr">' + esc(T("Cella {0}", d.radio)) + " " + esc(d.cid) + "</div>" +
      '<table class="cve-tab"><tr><td>' + esc(T("Posizione")) + '</td><td class="notr">' + esc(d.lat) + ", " + esc(d.lon) + "</td></tr>" +
      "<tr><td>" + esc(T("Raggio stimato")) + '</td><td class="notr">' + esc(d.raggio) + " m</td></tr><tr><td>" + esc(T("Fonte")) +
      '</td><td class="notr">' + esc(d.fonte) + "</td></tr></table></div>";
    sullaMappa({ ssid: "", bssid: "", lat: d.lat, lon: d.lon, acc: null, fonti: [d.fonte], ultima: "", celle: [d] });
  }

  async function apri(p) {
    passo = p || 0;
    if (passo === 0) return fonti();
    await caricaStato();
    finestra(cercaHtml());
    $("wf-cerca").addEventListener("click", cerca);
    $("wf-q").addEventListener("keydown", e => { if (e.key === "Enter") cerca(); });
    $("wf-cella-go").addEventListener("click", cella);
    if (ultimo) mostra(ultimo);
  }

  const b = $("wf-open");
  if (b) b.addEventListener("click", () => apri(fatto >= 1 ? 1 : 0));
  window.HORUS_reti = { apri: apri };
})();
