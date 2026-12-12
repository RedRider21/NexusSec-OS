// graph.js — Grafo relazionale del dossier per HORUS.
//
// Trasforma le voci del dossier (variabile globale `dossier` definita in app.js)
// in un grafo: i NODI sono le entità (la voce stessa più gli identificatori che
// contiene: IP, domini, email, username, ASN, luoghi); gli ARCHI sono i legami
// dedotti. Due voci che condividono lo stesso identificatore restano collegate
// automaticamente perché puntano allo stesso nodo-attributo — è così che si
// "tirano fuori le relazioni". In più: archi di vicinanza geografica e di
// finestra temporale fra le voci.
//
// Nessuna dipendenza esterna: layout force-directed (Fruchterman-Reingold) e
// rendering SVG scritti a mano. Dipende da: `dossier`, `esc`, `makeDraggable`
// (app.js), tutti nello stesso realm (script classici).
(function () {
  "use strict";
  const SVGNS = "http://www.w3.org/2000/svg";
  const W = 960, H = 640;                 // viewBox logico
  const KIND = {
    entry:    { color: "#00e5ff", label: "voce" },
    ip:       { color: "#ff5a8a", label: "IP" },
    domain:   { color: "#7ee0ff", label: "dominio" },
    email:    { color: "#ffd166", label: "email" },
    username: { color: "#b78cff", label: "username" },
    asn:      { color: "#7dffa8", label: "ASN" },
    place:    { color: "#ff9a5a", label: "luogo" },
    org:      { color: "#c3e88d", label: "organizzazione" },
    url:      { color: "#f78c6c", label: "URL" },
    port:     { color: "#ffcb6b", label: "porte" },
    net:      { color: "#89ddff", label: "rete" },
    person:   { color: "#ff6fb0", label: "persona" },
    phone:    { color: "#a3f7bf", label: "telefono" },
    wifi:     { color: "#00e5ff", label: "rete Wi-Fi" },
    cella:    { color: "#b77cff", label: "cella" },
  };
  // Colori che l'analista puo' dare a un nodo (A2)
  const TINTE = { sospetto: "#ff3b5c", attenzione: "#ffb000", pulito: "#2ec27e", neutro: "#8796a3" };

  // --- Livello d'INDAGINE (A2): cio' che l'analista aggiunge al grafo ---------
  // nodi a mano o da pivot, archi dei pivot, modifiche (nome/nota/colore),
  // nodi uniti (alias -> nodo principale) e nascosti. Si salva col fascicolo.
  function vuota() { return { nodi: {}, archi: [], modifiche: {}, uniti: {}, nascosti: [] }; }
  function inv() {
    let x = window.HORUS_indagine;
    if (!x || typeof x !== "object") x = window.HORUS_indagine = vuota();
    ["nodi", "modifiche", "uniti"].forEach(k => { if (!x[k] || typeof x[k] !== "object") x[k] = {}; });
    ["archi", "nascosti"].forEach(k => { if (!Array.isArray(x[k])) x[k] = []; });
    return x;
  }
  function radice(id) {
    const u = inv().uniti; let n = 0;
    while (u[id] && n++ < 20) id = u[id];
    return id;
  }

  let nodes = [], edges = [], adj = new Map(), selected = null;
  const el = () => document.getElementById("graphwin");
  const svg = () => document.getElementById("graph-svg");

  // --- Estrazione ------------------------------------------------------------
  const RE_EMAIL = /\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b/g;
  const RE_IP = /\b(?:\d{1,3}\.){3}\d{1,3}\b/g;
  const RE_ASN = /\bAS[\s]?(\d{2,6})\b/gi;
  const RE_DOMAIN = /\b(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}\b/gi;
  const BAD_TLD = /\.(html?|php|json|xml|css|js|png|jpe?g|gif|svg|txt|pdf|aspx?|csv|kismet|gz|plist|nmconnection|conf)$/i;

  function validIp(s) {
    return s.split(".").every(o => { const n = +o; return o.length && n >= 0 && n <= 255; });
  }
  function haversine(a, b) {
    const R = 6371, r = Math.PI / 180;
    const dLat = (b.lat - a.lat) * r, dLon = (b.lon - a.lon) * r;
    const s = Math.sin(dLat / 2) ** 2 +
      Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(s));
  }

  function nodeId(kind, val) { return kind + "|" + val; }

  let tieni = null;            // posizioni da mantenere dopo un pivot
  function build(opt) {
    const prima = new Map();
    if (opt && opt.tieni) nodes.forEach(n => prima.set(n.id, { x: n.x, y: n.y, fx: n.fx, fy: n.fy }));
    tieni = prima.size ? prima : null;
    const map = new Map();     // id -> node
    const emap = new Map();    // "a\tb" -> edge
    nodes = []; edges = []; selected = null;
    const ge = document.getElementById("graph-enrich"); if (ge) ge.hidden = true;
    function addNode(id, label, kind, extra) {
      let n = map.get(id);
      if (!n) { n = { id: id, label: label, kind: kind, deg: 0, extra: extra || {} }; map.set(id, n); nodes.push(n); }
      return n;
    }
    function addEdge(a, b, label, cls) {
      if (a === b) return;
      const k = a < b ? a + "\t" + b : b + "\t" + a;
      if (emap.has(k)) return;
      const e = { a: a, b: b, label: label || "", cls: cls || "shared" };
      emap.set(k, e); edges.push(e);
    }

    const items = (typeof dossier !== "undefined" && dossier) ? dossier : [];
    const geoEntries = [];
    items.forEach((it, i) => {
      if (it.type === "pivot") return;      // i pivot sono gia' archi del livello d'indagine
      const eid = "entry|" + i;
      const en = addNode(eid, it.title || (it.type + " #" + i), "entry",
        { type: it.type, via: it.via, time: it.time, target: it.target || "" });
      const text = [it.detail || "", it.target || "", (it.tags || []).join(" ")].join(" ");
      const seen = new Set();
      let budget = 22;
      const link = (kind, raw) => {
        const val = (raw || "").trim().toLowerCase();
        if (!val || seen.has(kind + val) || budget <= 0) return;
        seen.add(kind + val); budget--;
        const disp = kind === "asn" ? val.toUpperCase() : val;
        addNode(nodeId(kind, val), disp, kind);
        addEdge(eid, nodeId(kind, val), KIND[kind] ? KIND[kind].label : kind, "shared");
      };
      // target esplicito della voce
      if (it.target) {
        if (RE_EMAIL.test(it.target)) link("email", it.target);
        else if (RE_IP.test(it.target) && validIp(it.target)) link("ip", it.target);
        else if (it.type === "socmint") link("username", it.target);
        else if (/\./.test(it.target)) link("domain", it.target);
        RE_EMAIL.lastIndex = RE_IP.lastIndex = 0;
      }
      // estrazione dal testo
      (text.match(RE_EMAIL) || []).forEach(x => link("email", x));
      const emails = new Set((text.match(RE_EMAIL) || []).map(x => x.toLowerCase()));
      (text.match(RE_IP) || []).forEach(x => { if (validIp(x)) link("ip", x); });
      let m;
      RE_ASN.lastIndex = 0;
      while ((m = RE_ASN.exec(text))) link("asn", "AS" + m[1]);
      let dc = 0;
      (text.match(RE_DOMAIN) || []).forEach(x => {
        const d = x.toLowerCase();
        if (BAD_TLD.test(d)) return;
        if (/^\d+\.\d+\.\d+\.\d+$/.test(d)) return;
        // salta i domini che sono la parte destra di un'email già mappata
        let inEmail = false;
        emails.forEach(e => { if (e.endsWith("@" + d)) inEmail = true; });
        if (inEmail) return;
        if (dc++ >= 12) return;
        link("domain", d);
      });
      // luogo (coordinate)
      if (typeof it.lat === "number" && typeof it.lon === "number") {
        const key = it.lat.toFixed(3) + "," + it.lon.toFixed(3);
        addNode(nodeId("place", key), key, "place", { lat: it.lat, lon: it.lon });
        addEdge(eid, nodeId("place", key), "luogo", "shared");
        geoEntries.push({ id: eid, lat: it.lat, lon: it.lon });
      }
      en.extra.dt = it.iso || it.time || "";
    });

    // Archi di VICINANZA geografica fra voci (<= 60 km)
    for (let a = 0; a < geoEntries.length; a++)
      for (let b = a + 1; b < geoEntries.length; b++) {
        const d = haversine(geoEntries[a], geoEntries[b]);
        if (d <= 60) addEdge(geoEntries[a].id, geoEntries[b].id,
          "vicino " + d.toFixed(0) + " km", "geo");
      }

    // Archi TEMPORALI fra voci (<= 60 min)
    const timed = items.map((it, i) => ({ id: "entry|" + i, t: it.type === "pivot" ? NaN : Date.parse(it.iso || "") }))
      .filter(x => !isNaN(x.t));
    for (let a = 0; a < timed.length; a++)
      for (let b = a + 1; b < timed.length; b++)
        if (Math.abs(timed[a].t - timed[b].t) <= 3600000)
          addEdge(timed[a].id, timed[b].id, "stessa finestra", "time");

    // Livello d'indagine: nodi aggiunti, archi dei pivot, unioni, nascosti, modifiche
    const I = inv();
    Object.keys(I.nodi).forEach(id => {
      const x = I.nodi[id];
      addNode(id, x.label || id.slice(id.indexOf("|") + 1), x.kind || "person", Object.assign({ manual: !!x.manual }, x.extra || {}));
    });
    I.archi.forEach(e => {
      if (map.has(e.a) && map.has(e.b)) addEdge(e.a, e.b, e.label || "", "pivot");
      const k = e.a < e.b ? e.a + "\t" + e.b : e.b + "\t" + e.a;
      const ed = emap.get(k);
      if (ed) { ed.cls = "pivot"; ed.label = e.label || ed.label; ed.from = e.a; }
    });
    // unioni: gli alias spariscono, i loro archi passano al nodo principale
    const alias = {};
    nodes.forEach(n => { const r = radice(n.id); if (r !== n.id && map.has(r)) alias[n.id] = r; });
    const nasc = new Set(I.nascosti);
    if (Object.keys(alias).length || nasc.size) {
      Object.keys(alias).forEach(a => {
        const r = map.get(alias[a]);
        (r.extra.uniti = r.extra.uniti || []).push({ id: a, label: map.get(a).label });
      });
      nodes = nodes.filter(n => !alias[n.id] && !nasc.has(n.id));
      const keep = new Set(nodes.map(n => n.id));
      const seen2 = new Set();
      edges = edges.map(e => Object.assign({}, e, { a: alias[e.a] || e.a, b: alias[e.b] || e.b,
        from: e.from ? (alias[e.from] || e.from) : undefined }))
        .filter(e => {
          if (e.a === e.b || !keep.has(e.a) || !keep.has(e.b)) return false;
          const k = e.a < e.b ? e.a + "\t" + e.b : e.b + "\t" + e.a;
          if (seen2.has(k)) return false; seen2.add(k); return true;
        });
      map.clear(); nodes.forEach(n => map.set(n.id, n));
    }
    nodes.forEach(n => {
      const m = I.modifiche[n.id];
      if (m) { if (m.label) n.label = m.label; n.note = m.note || ""; n.tinta = m.tinta || ""; }
      n.deg = 0;
    });

    // gradi + adiacenze
    adj = new Map();
    nodes.forEach(n => adj.set(n.id, new Set()));
    edges = edges.filter(e => adj.has(e.a) && adj.has(e.b));     // mai archi verso nodi assenti
    edges.forEach(e => { adj.get(e.a).add(e.b); adj.get(e.b).add(e.a); byDeg(e.a); byDeg(e.b); });
    function byDeg(id) { const n = map.get(id); if (n) n.deg++; }

    layout();
    render();
    const cnt = document.getElementById("graph-count");
    if (cnt) cnt.textContent = nodes.length + " nodi · " + edges.length + " legami";
    const note = document.getElementById("graph-note");
    if (note) note.textContent = nodes.length
      ? "Trascina i nodi. Clic su un nodo per isolarne le connessioni."
      : "Dossier vuoto: aggiungi voci (GEOINT, recon, SOCMINT, correlazioni) e riapri.";
  }

  // --- Layout force-directed (Fruchterman-Reingold) --------------------------
  function layout() {
    const n = nodes.length;
    if (!n) return;
    const area = W * H, k = Math.sqrt(area / n) * 0.8;
    if (tieni) {
      // dopo un pivot: i nodi gia' presenti restano dove sono, i nuovi si
      // dispongono attorno al nodo da cui sono nati
      const nuovi = [];
      nodes.forEach(nd => {
        const p = tieni.get(nd.id);
        if (p) { nd.x = p.x; nd.y = p.y; nd.fx = p.fx; nd.fy = p.fy; nd._fermo = true; }
        else nuovi.push(nd);
      });
      nuovi.forEach((nd, i) => {
        const e = edges.find(x => (x.a === nd.id && tieni.has(x.b)) || (x.b === nd.id && tieni.has(x.a)));
        const par = e ? tieni.get(e.a === nd.id ? e.b : e.a) : { x: W / 2, y: H / 2 };
        // anello attorno a un punto spostato verso il centro (se il nodo di
        // partenza e' sul bordo, i figli non finiscono fuori dal riquadro)
        const cx = par.x + (W / 2 - par.x) * 0.35, cy = par.y + (H / 2 - par.y) * 0.35;
        const a = (i / Math.max(1, Math.min(nuovi.length, 12))) * Math.PI * 2 + Math.floor(i / 12) * 0.26;
        const r = 95 + 40 * Math.floor(i / 12);
        nd.x = Math.max(30, Math.min(W - 120, cx + Math.cos(a) * r));
        nd.y = Math.max(20, Math.min(H - 20, cy + Math.sin(a) * r));
      });
      nodes.forEach(nd => { delete nd._fermo; });
      tieni = null;
      return;
    }
    // init su cerchio
    nodes.forEach((nd, i) => {
      if (nd.fx == null) {
        const a = (i / n) * Math.PI * 2;
        nd.x = W / 2 + Math.cos(a) * W / 4 + (Math.random() - 0.5) * 20;
        nd.y = H / 2 + Math.sin(a) * H / 4 + (Math.random() - 0.5) * 20;
      }
    });
    const idx = new Map(nodes.map((nd, i) => [nd.id, i]));
    let temp = W / 8;
    const ITER = n > 120 ? 160 : 300;
    for (let it = 0; it < ITER; it++) {
      const dx = new Float64Array(n), dy = new Float64Array(n);
      // repulsione
      for (let i = 0; i < n; i++)
        for (let j = i + 1; j < n; j++) {
          let vx = nodes[i].x - nodes[j].x, vy = nodes[i].y - nodes[j].y;
          let d = Math.hypot(vx, vy) || 0.01;
          const f = (k * k) / d;
          vx = vx / d * f; vy = vy / d * f;
          dx[i] += vx; dy[i] += vy; dx[j] -= vx; dy[j] -= vy;
        }
      // attrazione lungo gli archi
      edges.forEach(e => {
        const i = idx.get(e.a), j = idx.get(e.b);
        if (i == null || j == null) return;
        let vx = nodes[i].x - nodes[j].x, vy = nodes[i].y - nodes[j].y;
        let d = Math.hypot(vx, vy) || 0.01;
        const f = (d * d) / k;
        vx = vx / d * f; vy = vy / d * f;
        dx[i] -= vx; dy[i] -= vy; dx[j] += vx; dy[j] += vy;
      });
      // spostamento limitato dalla temperatura + gravità
      for (let i = 0; i < n; i++) {
        if (nodes[i].fx != null) { nodes[i].x = nodes[i].fx; nodes[i].y = nodes[i].fy; continue; }
        let d = Math.hypot(dx[i], dy[i]) || 0.01;
        nodes[i].x += dx[i] / d * Math.min(d, temp);
        nodes[i].y += dy[i] / d * Math.min(d, temp);
        nodes[i].x += (W / 2 - nodes[i].x) * 0.01;
        nodes[i].y += (H / 2 - nodes[i].y) * 0.01;
      }
      temp *= 0.97;
    }
    // normalizza per riempire il viewBox con margine
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    nodes.forEach(nd => { minX = Math.min(minX, nd.x); minY = Math.min(minY, nd.y); maxX = Math.max(maxX, nd.x); maxY = Math.max(maxY, nd.y); });
    const pad = 46, sx = (W - 2 * pad) / (maxX - minX || 1), sy = (H - 2 * pad) / (maxY - minY || 1);
    const s = Math.min(sx, sy);
    nodes.forEach(nd => { nd.x = pad + (nd.x - minX) * s; nd.y = pad + (nd.y - minY) * s; });
  }

  // --- Render ----------------------------------------------------------------
  function radius(nd) { return nd.kind === "entry" ? 9 + Math.min(nd.deg, 8) : 5 + Math.min(nd.deg, 6); }

  function render() {
    const s = svg();
    if (!s) return;
    s.setAttribute("viewBox", "0 0 " + W + " " + H);
    while (s.firstChild) s.removeChild(s.firstChild);
    const gE = document.createElementNS(SVGNS, "g");
    const gN = document.createElementNS(SVGNS, "g");
    s.appendChild(gE); s.appendChild(gN);
    const pos = new Map(nodes.map(nd => [nd.id, nd]));

    edges.forEach(e => {
      const a = pos.get(e.a), b = pos.get(e.b);
      if (!a || !b) return;
      const ln = document.createElementNS(SVGNS, "line");
      ln.setAttribute("x1", a.x); ln.setAttribute("y1", a.y);
      ln.setAttribute("x2", b.x); ln.setAttribute("y2", b.y);
      ln.setAttribute("class", "gedge gedge-" + e.cls);
      ln.dataset.a = e.a; ln.dataset.b = e.b;
      const t = document.createElementNS(SVGNS, "title");
      t.textContent = e.label; ln.appendChild(t);
      gE.appendChild(ln);
      if (e.cls === "pivot" && e.label) {
        const tx = document.createElementNS(SVGNS, "text");
        tx.setAttribute("class", "gelab");
        tx.setAttribute("x", (a.x + b.x) / 2); tx.setAttribute("y", (a.y + b.y) / 2 - 3);
        tx.dataset.a = e.a; tx.dataset.b = e.b;
        tx.textContent = e.label.length > 18 ? e.label.slice(0, 17) + "…" : e.label;
        gE.appendChild(tx);
      }
    });

    nodes.forEach(nd => {
      const g = document.createElementNS(SVGNS, "g");
      g.setAttribute("class", "gnode gnode-" + nd.kind);
      g.setAttribute("transform", "translate(" + nd.x + "," + nd.y + ")");
      g.dataset.id = nd.id;
      const c = document.createElementNS(SVGNS, "circle");
      c.setAttribute("r", radius(nd));
      c.setAttribute("fill", (KIND[nd.kind] || KIND.entry).color);
      if (nd.tinta && TINTE[nd.tinta]) { c.setAttribute("stroke", TINTE[nd.tinta]); c.setAttribute("stroke-width", "4"); }
      if (nd.extra && nd.extra.manual) c.setAttribute("stroke-dasharray", "3 2");
      g.appendChild(c);
      const label = nd.kind === "entry" ? nd.label : nd.label;
      const tx = document.createElementNS(SVGNS, "text");
      tx.setAttribute("x", radius(nd) + 3); tx.setAttribute("y", 4);
      tx.textContent = label.length > 34 ? label.slice(0, 33) + "…" : label;
      g.appendChild(tx);
      const ti = document.createElementNS(SVGNS, "title");
      ti.textContent = (KIND[nd.kind] || {}).label + ": " + nd.label +
        (nd.extra && nd.extra.via ? "  ·  " + nd.extra.via : "");
      g.appendChild(ti);
      gN.appendChild(g);
      attachNodeEvents(g, nd);
    });
    exposeSVG();
  }

  // --- Interazione: drag + selezione ----------------------------------------
  function attachNodeEvents(g, nd) {
    let moved = false, drag = false, sx0, sy0, nx0, ny0;
    g.addEventListener("pointerdown", ev => {
      ev.stopPropagation();
      drag = true; moved = false;
      const p = svgPoint(ev); sx0 = p.x; sy0 = p.y; nx0 = nd.x; ny0 = nd.y;
      try { g.setPointerCapture(ev.pointerId); } catch (e) {}
    });
    g.addEventListener("pointermove", ev => {
      if (!drag) return;
      const p = svgPoint(ev);
      nd.x = nx0 + (p.x - sx0); nd.y = ny0 + (p.y - sy0);
      if (Math.abs(p.x - sx0) + Math.abs(p.y - sy0) > 3) moved = true;
      nd.fx = nd.x; nd.fy = nd.y;           // fissa il nodo dopo il trascinamento
      g.setAttribute("transform", "translate(" + nd.x + "," + nd.y + ")");
      updateEdges(nd.id);
    });
    g.addEventListener("pointerup", ev => {
      drag = false;
      try { g.releasePointerCapture(ev.pointerId); } catch (e) {}
      if (!moved) {
        if (unendo && unendo !== nd.id) {          // "Unisci con..." in corso
          inv().uniti[unendo] = nd.id; unendo = null; build({ tieni: true });
          selectNode(nd.id); pannello(nodes.find(n => n.id === nd.id) || nd); return;
        }
        const willSelect = nd.id !== selected;
        selectNode(willSelect ? nd.id : null);
        if (willSelect) pannello(nd); else hideEnrich();
      }
      exposeSVG();
    });
  }
  function svgPoint(ev) {
    const s = svg(), r = s.getBoundingClientRect();
    return { x: (ev.clientX - r.left) / r.width * W, y: (ev.clientY - r.top) / r.height * H };
  }
  function updateEdges(id) {
    const s = svg(); if (!s) return;
    const nd = nodes.find(n => n.id === id);
    s.querySelectorAll(".gedge").forEach(ln => {
      if (ln.dataset.a === id) { ln.setAttribute("x1", nd.x); ln.setAttribute("y1", nd.y); }
      if (ln.dataset.b === id) { ln.setAttribute("x2", nd.x); ln.setAttribute("y2", nd.y); }
    });
    s.querySelectorAll(".gelab").forEach(tx => {
      if (tx.dataset.a !== id && tx.dataset.b !== id) return;
      const a = nodes.find(n => n.id === tx.dataset.a), b = nodes.find(n => n.id === tx.dataset.b);
      if (a && b) { tx.setAttribute("x", (a.x + b.x) / 2); tx.setAttribute("y", (a.y + b.y) / 2 - 3); }
    });
  }
  function selectNode(id) {
    selected = id;
    const s = svg(); if (!s) return;
    if (!id) {
      s.querySelectorAll(".gnode,.gedge").forEach(x => x.classList.remove("dim", "hot"));
      return;
    }
    const near = adj.get(id) || new Set();
    s.querySelectorAll(".gnode").forEach(g => {
      const on = g.dataset.id === id || near.has(g.dataset.id);
      g.classList.toggle("dim", !on); g.classList.toggle("hot", g.dataset.id === id);
    });
    s.querySelectorAll(".gedge").forEach(ln => {
      const on = ln.dataset.a === id || ln.dataset.b === id;
      ln.classList.toggle("dim", !on); ln.classList.toggle("hot", on);
    });
    exposeSVG();
  }

  // --- Arricchimento indicatori (IP / dominio) -------------------------------
  const _enrichCache = {};
  function hideEnrich() { const b = document.getElementById("graph-enrich"); if (b) b.hidden = true; }
  async function enrichNode(nd) {
    const box = document.getElementById("graph-enrich");
    if (!box) return;
    if (nd.kind !== "ip" && nd.kind !== "domain") { box.hidden = true; return; }
    const value = nd.id.slice(nd.id.indexOf("|") + 1);
    box.hidden = false;
    box.innerHTML = '<div class="ge-head">' + (nd.kind === "ip" ? "IP " : "Dominio ") +
      esc(value) + '<button class="ge-x" title="Chiudi">&times;</button></div>' +
      '<div class="ge-body">Arricchimento in corso&hellip;</div>';
    box.querySelector(".ge-x").addEventListener("click", () => { box.hidden = true; });
    let d = _enrichCache[nd.kind + "|" + value];
    if (!d) {
      try {
        d = await (await fetch("api/enrich?type=" + nd.kind + "&value=" +
          encodeURIComponent(value))).json();
        _enrichCache[nd.kind + "|" + value] = d;
      } catch (e) { box.querySelector(".ge-body").textContent = "Arricchimento non riuscito."; return; }
    }
    box.querySelector(".ge-body").innerHTML = enrichHTML(d);
  }
  function row(k, v) {
    if (v == null || v === "" || (Array.isArray(v) && !v.length)) return "";
    if (Array.isArray(v)) v = v.join(", ");
    return '<tr><td>' + esc(k) + '</td><td>' + esc(String(v)) + '</td></tr>';
  }
  function enrichHTML(d) {
    if (!d || d.error) return "Nessun dato" + (d && d.error ? " (" + esc(d.error) + ")" : "") + ".";
    let r = "";
    if (d.kind === "ip") {
      const g = d.geo || {}, rd = d.rdap || {};
      r += row("Organizzazione", d.org);
      r += row("ASN", d.asn);
      r += row("Reverse DNS", d.reverse_dns);
      r += row("Luogo", [g.city, g.region, g.country].filter(Boolean).join(", "));
      r += row("Rete", rd.range || rd.net_name);
      if (g.lat != null && g.lon != null) {
        const osm = "https://www.openstreetmap.org/?mlat=" + g.lat + "&mlon=" + g.lon +
          "#map=8/" + g.lat + "/" + g.lon;
        r += '<tr><td>Coordinate</td><td>' + g.lat + ", " + g.lon +
          ' · <a href="' + esc(osm) + '" target="_blank" rel="noopener">mappa &#8599;</a></td></tr>';
      }
    } else {
      const rd = d.rdap || {}, pi = d.primary_ip || {}, g = pi.geo || {};
      r += row("Indirizzi IP", d.ips);
      r += row("Registrar", rd.registrar);
      r += row("Creato", rd.registration);
      r += row("Scadenza", rd.expiration);
      r += row("Nameserver", rd.nameservers);
      r += row("IP primario", d.ips && d.ips[0]);
      r += row("Org IP / ASN", [pi.org, pi.asn].filter(Boolean).join(" · "));
      r += row("Luogo IP", [g.city, g.country].filter(Boolean).join(", "));
    }
    return r ? '<table class="ge-tbl">' + r + "</table>" : "Nessun dato disponibile.";
  }

  // --- Pannello del nodo (A2): pivot, nota, colore, unisci/separa ----------
  let unendo = null;                       // id del nodo da unire al prossimo clic
  const T = (s) => (window._t ? window._t(s) : s);
  const PIVOTABILI = { ip: 1, domain: 1, email: 1, username: 1, url: 1, asn: 1 };
  function valoreDi(nd) { return nd.id.slice(nd.id.indexOf("|") + 1); }
  function salvaMod(id, campo, v) {
    const m = inv().modifiche[id] = inv().modifiche[id] || {};
    if (v) m[campo] = v; else delete m[campo];
  }
  async function pannello(nd) {
    const box = document.getElementById("graph-enrich");
    if (!box) return;
    box.hidden = false;
    const k = (KIND[nd.kind] || KIND.entry);
    const val = valoreDi(nd);
    let h = '<div class="ge-head"><span><i class="ge-dot" style="background:' + k.color + '"></i>' +
      esc(T(k.label)) + '</span><button class="ge-x" title="' + esc(T("Chiudi")) + '">&times;</button></div>' +
      '<div class="ge-body"><div class="ge-name">' + esc(nd.label) + "</div>";
    if (nd.extra && nd.extra.uniti && nd.extra.uniti.length)
      h += '<div class="ge-sub">' + esc(T("Uniti qui")) + ": " + nd.extra.uniti.map(u =>
        esc(u.label) + ' <button class="mini-btn ge-separa" data-id="' + esc(u.id) + '">' + esc(T("separa")) + "</button>").join(" ") + "</div>";
    h += '<div class="ge-info"></div>';
    if (PIVOTABILI[nd.kind]) h += '<div class="ge-sec">' + esc(T("Pivot: prossima ricerca")) + '</div><div class="ge-piv">' + esc(T("carico…")) + "</div>";
    h += '<div class="ge-sec">' + esc(T("Nota dell'analista")) + '</div><textarea class="ge-nota" rows="2">' + esc(nd.note || "") + "</textarea>" +
      '<div class="ge-sec">' + esc(T("Colore")) + '</div><div class="ge-tinte">' +
      Object.keys(TINTE).map(t => '<button class="ge-tinta' + (nd.tinta === t ? " on" : "") + '" data-t="' + t + '" style="--c:' + TINTE[t] + '">' + esc(T(t)) + "</button>").join("") +
      "</div>" +
      '<div class="ge-act">' +
      '<button class="mini-btn ge-ren">' + esc(T("Rinomina")) + "</button>" +
      '<button class="mini-btn ge-uni">' + esc(T("Unisci con…")) + "</button>" +
      '<button class="mini-btn ge-add">' + esc(T("+ Nodo collegato")) + "</button>" +
      '<button class="mini-btn ge-hide">' + esc(T("Togli dal grafo")) + "</button></div>" +
      '<div class="ge-form" hidden></div></div>';
    box.innerHTML = h;
    box.querySelector(".ge-x").addEventListener("click", () => { box.hidden = true; unendo = null; });
    box.querySelector(".ge-nota").addEventListener("change", ev => { salvaMod(nd.id, "note", ev.target.value.trim()); nd.note = ev.target.value.trim(); });
    box.querySelectorAll(".ge-tinta").forEach(b => b.addEventListener("click", () => {
      const nuovo = nd.tinta === b.dataset.t ? "" : b.dataset.t;
      salvaMod(nd.id, "tinta", nuovo); nd.tinta = nuovo; render(); selectNode(nd.id); pannello(nd);
    }));
    box.querySelectorAll(".ge-separa").forEach(b => b.addEventListener("click", () => {
      delete inv().uniti[b.dataset.id]; build({ tieni: true }); hideEnrich();
    }));
    box.querySelector(".ge-ren").addEventListener("click", () => forma(box, nd, "rinomina"));
    box.querySelector(".ge-add").addEventListener("click", () => forma(box, nd, "nuovo"));
    box.querySelector(".ge-uni").addEventListener("click", (ev) => {
      unendo = nd.id;
      ev.target.textContent = T("ora tocca il nodo da unire");
    });
    box.querySelector(".ge-hide").addEventListener("click", () => {
      inv().nascosti.push(nd.id); build({ tieni: true }); hideEnrich();
    });
    // dettagli rapidi per IP e domini (come prima)
    if (nd.kind === "ip" || nd.kind === "domain") {
      const inf = box.querySelector(".ge-info");
      let d = _enrichCache[nd.kind + "|" + val];
      if (!d) {
        inf.textContent = T("Arricchimento in corso…");
        try { d = await (await fetch("api/enrich?type=" + nd.kind + "&value=" + encodeURIComponent(val))).json(); _enrichCache[nd.kind + "|" + val] = d; }
        catch (e) { d = null; }
      }
      inf.innerHTML = d ? enrichHTML(d) : "";
    }
    if (PIVOTABILI[nd.kind]) {
      const pv = box.querySelector(".ge-piv");
      let m = [];
      try { m = (await (await fetch("api/pivot/menu?kind=" + nd.kind)).json()).menu || []; } catch (e) { m = []; }
      pv.innerHTML = m.length ? m.map(x => '<button class="ge-pv" data-p="' + esc(x.id) + '" title="' + esc(T(x.desc || "")) + '">' +
        esc(T(x.label)) + (x.fonte && x.fonte !== "gratuita" ? ' <span class="ge-fonte ' + esc(x.fonte) + '">' + esc(T(x.fonte === "pagamento" ? "💳 a pagamento" : "chiave")) + "</span>" : "") +
        "</button>").join("") : esc(T("Nessuna ricerca disponibile."));
      pv.querySelectorAll(".ge-pv").forEach(b => b.addEventListener("click", () => eseguiPivot(nd, b.dataset.p, b)));
    }
  }
  function forma(box, nd, modo) {
    const f = box.querySelector(".ge-form");
    f.hidden = false;
    if (modo === "rinomina") {
      f.innerHTML = '<div class="pv-form"><input class="gf-nome" type="text" value="' + esc(nd.label) + '"></div>' +
        '<button class="mini-btn gf-ok">' + esc(T("Salva")) + "</button>";
      f.querySelector(".gf-ok").addEventListener("click", () => {
        salvaMod(nd.id, "label", f.querySelector(".gf-nome").value.trim()); build({ tieni: true });
        const n2 = nodes.find(n => n.id === nd.id); if (n2) { selectNode(n2.id); pannello(n2); }
      });
    } else {
      f.innerHTML = nuovoForm() + '<button class="mini-btn gf-ok">' + esc(T("Aggiungi")) + "</button>";
      f.querySelector(".gf-ok").addEventListener("click", () => {
        const r = leggiForm(f); if (!r) return;
        aggiungiNodo(r.kind, r.value, r.label, nd.id, r.rel);
      });
    }
  }
  function nuovoForm() {
    return '<div class="pv-form"><select class="gf-kind">' +
      ["person", "org", "domain", "ip", "email", "username", "url", "phone", "place"].map(k =>
        '<option value="' + k + '">' + esc(T(KIND[k].label)) + "</option>").join("") + "</select>" +
      '<input class="gf-val" type="text" placeholder="' + esc(T("valore (es. Mario Rossi, acme.com)")) + '">' +
      '<input class="gf-rel" type="text" placeholder="' + esc(T("legame (es. dipendente di)")) + '"></div>';
  }
  function leggiForm(f) {
    const kind = f.querySelector(".gf-kind").value;
    const value = f.querySelector(".gf-val").value.trim();
    if (!value) return null;
    return { kind: kind, value: value, label: value, rel: f.querySelector(".gf-rel") ? f.querySelector(".gf-rel").value.trim() : "" };
  }
  function aggiungiNodo(kind, value, label, da, rel) {
    const id = nodeId(kind, value.toLowerCase());
    const I = inv();
    if (!I.nodi[id]) I.nodi[id] = { kind: kind, label: label, manual: true };
    if (da) I.archi.push({ a: da, b: id, label: rel || T("collegato a mano") });
    I.nascosti = I.nascosti.filter(x => x !== id);
    if (!el() || el().hidden) open(); else build({ tieni: true });
    selectNode(id); const n2 = nodes.find(n => n.id === id); if (n2) pannello(n2);
  }
  function nuovoNodo() {
    const box = document.getElementById("graph-enrich");
    if (!box) return;
    box.hidden = false;
    box.innerHTML = '<div class="ge-head"><span>' + esc(T("Nuovo nodo")) + '</span><button class="ge-x">&times;</button></div>' +
      '<div class="ge-body"><p class="ge-sub">' + esc(T("Aggiungi a mano una persona, un'organizzazione o un indicatore che hai trovato. Se un nodo è selezionato, il nuovo nodo gli viene collegato.")) + "</p>" +
      nuovoForm() + '<button class="mini-btn gf-ok">' + esc(T("Aggiungi")) + "</button></div>";
    box.querySelector(".ge-x").addEventListener("click", () => { box.hidden = true; });
    box.querySelector(".gf-ok").addEventListener("click", () => {
      const r = leggiForm(box); if (!r) return;
      aggiungiNodo(r.kind, r.value, r.label, selected, r.rel);
    });
  }
  // Integra il risultato di un pivot nel livello d'indagine (usato anche
  // dalla Ricognizione profonda, A4). Ritorna il numero di nodi nuovi.
  function integra(daId, daKind, daLabel, r, piv) {
    const I = inv();
    if (!I.nodi[daId] && !nodes.some(n => n.id === daId)) I.nodi[daId] = { kind: daKind, label: daLabel };
    let n = 0;
    (r.nodi || []).forEach((x, i) => {
      const id = nodeId(x.kind, String(x.value).toLowerCase());
      if (!I.nodi[id]) { I.nodi[id] = { kind: x.kind, label: x.label, extra: x.extra || {} }; n++; }
      const lab = (r.archi && r.archi[i] && r.archi[i].label) || piv;
      if (!I.archi.some(e => e.a === daId && e.b === id)) I.archi.push({ a: daId, b: id, label: lab });
    });
    return n;
  }
  window.HORUS_grafoIntegra = function (kind, value, r, piv) {
    const id = nodeId(kind, String(value).toLowerCase());
    const n = integra(id, kind, value, r, piv);
    const w = el();
    if (!w || w.hidden) open(); else build({ tieni: true });
    return n;
  };

  async function eseguiPivot(nd, piv, btn) {
    const val = valoreDi(nd);
    const old = btn.innerHTML;
    btn.disabled = true; btn.innerHTML = "&#8987; " + esc(T("ricerca in corso…"));
    let r;
    try {
      r = await (await fetch("api/pivot", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: nd.kind, value: val, pivot: piv }) })).json();
    } catch (e) { r = { error: String(e) }; }
    btn.disabled = false; btn.innerHTML = old;
    if (r.error) { btn.insertAdjacentHTML("afterend", '<div class="ge-err">' + esc(T(r.error)) + "</div>"); return; }
    integra(nd.id, nd.kind, nd.label, r, piv);
    // il pivot resta anche nel fascicolo, con le sue prove (A1)
    if (typeof addDossier === "function")
      addDossier("pivot", T("Pivot") + " " + btn.textContent.trim() + ": " + val, r.testo || "",
        { target: val, tags: ["pivot", piv], prove: r._prove || [] });
    build({ tieni: true });
    selectNode(nd.id);
    const n2 = nodes.find(n => n.id === nd.id); if (n2) pannello(n2);
    const note = document.getElementById("graph-note");
    if (note) note.textContent = (r.nodi || []).length + " " + T("nuovi nodi dal pivot") + ". " + T("Il pivot è anche nel fascicolo, con le sue prove.");
  }

  // --- SVG per l'export e per il report --------------------------------------
  function styledSVG() {
    const s = svg(); if (!s) return "";
    const css =
      ".gedge{stroke:#2b4b60;stroke-width:1}" +
      ".gedge-geo{stroke:#ff9a5a;stroke-dasharray:4 3}" +
      ".gedge-time{stroke:#7dffa8;stroke-dasharray:2 4}" +
      ".gedge-pivot{stroke:#00e5ff;stroke-width:1.4}.gelab{font:9px sans-serif;fill:#5a8a9a;text-anchor:middle}" +
      ".gedge.hot{stroke:#00e5ff;stroke-width:2}.gedge.dim{opacity:.12}" +
      ".gnode text{font:11px sans-serif;fill:#c8f5ff}" +
      ".gnode circle{stroke:#050a14;stroke-width:1.5}" +
      ".gnode.dim{opacity:.18}.gnode.hot circle{stroke:#fff;stroke-width:2}";
    const clone = s.cloneNode(true);
    clone.setAttribute("xmlns", SVGNS);
    clone.setAttribute("width", W); clone.setAttribute("height", H);
    const st = document.createElementNS(SVGNS, "style");
    st.textContent = css;
    const bg = document.createElementNS(SVGNS, "rect");
    bg.setAttribute("width", W); bg.setAttribute("height", H); bg.setAttribute("fill", "#050a14");
    clone.insertBefore(st, clone.firstChild);
    clone.insertBefore(bg, clone.firstChild.nextSibling);
    return clone.outerHTML;
  }
  function exposeSVG() { try { window.HORUS_graphSVG = nodes.length ? styledSVG() : ""; } catch (e) {} }

  // --- Legenda ---------------------------------------------------------------
  function renderLegend() {
    const box = document.getElementById("graph-legend");
    if (!box) return;
    box.innerHTML = Object.keys(KIND).map(k =>
      '<span class="glg"><i style="background:' + KIND[k].color + '"></i>' + esc(KIND[k].label) + "</span>").join("") +
      '<span class="glg"><i class="ln geo"></i>vicinanza</span>' +
      '<span class="glg"><i class="ln time"></i>tempo</span>' +
      '<span class="glg"><i class="ln pivot"></i>pivot</span>';
  }

  // --- Wiring ----------------------------------------------------------------
  function open() {
    const w = el(); if (!w) return;
    w.hidden = false;
    renderLegend();
    build();
  }
  function close() { const w = el(); if (w) w.hidden = true; }

  function exportSVG() {
    const data = styledSVG();
    if (!data) return;
    const blob = new Blob([data], { type: "image/svg+xml" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "horus-grafo-" + Date.now() + ".svg";
    document.body.appendChild(a); a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }

  document.addEventListener("DOMContentLoaded", function () { /* no-op */ });
  const bind = (id, ev, fn) => { const e = document.getElementById(id); if (e) e.addEventListener(ev, fn); };
  bind("corr-graph-btn", "click", open);
  bind("graph-close", "click", close);
  bind("graph-refresh", "click", () => build());
  bind("graph-add", "click", () => nuovoNodo());
  bind("graph-export", "click", exportSVG);
  bind("graph-expand", "click", () => { const w = el(); if (w) w.classList.toggle("expanded"); render(); });
  if (typeof makeDraggable === "function") makeDraggable("graphwin", "graph-head");

  // esposto per eventuali altri moduli
  window.HORUS_openGraph = open;
  window.HORUS_graphRebuild = () => { const w = el(); if (w && !w.hidden) build(); };
})();
