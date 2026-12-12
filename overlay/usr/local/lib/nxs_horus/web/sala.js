/* SPDX-License-Identifier: AGPL-3.0-or-later
   Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.

   HORUS - SALA OPERATIVA (2026-12).
   Tappa 1: finestra "Sala operativa" (schermi trovati da soli, una parete per
            schermo, disposizioni con un nome, riapertura all'avvio) e
            modalita' PARETE (?parete=<id>) composta da riquadri.
   Tappa 2: pareti collegate (selezione condivisa), coda dell'analista,
            sorveglianze con allarmi.
   Tappa 3: rete locale (condividi / unisciti con un codice), solo guardare.
   A6 (2026-12): chi entra aspetta l'approvazione con un RUOLO (osservatore,
            analista, responsabile) e c'e' il FASCICOLO DI SQUADRA: ogni voce
            col suo autore, le voci tolte restano barrate (chi, quando, perche').
   Server: /api/sala/* (sala.py, lan.py). */
"use strict";
(function () {
  const $ = id => document.getElementById(id);
  const QS = new URLSearchParams(location.search);
  const PARETE = QS.get("parete") || "";
  const WIN = Math.random().toString(36).slice(2, 10);     // questa finestra
  const LINK_KEY = "horus-sala-link:" + (PARETE || "main");
  let CFG = null, STATE = { seq: 0, alarms: [], queue: [], watches: [], lan: {}, sel: null, readonly: false };
  const listeners = [];

  const TILE = {
    map: { icon: "🗺", name: "Mappa" }, alarms: { icon: "🔔", name: "Allarmi" },
    cyber: { icon: "🛡", name: "Situazione cyber" }, actor: { icon: "🎯", name: "Gruppo in primo piano" },
    news: { icon: "📰", name: "Notizie" }, clocks: { icon: "🕒", name: "Orologi del mondo" },
    queue: { icon: "➜", name: "Coda dell'analista" }, case: { icon: "📁", name: "Fascicolo aperto" },
    quakes: { icon: "🌋", name: "Terremoti recenti" }, ransom: { icon: "💀", name: "Vittime ransomware" },
    watches: { icon: "👁", name: "Sorveglianze" },
  };
  const VISTE = { completa: "Completa", cyber: "Cyber", disastri: "Disastri e clima", trasporti: "Spazio e trasporti",
    geopolitica: "Geopolitica", minacce: "Minacce" };

  async function j(url, body) {
    const r = await fetch(url, body === undefined ? undefined :
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    return r.json();
  }
  const post = (a, b) => j("api/sala/" + a, b || {});
  function toast(m) {
    let t = $("thr-toast");
    if (!t) { t = document.createElement("div"); t.id = "thr-toast"; document.body.appendChild(t); }
    t.textContent = m; t.classList.add("on");
    clearTimeout(t.__t); t.__t = setTimeout(() => t.classList.remove("on"), 2800);
  }
  function hhmm(ts) {
    const d = new Date(ts * 1000);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  function ro(r) {
    if (r && r.error === "readonly") { toast(_t("Questa postazione è unita a un'altra sala: può solo guardare.")); return true; }
    return false;
  }
  const linked = () => localStorage.getItem(LINK_KEY) !== "0";

  // ===================================================================
  // STATO CONDIVISO (long-poll): selezione, allarmi, coda, sorveglianze
  // ===================================================================
  let lastSelAt = 0, firstPoll = true;
  async function poll() {
    for (;;) {
      try {
        const s = await j("api/sala/state?since=" + STATE.seq + "&wait=20");
        // Al primo giro la selezione in corso NON si riapplica (riaprendo una
        // parete non deve ricomparire una scheda vecchia): solo quelle nuove.
        if (firstPoll) { firstPoll = false; if (s.sel) lastSelAt = s.sel.at; }
        const prevSel = STATE.sel;
        STATE = s;
        listeners.forEach(fn => { try { fn(s); } catch (e) { /* riquadro */ } });
        if (s.sel && s.sel.at !== lastSelAt && (!prevSel || prevSel.at !== s.sel.at)) {
          lastSelAt = s.sel.at;
          if (s.sel.from !== WIN) onRemoteSelect(s.sel);
        }
      } catch (e) {
        await new Promise(r => setTimeout(r, 3000));
      }
    }
  }
  // Selezione fatta qui -> la vedono le altre pareti collegate
  window.HORUS_share = function (sel) {
    if (!linked() || STATE.readonly) return;
    post("select", Object.assign({ from: WIN }, sel)).catch(() => {});
  };
  function onRemoteSelect(sel) {
    if (!PARETE || !linked()) return;            // la finestra principale non viene "comandata"
    if (sel.kind === "actor" && window.HORUS_actors) HORUS_actors.open(sel.id);
    if (typeof sel.lat === "number" && typeof map !== "undefined") map.flyTo([sel.lat, sel.lon], Math.max(map.getZoom(), 5));
    if (sel.name) newsQuery = sel.name, refreshNews();
  }

  // ===================================================================
  // CAMPANELLA ALLARMI (finestra normale) + pulsante Sala operativa
  // ===================================================================
  function chrome() {
    const bar = $("view-bar");
    if (!bar) return;
    const b = document.createElement("button");
    b.id = "sala-open"; b.innerHTML = "&#128421; " + "Sala operativa";
    b.title = "Una parete per ogni schermo, sorveglianze, rete locale";
    bar.appendChild(b);
    const bell = document.createElement("button");
    bell.id = "sala-bell"; bell.title = "Allarmi delle sorveglianze"; bell.hidden = true;
    bar.appendChild(bell);
    b.addEventListener("click", () => openModal("avvia"));
    bell.addEventListener("click", () => openModal("sorveglianze"));
    listeners.push(s => {
      const n = (s.alarms || []).filter(a => !a.seen).length;
      bell.hidden = !n;
      bell.innerHTML = "&#128276; " + n;
      bell.classList.toggle("alarm", n > 0);
    });
  }

  // ===================================================================
  // FINESTRA "SALA OPERATIVA"
  // ===================================================================
  let modalTab = "avvia", plan = [];
  function modalShell() {
    if ($("sala-modal")) return;
    const m = document.createElement("div");
    m.id = "sala-modal"; m.hidden = true;
    m.innerHTML =
      '<div class="sm-card"><div class="sm-head"><h2>&#128421; Sala operativa</h2>' +
      '<nav class="sm-tabs"><button data-t="avvia">Schermi e pareti</button><button data-t="sorveglianze">Sorveglianze e allarmi</button>' +
      '<button data-t="coda">Coda dell\'analista</button><button data-t="rete">Più postazioni</button><button data-t="squadra">Fascicolo di squadra</button></nav>' +
      '<button class="ac-btn" id="sm-close" title="Chiudi">&#10005;</button></div><div class="sm-body" id="sm-body"></div></div>';
    document.body.appendChild(m);
    $("sm-close").onclick = () => { m.hidden = true; };
    // Si chiude cliccando lo sfondo solo se la pressione e' INIZIATA sullo
    // sfondo: se la finestra si ridisegna a meta' clic (aggiornamento della
    // sala) il browser attribuisce il clic allo sfondo e la chiuderebbe.
    let downOnBg = false;
    m.addEventListener("mousedown", ev => { downOnBg = ev.target === m; });
    m.addEventListener("click", ev => { if (ev.target === m && downOnBg) m.hidden = true; downOnBg = false; });
    m.querySelectorAll(".sm-tabs button").forEach(b => b.onclick = () => { modalTab = b.dataset.t; renderModal(); });
    document.addEventListener("keydown", ev => { if (ev.key === "Escape" && !m.hidden) m.hidden = true; });
    listeners.push(() => { if (!m.hidden && modalTab !== "avvia") renderModal(true); });
  }
  async function openModal(tab) {
    modalShell();
    modalTab = tab || "avvia";
    CFG = await j("api/sala/config");
    plan = (CFG.proposal || []).map(x => Object.assign({}, x));
    $("sala-modal").hidden = false;
    renderModal();
  }
  window.HORUS_sala = { apri: (tab) => openModal(tab) };
  function renderModal(soft) {
    const body = $("sm-body");
    if (soft && body.contains(document.activeElement) && document.activeElement.tagName !== "BUTTON") return;
    document.querySelectorAll("#sala-modal .sm-tabs button").forEach(b => b.classList.toggle("on", b.dataset.t === modalTab));
    if (modalTab === "avvia") return renderAvvia(body);
    if (modalTab === "sorveglianze") return renderWatches(body, true);
    if (modalTab === "coda") return renderQueue(body);
    if (modalTab === "rete") return renderLan(body);
    if (modalTab === "squadra") return renderSquadra(body);
  }

  // ---- Schermi e pareti ----
  function renderAvvia(body) {
    let scr = CFG.screens && CFG.screens.length ? CFG.screens :
      [{ n: 0, x: 0, y: 0, w: screen.width, h: screen.height, name: "Schermo 1" }];
    // Schermi duplicati (stessa posizione): disegnati affiancati e segnalati
    const pos = {}; let dup = false;
    scr.forEach(s => { const k = s.x + "," + s.y; if (pos[k]) dup = true; pos[k] = 1; });
    if (dup) {
      let x = 0;
      scr = scr.slice().sort((a, b) => a.n - b.n).map(s => { const o = Object.assign({}, s, { x: x, y: 0 }); x += s.w + 60; return o; });
    }
    const minx = Math.min(...scr.map(s => s.x)), miny = Math.min(...scr.map(s => s.y));
    const maxx = Math.max(...scr.map(s => s.x + s.w)), maxy = Math.max(...scr.map(s => s.y + s.h));
    const k = Math.min(760 / (maxx - minx), 210 / (maxy - miny));
    const wall = id => CFG.walls[id] || { name: id, icon: "?" };
    let mons = "";
    scr.forEach((s, i) => {
      const it = plan.find(p => p.monitor === s.n);
      const w = it ? wall(it.wall) : null;
      mons += '<div class="sm-mon' + (it ? " has" : "") + '" data-n="' + s.n + '" style="left:' + Math.round((s.x - minx) * k) +
        "px;top:" + Math.round((s.y - miny) * k) + "px;width:" + Math.round(s.w * k - 8) + "px;height:" + Math.round(s.h * k - 8) + 'px">' +
        (w ? '<div class="sm-wi">' + esc(w.icon) + '</div><div class="sm-wn notr">' + esc(_t(w.name)) + "</div>" : '<div class="sm-wn dim">Nessuna parete</div>') +
        '<select class="sm-sel" data-n="' + s.n + '"><option value="">— nessuna —</option>' +
        Object.keys(CFG.walls).map(id => '<option value="' + esc(id) + '"' + (it && it.wall === id ? " selected" : "") + ">" +
          esc(CFG.walls[id].icon + " " + _t(CFG.walls[id].name)) + "</option>").join("") + "</select>" +
        '<div class="sm-ml notr">' + esc(_t("Schermo {0}", i + 1)) + " · " + s.w + "×" + s.h + (s.primary ? " · " + _t("principale") : "") + "</div></div>";
    });
    const cards = Object.keys(CFG.walls).map(id => {
      const w = CFG.walls[id], used = plan.some(p => p.wall === id);
      return '<div class="sm-wc' + (used ? " used" : "") + '" draggable="true" data-w="' + esc(id) + '">' +
        '<div class="ic">' + esc(w.icon) + "</div><b class=\"notr\">" + esc(_t(w.name)) + "</b><span>" +
        esc((w.tiles || []).map(t => _t((TILE[t.t] || {}).name || t.t)).join(" · ")) + "</span>" +
        '<div class="sm-wc-act"><button class="ac-link" data-open="' + esc(id) + '">Apri in una finestra</button>' +
        (/^parete-/.test(id) ? ' <button class="ac-link" data-del="' + esc(id) + '">Elimina</button>' : "") + "</div></div>";
    }).join("");
    const lays = Object.keys(CFG.layouts || {});
    body.innerHTML =
      '<p class="hint">' + esc(_t("HORUS ha trovato {0} schermi e ti propone una disposizione: puoi avviarla così com'è.", scr.length)) +
      " " + esc(_t("Per cambiarla trascina una parete su uno schermo, oppure scegli dal menu sotto lo schermo.")) + "</p>" +
      (dup ? '<p class="msg">' + esc(_t("Alcuni schermi sono duplicati (mostrano la stessa immagine): basta una parete. Per usarli come schermi separati impostali come estesi in Centro di Controllo → Schermi.")) + "</p>" : "") +
      '<div class="sm-mons" style="height:' + Math.round((maxy - miny) * k + 34) + 'px">' + mons + "</div>" +
      '<div class="sm-sub">Pareti disponibili</div><div class="sm-walls">' + cards +
      '<div class="sm-wc new" id="sm-newwall"><div class="ic">+</div><b>Nuova parete</b><span>Componila con i riquadri che vuoi</span></div></div>' +
      '<div class="sm-row">' +
      (lays.length ? '<label>Disposizioni salvate <select id="sm-lay"><option value="">—</option>' +
        lays.map(n => '<option class="notr"' + (n === CFG.autostart ? " selected" : "") + ">" + esc(n) + "</option>").join("") +
        "</select></label>" : "") +
      '<input id="sm-name" placeholder="Nome, per esempio Turno di notte"><button class="btn btn-alt" id="sm-save">Salva disposizione</button>' +
      '<label class="sm-chk"><input type="checkbox" id="sm-auto"' + (CFG.autostart ? " checked" : "") + "> " +
      "Riapri all'avvio di HORUS</label></div>" +
      '<div class="sm-row end"><button class="btn sm-go" id="sm-go">&#9654; Avvia la sala operativa</button></div>' +
      (CFG.gtk ? "" : '<p class="hint">HORUS è aperto in un browser: le pareti si aprono come nuove finestre da spostare sugli schermi.</p>');
    body.querySelectorAll(".sm-sel").forEach(s => s.onchange = () => setPlan(+s.dataset.n, s.value));
    body.querySelectorAll(".sm-wc[draggable]").forEach(c => c.addEventListener("dragstart", ev => ev.dataTransfer.setData("text/plain", c.dataset.w)));
    body.querySelectorAll(".sm-mon").forEach(m => {
      m.addEventListener("dragover", ev => { ev.preventDefault(); m.classList.add("drop"); });
      m.addEventListener("dragleave", () => m.classList.remove("drop"));
      m.addEventListener("drop", ev => { ev.preventDefault(); setPlan(+m.dataset.n, ev.dataTransfer.getData("text/plain")); });
    });
    body.querySelectorAll("[data-open]").forEach(b => b.onclick = () => openWallHere(b.dataset.open));
    body.querySelectorAll("[data-del]").forEach(b => b.onclick = async () => {
      if (typeof hConfirm === "function" && !(await hConfirm(_t("Eliminare questa parete?"), { title: _t("Elimina"), ok: _t("Elimina"), danger: true }))) return;
      await post("wall-delete", { id: b.dataset.del }); CFG = await j("api/sala/config"); plan = plan.filter(p => p.wall !== b.dataset.del); renderModal();
    });
    $("sm-newwall").onclick = newWall;
    if ($("sm-lay")) $("sm-lay").onchange = () => {
      const n = $("sm-lay").value; if (!n) return;
      plan = (CFG.layouts[n] || []).map(x => Object.assign({}, x)); $("sm-name").value = n; renderModal();
    };
    $("sm-save").onclick = async () => {
      const n = $("sm-name").value.trim();
      if (!n) { $("sm-name").focus(); return; }
      await post("layout", { name: n, items: plan, autostart: $("sm-auto").checked });
      CFG = await j("api/sala/config"); toast(_t("Disposizione «{0}» salvata", n)); renderModal();
    };
    $("sm-auto").onchange = async () => {
      let n = ($("sm-lay") && $("sm-lay").value) || $("sm-name").value.trim();
      if ($("sm-auto").checked && !n) { n = _t("La mia sala"); $("sm-name").value = n; }
      if ($("sm-auto").checked) await post("layout", { name: n, items: plan, autostart: true });
      else await post("autostart", { name: "" });
      CFG = await j("api/sala/config");
      toast($("sm-auto").checked ? _t("All'avvio HORUS riaprirà «{0}»", n) : _t("All'avvio HORUS si apre normalmente"));
    };
    $("sm-go").onclick = start;
  }
  function setPlan(n, wid) {
    plan = plan.filter(p => p.monitor !== n);
    if (wid) plan.push({ monitor: n, wall: wid });
    renderModal();
  }
  async function start() {
    if (!plan.length) { toast(_t("Scegli almeno una parete")); return; }
    const r = await post("start", { items: plan });
    if (r.error) { toast(_t(r.error)); return; }
    if (!r.gtk) plan.forEach(p => window.open("?parete=" + encodeURIComponent(p.wall), "_blank"));
    $("sala-modal").hidden = true;
    toast(_t("Sala operativa avviata"));
  }
  // «Apri in una finestra»: nella distro la parete si apre in una finestra SUA
  // normale (ingrandita, con la X); prima sostituiva la finestra principale e
  // «✕ Chiudi» spegneva HORUS.
  async function openWallHere(id) {
    const r = await post("start", { items: [{ monitor: -1, wall: id }] });
    if (r && r.gtk) { $("sala-modal").hidden = true; return; }
    location.search = "?parete=" + encodeURIComponent(id);
  }
  async function newWall() {
    const name = prompt2(_t("Nome della nuova parete"), _t("La mia parete"));
    if (!name) return;
    const r = await post("wall", { name: name, icon: "🖥", vista: "completa", tiles: [{ t: "map", big: 1 }, { t: "alarms" }, { t: "clocks" }] });
    CFG = await j("api/sala/config");
    toast(_t("Parete «{0}» creata: aprila e aggiungi i riquadri", name));
    renderModal();
    return r;
  }
  function prompt2(label, def) {
    // prompt() nativo blocca WebKit: piccolo campo in linea al suo posto
    const v = window.__salaPrompt;
    window.__salaPrompt = null;
    if (v) return v;
    const row = document.createElement("div");
    row.className = "sm-row";
    row.innerHTML = '<input id="sm-pr" value="' + esc(def) + '"><button class="btn" id="sm-pr-ok">' + esc(_t("Crea")) + "</button>";
    $("sm-newwall").replaceWith(row);
    $("sm-pr").focus(); $("sm-pr").select();
    $("sm-pr-ok").onclick = () => { window.__salaPrompt = $("sm-pr").value.trim(); newWall(); };
    $("sm-pr").onkeydown = ev => { if (ev.key === "Enter") $("sm-pr-ok").click(); };
    return null;
  }

  // ---- Sorveglianze e allarmi ----
  const WTYPE = {
    ransom: "c'è una nuova vittima ransomware", news: "una parola o un gruppo compare nelle notizie",
    quake: "un terremoto forte colpisce una zona", flight: "un aereo entra nell'area che ho disegnato",
    ioc: "un IP o un dominio compare nei feed delle minacce", port: "una porta entra tra le 10 più attaccate",
    wifi: "una rete Wi-Fi compare in una nuova fonte o posizione",
  };
  const WHERE = { italy: "in Italia", europe: "in Europa", world: "ovunque", area: "nell'area disegnata" };
  function watchLabel(w) {
    if (w.label) return w.label;
    if (w.type === "ransom") return _t("Nuova vittima ransomware {0}", _t(WHERE[w.where] || w.where));
    if (w.type === "news") return _t("«{0}» nelle notizie", w.q);
    if (w.type === "quake") return _t("Terremoto ≥ {0} {1}", w.mag, _t(WHERE[w.where] || w.where));
    if (w.type === "flight") return _t("Aerei nell'area sorvegliata");
    if (w.type === "ioc") return _t("{0} nei feed delle minacce", w.q);
    if (w.type === "port") return _t("Porta {0} tra le più attaccate", w.q);
    if (w.type === "wifi") return _t("Rete Wi-Fi {0} vista di nuovo", w.q);
    return w.type;
  }
  function renderWatches(body, full) {
    const al = (STATE.alarms || []).slice().reverse();
    const unseen = al.filter(a => !a.seen).length;
    let h = "";
    if (full) {
      h += '<div class="sm-sub">' + esc(_t("Allarmi ({0} da vedere)", unseen)) +
        (unseen ? ' <button class="ac-link" data-ackall="1">Segna tutti come visti</button>' : "") + "</div>";
      h += al.length ? '<ul class="sm-alarms">' + al.slice(0, 40).map(alarmLi).join("") + "</ul>"
        : '<p class="hint">Nessun allarme. Quando una sorveglianza scatta: avviso sul desktop, suono e la parete lampeggia.</p>';
    }
    h += '<div class="sm-sub">Sorveglianze attive</div>';
    h += (STATE.watches || []).length ? (STATE.watches || []).map(w =>
      '<div class="watch"><span class="dot' + (al.some(a => a.watch === w.id && !a.seen) ? " a" : "") + '"></span><span class="wl">' +
      esc(watchLabel(w)) + (w.checked ? ' <span class="small">· ' + esc(_t("controllata alle {0}", hhmm(w.checked))) + "</span>" : "") +
      '</span><label class="sw2"><input type="checkbox" data-won="' + esc(w.id) + '"' + (w.on ? " checked" : "") + "><span></span></label>" +
      '<button class="ac-btn" data-wdel="' + esc(w.id) + '" title="Elimina">&#10005;</button></div>').join("")
      : '<p class="hint">Ancora nessuna sorveglianza. Componine una con la frase qui sotto: HORUS controlla da solo ogni 5 minuti.</p>';
    h += '<div class="sm-sub">Nuova sorveglianza</div><div class="sm-build"><span>Avvisami se</span>' +
      '<select id="wb-type">' + Object.keys(WTYPE).map(k => '<option value="' + k + '">' + esc(WTYPE[k]) + "</option>").join("") + "</select>" +
      '<span id="wb-extra"></span><button class="btn" id="wb-add">Aggiungi</button></div>' +
      (STATE.readonly ? '<p class="hint">Questa postazione è unita a un\'altra sala: può solo guardare.</p>' : "");
    body.innerHTML = h;
    const ex = () => {
      const t = $("wb-type").value, e = $("wb-extra");
      const whereSel = keys => '<select id="wb-where">' + keys.map(k => '<option value="' + k + '">' + esc(WHERE[k]) + "</option>").join("") + "</select>";
      if (t === "ransom") e.innerHTML = whereSel(["italy", "europe", "world"]);
      else if (t === "news") e.innerHTML = '<input id="wb-q" placeholder="' + esc(_t("parola o nome, per esempio APT28")) + '">';
      else if (t === "quake") e.innerHTML = '<select id="wb-mag"><option>4.5</option><option selected>5</option><option>6</option><option>7</option></select>' +
        whereSel(["italy", "europe", "world", "area"]);
      else if (t === "flight") e.innerHTML = '<span class="small">' + esc(typeof activeArea !== "undefined" && activeArea ? _t("area disegnata pronta") :
        _t("prima disegna un'area: scheda GEOINT → Area")) + "</span>";
      else if (t === "ioc") e.innerHTML = '<input id="wb-q" placeholder="' + esc(_t("IP o dominio")) + '">';
      else if (t === "port") e.innerHTML = '<input id="wb-q" type="number" min="1" max="65535" placeholder="3389">';
      else if (t === "wifi") e.innerHTML = '<input id="wb-q" placeholder="' + esc(_t("nome della rete o BSSID")) + '">';
    };
    $("wb-type").onchange = ex; ex();
    $("wb-add").onclick = async () => {
      const t = $("wb-type").value;
      const b = { type: t, where: $("wb-where") ? $("wb-where").value : "world", q: $("wb-q") ? $("wb-q").value.trim() : "",
        mag: $("wb-mag") ? $("wb-mag").value : 5 };
      if ((t === "news" || t === "ioc" || t === "port" || t === "wifi") && !b.q) { $("wb-q").focus(); return; }
      if (t === "flight" || b.where === "area") {
        if (typeof activeArea === "undefined" || !activeArea) { toast(_t("Prima disegna un'area: scheda GEOINT → Area")); return; }
        const bb = activeArea.getBounds ? activeArea.getBounds() : activeArea;
        b.area = [bb.getSouth(), bb.getWest(), bb.getNorth(), bb.getEast()];
      }
      if (ro(await post("watch-add", b))) return;
      toast(_t("Sorveglianza aggiunta"));
    };
    body.querySelectorAll("[data-won]").forEach(c => c.onchange = async () => { ro(await post("watch-set", { id: c.dataset.won, on: c.checked })); });
    body.querySelectorAll("[data-wdel]").forEach(b => b.onclick = async () => { ro(await post("watch-set", { id: b.dataset.wdel, delete: true })); });
    bindAlarmButtons(body);
  }
  function alarmLi(a) {
    return '<li class="' + (a.seen ? "" : "new") + '"><b>' + esc(hhmm(a.at)) + "</b> <span>" + esc(a.title) + "</span>" +
      (a.detail ? '<div class="small notr">' + esc(a.detail) + "</div>" : "") +
      '<div class="al-act">' + (a.seen ? "" : '<button class="ac-link" data-ack="' + esc(a.id) + '">Visto</button>') +
      ' <button class="ac-link" data-pass="' + esc(a.id) + '">&#10140; Passa all\'analista</button>' +
      (typeof a.lat === "number" ? ' <button class="ac-link" data-go="' + a.lat + "," + a.lon + '">Mostra sulla mappa</button>' : "") +
      (a.actor ? ' <button class="ac-link" data-actor="' + esc(a.actor) + '">Scheda del gruppo</button>' : "") + "</div></li>";
  }
  function bindAlarmButtons(root) {
    root.querySelectorAll("[data-ack]").forEach(b => b.onclick = async () => ro(await post("alarm-ack", { id: b.dataset.ack })));
    root.querySelectorAll("[data-ackall]").forEach(b => b.onclick = async () => ro(await post("alarm-ack", { id: "*" })));
    root.querySelectorAll("[data-pass]").forEach(b => b.onclick = async () => {
      const a = (STATE.alarms || []).find(x => x.id === b.dataset.pass); if (!a) return;
      if (ro(await post("queue-add", { title: a.title, detail: a.detail, from: PARETE ? "parete " + PARETE : "HORUS", lat: a.lat, lon: a.lon, actor: a.actor })))
        return;
      await post("alarm-ack", { id: a.id });
      toast(_t("Passato all'analista"));
    });
    root.querySelectorAll("[data-go]").forEach(b => b.onclick = () => {
      const p = b.dataset.go.split(",").map(Number); map.flyTo(p, 6);
      if ($("sala-modal")) $("sala-modal").hidden = true;
    });
    root.querySelectorAll("[data-actor]").forEach(b => b.onclick = async () => {
      if ($("sala-modal")) $("sala-modal").hidden = true;
      const r = await j("api/actors/byname?n=" + encodeURIComponent(b.dataset.actor));
      if (r.actor && window.HORUS_actors) HORUS_actors.open(r.actor.id);
      else if (window.HORUS_actors) HORUS_actors.search(b.dataset.actor);
    });
  }

  // ---- Coda dell'analista ----
  const QST = { new: "Da vedere", taken: "In lavorazione", done: "Fatto" };
  function renderQueue(body, compact) {
    const q = (STATE.queue || []).slice().reverse();
    const open = q.filter(i => i.status !== "done"), done = q.filter(i => i.status === "done");
    const li = i => '<div class="q ' + i.status + '"><div class="qt"><b class="notr">' + esc(i.title) + "</b> <span class=\"pill" +
      (i.status === "new" ? " r" : i.status === "taken" ? " y" : "") + '">' + esc(QST[i.status]) + "</span></div>" +
      (i.detail ? '<div class="small notr">' + esc(i.detail) + "</div>" : "") +
      '<div class="who">' + esc(_t("da {0} · {1}", i.from, hhmm(i.at))) + (i.who ? " · " + esc(_t("lo segue {0}", i.who)) : "") + "</div>" +
      (i.note ? '<div class="qn notr">“' + esc(i.note) + "”</div>" : "") +
      (STATE.readonly ? "" : '<div class="al-act">' +
        (i.status === "new" ? '<button class="ac-link" data-qs="taken" data-id="' + i.id + '">Prendo io</button>' : "") +
        (i.status !== "done" ? ' <button class="ac-link" data-qs="done" data-id="' + i.id + '">Fatto</button>' : "") +
        ' <button class="ac-link" data-qcase="' + i.id + '">Al fascicolo</button>' +
        ' <button class="ac-link" data-qnote="' + i.id + '">Nota</button>' +
        (typeof i.lat === "number" ? ' <button class="ac-link" data-go="' + i.lat + "," + i.lon + '">Mappa</button>' : "") +
        (i.actor ? ' <button class="ac-link" data-actor="' + esc(i.actor) + '">Gruppo</button>' : "") +
        ' <button class="ac-link dim" data-qs="delete" data-id="' + i.id + '">Elimina</button></div>') + "</div>";
    body.innerHTML = (compact ? "" : '<p class="hint">Chi guarda le pareti segnala con «➜ Passa all\'analista» (sugli allarmi, sulla scheda di un gruppo e nei fumetti della mappa); chi analizza prende la voce e la porta nel fascicolo.</p>') +
      (open.length ? open.map(li).join("") : '<p class="hint">La coda è vuota.</p>') +
      (done.length && !compact ? '<details class="sm-done"><summary>' + esc(_t("Fatte ({0})", done.length)) + "</summary>" + done.slice(0, 30).map(li).join("") + "</details>" : "");
    body.querySelectorAll("[data-qs]").forEach(b => b.onclick = async () => ro(await post("queue-set", { id: b.dataset.id, status: b.dataset.qs, who: b.dataset.qs === "taken" ? myName() : undefined })));
    body.querySelectorAll("[data-qcase]").forEach(b => b.onclick = () => {
      const i = (STATE.queue || []).find(x => x.id === b.dataset.qcase); if (!i || typeof addDossier !== "function") return;
      addDossier("nota", i.title, [i.detail, i.note].filter(Boolean).join(" — "), { lat: i.lat, lon: i.lon, tags: ["coda"] });
      toast(_t("Aggiunto al fascicolo"));
    });
    body.querySelectorAll("[data-qnote]").forEach(b => b.onclick = () => {
      const box = b.closest(".q");
      if (box.querySelector(".qin")) return;
      const d = document.createElement("div"); d.className = "sm-row qin";
      d.innerHTML = '<input placeholder="' + esc(_t("Scrivi una nota")) + '"><button class="btn btn-alt">OK</button>';
      box.appendChild(d); const inp = d.querySelector("input"); inp.focus();
      const ok = async () => { ro(await post("queue-set", { id: b.dataset.qnote, note: inp.value.trim() })); };
      d.querySelector("button").onclick = ok; inp.onkeydown = ev => { if (ev.key === "Enter") ok(); };
    });
    bindAlarmButtons(body);
  }
  function myName() { return localStorage.getItem("horus-sala-nome") || (PARETE ? "parete " + PARETE : "analista"); }

  // ---- Più postazioni (rete locale) ----
  let rooms = null;
  function renderLan(body) {
    const L2 = STATE.lan || {};
    let h = '<p class="hint">Spento di serie. Funziona solo nella rete locale, con connessione cifrata (TLS); si entra con il codice mostrato qui, che cambia ogni 10 minuti, e poi la postazione principale fa entrare e dà un ruolo (osservatore, analista o responsabile). Usala solo su reti di cui ti fidi.</p>';
    if (L2.joined) {
      h += '<div class="box2"><h3>' + esc(_t("Sei nella sala di «{0}»", L2.joined.host)) + "</h3>" +
        '<p class="small">' + esc(L2.joined.ok ? _t("Collegata: le tue pareti mostrano selezioni, allarmi e coda della postazione principale.")
          : _t("Collegamento interrotto: riprovo da solo…")) + "</p>" +
        (L2.joined.attesa ? '<p class="sq-attesa-msg">' + esc(_t("In attesa: la postazione principale deve farti entrare e darti un ruolo.")) + "</p>"
          : '<span class="badge ro">' + esc(_t("Il tuo ruolo")) + ": " + esc(_t(NOME_RUOLO[L2.joined.ruolo] || L2.joined.ruolo)) + "</span> ") +
        '<p class="small notr">TLS ' + esc(L2.joined.fp || "") + '</p><button class="btn btn-alt" id="ln-leave">Esci dalla sala</button></div>';
    } else {
      const fasi = [_t("Accendi «Condividi la sala in rete locale»"), _t("Dai il codice ai colleghi: lo scrivono in «Unisciti a una sala»"),
        _t("Fai entrare ognuno scegliendo il ruolo"), _t("Apri il «Fascicolo di squadra» (scheda in alto)")];
      const fase = !L2.on ? 0 : !(L2.peers || []).length ? 1 : (L2.peers || []).some(p => p.attesa) ? 2 : 3;
      h += '<ol class="passi">' + fasi.map((f, i) => '<li class="' + (i < fase ? "fatto" : i === fase ? "ora" : "dopo") + '"><span class="ps-n">' +
        (i < fase ? "&#10003;" : i + 1) + '</span><span class="ps-t"><b>' + esc(f) + "</b></span></li>").join("") + "</ol>";
      h += '<div class="cols2"><div class="box2"><h3>Su questa postazione (principale)</h3>' +
        '<label class="sm-chk big"><input type="checkbox" id="ln-on"' + (L2.on ? " checked" : "") + "> Condividi la sala in rete locale</label>" +
        (L2.on ? '<div class="small">Codice per entrare:</div><div class="code notr">' + esc((L2.code || "").replace(/(\d{3})(\d{3})/, "$1 $2")) + "</div>" : "") +
        (L2.error ? '<p class="msg">' + esc(L2.error === "firewall" ? _t("Non sono riuscito ad aprire le porte 47231/tcp e 47232/udp nel firewall: aprile con «nxs-firewall allow».") : L2.error) + "</p>" : "") +
        (L2.on ? '<div class="sm-sub">Postazioni collegate</div>' + ((L2.peers || []).length ? L2.peers.map(p =>
          '<div class="st"><div class="av">🖥</div><div><b class="notr">' + esc(p.name) + '</b><div class="small notr">' + esc(p.ip) + " · " +
          esc(_t("collegata dalle {0}", hhmm(p.since))) + "</div></div>" +
          (p.attesa ? '<span class="badge sq-attesa">' + esc(_t("chiede di entrare")) + "</span>" : "") +
          '<select class="sq-ruolo" data-ruolo="' + esc(p.id) + '">' + RUOLI.map(r => '<option value="' + r + '"' +
            ((p.ruolo || "osservatore") === r ? " selected" : "") + ">" + esc(_t(NOME_RUOLO[r])) + "</option>").join("") + "</select>" +
          (p.attesa ? '<button class="btn" data-entra="' + esc(p.id) + '">Fai entrare</button>' : "") +
          '<button class="btn btn-alt" data-kick="' + esc(p.id) + '">' + esc(p.attesa ? _t("Rifiuta") : _t("Scollega")) + "</button></div>").join("") +
          '<p class="hint">' + esc(_t("Osservatore: guarda. Analista: aggiunge voci al fascicolo di squadra. Responsabile: aggiunge e toglie voci.")) + "</p>"
          : '<p class="hint">Nessuna, per ora.</p>') : "") +
        "</div>" +
        '<div class="box2"><h3>Unisciti a una sala</h3><button class="btn btn-alt" id="ln-find">&#128269; Cerca sale nella rete</button>' +
        '<div id="ln-rooms">' + (rooms === null ? "" : rooms.length ? '<select id="ln-room">' + rooms.map(r =>
          '<option class="notr" value="' + esc(r.ip + ":" + r.port) + '">' + esc(_t("Sala di «{0}» ({1})", r.name, r.ip)) + "</option>").join("") + "</select>"
          : '<p class="hint">Nessuna sala trovata. Sulla postazione principale va acceso «Condividi la sala in rete locale».</p>') + "</div>" +
        '<label>Codice <input id="ln-code" inputmode="numeric" maxlength="7" placeholder="123 456"></label>' +
        '<label>Il tuo nome <input id="ln-name" value="' + esc(localStorage.getItem("horus-sala-nome") || "") + '" placeholder="' + esc(_t("per esempio Postazione 2")) + '"></label>' +
        '<button class="btn" id="ln-join">Entra nella sala</button><p class="msg" id="ln-msg"></p></div></div>';
    }
    body.innerHTML = h;
    if ($("ln-on")) $("ln-on").onchange = async () => { $("ln-on").disabled = true; await post($("ln-on").checked ? "lan-on" : "lan-off"); };
    body.querySelectorAll("[data-kick]").forEach(b => b.onclick = () => post("lan-kick", { id: b.dataset.kick }));
    body.querySelectorAll("[data-entra]").forEach(b => b.onclick = () => {
      const sel = body.querySelector('[data-ruolo="' + b.dataset.entra + '"]');
      post("lan-approva", { id: b.dataset.entra, ruolo: sel ? sel.value : "osservatore" });
    });
    body.querySelectorAll("[data-ruolo]").forEach(sel => sel.onchange = () => {
      const p = ((STATE.lan || {}).peers || []).find(x => x.id === sel.dataset.ruolo);
      if (p && !p.attesa) post("lan-approva", { id: sel.dataset.ruolo, ruolo: sel.value });
    });
    if ($("ln-leave")) $("ln-leave").onclick = () => post("lan-leave");
    if ($("ln-find")) $("ln-find").onclick = async () => {
      $("ln-find").textContent = _t("Cerco…");
      try { rooms = (await j("api/sala/discover")).rooms || []; } catch (e) { rooms = []; }
      renderModal();
    };
    if ($("ln-join")) $("ln-join").onclick = async () => {
      const sel = $("ln-room") ? $("ln-room").value : "";
      if (!sel) { $("ln-msg").textContent = _t("Prima cerca e scegli una sala."); return; }
      const [ip, port] = sel.split(":");
      const name = $("ln-name").value.trim();
      if (name) localStorage.setItem("horus-sala-nome", name);
      $("ln-msg").textContent = _t("Mi collego…");
      const r = await post("lan-join", { ip: ip, port: +port, code: $("ln-code").value.replace(/\D/g, ""), name: name });
      $("ln-msg").textContent = r.error ? _t(r.error) : "";
    };
  }

  // ---- Fascicolo di squadra (A6) ----
  const RUOLI = ["osservatore", "analista", "responsabile"];
  const NOME_RUOLO = { osservatore: "Osservatore", analista: "Analista", responsabile: "Responsabile", principale: "Postazione principale" };
  const chiaveVoce = e => (e.iso || "") + "|" + (e.title || "");
  function mieVoci() { return typeof dossier !== "undefined" ? dossier : []; }
  function giaInviate() { try { return new Set(JSON.parse(localStorage.getItem("horus-squadra-inviate") || "[]")); } catch (e) { return new Set(); } }
  function segnaInviate(lista) {
    const s = giaInviate(); lista.forEach(e => s.add(chiaveVoce(e)));
    localStorage.setItem("horus-squadra-inviate", JSON.stringify([...s].slice(-3000)));
  }
  function perInvio(e) {
    return { type: e.type, title: e.title, detail: e.detail, target: e.target, iso: e.iso, orig: chiaveVoce(e).slice(0, 120),
      tags: e.tags, lat: e.lat, lon: e.lon, val: e.val, prove: (e.prove || []).map(p => ({ id: p.id, sha256: p.sha256, fonte: p.fonte })) };
  }
  function renderSquadra(body) {
    const SQ = STATE.squadra || { on: false };
    const ruolo = STATE.ruolo || "";
    const L2 = STATE.lan || {};
    const puoScrivere = ruolo === "principale" || ruolo === "analista" || ruolo === "responsabile";
    const puoTogliere = ruolo === "principale" || ruolo === "responsabile";
    let h = '<p class="hint">' + esc(_t("Un fascicolo unico per tutta la sala: ogni voce porta il nome di chi l'ha scritta. Le voci tolte restano visibili, barrate, con chi le ha tolte e perché.")) + "</p>";
    if (L2.joined && L2.joined.attesa) {
      body.innerHTML = h + '<p class="sq-attesa-msg">' + esc(_t("In attesa: la postazione principale deve farti entrare e darti un ruolo.")) + "</p>";
      return;
    }
    if (!SQ.on) {
      if (ruolo === "principale") {
        h += '<div class="box2"><h3>' + esc(_t("Apri un fascicolo di squadra")) + "</h3>" +
          '<label>' + esc(_t("Titolo")) + ' <input id="sq-titolo" value="' + esc(($("report-title") || {}).value || "") + '"></label>' +
          '<label class="sm-chk"><input type="checkbox" id="sq-copia" checked> ' + esc(_t("Parti dalle voci del mio fascicolo ({0})", mieVoci().length)) + "</label>" +
          '<button class="btn" id="sq-avvia">' + esc(_t("Apri il fascicolo di squadra")) + "</button>" +
          '<p class="hint">' + esc(_t("Le postazioni lo vedono quando sono nella sala (scheda «Più postazioni»).")) + "</p></div>";
      } else {
        h += '<p class="hint">' + esc(_t("La postazione principale non ha ancora aperto un fascicolo di squadra.")) + "</p>";
      }
      body.innerHTML = h;
      if ($("sq-avvia")) $("sq-avvia").onclick = async () => {
        const voci = $("sq-copia").checked ? mieVoci().map(perInvio) : [];
        const r = await post("squadra-avvia", { titolo: $("sq-titolo").value.trim(), voci: voci, autore: myName() });
        if (r.error) toast(_t(r.error)); else if (voci.length) segnaInviate(mieVoci());
      };
      return;
    }
    const voci = (SQ.voci || []).slice().reverse();
    const attive = voci.filter(v => !v.rimossa).length;
    const nuove = mieVoci().filter(e => !giaInviate().has(chiaveVoce(e)));
    h += '<div class="sq-testa"><b>' + esc(SQ.titolo) + "</b> <span class=\"small\">" + esc(_t("attive: {0} · tolte: {1}", attive, voci.length - attive)) +
      "</span> <span class=\"badge ro\">" + esc(_t(NOME_RUOLO[ruolo] || ruolo || "Osservatore")) + "</span></div>";
    if (puoScrivere) {
      h += '<div class="sq-azioni"><button class="btn" id="sq-invia"' + (nuove.length ? "" : " disabled") + ">" +
        esc(_t("Condividi le mie voci nuove ({0})", nuove.length)) + "</button>" +
        '<input id="sq-nota" placeholder="' + esc(_t("Scrivi una nota per la squadra")) + '"><button class="btn btn-alt" id="sq-nota-ok">' + esc(_t("Aggiungi")) + "</button>" +
        (ruolo === "principale" ? '<button class="btn btn-alt" id="sq-chiudi">' + esc(_t("Chiudi il fascicolo di squadra")) + "</button>" : "") + "</div>";
    }
    h += '<ul class="sq-voci">' + (voci.length ? voci.map(v =>
      '<li class="' + (v.rimossa ? "sq-tolta" : "") + '"><div class="sq-v"><span class="sq-tipo">' + esc(_t(window.dossierLabel ? dossierLabel(v.type) : v.type)) + "</span> " +
      "<b>" + esc(v.title) + "</b>" + ((v.prove || []).length ? ' <span class="pv-pill">&#128274; ' + v.prove.length + "</span>" : "") + "</div>" +
      '<div class="small notr">' + esc(v.autore) + " · " + esc(hhmm(v.quando)) + (v.ruolo && v.ruolo !== "principale" ? " · " + esc(_t(NOME_RUOLO[v.ruolo] || v.ruolo)) : "") + "</div>" +
      (v.rimossa ? '<div class="sq-motivo">' + esc(_t("Tolta da {0} alle {1}", v.rimossa.da, hhmm(v.rimossa.quando))) + (v.rimossa.motivo ? ": " + esc(v.rimossa.motivo) : "") + "</div>" : "") +
      '<div class="sq-bott"><button class="mini-btn" data-copia="' + esc(v.id) + '">' + esc(_t("Copia nel mio fascicolo")) + "</button>" +
      (puoTogliere && !v.rimossa ? '<button class="mini-btn" data-togli="' + esc(v.id) + '">' + esc(_t("Togli")) + "</button>" : "") + "</div></li>").join("")
      : '<li class="hint">' + esc(_t("Ancora nessuna voce.")) + "</li>") + "</ul>";
    body.innerHTML = h;
    if ($("sq-invia")) $("sq-invia").onclick = async () => {
      const lista = mieVoci().filter(e => !giaInviate().has(chiaveVoce(e)));
      const r = await post("squadra-voce", { voci: lista.map(perInvio), autore: myName() });
      if (r.error) { toast(_t(r.error)); return; }
      segnaInviate(lista);
      toast(_t("{0} voci condivise con la squadra", r.aggiunte || 0));
    };
    const nota = async () => {
      const t = $("sq-nota").value.trim();
      if (!t) return;
      const r = await post("squadra-voce", { voci: [{ type: "nota", title: t.slice(0, 120), detail: t, iso: new Date().toISOString() }], autore: myName() });
      if (r.error) toast(_t(r.error)); else $("sq-nota").value = "";
    };
    if ($("sq-nota-ok")) { $("sq-nota-ok").onclick = nota; $("sq-nota").onkeydown = ev => { if (ev.key === "Enter") nota(); }; }
    if ($("sq-chiudi")) $("sq-chiudi").onclick = () => post("squadra-chiudi");
    body.querySelectorAll("[data-copia]").forEach(b => b.onclick = () => {
      const v = (SQ.voci || []).find(x => x.id === b.dataset.copia);
      if (!v || typeof addDossier !== "function") return;
      addDossier(v.type, v.title, v.detail, { target: v.target, tags: (v.tags || []).concat(["squadra", v.autore]), lat: v.lat, lon: v.lon });
      toast(_t("Copiata nel tuo fascicolo"));
    });
    body.querySelectorAll("[data-togli]").forEach(b => b.onclick = () => {
      const li = b.closest("li");
      if (li.querySelector(".sq-perche")) return;
      const d = document.createElement("div"); d.className = "sm-row sq-perche";
      d.innerHTML = '<input placeholder="' + esc(_t("Perché la togli? (resta scritto)")) + '"><button class="btn btn-alt">' + esc(_t("Togli")) + "</button>";
      li.appendChild(d);
      const inp = d.querySelector("input"); inp.focus();
      const ok = async () => {
        const r = await post("squadra-togli", { id: b.dataset.togli, motivo: inp.value.trim(), autore: myName() });
        if (r.error) toast(_t(r.error));
      };
      d.querySelector("button").onclick = ok; inp.onkeydown = ev => { if (ev.key === "Enter") ok(); };
    });
  }

  // ===================================================================
  // MODALITA' PARETE (?parete=<id>)
  // ===================================================================
  let WALL = null, editing = false, newsQuery = "";
  async function wallMode() {
    CFG = await j("api/sala/config");
    WALL = CFG.walls[PARETE];
    if (!WALL) { toast(_t("Parete sconosciuta")); return; }
    // la parete usa i layer della sua vista: ricarica una volta con &vista=
    const v = WALL.vista || "completa";
    if ((QS.get("vista") || "completa") !== v) {
      QS.set("vista", v); location.replace("?" + QS.toString()); return;
    }
    document.body.classList.add("parete");
    document.title = "HORUS · " + _t(WALL.name);
    const stage = $("stage");
    const pw = document.createElement("div");
    pw.id = "pw";
    pw.innerHTML =
      '<div class="pw-title"><span class="nm notr">' + esc(WALL.icon + " HORUS · " + _t(WALL.name).toUpperCase()) + "</span>" +
      '<span id="pw-infocon" class="pill">INFOCON …</span><span id="pw-al" class="pill r" hidden></span>' +
      '<button id="pw-link" class="pill pw-pill"></button><span id="pw-ro" class="pill y" hidden>solo guardare</span>' +
      '<span class="pw-sp"></span><button class="pw-b" id="pw-add">+ Aggiungi un riquadro</button>' +
      '<button class="pw-b" id="pw-edit">&#9998; Sistema</button><button class="pw-b" id="pw-sala">&#128421;</button>' +
      '<button class="pw-b pw-exit" id="pw-exit" title="Chiudi questa parete">&#10005; Chiudi</button><span class="clk notr" id="pw-clk"></span></div>' +
      '<div class="pw-grid" id="pw-grid"></div>';
    stage.appendChild(pw);
    buildTiles();
    $("pw-add").onclick = addTileMenu;
    $("pw-edit").onclick = () => { editing = !editing; pw.classList.toggle("editing", editing); $("pw-edit").classList.toggle("on", editing); };
    $("pw-sala").onclick = () => openModal("avvia");
    // Nella finestra nativa la chiude app.py (window.close() li' non funziona e la
    // parete e' a tutto schermo senza bordi); nel browser si torna a HORUS.
    $("pw-exit").onclick = () => {
      const h = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.horus;
      if (h) { h.postMessage("chiudi"); return; }
      window.close();
      location.search = "";
    };
    const linkBtn = () => { $("pw-link").textContent = linked() ? "🔗 " + _t("collegata") : "⛓ " + _t("scollegata");
      $("pw-link").title = _t("Collegata: segue le selezioni delle altre pareti. Tocca per scollegarla."); };
    $("pw-link").onclick = () => { localStorage.setItem(LINK_KEY, linked() ? "0" : "1"); linkBtn(); };
    linkBtn();
    setInterval(() => { $("pw-clk").textContent = new Date().toLocaleTimeString(); }, 1000);
    listeners.push(s => {
      const n = (s.alarms || []).filter(a => !a.seen).length;
      $("pw-al").hidden = !n; $("pw-al").textContent = _t("{0} allarmi", n);
      $("pw-ro").hidden = !s.readonly;
    });
    document.addEventListener("keydown", ev => {
      if (ev.key === "Escape" && editing) $("pw-edit").click();
    });
    document.addEventListener("horus-lang", () => buildTiles());
  }
  function saveWall() {
    post("wall", { id: PARETE, name: WALL.name, icon: WALL.icon, vista: WALL.vista, tiles: WALL.tiles });
  }
  function buildTiles() {
    const g = $("pw-grid");
    // la mappa non si distrugge: si rimette nello stage prima di ricostruire
    const mp = $("map"); if (mp && mp.parentNode !== $("stage")) $("stage").insertBefore(mp, $("stage").firstChild);
    g.innerHTML = "";
    tileTimers.forEach(clearInterval); tileTimers.length = 0;
    WALL.tiles.forEach((t, i) => {
      const def = TILE[t.t] || { icon: "?", name: t.t };
      const el = document.createElement("div");
      el.className = "pw-tile" + (t.big ? " big" : "") + " t-" + t.t;
      el.dataset.i = i; el.draggable = false;
      el.innerHTML = '<div class="pw-th"><span class="pw-h"><span>' + esc(def.icon) + "</span> <span>" + esc(def.name) + "</span></span>" +
        '<span class="pw-ctl"><button data-mv="-1" title="Sposta prima">&#9664;</button><button data-mv="1" title="Sposta dopo">&#9654;</button>' +
        '<button data-big="1" title="Ingrandisci o riduci">&#11034;</button><button data-x="1" title="Togli il riquadro">&#10005;</button></span></div>' +
        '<div class="pw-tb"></div>';
      g.appendChild(el);
      el.querySelector("[data-x]").onclick = () => { WALL.tiles.splice(i, 1); saveWall(); buildTiles(); };
      el.querySelector("[data-big]").onclick = () => { t.big = t.big ? 0 : 1; saveWall(); buildTiles(); };
      el.querySelectorAll("[data-mv]").forEach(b => b.onclick = () => {
        const k = i + (+b.dataset.mv); if (k < 0 || k >= WALL.tiles.length) return;
        WALL.tiles.splice(k, 0, WALL.tiles.splice(i, 1)[0]); saveWall(); buildTiles();
      });
      try { RENDER[t.t] && RENDER[t.t](el.querySelector(".pw-tb"), el); } catch (e) { /* riquadro */ }
    });
    if (!WALL.tiles.some(t => t.t === "map")) {
      // senza riquadro mappa, la mappa resta nascosta dietro
      $("map").classList.add("pw-hidden");
    } else $("map").classList.remove("pw-hidden");
    setTimeout(() => { try { map.invalidateSize(); } catch (e) { /* */ } }, 50);
  }
  function addTileMenu() {
    let m = $("pw-menu");
    if (m) { m.remove(); return; }
    m = document.createElement("div"); m.id = "pw-menu";
    m.innerHTML = Object.keys(TILE).map(k => '<button data-t="' + k + '"><span>' + esc(TILE[k].icon) + "</span> " + esc(TILE[k].name) + "</button>").join("");
    $("pw").appendChild(m);
    m.querySelectorAll("button").forEach(b => b.onclick = () => {
      WALL.tiles.push({ t: b.dataset.t, big: 0 }); saveWall(); m.remove(); buildTiles();
    });
  }

  // ---- contenuto dei riquadri ----
  const tileTimers = [];
  function every(sec, fn) { fn(); tileTimers.push(setInterval(fn, sec * 1000)); }
  const RENDER = {
    map(tb) {
      const mp = $("map"); tb.appendChild(mp); mp.classList.remove("pw-hidden");
      setTimeout(() => map.invalidateSize(), 60);
    },
    alarms(tb, el) {
      const draw = s => {
        const al = (s.alarms || []).slice().reverse().slice(0, 25);
        el.classList.toggle("alarm", al.some(a => !a.seen));
        tb.innerHTML = al.length ? '<ul class="sm-alarms">' + al.map(alarmLi).join("") + "</ul>" :
          '<p class="hint">Nessun allarme. Aggiungi sorveglianze da «Sala operativa → Sorveglianze».</p>';
        bindAlarmButtons(tb);
      };
      listeners.push(s => { if (tb.isConnected) draw(s); }); draw(STATE);
    },
    async cyber(tb) {
      every(300, async () => {
        let c = {}, n = { a: "–", c2: "–", rw: "–" };
        try { c = await j("api/cyber"); } catch (e) { /* */ }
        try {
          const [a, c2, rw] = await Promise.all(["attackers", "c2", "ransomware"].map(f => j("api/feed/" + f).catch(() => ({}))));
          n = { a: (a.features || []).length, c2: (c2.features || []).filter(f => (f.properties || {}).pulse).length, rw: (rw.features || []).length };
        } catch (e) { /* */ }
        if ($("pw-infocon")) $("pw-infocon").textContent = "INFOCON " + (c.infocon || "?");
        tb.innerHTML = '<div class="pw-nums"><div><b>' + n.a + "</b><span>attaccanti</span></div><div><b>" + n.c2 +
          "</b><span>C2 attivi</span></div><div><b class=\"r\">" + n.rw + "</b><span>vittime ransomware</span></div></div>" +
          ((c.ports || []).length ? '<div class="small">Porte più attaccate oggi</div><div class="pw-ports">' +
            c.ports.slice(0, 8).map(p => '<span class="pill">' + esc(p.port) + "</span>").join(" ") + "</div>" : "");
      });
    },
    actor(tb) {
      const draw = async () => {
        let a = window.HORUS_actors && HORUS_actors.current;
        if (!a && STATE.sel && STATE.sel.kind === "actor") {
          try { a = await j("api/actor?id=" + encodeURIComponent(STATE.sel.id)); } catch (e) { /* */ }
        }
        if (!a || a.error) {
          // il gruppo ransomware con piu' rivendicazioni recenti
          try {
            const rw = await j("api/feed/ransomware"), cnt = {};
            (rw.features || []).forEach(f => { const g = (f.properties || {}).actor; if (g) cnt[g] = (cnt[g] || 0) + 1; });
            const top = Object.keys(cnt).sort((x, y) => cnt[y] - cnt[x])[0];
            if (top) {
              const r = await j("api/actors/byname?n=" + encodeURIComponent(top));
              a = r.actor ? Object.assign({}, r.actor, { _recent: cnt[top] }) : { name: top, type: "ransomware", _recent: cnt[top] };
            }
          } catch (e) { /* offline */ }
        }
        if (!a) { tb.innerHTML = '<p class="hint">Tocca un gruppo nella scheda Minacce di qualsiasi parete.</p>'; return; }
        tb.innerHTML = '<div class="pw-actor"><b class="notr">' + esc(a.name) + "</b> " +
          (a._recent ? '<div class="small">' + esc(_t("{0} vittime rivendicate di recente", a._recent)) + "</div>" : "") +
          ((a.aka || []).length ? '<div class="small notr">' + esc(a.aka.slice(0, 5).join(" · ")) + "</div>" : "") +
          (a.id ? '<button class="ac-link" data-open-actor="' + esc(a.id) + '">Apri la scheda</button>' : "") + "</div>";
        const b = tb.querySelector("[data-open-actor]");
        if (b) b.onclick = () => window.HORUS_actors && HORUS_actors.open(b.dataset.openActor);
      };
      let last = null;
      listeners.push(s => { const k = s.sel && s.sel.at; if (tb.isConnected && k !== last) { last = k; draw(); } });
      draw();
    },
    news(tb) {
      const draw = async () => {
        const q = newsQuery || "world";
        tb.innerHTML = '<p class="hint">' + esc(_t("Carico le notizie su «{0}»…", q === "world" ? _t("mondo") : q)) + "</p>";
        let d = {};
        try { d = await j("api/news?q=" + encodeURIComponent(q)); } catch (e) { /* */ }
        const arts = (d.articles || []).slice(0, 30);
        tb.innerHTML = (newsQuery ? '<div class="small">' + esc(_t("Notizie su «{0}»", newsQuery)) + ' <button class="ac-link" id="pw-nall">' + esc(_t("tutte")) + "</button></div>" : "") +
          (arts.length ? '<ul class="pw-news">' + arts.map((a, i) => '<li data-i="' + i + '"><b class="notr">' + esc(a.title || "") +
            '</b><span class="small notr">' + esc([a.source || a.domain, (a.seendate || a.date || "").slice(0, 16)].filter(Boolean).join(" · ")) + "</span></li>").join("") + "</ul>"
            : '<p class="hint">Nessuna notizia (rete assente?).</p>');
        tb.querySelectorAll("li").forEach(li => li.onclick = () => {
          const a = arts[+li.dataset.i]; if (typeof openReader === "function") openReader(a.url, a.title, a.source || a.domain || "");
        });
        if ($("pw-nall")) $("pw-nall").onclick = () => { newsQuery = ""; draw(); };
      };
      refreshNews = draw;
      every(900, draw);
    },
    clocks(tb) {
      const Z = [["UTC", "UTC"], ["Roma", "Europe/Rome"], ["Londra", "Europe/London"], ["New York", "America/New_York"],
        ["Mosca", "Europe/Moscow"], ["Dubai", "Asia/Dubai"], ["Pechino", "Asia/Shanghai"], ["Tokyo", "Asia/Tokyo"]];
      every(1, () => {
        const now = new Date();
        tb.innerHTML = '<div class="pw-clocks">' + Z.map(z => {
          let t = "";
          try { t = now.toLocaleTimeString([], { timeZone: z[1], hour: "2-digit", minute: "2-digit" }); } catch (e) { t = "--:--"; }
          return "<div><b class=\"notr\">" + t + "</b><span>" + esc(z[0]) + "</span></div>";
        }).join("") + "</div>";
      });
    },
    queue(tb) { const d = () => { if (tb.isConnected) renderQueue(tb, true); }; listeners.push(d); d(); },
    case(tb) {
      every(4, () => {
        const list = typeof dossier !== "undefined" ? dossier : [];
        tb.innerHTML = list.length ? '<ul class="pw-case">' + list.slice().reverse().slice(0, 30).map(e =>
          "<li><b>" + esc(typeof dossierLabel === "function" ? dossierLabel(e.type) : e.type) + '</b> <span class="notr">' + esc(e.title) + "</span></li>").join("") + "</ul>"
          : '<p class="hint">Il fascicolo aperto è vuoto. Le voci arrivano da «Aggiungi al fascicolo» e dalla coda dell\'analista.</p>';
      });
    },
    quakes(tb) {
      every(600, async () => {
        let d = {};
        try { d = await j("api/feed/quakes"); } catch (e) { /* */ }
        const q = (d.features || []).filter(f => (f.properties || {}).mag >= 4).sort((a, b) => b.properties.time - a.properties.time).slice(0, 20);
        tb.innerHTML = q.length ? '<ul class="pw-list">' + q.map(f => {
          const p = f.properties, c = f.geometry.coordinates;
          return '<li data-go="' + c[1] + "," + c[0] + '"><b>M ' + esc(p.mag) + '</b> <span class="notr">' + esc(p.place || "") + '</span> <span class="small">' + esc(hhmm(p.time / 1000)) + "</span></li>";
        }).join("") + "</ul>" : '<p class="hint">Nessun terremoto ≥ 4 nelle ultime ore.</p>';
        tb.querySelectorAll("[data-go]").forEach(li => li.onclick = () => map.flyTo(li.dataset.go.split(",").map(Number), 6));
      });
    },
    ransom(tb) {
      every(900, async () => {
        let d = {};
        try { d = await j("api/feed/ransomware"); } catch (e) { /* */ }
        const v = (d.features || []).slice(0, 25);
        tb.innerHTML = v.length ? '<ul class="pw-list">' + v.map(f => {
          const p = f.properties || {};
          return '<li><b class="notr">' + esc(p.t || "") + '</b> <span class="small notr">' + esc((p.rows || []).filter(r => r[0] === "Paese" || r[0] === "Settore").map(r => r[1]).filter(Boolean).join(" · ")) +
            "</span> " + (p.actor ? '<button class="ac-link notr" data-actor="' + esc(p.actor) + '">' + esc(p.actor) + "</button>" : "") + "</li>";
        }).join("") + "</ul>" : '<p class="hint">Nessun dato (rete assente?).</p>';
        bindAlarmButtons(tb);
      });
    },
    watches(tb) { const d = () => { if (tb.isConnected && !tb.contains(document.activeElement)) renderWatches(tb, false); }; listeners.push(d); d(); },
  };
  let refreshNews = () => {};

  // ===================================================================
  // "➜ Passa all'analista" nei fumetti della mappa e nella scheda attore
  // ===================================================================
  document.addEventListener("click", async ev => {
    const b = ev.target.closest(".pass-analyst");
    if (!b) return;
    ev.preventDefault();
    const r = await post("queue-add", { title: b.dataset.t || "?", detail: b.dataset.d || "", from: PARETE ? "parete " + PARETE : "HORUS",
      lat: b.dataset.lat ? +b.dataset.lat : undefined, lon: b.dataset.lon ? +b.dataset.lon : undefined, actor: b.dataset.actor || undefined });
    if (!ro(r)) toast(_t("Passato all'analista"));
  });
  // Sorveglianza "torna nelle notizie" dalla scheda di un gruppo
  window.HORUS_watchAdd = async function (w) {
    const r = await post("watch-add", { type: w.kind === "news" ? "news" : w.kind, q: w.q || "", label: w.label || "" });
    if (!ro(r)) toast(_t("Sorveglianza aggiunta: ti avviso io"));
  };

  // ===================================================================
  chrome();
  poll();
  if (QS.has("sala") && !PARETE) openModal(QS.get("sala") || "avvia");
  if (PARETE) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", wallMode);
    else wallMode();
  }
})();
