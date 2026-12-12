# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Helper condivisi e tema del Centro di Controllo NexusSec."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

try:
    from nxs_i18n import t as _t
except Exception:                       # noqa: BLE001
    def _t(chiave, **kw):               # ripiego: mostra la chiave
        return chiave

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gio", "2.0")
from gi.repository import Gtk, Gdk, GLib, Gio  # noqa: E402

HOME = Path(os.path.expanduser("~"))

# Palette Nebula
COL_BG = "#050a14"
COL_PANEL = "#0a1a26"
COL_ACCENT = "#00e5ff"
COL_TEXT = "#c8f5ff"
COL_DIM = "#5a8a9a"
COL_BORDER = "#1a3a52"
COL_ALERT = "#ff5a8a"

CSS = b"""
window, .background, dialog { background-color: #050a14; color: #c8f5ff; }
/* Viewport (dentro gli ScrolledWindow) trasparente: senza, userebbe il colore
   "base" del tema (bianco) e le viste scrollabili apparirebbero bianche. */
viewport { background-color: transparent; }
/* Font dell'interfaccia (inclusi in /usr/share/fonts/nexussec): titoli ed
   etichette in Chakra Petch (look "tech" del mockup), meta in IBM Plex Mono. */
.nxs-headerbar label.title, .nxs-section, .nxs-key, .nxs-card-title,
.nxs-tile label, frame > label, .nxs-primary, .nxs-primary label {
  font-family: "Chakra Petch", "DejaVu Sans", sans-serif;
}
.nxs-headerbar label.subtitle, .nxs-footer {
  font-family: "IBM Plex Mono", monospace;
}
.nxs-section {
  color: #00e5ff; font-weight: bold; font-size: 11pt;
  padding: 10px 4px 6px 4px; border-bottom: 1px solid #1a3a52; margin-bottom: 8px;
}
.nxs-tile {
  background-color: #0a1422; color: #c8f5ff;
  border: 1px solid #12202e; border-radius: 12px;
  padding: 14px; min-width: 110px; min-height: 96px;
  transition: background-color 120ms ease, border-color 120ms ease;
}
.nxs-tile:hover { background-color: rgba(0,229,255,0.10); border-color: #00e5ff; }
.nxs-tile:active, .nxs-tile:focus { background-color: rgba(0,229,255,0.18); border-color: #00e5ff; }
.nxs-tile label { color: #c8f5ff; font-size: 9pt; }
/* dentro una scheda il testo dei PULSANTI prende il colore del pulsante: la
   regola sopra lo forzava chiaro anche sui pulsanti principali a fondo pieno
   (accent), dove diventava illeggibile (es. "Connetti" in Gestione Bluetooth) */
.nxs-tile button label { color: inherit; }
.nxs-tile-badge { background-color: rgba(0,229,255,0.14); border-radius: 9px;
  padding: 7px; min-width: 20px; min-height: 20px; }
.nxs-tile-badge image { color: #00e5ff; }
.nxs-headerbar {
  background-color: #0a1a26; color: #c8f5ff;
  border-bottom: 1px solid #00e5ff; padding: 8px 14px;
}
.nxs-headerbar label.title { color: #00e5ff; font-weight: bold; font-size: 12pt; }
.nxs-headerbar label.subtitle { color: #5a8a9a; font-size: 9pt; }
/* Eyebrow: marchietto "NexusSec" discreto in cima all'header (mono, accent). */
.nxs-eyebrow { color: #35d0e0; font-family: "IBM Plex Mono", monospace;
  font-size: 8pt; margin-bottom: 2px; }
.nxs-footer {
  background-color: #050a14; color: #5a8a9a;
  border-top: 1px solid #1a3a52; padding: 6px 12px; font-size: 8pt;
}
.nxs-key { color: #00e5ff; font-weight: bold; font-size: 11pt; }
.nxs-val { color: #c8f5ff; font-size: 11pt; }
.nxs-card {
  background-color: #0a1422; border: 1px solid #12202e;
  border-radius: 12px; padding: 14px; margin: 4px;
}
.nxs-card-title { color: #00e5ff; font-weight: bold; }
textview, textview text {
  background-color: #050a14; color: #c8f5ff;
  font-family: monospace; caret-color: #00e5ff;
}
textview text selection { background-color: #00e5ff; color: #050a14; }
button {
  background-image: none; background-color: #0d1622; color: #c8f5ff;
  border: 1px solid #17293a; border-radius: 9px; padding: 7px 16px;
  transition: background-color 120ms ease, border-color 120ms ease;
}
button:hover { border-color: #00e5ff; background-color: #12202e; }
button:active, button:checked { background-color: #00e5ff; color: #050a14; }
button.nxs-primary { background-color: #00334a; border-color: #00e5ff; color: #00e5ff; }
button.nxs-primary:hover { background-color: #00475f; }
/* Pulsanti DISATTIVATI riconoscibili (2026-11-21): prima un pulsante primario
   disattivato (es. "Monta sola lettura" sulla persistenza) sembrava cliccabile. */
button:disabled, button.nxs-primary:disabled { opacity: 0.4; }
button.nxs-primary:disabled { background-color: #0a1a26; border-color: #1a3a52; color: #5a8a9a; }
entry {
  background-color: #070f1a; color: #c8f5ff;
  border: 1px solid #17293a; border-radius: 9px; caret-color: #00e5ff; padding: 6px 12px;
}
entry:focus { border-color: #00e5ff; }
treeview {
  background-color: #050a14; color: #c8f5ff;
}
treeview:selected { background-color: #00334a; color: #00e5ff; }
treeview header button {
  background-color: #0a1a26; color: #00e5ff; border: none;
  border-bottom: 1px solid #1a3a52; border-radius: 0; font-weight: bold;
}
progressbar > trough { background-color: #0a1422; border: 1px solid #17293a;
  min-height: 12px; border-radius: 7px; }
progressbar > trough > progress { background-color: #00e5ff; border-radius: 7px; }
progressbar.nxs-warn > trough > progress { background-color: #ffaa00; }
progressbar.nxs-alert > trough > progress { background-color: #ff5a8a; }
levelbar block.filled { background-color: #00e5ff; }
notebook header { background-color: #0a1a26; }
notebook tab { background-color: transparent; color: #5a8a9a; padding: 6px 12px;
  margin: 2px 1px 0 1px; border-radius: 8px 8px 0 0; }
notebook tab:hover { background-color: #101b28; color: #c8f5ff; }
notebook tab:checked { color: #00e5ff; background-color: #0d1622;
  box-shadow: inset 0 -2px #00e5ff; }
switch { background-color: #0a1422; border: 1px solid #17293a; border-radius: 13px; }
switch:checked { background-color: #00334a; border-color: #00e5ff; }
switch slider { background-color: #5a8a9a; border-radius: 50%; }
switch:checked slider { background-color: #00e5ff; }
radiobutton, checkbutton { color: #c8f5ff; }
combobox { color: #c8f5ff; }
frame { border-radius: 12px; }
frame > border { border: 1px solid #17293a; border-radius: 12px; }
frame > label { color: #00e5ff; font-weight: bold; }
spinner { color: #00e5ff; }

/* ---- Pannello inferiore stile MATE (nxs-panel) ---- */
.nxs-panel {
  background-color: #0a1a26;
  border-top: 1px solid #1a3a52;
}
.nxs-panel.nxs-panel-top { border-top: none; border-bottom: 1px solid #1a3a52; }
.nxs-panel button {
  background-color: transparent; background-image: none;
  border: 1px solid transparent; border-radius: 3px;
  color: #c8f5ff; padding: 2px 10px; margin: 3px 1px;
}
.nxs-panel button:hover { background-color: rgba(0,229,255,0.10); border-color: #1a3a52; }
.nxs-panel button:active { background-color: rgba(0,229,255,0.20); }
/* Icone simboliche monocrome in cyan Nebula */
.nxs-panel button image { color: #00e5ff; -gtk-icon-style: symbolic; }
.nxs-panel button.nxs-icon { padding: 3px 5px; margin: 2px 0px; }
.nxs-panel button.nxs-icon:hover image { color: #c8f5ff; }
.nxs-panel button.nxs-menu { color: #00e5ff; font-weight: bold; padding: 2px 12px; }
.nxs-panel button.nxs-menu image { color: #00e5ff; }
.nxs-panel button.nxs-launcher { padding: 2px 8px; }
.nxs-panel button.nxs-task {
  color: #5a8a9a; padding: 2px 12px; margin: 3px 1px;
}
.nxs-panel button.nxs-task:hover { color: #c8f5ff; }
.nxs-panel button.nxs-task-active {
  color: #00e5ff; background-color: rgba(0,229,255,0.12);
  border-color: #1a3a52;
}
/* Pager desktop virtuali (workspaces) */
.nxs-panel button.nxs-pager-btn {
  color: #5a8a9a; padding: 1px 8px; margin: 4px 1px; font-size: 9pt;
  min-width: 20px; border: 1px solid #163040; border-radius: 6px;
}
.nxs-panel button.nxs-pager-btn:hover { color: #c8f5ff; }
.nxs-panel button.nxs-pager-active {
  color: #050a14; background-color: #00e5ff; border-color: #00e5ff;
  font-weight: bold;
}
.nxs-panel label.nxs-clock { color: #c8f5ff; font-size: 10pt; padding: 0 6px; }
.nxs-panel label.nxs-clock-date { color: #5a8a9a; font-size: 8pt; padding: 0 6px; }
.nxs-panel separator { background-color: #1a3a52; margin: 5px 4px; }
/* Menu a comparsa del pulsante NexusSec */
menu, .menu, menu.background {
  background-color: #0a1a26; color: #c8f5ff; border: 1px solid #1a3a52;
}
menu menuitem { padding: 6px 14px; }
menu menuitem:hover { background-color: rgba(0,229,255,0.14); color: #00e5ff; }
menu separator { background-color: #1a3a52; }

/* Popup del pannello come finestre toplevel (menu start, calendario) */
.nxs-popup, .nxs-popup.background {
  background-color: #0a1a26; border: 1px solid #1a3a52;
}

/* Menu NexusSec con banda verticale stile Windows */
popover.nxs-startmenu, popover.nxs-startmenu.background {
  background-color: #0a1a26; border: 1px solid #1a3a52; padding: 0;
}
popover.nxs-startmenu > arrow {
  background-color: #00334a; border: 1px solid #1a3a52;
}
.nxs-menu-strip {
  background-image: linear-gradient(to top, #03070f, #00334a 45%, #00e5ff);
  border-right: 1px solid #1a3a52;
  padding: 10px 6px;
}
.nxs-menu-strip label.brand {
  color: #eafcff; font-weight: bold; font-size: 14pt;
  text-shadow: 0 1px 2px rgba(0,0,0,0.6);
}
.nxs-menu-strip label.brand-sub {
  color: #dff6ff; font-weight: bold; font-size: 9pt;
  text-shadow: 0 1px 2px rgba(0,0,0,0.7);
}
.nxs-startmenu-list { padding: 6px; }
button.nxs-menu-item {
  background-color: transparent; background-image: none;
  border: 1px solid transparent; border-radius: 3px;
  color: #c8f5ff; padding: 7px 16px 7px 10px; margin: 1px 2px;
}
button.nxs-menu-item label { color: #c8f5ff; }
button.nxs-menu-item image { color: #00e5ff; }
button.nxs-menu-item:hover {
  background-color: rgba(0,229,255,0.14); border-color: #1a3a52;
}
button.nxs-menu-item:hover label { color: #00e5ff; }
.nxs-startmenu-list separator { background-color: #1a3a52; margin: 4px 6px; }

/* Ricerca strumenti in cima al menu start */
entry.nxs-menu-search {
  background-color: #050a14; color: #c8f5ff;
  border: 1px solid #1a3a52; border-radius: 3px;
  margin: 6px 8px 2px 8px; padding: 4px 6px;
}
entry.nxs-menu-search:focus { border-color: #00e5ff; }
entry.nxs-menu-search image { color: #5a8a9a; }

/* Intestazione di categoria nella lista tool: banda di sezione con marcatore
   accent a sinistra e lieve gradiente (NB: niente text-transform/letter-spacing
   = proprieta' GTK4, in GTK3 fanno fallire il parser CSS). */
label.nxs-menu-cat {
  color: #5a8a9a; font-size: 10px; font-weight: bold;
  padding: 8px 10px 2px 12px;
}
button.nxs-menu-cat {
  background-image: linear-gradient(to right, rgba(0,229,255,0.06), rgba(0,229,255,0));
  border: none; border-left: 2px solid #1a3a52; box-shadow: none;
  padding: 7px 10px 7px 12px; margin: 3px 4px 1px 4px;
  color: #7fb0c2; font-size: 10px; font-weight: bold;
}
button.nxs-menu-cat:hover {
  background-image: linear-gradient(to right, rgba(0,229,255,0.16), rgba(0,229,255,0));
  border-left-color: #00e5ff; color: #00e5ff;
}
/* Righe-tool (e app): rientrate sotto la categoria, con barra accent all'hover
   e sfondo tenue, per una lista piu' leggibile e curata. */
button.nxs-tool-item {
  padding-left: 26px; margin: 1px 4px 1px 8px;
  border-left: 2px solid transparent; border-radius: 0 3px 3px 0;
}
button.nxs-tool-item:hover {
  border-left-color: #00e5ff; background-color: rgba(0,229,255,0.12);
}
button.nxs-tool-item label { font-size: 10.5px; }
/* Pallino di stato del tool: verde=installato, ambra=da scaricare, grigio=ignoto */
label.nxs-tool-dot { font-size: 11px; margin-left: 6px; }
label.nxs-tool-dot.ok { color: #4be38a; text-shadow: 0 0 4px rgba(75,227,138,0.6); }
label.nxs-tool-dot.todo { color: #e5b34b; text-shadow: 0 0 4px rgba(229,179,75,0.5); }
label.nxs-tool-dot.unknown { color: #5a8a9a; }
/* Lo scroller del menu non deve disegnare un fondo opaco sopra il popup */
.nxs-startmenu-scroll, .nxs-startmenu-scroll viewport {
  background-color: transparent; border: none;
}

/* Pulsante orologio + calendario a comparsa (stile MATE) */
.nxs-panel button.nxs-clock-btn { padding: 1px 8px; margin: 2px 1px; }
.nxs-calbox { padding: 6px; }
calendar.nxs-calendar {
  background-color: #0a1a26; color: #c8f5ff;
  border: 1px solid #1a3a52; padding: 4px;
}
calendar.nxs-calendar:selected {
  background-color: #00e5ff; color: #050a14; border-radius: 3px;
}
calendar.nxs-calendar.header { color: #00e5ff; font-weight: bold; }
calendar.nxs-calendar.button { color: #00e5ff; }
calendar.nxs-calendar.highlight { color: #00e5ff; }
calendar.nxs-calendar:indeterminate { color: #5a8a9a; }

/* Righe regolazione ora/data/fuso nel popup dell'orologio */
.nxs-dt-row { padding: 2px 2px; }
.nxs-dt-row label { color: #5a8a9a; font-size: 9pt; padding: 0 2px; }
.nxs-dt-row spinbutton, .nxs-dt-row combobox {
  background-color: #0a1a26; color: #c8f5ff;
  border: 1px solid #1a3a52; min-height: 20px;
}
.nxs-dt-row spinbutton entry { background-color: #0a1a26; color: #c8f5ff; }
.nxs-dt-row button.nxs-menu-item { padding: 1px 8px; }

/* Applet monitor risorse (mini-grafici CPU/RAM/Rete) */
.nxs-loadmon { padding: 0 2px; margin: 2px 1px; }

/* File manager nxs-files (dal 2026-12-12, portato da Vesper) */
list.nxs-fm-places, list.nxs-fm-places row { background-color: #070f1a; }
/* viste a icone/elenco: senza regole GTK usa il "base" BIANCO del tema */
.nxs-fm scrolledwindow, .nxs-fm scrolledwindow > viewport { background-color: #050a14; }
.nxs-fm iconview, .nxs-fm .view, .nxs-fm treeview.view, .nxs-fm list, .nxs-fm list row {
  background-color: #050a14; color: #c8f5ff; }
.nxs-fm iconview:selected, .nxs-fm iconview .cell:selected, .nxs-fm .view:selected,
.nxs-fm treeview.view:selected, .nxs-fm list row:selected {
  background-color: #00334a; color: #00e5ff; }
.nxs-fm list.nxs-fm-places, .nxs-fm list.nxs-fm-places row { background-color: #070f1a; }
menu label.nxs-fm-menu-head { color: #5a8a9a; font-size: 8pt; font-weight: bold;
  padding: 2px 2px 4px 2px; }
menu label.nxs-fm-menu-title { color: #00e5ff; font-weight: bold; padding: 5px 0 6px 0;
  background-color: rgba(0,0,0,0.28); border-radius: 6px; }
"""

