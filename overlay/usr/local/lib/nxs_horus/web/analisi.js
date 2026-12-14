// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
//
// MINACCE: «Analizza un'email sospetta» e «Analizza un file sospetto».
// Si aprono nel riquadro a parte (lo stesso dei Bollettini), a passi numerati:
// 1 carica, 2 analisi, 3 esito, 4 fascicolo. Il server (nxs_horus/analisi.py)
// legge i byte come DATI: nulla viene aperto, eseguito o visitato. I controlli
// online sono facoltativi e mandano solo nomi di dominio, IP e impronte.
"use strict";
(function () {
  const T = (s, ...a) => (window._t ? window._t(s, ...a) : s.replace(/\{(\d)\}/g, (_m, i) => a[i]));
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (id) => document.getElementById(id);
  const MAXB = 40 * 1024 * 1024;

  // codice -> frase (chiave di traduzione) ; {0},{1} = argomenti dal server
  const FRASI = {
    "e.reale_diverso": "Il mittente reale ({0}) non è del dominio mostrato ({1})",
    "e.rispondi_diverso": "Le risposte andrebbero a un altro indirizzo: {0}",
    "e.rispondi_imita": "L'indirizzo per le risposte imita il mittente: {0} invece di {1}",
    "e.nome_ingannevole": "Il nome mostrato contiene un indirizzo diverso: {0}",
    "e.spf": "SPF non superato ({0}): il server che l'ha spedita non è autorizzato dal dominio",
    "e.dkim": "Firma DKIM assente o non valida ({0})",
    "e.dmarc": "DMARC fallito: il dominio del mittente non riconosce questa email",
    "e.urgenza": "Toni di urgenza o di pagamento: {0}",
    "l.ip": "porta a un indirizzo IP, non a un nome",
    "l.accorciato": "link accorciato: la destinazione vera è nascosta",
    "l.punycode": "dominio con caratteri internazionali (può imitare lettere latine)",
    "l.chiocciola": "contiene «@»: la parte prima è solo una maschera",
    "l.testo_diverso": "il testo mostra {0} ma il link porta altrove",
    "l.imita": "imita {0}",
    "l.nuovo": "dominio di {0} giorni",
    "f.doppia": "Doppia estensione: {0}",
    "f.est_diversa": "L'estensione .{0} non corrisponde al contenuto reale ({1})",
    "f.eseguibile": "È un programma o un contenitore di programmi ({0})",
    "f.modello_remoto": "All'apertura scarica un modello da Internet: {0}",
    "f.xlm": "Contiene vecchie macro di Excel 4.0 (XLM)",
    "f.macro": "Contiene macro ({0} moduli)",
    "f.macro_est": "L'estensione .{0} permette le macro",
    "pdf.js": "Contiene JavaScript",
    "pdf.apre": "Esegue un'azione appena aperto",
    "pdf.lancia": "Può lanciare un programma (/Launch)",
    "pdf.allegato": "Contiene file allegati",
    "pdf.modulo": "Invia i dati di un modulo",
    "pdf.link": "Contiene {0} link",
    "rtf.oggetto": "Contiene oggetti incorporati (tecnica usata per sfruttare Office)",
    "pe.non_firmato": "Programma senza firma digitale",
    "pe.api": "Usa funzioni tipiche dei malware: {0}",
    "pe.compresso": "Compresso con {0}: il codice è nascosto",
    "lnk.comando": "Il collegamento lancia un comando (PowerShell, cmd, mshta…)",
    "s.powershell": "Richiama PowerShell",
    "h.modulo_password": "Pagina con un modulo che chiede la password",
    "z.eseguibile": "L'archivio contiene un programma: {0}",
    "z.cifrato": "Archivio protetto da password (spesso per sfuggire agli antivirus)",
    "vba.auto": "si avvia da sola all'apertura ({0})",
    "vba.download": "scarica dati da Internet ({0})",
    "vba.esegue": "esegue programmi ({0})",
    "vba.powershell": "usa PowerShell",
    "vba.scrive": "scrive file sul disco",
    "vba.cartella": "usa cartelle di sistema o temporanee",
    "vba.nasconde": "nasconde il testo (Chr, Base64, StrReverse)",
    "vba.memoria": "scrive direttamente in memoria (tecnica di iniezione)",
    "vba.wmi": "avvia processi tramite WMI",
  };
  const frase = (s) => T(FRASI[s.k] || s.k, ...(s.a || []));
  const TIPI = { "eseguibile Windows": 1, "eseguibile Linux": 1, "eseguibile macOS": 1, "documento PDF": 1,
    "documento Office vecchio formato (OLE)": 1, "documento Word": 1, "foglio Excel": 1,
    "presentazione PowerPoint": 1, "documento Office": 1, "archivio Java": 1, "archivio ZIP": 1,
    "archivio RAR": 1, "archivio 7-Zip": 1, "immagine disco ISO": 1, "collegamento Windows (LNK)": 1,
    "documento RTF": 1, "archivio gzip": 1, "pagina HTML": 1, "immagine": 1, "testo": 1,
    "dati non riconosciuti": 1 };   // descrizioni del server = chiavi di traduzione

  let modo = "email";          // "email" | "file"
  let ultimo = null;           // risultato mostrato
  let daEmail = null;          // se il file viene da un allegato: l'email da cui tornare
  let strato = null;           // livello mappa dei server
  let mio = false;             // il riquadro mostra l'analisi (pulsanti del lettore nascosti)

  function passi(n) {
    const P = modo === "email"
      ? [["Email", "incolla o trascina"], ["Analisi", "intestazioni e link"], ["Esito", "cosa fare"], ["Fascicolo", "con le prove"]]
      : [["File", "trascina qui"], ["Analisi", "senza eseguirlo"], ["Esito", "cosa fare"], ["Fascicolo", "con le prove"]];
    return '<div class="an-passi">' + P.map((p, i) =>
      '<div class="an-passo' + (i + 1 < n ? " fatto" : i + 1 === n ? " ora" : "") + '">' +
      '<b><span class="notr">' + (i + 1 < n ? "✓" : i + 1) + "</span> <span>" + esc(T(p[0])) + "</span></b>" +
      "<small>" + esc(T(p[1])) + "</small></div>").join("") + "</div>";
  }

  function apriRiquadro() {
    $("reader-title").textContent = T(modo === "email" ? "Analisi email" : "Analisi file");
    $("reader-src").textContent = T("Minacce");
    readerContent.hidden = false; readerBlock.hidden = true;
    if (reader.hidden) reader.classList.remove("expanded");
    reader.hidden = false;
    readerState = null;
    reader.classList.add("an-mode");
    mio = true;
  }
  // un altro contenuto nel riquadro (notizia, bollettino): tornano i suoi pulsanti
  new MutationObserver(() => {
    if (!mio) return;
    const t = $("reader-title").textContent;
    if (t !== T("Analisi email") && t !== T("Analisi file")) { mio = false; reader.classList.remove("an-mode"); }
  }).observe($("reader-title"), { childList: true, characterData: true, subtree: true });

  // ---- passo 1 --------------------------------------------------------------
  function inizio(m) {
    modo = m; ultimo = null; daEmail = null;
    apriRiquadro();
    const email = modo === "email";
    let h = "<h1>" + esc(T(email ? "Analisi di un'email sospetta" : "Analisi di un file sospetto")) + "</h1>" + passi(1) +
      '<div id="an-drop" class="an-drop">' +
      '<p><b>' + esc(T(email ? "Trascina qui il file dell'email (.eml)" : "Trascina qui il file")) + "</b></p>" +
      '<p class="hint">' + esc(T(email
        ? "Dal programma di posta: «Salva come» o «Scarica il messaggio» (.eml). Oppure incolla qui sotto il sorgente del messaggio («Mostra originale»)."
        : "Documenti, PDF, programmi, archivi, collegamenti: viene letto come dati, mai aperto né eseguito.")) + "</p>" +
      '<label class="btn btn-alt an-scegli"><input type="file" id="an-file" hidden> <span>' + esc(T("Scegli il file…")) + "</span></label>" +
      "</div>" +
      (email ? '<textarea id="an-sorgente" class="an-sorgente" rows="6" placeholder="' +
        esc(T("…oppure incolla qui il sorgente completo dell'email (intestazioni comprese)")) + '"></textarea>' +
        '<button id="an-vai" class="btn">' + esc(T("Analizza il testo incollato")) + "</button>" : "") +
      '<label class="an-online"><input type="checkbox" id="an-online" checked> <span>' +
      esc(T(email
        ? "Anche controlli online: età dei domini dei link, posizione dei server e impronte degli allegati su VirusTotal se hai la chiave. Escono solo nomi di dominio, IP e impronte."
        : "Anche controllo online dell'impronta su VirusTotal (solo se hai inserito la chiave nei Canali dati). Esce solo l'impronta, mai il file.")) +
      "</span></label>" +
      '<p class="an-privacy"><span class="notr">⚖</span> <span>' + esc(T(email
        ? "L'email resta sul tuo computer: nessun servizio esterno la riceve. I link vengono solo letti, mai visitati."
        : "Il file non viene mai aperto né eseguito: lo si legge come dati. Per controllarlo online si invia solo l'impronta, mai il file.")) +
      "</span></p>";
    readerContent.innerHTML = h;
    readerContent.scrollTop = 0;
    const drop = $("an-drop");
    ["dragenter", "dragover"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("su"); }));
    ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("su"); }));
    drop.addEventListener("drop", e => { const f = e.dataTransfer.files && e.dataTransfer.files[0]; if (f) leggiFile(f); });
    $("an-file").addEventListener("change", e => { const f = e.target.files[0]; if (f) leggiFile(f); });
    if (email) $("an-vai").addEventListener("click", () => {
      const t = $("an-sorgente").value;
      if (!t.trim()) return;
      invia(btoa(unescape(encodeURIComponent(t))), "email-incollata.eml");
    });
  }

  function leggiFile(f) {
    if (f.size > MAXB) { avviso(T("File troppo grande (massimo 40 MB).")); return; }
    const r = new FileReader();
    r.onload = () => invia(String(r.result).split(",")[1] || "", f.name);
    r.onerror = () => avviso(T("File non leggibile."));
    r.readAsDataURL(f);
  }
  function avviso(t) {
    let n = $("an-nota");
    if (!n) { n = document.createElement("p"); n.id = "an-nota"; n.className = "an-ko"; readerContent.appendChild(n); }
    n.textContent = t;
  }

  async function invia(b64, nome) {
    const online = $("an-online") && $("an-online").checked;
    readerContent.innerHTML = "<h1>" + esc(T(modo === "email" ? "Analisi di un'email sospetta" : "Analisi di un file sospetto")) +
      "</h1>" + passi(2) + '<p class="reader-loading">' + esc(T("Leggo il contenuto come dati, senza aprirlo…")) + "</p>";
    let r;
    try {
      r = await (await fetch("api/analisi/" + modo, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dati: b64, nome: nome, online: online }) })).json();
    } catch (e) { r = { error: String(e) }; }
    if (r.error) { inizio(modo); avviso(T(r.error)); return; }
    ultimo = r;
    if (modo === "email") mostraEmail(r); else mostraFile(r);
  }

  // ---- esito: pezzi comuni ---------------------------------------------------
  function riga(a, b, cls) { return "<tr><td>" + esc(T(a)) + '</td><td class="' + (cls || "") + '">' + b + "</td></tr>"; }
  function corto(h) { return h ? h.slice(0, 6) + "…" + h.slice(-8) : ""; }
  function testata(r, colore, titolo, sotto, extra) {
    return '<div class="an-esito an-' + colore + '"><div class="an-meta notr">' + esc(r.nome) + " · " +
      esc(kb(r.impronte.byte)) + (extra ? " · " + esc(extra) : "") + " · " + esc(T("impronta")) + " " + esc(corto(r.impronte.sha256)) +
      '</div><div class="an-titolo notr">' + esc(titolo) + '</div><p class="notr">' + esc(sotto) + "</p></div>";
  }
  function kb(n) { return n > 1048576 ? (n / 1048576).toFixed(1).replace(".", ",") + " MB" : Math.max(1, Math.round(n / 1024)) + " KB"; }
  function etichette(segni, sempre) {
    return segni.map(s => '<span class="notr an-tag' + (s.w >= 20 ? " rosso" : s.w >= 10 ? " giallo" : "") + '">' + esc(frase(s)) + "</span>").join(" ") +
      (sempre || "");
  }
  function azioni(lista) {
    return '<div class="an-azioni">' + lista.map((a, i) =>
      '<button class="btn' + (i ? " btn-alt" : "") + '" data-az="' + a[0] + '">' + esc(T(a[1])) + "</button>").join("") + "</div>";
  }
  function indicatoriCTI(r) {
    const ind = [], I = r.indicatori || {};
    const K = { url: "url", ip: "ip", domain: "domain", hash: "hash", email: "email" };
    Object.keys(K).forEach(k => (I[k] || []).forEach(v => ind.push({ kind: K[k], value: v, label: v, contesto: r.nome })));
    if (r.impronte && !(I.hash || []).includes(r.impronte.sha256))
      ind.push({ kind: "hash", value: r.impronte.sha256, label: r.impronte.sha256, contesto: r.nome });
    return ind;
  }
  function inCTI(r) {
    const ind = indicatoriCTI(r);
    if (!window.HORUS_cti || !ind.length) return;
    const conta = {};
    ind.forEach(i => { conta[i.kind] = (conta[i.kind] || 0) + 1; });
    const box = $("cti-box");
    if (box) { box.open = true; box.scrollIntoView({ block: "start" }); }
    window.HORUS_cti.importa({ fonte: T("Analisi") + " · " + r.nome, indicatori: ind, conta: conta });
  }
  async function nelFascicolo(r, grafo) {
    let c = {};
    try {
      c = await (await fetch("api/analisi/conserva", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sha256: r.impronte.sha256 }) })).json();
    } catch (e) { c = { error: String(e) }; }
    const I = r.indicatori || {};
    const det = [T(esitoTitolo(r)), "SHA-256 " + r.impronte.sha256]
      .concat((I.domain || []).slice(0, 15), (I.ip || []).slice(0, 15), (I.email || []).slice(0, 6), (I.url || []).slice(0, 8))
      .concat(c.campione ? [T("copia in sola lettura: {0}", c.campione)] : []).join(" · ");
    if (typeof addDossier === "function")
      addDossier(modo === "email" ? "analisi-email" : "analisi-file", (modo === "email" ? (r.oggetto || r.nome) : r.nome), det,
        { target: r.impronte.sha256, tags: ["minaccia", modo === "email" ? "phishing" : "file", r.esito], prove: r._prove || [] });
    const n = $("an-fatto");
    if (n) n.textContent = c.error ? T(c.error) : T("Nel fascicolo, con la copia del campione nella pratica: {0}", c.campione);
    const p = readerContent.querySelector(".an-passo:nth-child(4)");
    if (p && !c.error) { p.classList.add("fatto"); p.classList.remove("ora"); }
    if (grafo && window.HORUS_openGraph) HORUS_openGraph();
  }
  function esitoTitolo(r) {
    if (modo === "email") return { phishing: "Quasi certamente phishing", sospetta: "Email sospetta",
      pochi: "Pochi segnali di pericolo", nessuno: "Nessun segnale evidente" }[r.esito] || r.esito;
    return { pericoloso: "Pericoloso: non aprirlo", sospetto: "Sospetto: aprilo solo in un ambiente isolato",
      nessuno: "Nessun segnale evidente" }[r.esito] || r.esito;
  }
  function collega(r) {
    readerContent.querySelectorAll("[data-az]").forEach(b => b.addEventListener("click", () => {
      const a = b.dataset.az;
      if (a === "fascicolo") nelFascicolo(r, false);
      else if (a === "grafo") nelFascicolo(r, true);
      else if (a === "cti") inCTI(r);
      else if (a === "mappa") sullaMappa(r);
      else if (a === "nuova") inizio(modo);
      else if (a === "torna" && daEmail) { modo = "email"; ultimo = daEmail; const e = daEmail; daEmail = null; apriRiquadro(); mostraEmail(e); }
    }));
  }
  function sullaMappa(r) {
    const pts = (r.percorso || []).filter(h => typeof h.lat === "number" && typeof h.lon === "number");
    if (!pts.length) { $("an-fatto").textContent = T("Nessuna posizione: attiva i controlli online e rifai l'analisi."); return; }
    if (!strato) strato = L.layerGroup().addTo(map);
    strato.clearLayers();
    const ll = pts.map(h => [h.lat, h.lon]);
    pts.forEach((h, i) => L.circleMarker([h.lat, h.lon], { radius: 7, color: "#ff5a8a", weight: 2, fillOpacity: .5 })
      .bindTooltip((i + 1) + ". " + h.ip + (h.org ? " · " + h.org : "") + (h.paese ? " · " + h.paese : "")).addTo(strato));
    if (ll.length > 1) L.polyline(ll, { color: "#ff5a8a", weight: 2, dashArray: "6 6" }).addTo(strato);
    map.fitBounds(L.latLngBounds(ll).pad(0.4), { maxZoom: 6 });
  }

  // ---- esito email -------------------------------------------------------------
  function mostraEmail(r) {
    const col = { phishing: "rosso", sospetta: "giallo", pochi: "giallo", nessuno: "verde" }[r.esito];
    const top = r.segni.concat(...(r.link || []).map(l => l.segni)).sort((a, b) => b.w - a.w).slice(0, 3);
    const sotto = top.length ? top.map(frase).join(" · ") + "." : T("Nessuno dei controlli ha trovato qualcosa di strano. Resta prudente con link e allegati.");
    let h = "<h1>" + esc(T("Analisi di un'email sospetta")) + "</h1>" + passi(3) +
      testata(r, col, T(esitoTitolo(r)) + " " + T("(punteggio {0} su 100)", r.punteggio), sotto);
    const a = r.auth;
    const ok = (v) => v === "pass" ? '<span class="an-ok">' + esc(T("superato")) + "</span>"
      : '<span class="an-no">' + esc(T({ fail: "fallito", softfail: "non superato", none: "assente", assente: "assente" }[v] || v)) + "</span>";
    h += "<h3>" + esc(T("Chi l'ha davvero spedita")) + '</h3><table class="an-tab">' +
      riga("Oggetto", esc(r.oggetto)) +
      riga("Mittente mostrato", esc(r.mittente)) +
      (r.mittente_reale ? riga("Mittente reale", esc(r.mittente_reale), r.segni.some(s => s.k === "e.reale_diverso") ? "an-no" : "") : "") +
      (r.rispondi_a ? riga("Risposte a", esc(r.rispondi_a), r.segni.some(s => s.k.startsWith("e.rispondi")) ? "an-no" : "") : "") +
      riga("SPF · DKIM · DMARC", ok(a.spf) + " · " + ok(a.dkim) + " · " + ok(a.dmarc)) +
      riga("Percorso", (r.percorso || []).length
        ? esc(T("{0} passaggi", r.percorso.length)) + ": " + r.percorso.map(x => esc(x.ip || x.da) + (x.paese ? " (" + esc(x.paese) + ")" : "")).join(" → ")
        : "-") + "</table>";
    const altri = r.segni.filter(s => !["e.reale_diverso"].includes(s.k));
    if (altri.length) h += '<div class="an-tags">' + etichette(altri) + "</div>";
    const nl = (r.link || []).length;
    h += "<h3>" + esc(T("Link ({0}) · nessuno è stato aperto", nl)) + "</h3>";
    (r.link || []).slice(0, 20).forEach(l => {
      h += '<div class="an-voce"><div class="an-url notr">' + esc(l.url.replace(/^https?:\/\//, "")) + "</div>" +
        (l.testo && l.testo !== l.url ? '<div class="hint">' + esc(T("testo mostrato:")) + " " + esc(l.testo) + "</div>" : "") +
        '<div class="an-tags">' + etichette(l.segni, l.registrato ? ' <span class="an-tag">' + esc(T("registrato il {0}", l.registrato)) + "</span>" : "") + "</div></div>";
    });
    const na = (r.allegati || []).length;
    h += "<h3>" + esc(T("Allegati ({0})", na)) + "</h3>";
    (r.allegati || []).forEach((x, i) => {
      h += '<div class="an-voce"><div class="an-url notr">' + esc(x.nome) + " · " + esc(kb(x.impronte.byte)) + "</div>" +
        '<div class="an-tags">' + etichette(x.segni.filter(s => s.w)) +
        (x.macro && x.macro.length ? ' <span class="an-tag giallo">' + esc(T("contiene macro")) + "</span>" : "") +
        ' <span class="an-tag notr">sha256 ' + esc(corto(x.impronte.sha256)) + "</span></div>" +
        '<button class="btn btn-alt an-allegato" data-i="' + i + '">' + esc(T("Analizza il file")) + "</button></div>";
    });
    h += azioni([["fascicolo", "Nel fascicolo"], ["mappa", "Sulla mappa"], ["grafo", "Nel grafo"], ["cti", "Indicatori in CTI"], ["nuova", "Un'altra email"]]) +
      '<p id="an-fatto" class="hint"></p>' + inviati(r) +
      '<p class="an-privacy"><span class="notr">⚖</span> <span>' + esc(T("L'email resta sul tuo computer: nessun servizio esterno la riceve. I link vengono solo letti, mai visitati.")) + "</span></p>";
    readerContent.innerHTML = h;
    readerContent.scrollTop = 0;
    collega(r);
    readerContent.querySelectorAll(".an-allegato").forEach(b => b.addEventListener("click", () => {
      daEmail = r; modo = "file"; apriRiquadro();
      mostraFile(r.allegati[+b.dataset.i]);
    }));
  }
  function inviati(r) {
    const v = r.inviati;
    if (!v) return '<p class="hint">' + esc(T("Controlli online spenti: nulla è uscito dal computer.")) + "</p>";
    const n = v.domini.length + v.ip.length + v.impronte.length;
    return '<p class="hint">' + esc(T("Controlli online: inviati {0} domini, {1} IP e {2} impronte (nient'altro).",
      v.domini.length, v.ip.length, v.impronte.length)) + (n ? "" : "") + "</p>";
  }

  // ---- esito file --------------------------------------------------------------
  function mostraFile(r) {
    const col = { pericoloso: "rosso", sospetto: "giallo", nessuno: "verde" }[r.esito];
    const top = r.segni.filter(s => s.w).sort((a, b) => b.w - a.w).slice(0, 3);
    let sotto = r.esito === "pericoloso" ? T("Non aprirlo. Le righe qui sotto spiegano perché.")
      : r.esito === "sospetto" ? T("Aprilo solo in una macchina virtuale o in un ambiente isolato.")
      : T("Nessun segnale non vuol dire innocuo: è solo ciò che si vede senza eseguirlo.");
    if (top.length) sotto = top.map(frase).join(" · ") + ". " + sotto;
    let h = "<h1>" + esc(T("Analisi di un file sospetto")) + "</h1>" + passi(3) +
      testata(r, col, T(esitoTitolo(r)), sotto, TIPI[r.tipo_desc] ? T(r.tipo_desc) : r.tipo_desc);
    const im = r.impronte;
    let noto = esc(T("non controllato (controlli online spenti)"));
    if (r.noto) {
      if (r.noto.senza_chiave) noto = esc(T("non controllato (serve la chiave VirusTotal nei Canali dati)"));
      else if (r.noto.sconosciuto) noto = esc(T("mai visto da VirusTotal"));
      else if (r.noto.fonte) noto = '<span class="' + (r.noto.maligni ? "an-no" : "an-ok") + '">' +
        esc(T("{0} su {1} motori lo segnalano", r.noto.maligni, r.noto.totale)) + "</span>" +
        (r.noto.nome ? " · " + esc(r.noto.nome) : "") + " (" + esc(r.noto.fonte) + ", " + esc(T("inviata solo l'impronta")) + ")";
    }
    h += '<table class="an-tab">' + riga("SHA-256", '<span class="notr">' + esc(im.sha256) + "</span>") +
      riga("MD5", '<span class="notr">' + esc(im.md5) + "</span>") +
      riga("Tipo reale", esc(TIPI[r.tipo_desc] ? T(r.tipo_desc) : r.tipo_desc) +
        (r.segni.some(s => s.k === "f.est_diversa") ? ' <span class="an-no">' + esc(T("(l'estensione NON corrisponde)")) + "</span>"
          : r.estensione ? " " + esc(T("(l'estensione corrisponde)")) : "")) +
      (r.compilato ? riga("Compilato il", esc(r.compilato) + (r.firmato === false ? " · " + esc(T("senza firma digitale")) : "")) : "") +
      riga("Già noto?", noto) + "</table>";
    const altri = r.segni.filter(s => s.w && !["f.est_diversa"].includes(s.k));
    if (altri.length) h += '<div class="an-tags">' + etichette(altri) + "</div>";
    if (r.macro_cose && r.macro_cose.length) {
      h += "<h3>" + esc(T("Cosa fa la macro")) + '</h3><ul class="an-lista">' +
        r.macro_cose.map(s => '<li class="notr">' + esc(frase(s)) + "</li>").join("") + "</ul>";
      if (r.righe && r.righe.length) h += '<pre class="an-codice notr">' + esc(r.righe.join("\n")) + "</pre>";
    }
    if (r.decodificato && r.decodificato.length)
      h += "<h3>" + esc(T("Testo nascosto, decodificato")) + '</h3><pre class="an-codice notr">' + esc(r.decodificato.join("\n\n")) + "</pre>";
    if (r.contenuto && r.contenuto.length)
      h += "<h3>" + esc(T("Dentro l'archivio ({0})", r.contenuto.length)) + '</h3><pre class="an-codice notr">' + esc(r.contenuto.slice(0, 40).join("\n")) + "</pre>";
    const reg = (r.regole || []).concat((r.yara && r.yara.regole) || []);
    h += "<h3>" + esc(T("Regole che corrispondono")) + '</h3><div class="an-tags">' +
      (reg.length ? reg.map(x => '<span class="an-tag rosso notr">' + esc(x) + "</span>").join(" ") : '<span class="hint">' + esc(T("nessuna")) + "</span>") +
      (r.yara && r.yara.stato === "assenti" ? ' <span class="hint">' + esc(T("(per aggiungere le regole YARA pubbliche: installa yara dal menu e lancia una volta «yara --firme CARTELLA»)")) + "</span>" : "") +
      "</div>";
    const I = r.indicatori || {};
    const tutti = [].concat(I.ip || [], I.domain || [], I.url || [], I.file || []);
    h += "<h3>" + esc(T("Indicatori estratti ({0})", tutti.length)) + '</h3><div class="an-tags">' +
      (tutti.length ? tutti.slice(0, 40).map(x => '<span class="an-tag notr">' + esc(x) + "</span>").join(" ") : '<span class="hint">' + esc(T("nessuno")) + "</span>") + "</div>";
    const lst = [["fascicolo", "Nel fascicolo"], ["grafo", "Nel grafo"], ["cti", "Indicatori in CTI"]];
    if (daEmail) lst.push(["torna", "Torna all'email"]); else lst.push(["nuova", "Un altro file"]);
    h += azioni(lst) + '<p id="an-fatto" class="hint"></p>' + (daEmail ? "" : inviati(r)) +
      '<p class="an-privacy"><span class="notr">⚖</span> <span>' + esc(T("Il file non viene mai aperto né eseguito: lo si legge come dati. Per controllarlo online si invia solo l'impronta, mai il file.")) + "</span></p>";
    readerContent.innerHTML = h;
    readerContent.scrollTop = 0;
    collega(r);
  }

  ["an-email", "an-file"].forEach(id => {
    const b = $(id);
    if (b) b.addEventListener("click", () => inizio(id === "an-email" ? "email" : "file"));
  });
  window.HORUS_analisi = { email: () => inizio("email"), file: () => inizio("file") };
})();