# Stato DISATTIVATO dei pulsanti, sopra ogni skin (vedi apply_css). Solo
# proprieta' GTK3 (opacity, -gtk-icon-effect): niente CSS web/GTK4.
DISABLED_CSS = b"""
button:disabled, button.nxs-primary:disabled {
    opacity: 0.38; box-shadow: none; background-image: none;
}
button:disabled image { -gtk-icon-effect: dim; }
"""

# Stile SOBRIO del Centro di Controllo e delle sue finestre (2026-12-05,
# prima/dopo approvato dall'utente). Vale per le finestre con la classe
# .nxs-sobrio (main.build_window e panel_window); priorita' +7, sopra skin e
# stile finestre, cosi' vale con ogni scelta. Scelta in ~/.config/nxs/cc-style:
# "sobrio" (predefinito) o "hud" (lo stile di prima). L'accento e' quello del
# profilo, attenuato verso il grigio. Barra e desktop NON sono toccati.
CC_STYLE_FILE = HOME / ".config" / "nxs" / "cc-style"
_sobrio_prov = None


def cc_style() -> str:
    try:
        v = CC_STYLE_FILE.read_text().strip()
    except OSError:
        v = ""
    return "hud" if v == "hud" else "sobrio"


def set_cc_style(v: str) -> None:
    CC_STYLE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CC_STYLE_FILE.write_text(("hud" if v == "hud" else "sobrio") + "\n")
    apply_sobrio_live()


def _accento_tenue() -> str:
    acc = "#00e5ff"
    try:
        from nxs_profiles import model            # import morbido
        acc = model.accent() or acc
    except Exception:                              # noqa: BLE001
        pass
    try:
        h = acc.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        r, g, b = ((c + t) // 2 for c, t in zip((r, g, b), (0x9f, 0xb0, 0xc0)))
        return "#%02x%02x%02x" % (r, g, b)
    except (ValueError, TypeError):
        return "#4fc3d9"


def _sobrio_css(ac: str) -> bytes:
    w = "window.nxs-sobrio"
    regole = """
{w}, {w} dialog {{ background-color:#0b1118; background-image:none; color:#d5dde5; }}
{w} label, {w} button, {w} entry, {w} combobox, {w} checkbutton, {w} radiobutton,
{w} notebook tab, {w} treeview {{ font-family:"DejaVu Sans", sans-serif; }}
{w} textview, {w} textview text {{ font-family:monospace; }}
{w} .nxs-headerbar {{ background-color:#0e1620; background-image:none; color:#e6edf3;
  border-bottom:1px solid #1c2733; box-shadow:none; padding:12px 18px; }}
{w} .nxs-headerbar label.title {{ color:#e6edf3; font-size:14pt; font-weight:bold; }}
{w} .nxs-headerbar label.subtitle {{ color:#7d8b99; font-size:9pt; }}
{w} .nxs-section {{ color:#7d8b99; font-size:8pt; font-weight:bold; border-bottom:none;
  padding:0; margin-top:6px; }}
{w} .nxs-key, {w} .nxs-card-title, {w} frame > label {{ color:#9fb0c0; }}
{w} .nxs-val {{ color:#d5dde5; }}
{w} .nxs-card, {w} .nxs-tile {{ background-color:#111a23; background-image:none; color:#d5dde5;
  border:1px solid #18222d; border-radius:8px; box-shadow:none; }}
{w} .nxs-tile:hover {{ background-color:#15212c; border-color:#2a3a4a; }}
{w} .nxs-tile:focus {{ border-color:{ac}; }}
{w} .nxs-tile image, {w} .nxs-tile-badge image {{ color:#9fb0c0; }}
{w} .nxs-tile:hover image {{ color:{ac}; }}
{w} .nxs-tile-badge {{ background-color:transparent; background-image:none; box-shadow:none; }}
{w} .nxs-tile-title {{ color:#e6edf3; font-size:10pt; }}
{w} .nxs-tile-desc {{ color:#7d8b99; font-size:8pt; }}
{w} button {{ background-color:#141e28; background-image:none; color:#d5dde5;
  border:1px solid #22303e; border-radius:6px; box-shadow:none; text-shadow:none; }}
{w} button label {{ color:#d5dde5; }}
{w} button image {{ color:#9fb0c0; }}
{w} button:hover {{ background-color:#1a2632; border-color:#34465a; box-shadow:none; }}
{w} button.nxs-primary {{ background-color:#132531; border-color:{ac}; }}
{w} button.nxs-primary label, {w} button.nxs-primary image {{ color:#e6edf3; }}
{w} button:active, {w} button:checked {{ background-color:{ac}; border-color:{ac}; }}
{w} button:active label, {w} button:checked label, {w} button:active image,
{w} button:checked image {{ color:#06121a; }}
{w} button.nxs-tile {{ background-color:#111a23; border-color:#18222d; }}
{w} button.nxs-tile:hover {{ background-color:#15212c; border-color:#2a3a4a; }}
{w} entry {{ background-color:#0e1620; background-image:none; color:#d5dde5;
  border:1px solid #22303e; border-radius:6px; box-shadow:none; caret-color:{ac}; }}
{w} entry:focus {{ border-color:{ac}; }}
{w} switch {{ background-color:#141e28; background-image:none; border:1px solid #22303e; }}
{w} switch:checked {{ background-color:#132531; border-color:{ac}; }}
{w} switch slider {{ background-color:#7d8b99; background-image:none; box-shadow:none; }}
{w} switch:checked slider {{ background-color:{ac}; }}
{w} progressbar > trough {{ background-color:#141e28; border:1px solid #22303e; }}
{w} progressbar > trough > progress, {w} levelbar block.filled {{ background-color:{ac}; background-image:none; }}
{w} notebook header {{ background-color:#0e1620; border-color:#1c2733; }}
{w} notebook tab {{ color:#7d8b99; background-color:transparent; box-shadow:none; }}
{w} notebook tab:checked {{ color:#e6edf3; box-shadow:inset 0 -2px {ac}; }}
{w} notebook tab label {{ color:inherit; }}
{w} treeview, {w} textview, {w} textview text {{ background-color:#0e1620; color:#d5dde5; }}
{w} treeview:selected {{ background-color:#1d2c3a; color:#e6edf3; }}
{w} treeview header button {{ background-color:#0e1620; color:#9fb0c0; border-color:#1c2733; }}
{w} scrollbar slider {{ background-color:#2a3a4a; }}
{w} .nxs-footer {{ background-color:#0e1620; background-image:none; color:#5f6d7a;
  border-top:1px solid #1c2733; }}
{w} separator {{ background-color:#1c2733; }}
""".format(w=w, ac=ac)
    return regole.encode()


# Solo DISPOSIZIONE (niente colori): vale con qualunque skin. Con una skin
# coordinata (Chiaro, Nord...) i colori li decide la skin, come prima.
_SOBRIO_STRUTTURA = b"""
window.nxs-sobrio .nxs-tile { padding:10px 12px; min-height:0; min-width:0; }
window.nxs-sobrio .nxs-tile-title { font-size:10pt; }
window.nxs-sobrio .nxs-tile-desc { font-size:8pt; opacity:0.72; }
window.nxs-sobrio .nxs-section { font-size:8pt; font-weight:bold; }
"""


def _sobrio_colori_ok() -> bool:
    """I colori sobri valgono SOLO con la skin "Segui il profilo", una famiglia
    di tema SCURA (macOS scuro predefinito o Core) e senza il vetro reale (aero). Con una skin coordinata
    o col vetro reale i colori restano quelli scelti dall'utente (2026-12-05:
    col tema coordinato Chiaro il sobrio a +7 copriva tutto di scuro)."""
    try:
        from nxs_cc import paneltheme
        if paneltheme.get_theme() != "profile":
            return False
    except Exception:                    # noqa: BLE001
        pass
    try:
        from nxs_profiles import model
        if model.get_window_style() == "aero":
            return False
        # famiglie chiare (macOS chiaro, Retro, Cards): colori del tema scelto
        if model.theme_family() not in ("mac-scuro", "core"):
            return False
    except Exception:                    # noqa: BLE001
        pass
    return True


def apply_sobrio_live() -> None:
    """(Ri)carica lo stile sobrio: vuoto con lo stile "hud"; solo disposizione
    con una skin coordinata; disposizione + colori sobri con "Segui il profilo"."""
    global _sobrio_prov
    scr = Gdk.Screen.get_default()
    if scr is None:
        return
    if _sobrio_prov is not None:
        try:
            Gtk.StyleContext.remove_provider_for_screen(scr, _sobrio_prov)
        except Exception:                # noqa: BLE001
            pass
        _sobrio_prov = None
    if cc_style() == "hud":
        _reset_widgets_kick()
        return
    try:
        p = Gtk.CssProvider()
        css = _SOBRIO_STRUTTURA
        if _sobrio_colori_ok():
            css += _sobrio_css(_accento_tenue())
        p.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(
            scr, p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 7)
        _sobrio_prov = p
    except Exception:                    # noqa: BLE001
        import sys
        print("[nxs] stile sobrio non applicato:", sys.exc_info()[1], file=sys.stderr)
    _reset_widgets_kick()


_css_done = False


# Accent del profilo: CSS opzionale generato da nxs_profiles (model.write_accent_css).
ACCENT_CSS_FILE = HOME / ".config" / "nxs" / "accent.css"
# Stile finestre (flat/vetro/telaio): CSS generato da nxs_profiles, sopra l'accent.
WINDOW_STYLE_CSS_FILE = HOME / ".config" / "nxs" / "window-style.css"

# Provider accent tracciato per il reload a caldo (vedi apply_accent_live).
_accent_prov = None
_accent_mon = None
_accent_reloading = False

# Skin colore del pannello (barra + menu + popup), indipendente dal profilo.
# Vedi nxs_cc.paneltheme. Il file di scelta e' sorvegliato per il reload a caldo.
PANEL_THEME_CONF = HOME / ".config" / "nxs" / "panel-theme"
_paneltheme_prov = None
_paneltheme_mon = None
_paneltheme_reloading = False


def apply_css() -> None:
    global _css_done
    if _css_done:
        return
    prov = Gtk.CssProvider()
    # Difensivo: un errore nel CSS NON deve mai far crashare il pannello/le app
    # (in GTK3 load_from_data SOLLEVA su CSS non valido). Se fallisce, l'app
    # resta funzionante col tema GTK di default.
    try:
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), prov,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    except Exception:                    # noqa: BLE001
        import sys
        print("[nxs] CSS non applicato (parse error):", sys.exc_info()[1],
              file=sys.stderr)
    # Override accent del profilo attivo (priorita' piu' alta del tema base).
    # Ricaricato A CALDO se il file cambia: cosi' le finestre gia' aperte
    # (es. il Centro di Controllo) cambiano colore al cambio profilo senza
    # chiudere/riaprire.
    apply_accent_live()
    _install_accent_monitor()
    # Stile finestre (flat/vetro/telaio): caricato come UNICO provider tracciato
    # (sopra l'accent), cosi' un cambio stile lo rimuove e rimpiazza in modo
    # pulito (prima il provider d'avvio restava e i cambi non si vedevano).
    apply_window_style_live()
    # Skin del pannello: caricata SOPRA l'accent (APPLICATION+2), cosi' una skin
    # a palette fissa vince sull'accent del profilo (barra indipendente). La
    # skin "profile" non e' un file: niente provider -> resta base+accent.
    apply_panel_theme_live()
    _install_paneltheme_monitor()
    # Pulsanti DISATTIVATI (2026-12-05): accent, stile finestre e skin ridipingono
    # i pulsanti con priorita' piu' alta del CSS base, coprendo la sua regola
    # :disabled -> un pulsante spento sembrava cliccabile (es. "Installa" negli
    # Aggiornamenti). Questo piccolo foglio sta SOPRA tutti (+6) e tocca solo lo
    # stato :disabled, quindi vale con ogni skin/stile/profilo.
    try:
        dp = Gtk.CssProvider()
        dp.load_from_data(DISABLED_CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), dp,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 6)
    except Exception:                    # noqa: BLE001
        pass
    apply_sobrio_live()
    # Icona predefinita di TUTTE le finestre NexusSec: il logo (esagono + N).
    # Openbox la mostra nella barra del titolo, a destra (titleLayout ...N).
    try:
        Gtk.Window.set_default_icon_from_file("/usr/local/share/nexussec/nxs-logo-64.png")
    except Exception:                    # noqa: BLE001
        pass
    _css_done = True


def apply_panel_theme_live() -> None:
    """Applica/ricarica a caldo la skin del pannello scelta in ~/.config/nxs/
    panel-theme. Sostituisce il provider precedente, cosi' un cambio skin si
    vede subito su barra e menu gia' aperti."""
    global _paneltheme_prov, _paneltheme_reloading
    if _paneltheme_reloading:
        return
    _paneltheme_reloading = True
    try:
        from nxs_cc import paneltheme
        scr = Gdk.Screen.get_default()
        if scr is None:
            return
        if _paneltheme_prov is not None:
            try:
                Gtk.StyleContext.remove_provider_for_screen(scr, _paneltheme_prov)
            except Exception:            # noqa: BLE001
                pass
            _paneltheme_prov = None
        p = paneltheme.css_path(paneltheme.get_theme())
        if p is not None:
            try:
                pv = Gtk.CssProvider()
                pv.load_from_path(str(p))
                # Priorita' +4: DEVE stare SOPRA lo stile finestre (window-style
                # a +3). window-style imposta `window { background }` generico, che
                # colpisce anche la FINESTRA del menu (una Gtk.Window .nxs-popup):
                # a +2 lo sfondo scuro dello stile vinceva sullo sfondo della skin
                # -> nella skin "Chiaro" il menu restava scuro col testo scuro
                # (illeggibile). A +4 la skin del pannello/menu prevale come deve.
                Gtk.StyleContext.add_provider_for_screen(
                    scr, pv, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 4)
                _paneltheme_prov = pv
            except Exception:            # noqa: BLE001
                import sys
                print("[nxs] skin pannello non applicata:", sys.exc_info()[1],
                      file=sys.stderr)
        apply_sobrio_live()
        _reset_widgets_kick()
        try:
            GLib.idle_add(_reset_widgets_kick)
        except Exception:                # noqa: BLE001
            pass
    finally:
        _paneltheme_reloading = False


def _on_paneltheme_changed(mon, _file, _other, etype) -> None:
    if etype in (Gio.FileMonitorEvent.CHANGED,
                 Gio.FileMonitorEvent.CHANGES_DONE_HINT,
                 Gio.FileMonitorEvent.CREATED,
                 Gio.FileMonitorEvent.MOVED):
        try:
            GLib.idle_add(apply_panel_theme_live)
        except Exception:                # noqa: BLE001
            pass


def _install_paneltheme_monitor() -> None:
    """Sorveglia il file di scelta skin: ogni processo GTK NexusSec che ha
    chiamato apply_css cambia skin da solo quando la scelta cambia."""
    global _paneltheme_mon
    if _paneltheme_mon is not None:
        return
    try:
        f = Gio.File.new_for_path(str(PANEL_THEME_CONF))
        mon = f.monitor_file(Gio.FileMonitorFlags.NONE, None)
        if mon is None:
            return
        mon.connect("changed", _on_paneltheme_changed)
        _paneltheme_mon = mon
    except Exception:                    # noqa: BLE001
        _paneltheme_mon = None


def apply_accent_live() -> None:
    """Ricarica accent.css a caldo (dopo un cambio di profilo), sostituendo il
    provider accent precedente. Senza questo la finestra del Centro di Controllo
    gia' aperta resterebbe col colore vecchio finche' non si chiude e riapre."""
    global _accent_prov, _accent_reloading
    if _accent_reloading:
        return
    _accent_reloading = True
    try:
        scr = Gdk.Screen.get_default()
        if scr is None:
            return
        if _accent_prov is not None:
            try:
                Gtk.StyleContext.remove_provider_for_screen(scr, _accent_prov)
            except Exception:            # noqa: BLE001
                pass
            _accent_prov = None
        if ACCENT_CSS_FILE.exists():
            try:
                ap = Gtk.CssProvider()
                ap.load_from_path(str(ACCENT_CSS_FILE))
                Gtk.StyleContext.add_provider_for_screen(
                    scr, ap, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
                _accent_prov = ap
            except Exception:            # noqa: BLE001
                pass
        apply_sobrio_live()
        # Ristila SUBITO i widget gia' realizzati (vedi _reset_widgets_kick):
        # una volta a giro corrente e una a idle.
        _reset_widgets_kick()
        try:
            GLib.idle_add(_reset_widgets_kick)
        except Exception:                # noqa: BLE001
            pass
    finally:
        _accent_reloading = False


def _on_accent_file_changed(mon, _file, _other, etype) -> None:
    """Il file accent.css e' cambiato (profilo appena applicato): riaggiorna i
    colori delle finestre gia' aperte. Il guard in apply_accent_live evita
    doppioni quando arrivano piu' eventi insieme."""
    if etype in (Gio.FileMonitorEvent.CHANGED,
                 Gio.FileMonitorEvent.CHANGES_DONE_HINT,
                 Gio.FileMonitorEvent.CREATED,
                 Gio.FileMonitorEvent.MOVED):
        try:
            GLib.idle_add(apply_accent_live)
        except Exception:                # noqa: BLE001
            pass


def _install_accent_monitor() -> None:
    """Sorveglia accent.css: se il profilo cambia mentre le app sono aperte,
    ogni processo GTK NexusSec che ha chiamato apply_css si ricolora da solo."""
    global _accent_mon
    if _accent_mon is not None:
        return
    try:
        f = Gio.File.new_for_path(str(ACCENT_CSS_FILE))
        mon = f.monitor_file(Gio.FileMonitorFlags.NONE, None)
        if mon is None:
            return
        mon.connect("changed", _on_accent_file_changed)
        _accent_mon = mon
    except Exception:                    # noqa: BLE001
        _accent_mon = None


# ---- Reload schermi al volo (cambio monitor/risoluzione) ----
# nxs-screens tocca questo file dopo ogni modifica (mirror/extend/only/mode/
# primary). Pannello e Centro di Controllo lo ascoltano per riposizionare
# barre e finestre sul monitor attivo: xrandr --off/--primary spesso NON
# scatena "monitors-changed" di GTK, quindi senza questo le barre restano
# sul monitor spento e le finestre non si ricentrano.
SCREENS_REFRESH_FILE = HOME / ".cache" / "nxs" / "screens-refresh"

_refresh_mon = None


def install_screens_refresh_monitor(cb) -> None:
    """Installa UNA volta per processo un monitor sul file di refresh scritto da
    nxs-screens. Quando scatta chiama cb (via idle, dopo che il file e'
    completamente scritto)."""
    global _refresh_mon
    if _refresh_mon is not None:
        return
    try:
        f = Gio.File.new_for_path(str(SCREENS_REFRESH_FILE))
        mon = f.monitor_file(Gio.FileMonitorFlags.NONE, None)
        if mon is None:
            return
        def _on_refresh(mon, _file, _other, etype):
            if etype in (Gio.FileMonitorEvent.CHANGED,
                         Gio.FileMonitorEvent.CHANGES_DONE_HINT,
                         Gio.FileMonitorEvent.CREATED,
                         Gio.FileMonitorEvent.MOVED):
                try:
                    GLib.idle_add(cb)
                except Exception:            # noqa: BLE001
                    pass
        mon.connect("changed", _on_refresh)
        _refresh_mon = mon
    except Exception:                        # noqa: BLE001
        _refresh_mon = None


def center_win_on_screen(win) -> None:
    """Centra una finestra sul monitor dove sta (o su quello primario se e'
    rimasta su un monitor appena spento). Serve dopo un cambio schermi, quando
    la finestra del Centro di Controllo era su un output ora spento."""
    scr = Gdk.Screen.get_default()
    if scr is None:
        return
    try:
        gw = win.get_window()
        if gw is not None:
            mon = scr.get_monitor_at_window(gw)
        else:
            mon = scr.get_primary_monitor()
        if mon < 0 or mon >= scr.get_n_monitors():
            mon = scr.get_primary_monitor()
        g = scr.get_monitor_geometry(mon)
        w, h = win.get_size()
        win.move(g.x + max(0, (g.width - w) // 2), g.y + max(0, (g.height - h) // 2))
    except Exception:                        # noqa: BLE001
        pass


def center_toplevel_windows() -> bool:
    """Centra tutte le finestre visibili di QUESTO processo (le viste del
    Centro di Controllo). Ritorna False per GLib.idle_add."""
    try:
        for w in Gtk.Window.list_toplevels():
            if w.get_visible() and not w.get_decorated():
                continue                     # popup del pannello: niente da centrare
            if w.get_visible():
                center_win_on_screen(w)
    except Exception:                        # noqa: BLE001
        pass
    return False


_live_style_prov = None


def _ensure_window_style_css() -> None:
    """Se window-style.css non esiste ancora su disco (es. profilo mai
    applicato, oppure primo avvio prima che `nxs-tool apply` scriva i CSS), lo
    generiamo al volo con lo stile scelto (default 'vetro'). Senza questo file
    lo stile finestre semplicemente NON si vedrebbe: e' la causa n.1 del
    sintomo "la grafica sulle finestre non si vede per nulla"."""
    if WINDOW_STYLE_CSS_FILE.exists():
        return
    try:
        from nxs_profiles import model            # import morbido
        model.write_window_style_css()
    except Exception:                              # noqa: BLE001
        pass


def _reset_widgets_kick() -> bool:
    """Forza GTK a ri-applicare lo stile a TUTTI i widget gia' realizzati.
    Necessario perche' il provider viene aggiunto quando la finestra e' gia'
    disegnata: GTK non ristila i widget realizzati finche' non cambia stato
    (es. perdita del focus -> :backdrop). Senza questo, lo stile appare solo
    dopo aver aperto una seconda finestra (sintomo riportato dall'utente).
    Ritorna False per non ripetersi (uso con GLib.idle_add)."""
    scr = Gdk.Screen.get_default()
    if scr is not None:
        try:
            Gtk.StyleContext.reset_widgets(scr)
        except Exception:                # noqa: BLE001
            pass
    return False


def apply_window_style_live() -> None:
    """Ricarica window-style.css a caldo (dopo un cambio di stile), sostituendo
    l'eventuale provider live precedente cosi' la finestra corrente si aggiorna
    subito senza riavvio."""
    global _live_style_prov
    scr = Gdk.Screen.get_default()
    if scr is None:
        return
    if _live_style_prov is not None:
        try:
            Gtk.StyleContext.remove_provider_for_screen(scr, _live_style_prov)
        except Exception:                # noqa: BLE001
            pass
        _live_style_prov = None
    _ensure_window_style_css()
    if not WINDOW_STYLE_CSS_FILE.exists():
        return
    try:
        p = Gtk.CssProvider()
        p.load_from_path(str(WINDOW_STYLE_CSS_FILE))
        Gtk.StyleContext.add_provider_for_screen(
            scr, p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 3)
        _live_style_prov = p
    except Exception:                    # noqa: BLE001
        return
    # Ristila SUBITO i widget gia' realizzati (vedi _reset_widgets_kick): una
    # volta a giro corrente e una a idle (dopo che la finestra e' mostrata).
    _reset_widgets_kick()
    try:
        GLib.idle_add(_reset_widgets_kick)
    except Exception:                    # noqa: BLE001
        pass
    apply_sobrio_live()      # col vetro reale (aero) il sobrio lascia i colori


def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def run_bg(cmd: list[str]) -> None:
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError as e:
        info_dialog(_t("cc.cmd_not_found"), str(e), level="warn")


def run_capture(cmd: list[str], timeout: int = 6) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        out = res.stdout or ""
        if res.returncode != 0 and res.stderr:
            out += ("\n" if out else "") + res.stderr.strip()
        return out.strip()
    except FileNotFoundError:
        return ""
    except subprocess.TimeoutExpired:
        return "(timeout)"


def info_dialog(title: str, body: str = "", level: str = "info", parent=None) -> None:
    typ = {"info": Gtk.MessageType.INFO, "warn": Gtk.MessageType.WARNING,
           "error": Gtk.MessageType.ERROR}.get(level, Gtk.MessageType.INFO)
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=typ,
                          buttons=Gtk.ButtonsType.OK, text=title)
    if body:
        d.format_secondary_text(body)
    d.run()
    d.destroy()


def panel_window(title: str, width: int = 640, height: int = 460):
    """Crea una finestra stilizzata con header. Ritorna (win, body_box)."""
    apply_css()
    win = Gtk.Window(title=title)
    win.set_default_size(width, height)
    win.set_position(Gtk.WindowPosition.CENTER)
    win.get_style_context().add_class("nxs-sobrio")   # stile scelto: vedi _sobrio_css

    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    win.add(outer)

    header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    header.get_style_context().add_class("nxs-headerbar")
    lab = Gtk.Label(label=title)
    lab.set_xalign(0)
    lab.get_style_context().add_class("title")
    header.pack_start(lab, True, True, 0)
    win.nxs_header_label = lab            # per aggiornare il titolo (es. cambio lingua)
    outer.pack_start(header, False, False, 0)

    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    body.set_margin_top(12)
    body.set_margin_bottom(12)
    body.set_margin_start(14)
    body.set_margin_end(14)
    # SCORRIMENTO VERTICALE: se il contenuto e' piu' alto della finestra (schermi
    # piccoli/bassa risoluzione) comparirebbe tagliato. Avvolgiamo il corpo in
    # uno ScrolledWindow (mai orizzontale, verticale automatico) cosi' TUTTE le
    # finestre del Centro di Controllo scorrono senza dover cambiare risoluzione.
    scroller = Gtk.ScrolledWindow()
    scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroller.add(body)                     # GTK3 crea da solo il viewport per un Box
    outer.pack_start(scroller, True, True, 0)

    # Dopo un cambio schermi la vista si ricentra sul monitor attivo da sola.
    install_screens_refresh_monitor(center_toplevel_windows)

    return win, body


def icon_button(label: str, icon_name: str, primary: bool = False):
    """Pulsante con icona + testo, coerente col tema Nebula.

    icon_name e' un nome di icona del tema (es. 'window-close',
    'preferences-desktop-keyboard'); se assente nel tema GTK ripiega
    sull'icona 'image-missing' senza rompere il layout.
    """
    btn = Gtk.Button()
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    img = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.BUTTON)
    box.pack_start(img, False, False, 0)
    box.pack_start(Gtk.Label(label=label), False, False, 0)
    btn.add(box)
    if primary:
        btn.get_style_context().add_class("nxs-primary")
    return btn


def cc_tile(icon_name: str, title: str, desc: str, handler=None, keywords: str = ""):
    """Tessera del Centro di Controllo (2026-12-05): icona simbolica, titolo e
    UNA riga di descrizione, in orizzontale. `keywords` (testo nascosto) serve
    alla ricerca: es. le voci interne di "Aspetto"."""
    btn = Gtk.Button()
    btn.set_relief(Gtk.ReliefStyle.NONE)
    btn.get_style_context().add_class("nxs-tile")
    btn.set_tooltip_text(desc)
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    img = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.LARGE_TOOLBAR)
    img.set_pixel_size(22)
    img.set_valign(Gtk.Align.CENTER)
    box.pack_start(img, False, False, 0)
    testi = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    testi.set_valign(Gtk.Align.CENTER)
    lt = Gtk.Label(label=title); lt.set_xalign(0)
    lt.get_style_context().add_class("nxs-tile-title")
    ld = Gtk.Label(label=desc); ld.set_xalign(0)
    ld.set_ellipsize(3)                    # Pango.EllipsizeMode.END
    ld.get_style_context().add_class("nxs-tile-desc")
    testi.pack_start(lt, False, False, 0)
    testi.pack_start(ld, False, False, 0)
    box.pack_start(testi, True, True, 0)
    btn.add(box)
    btn.nxs_cerca = " ".join((title, desc, keywords)).lower()
    if handler is not None:
        btn.connect("clicked", handler)
    return btn


def read_file(path) -> str:
    p = Path(path)
    try:
        return p.read_text() if p.exists() else f"(file inesistente: {p})"
    except OSError as e:
        return f"(errore lettura: {e})"
