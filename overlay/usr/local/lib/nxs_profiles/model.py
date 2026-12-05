# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Dati e stato dei profili NexusSec (base Alpine Linux).

Attivare un profilo = installare il suo META-PACCHETTO apk
(`apk add --no-cache sec-profile-<chiave>`), che tira con se' tutti i tool.
Il codice Python e' quindi un semplice "direttore d'orchestra": apk fa il
lavoro pesante (download, dipendenze, integrazione nel sistema).

- catalogo profili/tool: /usr/local/share/nexussec/{profiles,repo}.json
- profilo attivo: /etc/sec_os/state.json  ({"active_profile": "<chiave>"})
  (fallback scrivibile: ~/.config/nxs/profile, utile in live read-only/dev)
- sfondi: ~/.themes/NexusSec-Core/backgrounds/<wallpaper>

Nessuna dipendenza GTK: importabile da CLI (nxs-tool) e dal pannello.
Percorsi ridefinibili via env (NXS_PREFIX, NXS_STATE, NXS_CONF_DIR,
NXS_BG_DIR) per test/sviluppo su host.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

PREFIX = Path(os.environ.get("NXS_PREFIX", "/usr/local/share/nexussec"))
PROFILES_JSON = PREFIX / "profiles.json"
REPO_JSON = PREFIX / "repo.json"
# Catalogo dell'INTERO arsenale Kali (categoria/profilo/bin per ~360 tool): serve
# a categorizzare nel menu i tool installati on-demand che NON sono in repo.json.
KALI_CATALOG_JSON = PREFIX / "kali_catalog.json"

HOME = Path(os.path.expanduser("~"))
CONF_DIR = Path(os.environ.get("NXS_CONF_DIR", str(HOME / ".config" / "nxs")))
USER_PROFILE_FILE = CONF_DIR / "profile"     # fallback se /etc/sec_os non scrivibile
STATE_FILE = Path(os.environ.get("NXS_STATE", "/etc/sec_os/state.json"))
ACCENT_CSS = CONF_DIR / "accent.css"
# Tema Openbox (decorazioni/bordi finestre): i colori "accent" del themerc vanno
# tinti col profilo, altrimenti le finestre restano sempre col base (cyan).
OB_THEMERC = HOME / ".themes" / "NexusSec-Core" / "openbox-3" / "themerc"
_OB_ACCENT_KEYS = (
    "window.active.grip.bg.color",
    "window.active.border.color",
    "window.active.label.text.color",
    "window.active.button.unpressed.image.color",
    "window.active.button.pressed.image.color",
    "menu.title.text.color",
    "menu.items.active.text.color",
    "osd.label.text.color",
)

# rc.xml di Openbox: contiene <theme><name>...</name></theme>. Cambiare tema
# finestre = riscrivere quel nome e fare "openbox --reconfigure".
RC_XML = Path(os.environ.get(
    "NXS_RC_XML", str(HOME / ".config" / "openbox" / "rc.xml")))
# Famiglia del tema finestre COORDINATA col profilo (~/.config/nxs/theme):
#   core  -> NexusSec-Core (HUD scuro fisso, NON segue il profilo) [default]
#   retro -> NexusSec-Retro-<profilo> (flat chiaro, derivato dal tema "1977")
#   cards -> NexusSec-Cards-<profilo> (stile "scheda" iOS, header colorato)
#   raw:<nome> -> un qualsiasi tema Openbox installato, fisso (non coordinato)
THEME_FAMILY_FILE = CONF_DIR / "theme"
THEME_FAMILIES = ("core", "retro", "cards", "mac", "mac-scuro")
# Famiglie in stile macOS (2026-11-22): temi FISSI (non seguono il profilo)
# NexusSec-Mac / NexusSec-Mac-Scuro, semafori a sinistra, titolo centrato con
# un font neutro (come su Mac) e picom per angoli arrotondati + ombre.
_MAC_THEMES = {"mac": "NexusSec-Mac", "mac-scuro": "NexusSec-Mac-Scuro"}
_LEFT_FAMILIES = ("cards", "mac", "mac-scuro")
DEFAULT_THEME_FAMILY = "mac-scuro"
# font del titolo finestre: quello della distro e quello "neutro" stile Mac
OB_TITLE_FONT_DEFAULT = "Chakra Petch"
OB_TITLE_FONT_MAC = "DejaVu Sans"
# titleLayout di Openbox: default = pulsanti a DESTRA (N=icona, L=titolo, I/M/C);
# Cards (macOS) = pulsanti a SINISTRA (C=chiudi, I=minimizza, M=massimizza, L).
OB_TITLELAYOUT_DEFAULT = "NLIMC"
OB_TITLELAYOUT_LEFT = "CIMLN"     # N = icona del programma, a destra (2026-11-22)
# Compositor per gli angoli arrotondati: attivo SOLO con la famiglia Cards.
PICOM_CONF = HOME / ".config" / "picom.conf"

BG_DIR = Path(os.environ.get(
    "NXS_BG_DIR", str(HOME / ".themes" / "NexusSec-Core" / "backgrounds")))
# themerc di Openbox: la DECORAZIONE delle finestre (cornice, barra titolo,
# pulsanti). La rigeneriamo con l'accent del profilo e lo stile finestre scelto
# cosi' anche il bordo/titlebar seguono vetro/telaio/flat (non piu' fisso ciano).
OB_THEMERC = Path(os.environ.get("NXS_OB_THEMERC",
    str(HOME / ".themes" / "NexusSec-Core" / "openbox-3" / "themerc")))


_JSON_CACHE: dict = {}   # path -> (mtime, dati): evita di ri-parsare i cataloghi
                         # (repo.json ~200 + kali_catalog ~360) ad ogni tool_data
                         # durante la costruzione del menu (centinaia di voci).


def _load_json(path: Path) -> dict:
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return {}
    cached = _JSON_CACHE.get(path)
    if cached and cached[0] == mtime:
        return cached[1]
    try:
        with open(path, "r") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    _JSON_CACHE[path] = (mtime, data)
    return data


# ---------------------------------------------------------------- catalogo
def profiles() -> dict:
    return _load_json(PROFILES_JSON).get("profiles", {})


def default_profile() -> str:
    return _load_json(PROFILES_JSON).get("default", "base")


def repo() -> dict:
    return _load_json(REPO_JSON).get("tools", {})


def kali_catalog() -> dict:
    """Catalogo dell'intero arsenale Kali (pkg -> {category, profile, bin, ...}).
    Usato per categorizzare i tool installati on-demand non presenti in repo.json."""
    return _load_json(KALI_CATALOG_JSON)


def kali_installed() -> list[str]:
    """Pacchetti Kali gia installati nell'ambiente condiviso (file di stato di
    isolation._kali_mark). Letto come semplice file per evitare cicli di import."""
    try:
        return [ln.strip() for ln in (CONF_DIR / "kali_installed.txt")
                .read_text().splitlines() if ln.strip()]
    except OSError:
        return []


def tool_data(name: str) -> dict:
    """Dati del tool: prima repo.json, poi (fallback) il catalogo Kali completo,
    cosi anche un tool installato ma non elencato ha categoria/bin/descrizione."""
    return repo().get(name) or kali_catalog().get(name, {})


def profile_data(key: str | None = None) -> dict:
    if key is None:
        key = current_profile()
    return profiles().get(key, {})


def profile_tools(key: str | None = None) -> list[str]:
    """Tool del profilo = elenco statico (profiles.json) PIU i tool Kali
    installati on-demand che appartengono a questo profilo ma non erano elencati.
    Cosi qualunque programma aggiuntivo installato compare da solo nel menu, nella
    sezione (categoria) giusta ricavata dal catalogo Kali."""
    key = key or current_profile()
    tools = list(profile_data(key).get("tools", []))
    have = set(tools)
    known_apt = {t.get("apt") for t in repo().values() if t.get("method") == "kali"}
    cat = kali_catalog()
    for pkg in kali_installed():
        if pkg in have or pkg in known_apt:
            continue                       # gia rappresentato in repo.json
        info = cat.get(pkg)
        if info and info.get("profile") == key:
            tools.append(pkg)
            have.add(pkg)
    return tools


def menu_tools(key: str | None = None) -> list[str]:
    """Tool da mostrare nel menu start.

    Per i profili operativi = profile_tools() (il set del profilo + i Kali
    installati che gli appartengono). Per il profilo BASE, invece, si ritorna
    l'INTERO catalogo (repo.json) + i Kali installati non elencati: cosi' dal
    profilo base la ricerca del menu trova e lancia QUALSIASI programma della
    distro (installazione on-demand al primo avvio), non solo quelli del profilo.
    """
    key = key or current_profile()
    if key == default_profile():
        names = list(repo().keys())
        have = set(names)
        cat = kali_catalog()
        for pkg in kali_installed():
            if pkg not in have and pkg in cat:
                names.append(pkg)
                have.add(pkg)
        return names
    return profile_tools(key)


def accent(key: str | None = None) -> str:
    return profile_data(key).get("accent", "#00e5ff")


# ---------------------------------------------------------------- stato
def current_profile() -> str:
    """Chiave del profilo attivo, da state.json (o fallback utente)."""
    for src in (STATE_FILE, USER_PROFILE_FILE):
        try:
            txt = src.read_text().strip()
        except OSError:
            continue
        key = json.loads(txt).get("active_profile", "") if txt.startswith("{") else txt
        if key and key in profiles():
            return key
    return default_profile()


def set_current(key: str) -> None:
    """Salva il profilo attivo. Prova /etc/sec_os, poi la home dell'utente."""
    payload = json.dumps({"active_profile": key}) + "\n"
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(payload)
        return
    except OSError:
        pass
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    USER_PROFILE_FILE.write_text(payload)


# ---------------------------------------------------------------- aspetto
# Sfondo SCELTO A MANO (voce separata, indipendente dal profilo): se presente e
# valido ha la precedenza sullo sfondo del profilo e sopravvive al cambio
# profilo (activate_profile/apply_current passano sempre da wallpaper_path()).
# Vuoto/assente = si torna allo sfondo del profilo. Gestito da `nxs-wallpaper`.
WALLPAPER_CONF = CONF_DIR / "wallpaper"


def wallpaper_path(key: str | None = None) -> Path:
    try:
        ov = WALLPAPER_CONF.read_text().strip()
        if ov:
            p = Path(ov)
            if p.is_file():
                return p
    except OSError:
        pass
    return BG_DIR / profile_data(key).get("wallpaper", "nebula.png")


def set_wallpaper(path: Path) -> bool:
    if not path.exists():
        return False
    # Preferisci pcmanfm: gestisce desktop (icone) E sfondo insieme, cosi' lo
    # sfondo NON viene coperto dal desktop di pcmanfm (con feh succedeva).
    # Richiede 'pcmanfm --desktop' gia' in esecuzione (vedi autostart).
    if shutil.which("pcmanfm"):
        try:
            subprocess.run(
                ["pcmanfm", "--set-wallpaper", str(path),
                 "--wallpaper-mode=stretch"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:                 # noqa: BLE001
            pass
    # Fallback: feh (se pcmanfm assente, es. in dev/host).
    try:
        subprocess.Popen(["feh", "--bg-scale", str(path)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except FileNotFoundError:
        return False


def write_accent_css(key: str | None = None) -> None:
    """Genera ~/.config/nxs/accent.css con gli accenti del profilo (override
    mirati, caricati da nxs_cc.common.apply_css)."""
    ac = accent(key)
    try:
        h = ac.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, IndexError):
        r, g, b = 0, 229, 255
    rgb = f"{r},{g},{b}"
    css = f"""/* accent del profilo NexusSec - generato da nxs_profiles
   Restyle 'badge' 2026-08-25: colorazione raffinata per profilo su barra,
   menu e finestre (accent usato con parsimonia: filetti, tag, aloni morbidi).
   Caricato con priorita' sopra il tema base (vedi nxs_cc.common.apply_css). */

/* --- BARRA: filetto accento + stati con alone morbido --- */
.nxs-panel {{ border-top: 2px solid {ac}; }}
.nxs-panel.nxs-panel-top {{ border-top: none; border-bottom: 2px solid {ac}; }}
.nxs-panel button.nxs-menu, .nxs-panel button.nxs-menu image {{ color: {ac}; }}
.nxs-panel button image {{ color: {ac}; }}
.nxs-panel button:hover {{ background-color: rgba({rgb},0.14); border-color: transparent; }}
.nxs-panel button.nxs-icon:hover image {{ color: {ac}; }}
.nxs-panel button.nxs-task-active {{
  color: {ac}; background-color: rgba({rgb},0.14);
  border-color: transparent; box-shadow: inset 0 -2px {ac}; }}
.nxs-panel button.nxs-pager-active {{
  color: #050a14; background-color: {ac}; border-color: {ac}; }}

/* --- MENU: striscia, categorie a tag, hover e selezione --- */
.nxs-menu-strip {{ background-image: linear-gradient(to top, #03070f, {ac} 60%, {ac}); }}
label.nxs-menu-cat {{ color: {ac}; }}
button.nxs-menu-cat {{ border-left-color: {ac}; }}
button.nxs-menu-cat:hover {{ border-left-color: {ac}; color: {ac};
  background-image: linear-gradient(to right, rgba({rgb},0.16), rgba({rgb},0)); }}
button.nxs-menu-item image {{ color: {ac}; }}
button.nxs-menu-item:hover {{ background-color: rgba({rgb},0.14); border-color: transparent; }}
button.nxs-menu-item:hover label {{ color: {ac}; }}
button.nxs-tool-item:hover {{ border-left-color: {ac}; background-color: rgba({rgb},0.12); }}

/* --- FINESTRE (Centro di Controllo, viste, dialoghi): raffinato --- */
.nxs-section {{ color: {ac}; border-bottom-color: {ac}; }}
.nxs-headerbar {{ border-bottom-color: {ac}; box-shadow: inset 0 -2px {ac}; }}
.nxs-headerbar label.title {{ color: {ac}; }}
.nxs-eyebrow {{ color: {ac}; }}
.nxs-key, .nxs-card-title {{ color: {ac}; }}
.nxs-tile-badge {{ background-color: rgba({rgb},0.16); }}
.nxs-tile-badge image {{ color: {ac}; }}
.nxs-tile:hover, .nxs-card:hover {{ border-color: {ac}; box-shadow: inset 0 2px {ac}; }}
button.nxs-primary {{ color: {ac}; border-color: {ac}; background-color: rgba({rgb},0.12); }}
button.nxs-primary:hover {{ background-color: rgba({rgb},0.22); box-shadow: 0 6px 22px rgba({rgb},0.28); }}
button:hover {{ border-color: {ac}; background-color: rgba({rgb},0.12); }}
button:active, button:checked {{ background-color: {ac}; color: #04121a; border-color: {ac}; }}
button:active label, button:checked label, button:active image, button:checked image {{ color: #04121a; }}
button:hover image {{ color: {ac}; }}
entry:focus {{ border-color: {ac}; box-shadow: 0 0 0 3px rgba({rgb},0.18); }}
switch:checked {{ background-color: rgba({rgb},0.30); border-color: {ac}; }}
switch:checked slider {{ background-color: {ac}; }}
notebook tab:checked {{ color: {ac}; box-shadow: inset 0 -2px {ac}; }}
progressbar > trough > progress {{ background-color: {ac}; }}
treeview:selected {{ background-color: rgba({rgb},0.20); color: {ac}; }}
list row:selected {{ background-color: rgba({rgb},0.20); box-shadow: inset 3px 0 {ac}; }}
list row:selected label {{ color: {ac}; }}
scale highlight {{ background-color: {ac}; }}
scale slider {{ background-color: {ac}; border-color: {ac}; }}
"""
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    ACCENT_CSS.write_text(css)
    # rigenera anche lo stile finestre (usa lo stesso accent del profilo)
    write_window_style_css(key=key)
    # e la decorazione Openbox (cornice/titlebar/pulsanti) intonata al profilo
    write_openbox_theme(key=key)


# ---- Stile finestre (flat / vetro / telaio) commutabile -------------------
WINDOW_STYLE_CONF = CONF_DIR / "window-style"
WINDOW_STYLE_CSS = CONF_DIR / "window-style.css"
#   aero = "Vetro reale": finestre semi-trasparenti + sfocatura del compositor
#          (picom, blur dual_kawase) dietro, effetto acrilico/Aero stile Windows.
#          A differenza di 'vetro' (che simula il vetro col solo CSS) questo
#          rende le finestre DAVVERO traslucide, quindi ACCENDE picom anche senza
#          la famiglia Cards (vedi _picom_wanted / set_window_style).
WINDOW_STYLES = ("flat", "vetro", "telaio", "aero")
DEFAULT_WINDOW_STYLE = "vetro"


def get_window_style() -> str:
    """Ritorna lo stile finestre scelto (default 'vetro')."""
    try:
        s = WINDOW_STYLE_CONF.read_text().strip().lower()
        if s in WINDOW_STYLES:
            return s
    except OSError:
        pass
    return DEFAULT_WINDOW_STYLE


def set_window_style(style: str, key: str | None = None) -> None:
    """Persiste lo stile e rigenera il CSS relativo con l'accent corrente."""
    if style not in WINDOW_STYLES:
        style = DEFAULT_WINDOW_STYLE
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    WINDOW_STYLE_CONF.write_text(style + "\n")
    write_window_style_css(style=style, key=key)
    write_openbox_theme(style=style, key=key)
    # 'aero' richiede il compositor per la trasparenza/sfocatura reale; gli altri
    # stili non lo pretendono, ma potrebbe servire ancora alla famiglia Cards.
    _manage_picom(_picom_wanted())


def write_window_style_css(style: str | None = None, key: str | None = None) -> None:
    """Genera ~/.config/nxs/window-style.css per lo stile scelto, tinto con
    l'accent del profilo. Caricato SOPRA accent.css (vedi nxs_cc.common)."""
    if style is None:
        style = get_window_style()
    ac = accent(key)
    try:
        h = ac.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, IndexError):
        r, g, b = 0, 229, 255
    rgb = f"{r},{g},{b}"
    head = ("/* stile finestre NexusSec: %s - generato da nxs_profiles.\n"
            "   Caricato sopra accent.css (nxs_cc.common.apply_css). */\n" % style)
    if style == "flat":
        css = head + "/* Flat arrotondato: nessun override, usa il tema base + accent. */\n"
    elif style == "aero":
        # VETRO REALE (Aero/acrilico): lo SFONDO della finestra e' semi-trasparente
        # (alpha < 1) cosi' picom, che sfoca lo sfondo dietro le finestre traslucide
        # (blur dual_kawase in picom.conf), crea il tipico effetto "vetro smerigliato"
        # di Windows. GTK3 usa il visual RGBA quando c'e' un compositor, quindi
        # basta l'alpha nel background per rendere la finestra davvero traslucida.
        # Testi e tessere restano su fondi piu' pieni per la leggibilita'.
        css = head + f"""
/* VETRO REALE (trasparenza + sfocatura del compositor). Serve picom acceso:
   lo accende set_window_style quando questo stile e' attivo. */
window, .background, dialog {{
  background-color: rgba(10,18,32,0.68);
}}
.nxs-headerbar {{
  background-color: rgba({rgb},0.12);
  border-top: 2px solid {ac};
  border-bottom: 1px solid rgba({rgb},0.22);
}}
.nxs-tile, .nxs-card, .nxs-profilo-card {{
  background-color: rgba({rgb},0.10);
  border: 1px solid rgba({rgb},0.20);
  border-radius: 10px;
}}
.nxs-tile:hover, .nxs-card:hover, .nxs-profilo-card:hover {{
  background-color: rgba({rgb},0.18); border-color: {ac};
  box-shadow: inset 0 0 0 1px rgba({rgb},0.30); }}
.nxs-profilo-card.sel {{ border-color: {ac}; background-color: rgba({rgb},0.22);
  box-shadow: inset 0 0 0 1px rgba({rgb},0.40); }}
button {{ background-color: rgba({rgb},0.10); border: 1px solid rgba({rgb},0.28);
  border-radius: 9px; }}
button:hover {{ border-color: {ac}; background-color: rgba({rgb},0.18); }}
button:active, button:checked {{ background-color: {ac}; color: #04121a; border-color: {ac}; }}
button:active label, button:checked label, button:active image, button:checked image {{ color: #04121a; }}
button.nxs-primary {{ background-color: {ac}; color: #04121a; border-color: {ac};
  box-shadow: 0 0 18px rgba({rgb},0.55); }}
entry {{ background-color: rgba(5,9,15,0.55); border: 1px solid rgba({rgb},0.24); }}
textview, textview text {{ background-color: rgba(5,9,15,0.45); }}
frame > border {{ border-color: rgba({rgb},0.18); }}
progressbar > trough {{ background-color: rgba(26,45,58,0.6); border-radius: 999px; }}
progressbar > trough > progress {{ border-radius: 999px; background-color: {ac}; }}
"""
    elif style == "telaio":
        # Fedele al mockup "Telaio a contorno": fondo quasi nero (#05090f),
        # header con barretta laterale d'accento, tessere #070d14 col bordo
        # d'accento e un filetto verticale sinistro. Primario pieno.
        css = head + f"""
/* TELAIO A CONTORNO (neon outline): fondo quasi NERO, elementi definiti da un
   bordo d'accento e da una barretta laterale. Estetica terminale/cyber. */
window, .background, dialog {{ background-color: #05090f; }}
.nxs-headerbar {{
  background-color: #070d14;
  border-top: none;
  border-left: 3px solid {ac};
  border-bottom: 1px solid rgba({rgb},0.24);
  box-shadow: none;
}}
.nxs-tile, .nxs-card, .nxs-profilo-card {{
  background-color: #070d14;
  border: 1px solid rgba({rgb},0.20);
  border-left: 3px solid rgba({rgb},0.55);
  border-radius: 6px;
}}
.nxs-tile:hover, .nxs-card:hover, .nxs-profilo-card:hover {{
  background-color: rgba({rgb},0.10);
  border-color: {ac}; border-left-color: {ac}; box-shadow: none; }}
.nxs-profilo-card.sel {{ border-color: {ac}; border-left-color: {ac};
  background-color: rgba({rgb},0.12); }}
.nxs-section {{ border-bottom: 1px solid rgba({rgb},0.24); }}
button {{ border-radius: 5px; background-color: #080f18; border: 1px solid rgba({rgb},0.30); }}
button:hover {{ border-color: {ac}; background-color: rgba({rgb},0.10); }}
button:active, button:checked {{ background-color: {ac}; color: #04121a; border-color: {ac}; }}
button:active label, button:checked label, button:active image, button:checked image {{ color: #04121a; }}
button.nxs-primary {{ background-color: {ac}; color: #04121a; border-color: {ac};
  box-shadow: none; }}
entry {{ border-radius: 5px; background-color: #05090f; border: 1px solid rgba({rgb},0.24); }}
frame > border {{ border-color: rgba({rgb},0.24); border-radius: 6px; }}
notebook tab {{ border-radius: 5px 5px 0 0; }}
progressbar > trough {{ background-color: #071019; border-radius: 999px; }}
progressbar > trough > progress {{ border-radius: 999px; background-color: {ac}; }}
switch {{ background-color: #05090f; border-color: rgba({rgb},0.30); }}
"""
    else:  # vetro (default)
        # FEDELE AL MOCKUP "Vetro / HUD". Il tratto distintivo NON e' un fondo
        # piu' chiaro (il mockup resta su #0a1220, vicino al base) ma:
        #  1) la TRAMA A RIGHE verticali nell'header (repeating-linear-gradient);
        #  2) il filetto superiore d'accento 2px + velatura sull'header;
        #  3) le tessere con velatura d'accento e bordo ciano;
        #  4) il primario pieno con glow.
        # NB GTK3: gradienti con sintassi vecchia (to bottom/to right, niente
        # angoli), e repeating-linear-gradient con DUE stop espliciti per colore.
        css = head + f"""
/* VETRO / HUD: velatura d'accento, filo superiore colorato e trama a righe
   nell'header. "Console operativa" ma elegante (identico al mockup). */
window, .background, dialog {{
  background-color: #0a1220;
  background-image: linear-gradient(to bottom, rgba({rgb},0.06), rgba(10,18,32,0.0) 55%);
}}
.nxs-headerbar {{
  background-color: #0a1220;
  border-top: 2px solid {ac};
  border-bottom: 1px solid #122536;
  background-image:
    repeating-linear-gradient(to right,
      rgba({rgb},0.07) 0px, rgba({rgb},0.07) 1px,
      rgba(10,18,32,0.0) 1px, rgba(10,18,32,0.0) 7px),
    linear-gradient(to bottom, rgba({rgb},0.10), rgba(10,18,32,0.0));
}}
.nxs-tile, .nxs-card, .nxs-profilo-card {{
  background-color: rgba({rgb},0.05);
  border: 1px solid rgba({rgb},0.16);
  border-radius: 10px;
}}
.nxs-tile:hover, .nxs-card:hover, .nxs-profilo-card:hover {{
  background-color: rgba({rgb},0.12); border-color: {ac};
  box-shadow: inset 0 0 0 1px rgba({rgb},0.30); }}
.nxs-profilo-card.sel {{ border-color: {ac}; background-color: rgba({rgb},0.16);
  box-shadow: inset 0 0 0 1px rgba({rgb},0.40); }}
button {{ background-color: rgba({rgb},0.05); border: 1px solid #173042; border-radius: 9px; }}
button:hover {{ border-color: {ac}; background-color: rgba({rgb},0.12); }}
button:active, button:checked {{ background-color: {ac}; color: #04121a; border-color: {ac}; }}
button:active label, button:checked label, button:active image, button:checked image {{ color: #04121a; }}
button.nxs-primary {{ background-color: {ac}; color: #04121a; border-color: {ac};
  box-shadow: 0 0 18px rgba({rgb},0.55); }}
button.nxs-primary:hover {{ background-color: {ac}; box-shadow: 0 0 24px rgba({rgb},0.80); }}
entry {{ background-color: rgba({rgb},0.04); border: 1px solid #173042; }}
frame > border {{ border-color: rgba({rgb},0.16); }}
progressbar > trough {{ background-color: #1a2d3a; border-radius: 999px; }}
progressbar > trough > progress {{ border-radius: 999px; background-color: {ac}; }}
"""
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    WINDOW_STYLE_CSS.write_text(css)


def _mix(fg: str, bg: str, frac: float) -> str:
    """Miscela fg su bg (frac = quota di fg, 0..1) -> #rrggbb."""
    def _rgb(h):
        h = h.lstrip("#")
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    try:
        f, b = _rgb(fg), _rgb(bg)
    except (ValueError, IndexError):
        return bg
    return "#%02x%02x%02x" % tuple(
        max(0, min(255, round(frac * f[i] + (1 - frac) * b[i]))) for i in range(3))


def write_openbox_theme(style: str | None = None, key: str | None = None) -> None:
    """Rigenera il themerc di Openbox (DECORAZIONE finestre: cornice, barra
    titolo, pulsanti) intonandolo all'accent del profilo e allo stile scelto.
    DISABILITATA (2026-08-26): la decorazione finestre e' ora un TEMA OPENBOX
    STATICO e curato (~/.themes/NexusSec-Core/openbox-3/themerc), NON piu'
    generato a runtime. La generazione dinamica si e' rivelata fragile (bytecode
    stale, doppie scritture con set_window_theme, timing di openbox
    --reconfigure) e di fatto non applicava lo stile. Ora e' un no-op: la
    decorazione (barra del titolo, bordo, pulsanti) la definisce il themerc
    statico; la parte INTERNA delle finestre resta gestita da GTK
    (window-style.css / accent.css). Cosi' la decorazione e' deterministica."""
    return
    # --- codice storico (non eseguito) -------------------------------------
    if style is None:
        style = get_window_style()
    ac = accent(key)
    g2 = "#0a1220"          # fondo finestra "vetro" del mockup
    title_top = _mix(ac, g2, 0.42)     # velatura d'accento in cima alla barra
    title_bot = g2
    dim = _mix(ac, "#050a14", 0.45)    # accent tenue (bordo inattivo/telaio)
    if style == "telaio":
        border_w = 1
        act_border = ac
        title_bg = ("window.active.title.bg: flat solid\n"
                    "window.active.title.bg.color: #070d14\n")
        handle_c = "#070d14"
    elif style == "flat":
        border_w = 3
        act_border = ac
        title_bg = ("window.active.title.bg: flat solid\n"
                    "window.active.title.bg.color: #0a1a26\n")
        handle_c = "#0a1a26"
    else:                  # vetro (default): NIENTE cornice colorata. Il bordo
        # Openbox e' reso INVISIBILE (colore == fondo finestra): la "riga
        # colorata" in alto la disegna la GRAFICA GTK (border-top d'accento su
        # .nxs-headerbar nel window-style), non piu' la cornice attorno alla
        # finestra. Cosi' aggiriamo i limiti di Openbox (angoli/filo) e il
        # colore resta solo in cima, come nel mockup. 1px per afferrare il resize.
        border_w = 1
        act_border = g2
        title_bg = ("window.active.title.bg: gradient vertical\n"
                    "window.active.title.bg.color: %s\n"
                    "window.active.title.bg.colorTo: %s\n" % (title_top, title_bot))
        handle_c = title_bot
    txt = f"""# NexusSec-Core - tema finestre Openbox (GENERATO da nxs_profiles).
# Rigenerato con l'accent del profilo e lo stile finestre '{style}'.
# NON modificare a mano: viene sovrascritto al cambio profilo/stile.
padding.width: 4
padding.height: 3
border.width: {border_w}
window.client.padding.width: 0
window.handle.width: 6
window.active.handle.bg: flat solid
window.active.handle.bg.color: {handle_c}
window.inactive.handle.bg: flat solid
window.inactive.handle.bg.color: #050a14
window.active.grip.bg: flat solid
window.active.grip.bg.color: {ac}
window.inactive.grip.bg: flat solid
window.inactive.grip.bg.color: #1a3a52

# Bordi
window.active.border.color: {act_border}
window.inactive.border.color: #1a3a52

# Barra del titolo
{title_bg}window.inactive.title.bg: flat solid
window.inactive.title.bg.color: #050a14

# Testo titolo
window.active.label.text.color: {ac}
window.inactive.label.text.color: #5a8a9a
window.label.text.justify: center

# Pulsanti (minimizza / massimizza / chiudi)
window.active.button.unpressed.image.color: {ac}
window.inactive.button.unpressed.image.color: #5a8a9a
window.active.button.hover.image.color: #c8f5ff
window.active.button.pressed.image.color: #ffffff
window.active.button.disabled.image.color: {dim}

# Menu
menu.title.bg: flat solid
menu.title.bg.color: #0a1a26
menu.title.text.color: {ac}
menu.items.bg: flat solid
menu.items.bg.color: #0a1a26
menu.items.text.color: #c8f5ff
menu.items.active.bg: flat solid
menu.items.active.bg.color: {_darken(ac)}
menu.items.active.text.color: {ac}

# OSD
osd.bg: flat solid
osd.bg.color: #0a1a26
osd.label.text.color: {ac}
"""
    try:
        OB_THEMERC.parent.mkdir(parents=True, exist_ok=True)
        OB_THEMERC.write_text(txt)
    except OSError:
        return
    # applica a caldo se Openbox e' in esecuzione (best-effort)
    try:
        subprocess.Popen(["openbox", "--reconfigure"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (FileNotFoundError, OSError):
        pass


def _darken(hex_color: str, factor: float = 0.32) -> str:
    """Versione scura di un colore #rrggbb (per lo sfondo voce-menu attiva)."""
    try:
        h = hex_color.lstrip("#")
        r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
        return "#%02x%02x%02x" % (int(r*factor), int(g*factor), int(b*factor))
    except (ValueError, IndexError):
        return hex_color


def theme_family() -> str:
    """Famiglia tema finestre scelta (~/.config/nxs/theme). Default (dal
    2026-11-22, scelta dell'utente): 'mac-scuro', nel colore del profilo."""
    try:
        v = THEME_FAMILY_FILE.read_text().strip()
        if v:
            return v
    except OSError:
        pass
    return DEFAULT_THEME_FAMILY


def set_theme_family(fam: str) -> None:
    """Salva la famiglia tema e la applica al profilo corrente."""
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    try:
        THEME_FAMILY_FILE.write_text(fam.strip() + "\n")
    except OSError:
        return
    set_window_theme()


def _theme_installed(name: str) -> bool:
    for d in (HOME / ".themes", HOME / ".local" / "share" / "themes",
              Path("/usr/share/themes")):
        if (d / name / "openbox-3" / "themerc").is_file():
            return True
    return False


def resolve_ob_theme(family: str | None = None, key: str | None = None) -> str:
    """Dal (famiglia, profilo) al nome del tema Openbox concreto da applicare.
    Le famiglie coordinate (retro/cards) mappano su NexusSec-<Fam>-<profilo>;
    con fallback alla variante -base e infine a NexusSec-Core se il tema manca."""
    if family is None:
        family = theme_family()
    if key is None:
        key = look_profile()
    if family.startswith("raw:"):
        name = family[4:].strip()
        return name if _theme_installed(name) else "NexusSec-Core"
    if family in _MAC_THEMES:
        # skin coordinata attiva (non "Segui il profilo"): menu del tasto destro
        # e Alt+Tab nei colori della skin (build/make-skin-ob-themes.py)
        try:
            skin = (CONF_DIR / "panel-theme").read_text().strip()
        except OSError:
            skin = ""
        if skin and skin != "profile" and _theme_installed("NexusSec-Skin-" + skin):
            return "NexusSec-Skin-" + skin
        # variante nel colore del PROFILO, poi quella base, poi la neutra
        pre = _MAC_THEMES[family]
        for name in ("%s-%s" % (pre, key), pre + "-base", pre):
            if _theme_installed(name):
                return name
        return "NexusSec-Core"
    if family == "retro":
        cand = "NexusSec-Retro-%s" % key
    elif family == "cards":
        cand = "NexusSec-Cards-%s" % key
    else:
        # core: decorazione HUD fissa, ma il MENU del tasto destro nel colore
        # del profilo (NexusSec-Core-<profilo>; base = NexusSec-Core)
        cand = "NexusSec-Core-%s" % key
        return cand if _theme_installed(cand) else "NexusSec-Core"
    if not _theme_installed(cand):
        base = cand.rsplit("-", 1)[0] + "-base"
        cand = base if _theme_installed(base) else "NexusSec-Core"
    return cand


def _apply_rc(name: str, layout: str, reconfigure: bool = True,
              title_font: str | None = None) -> None:
    """Scrive in rc.xml <theme><name>, <titleLayout> e (se dato) il font del
    titolo delle finestre attive/inattive, in una sola read-modify-write, e
    ricarica Openbox una volta sola."""
    try:
        txt = RC_XML.read_text()
    except OSError:
        return
    new = re.sub(r"(<theme>.*?<name>)[^<]*(</name>)",
                 r"\g<1>" + name + r"\g<2>", txt, count=1, flags=re.DOTALL)
    new = re.sub(r"<titleLayout>[^<]*</titleLayout>",
                 "<titleLayout>" + layout + "</titleLayout>", new, count=1)
    if title_font:
        for place in ("ActiveWindow", "InactiveWindow"):
            new = re.sub(r'(<font place="%s">\s*<name>)[^<]*(</name>)' % place,
                         r"\g<1>" + title_font + r"\g<2>", new, count=1)
    if new != txt:
        try:
            RC_XML.write_text(new)
        except OSError:
            return
    if reconfigure:
        try:
            subprocess.Popen(["openbox", "--reconfigure"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (FileNotFoundError, OSError):
            pass


def _picom_wanted() -> bool:
    """picom serve se: la famiglia tema e' 'cards' (angoli arrotondati) OPPURE
    lo stile finestre e' 'aero' (trasparenza + sfocatura reale). Cosi' la scelta
    del vetro reale e' INDIPENDENTE dal profilo/dalla famiglia di decorazione."""
    try:
        return theme_family() in _LEFT_FAMILIES or get_window_style() == "aero"
    except Exception:                            # noqa: BLE001
        return False


# Driver DRM delle schede video VERE con accelerazione 3D. Solo con queste si
# avvia il compositor (angoli arrotondati, ombre). Nelle VM (vmwgfx di
# VirtualBox/VMware, bochs/qxl/cirrus di QEMU) e senza driver (simpledrm,
# vesa) l'OpenGL e' software (llvmpipe): picom rendeva le finestre BIANCHE
# (VirtualBox) e quelle del motore web (HORUS, browser) NERE (QEMU), anche con
# WEBKIT_DISABLE_COMPOSITING_MODE. Collaudo 2026-11-22.
_GPU_3D = ("i915", "xe", "amdgpu", "radeon", "nouveau")


def _gpu_3d() -> bool:
    """True se c'e' una scheda video vera con driver 3D (vedi _GPU_3D)."""
    import glob
    for d in glob.glob("/sys/class/drm/card[0-9]*/device/driver"):
        try:
            if os.path.basename(os.readlink(d)) in _GPU_3D:
                return True
        except OSError:
            continue
    return False


def _manage_picom(enable: bool) -> None:
    """Compositor per gli angoli arrotondati dello stile Cards. Avvia picom se
    serve (e non gira gia'), lo ferma altrimenti. Best-effort: se picom non c'e'
    o il backend GLX non e' disponibile (certe VM), non blocca nulla."""
    try:
        running = subprocess.run(["pgrep", "-x", "picom"],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL).returncode == 0
    except (FileNotFoundError, OSError):
        running = False
    if enable and not running and not _gpu_3d():
        return                          # VM o nessun driver 3D: niente compositor
    if enable and not running:
        # SOLO backend GLX (picom.conf). NIENTE ripiego software xrender:
        # in VirtualBox disegnava le finestre tutte BIANCHE (v2026.11.22).
        try:
            cmd = ["picom", "-b"]
            if PICOM_CONF.is_file():
                cmd += ["--config", str(PICOM_CONF)]
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except (FileNotFoundError, OSError):
            pass
    elif not enable and running:
        try:
            subprocess.run(["pkill", "-x", "picom"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (FileNotFoundError, OSError):
            pass


MENU_XML = Path(os.environ.get(
    "NXS_OB_MENU", str(HOME / ".config" / "openbox" / "menu.xml")))
MENU_ICONS = "/usr/local/share/nexussec/menu-icons"


def tint_menu_icons(key: str | None = None) -> bool:
    """Punta le icone del menu del tasto destro alla serie tinta col profilo
    (menu-icons-<profilo>/, generata al build; base = menu-icons/). Tocca SOLO i
    percorsi delle nostre icone, quindi vale anche per un menu personalizzato.
    True se il file e' cambiato (serve un reconfigure di Openbox)."""
    k = key or look_profile()
    dest = MENU_ICONS + ("-" + k if k != "base" else "")
    # skin coordinata attiva: iconette nel colore della skin (2026-12-05)
    try:
        skin = (CONF_DIR / "panel-theme").read_text().strip()
    except OSError:
        skin = ""
    if skin and skin != "profile" and os.path.isdir(MENU_ICONS + "-skin-" + skin):
        dest = MENU_ICONS + "-skin-" + skin
    if not os.path.isdir(dest):
        dest = MENU_ICONS
    try:
        txt = MENU_XML.read_text()
    except OSError:
        return False
    new = re.sub(re.escape(MENU_ICONS) + r"(-[a-z-]+)?/", dest + "/", txt)
    if new == txt:
        return False
    try:
        MENU_XML.write_text(new)
    except OSError:
        return False
    return True


def set_window_theme(key: str | None = None, reconfigure: bool = True) -> None:
    """Applica il tema finestre Openbox COORDINATO col profilo.
    La famiglia scelta (~/.config/nxs/theme) decide QUALE tema statico usare:
    'core' = HUD scuro fisso (menu nel colore del profilo); 'retro'/'cards' = NexusSec-<Fam>-<profilo>, cosi'
    la decorazione segue il colore del profilo restando un file STATICO e curato
    (nessuna generazione a runtime: vedi CLAUDE.md). Per 'cards' (stile macOS)
    sposta anche i pulsanti a SINISTRA (titleLayout) e accende picom per gli
    angoli arrotondati; per le altre famiglie ripristina i pulsanti a destra e
    spegne picom. write_openbox_theme resta un no-op."""
    fam = theme_family()
    name = resolve_ob_theme(fam, key)
    layout = OB_TITLELAYOUT_LEFT if fam in _LEFT_FAMILIES else OB_TITLELAYOUT_DEFAULT
    font = OB_TITLE_FONT_MAC if fam in _MAC_THEMES else OB_TITLE_FONT_DEFAULT
    tint_menu_icons(key)                 # icone del menu: ricaricate col reconfigure
    _apply_rc(name, layout, reconfigure=reconfigure, title_font=font)
    _manage_picom(_picom_wanted())


# ---------------------------------------------------------------- tema icone
def icon_theme_name(key: str | None = None) -> str:
    """Nome del tema icone tinto per il profilo (NexusSec-<Profilo>).
    I temi sono pre-generati al build da build/make-icons.py ed ereditano
    NexusSec-Core/nuoveXT2/Adwaita per la copertura completa."""
    k = key or look_profile()
    return "NexusSec-" + (k[:1].upper() + k[1:])


def _replace_line(path: Path, prefix: str, newline: str) -> None:
    """Sostituisce (o aggiunge) una riga che inizia con prefix in un file di
    config a righe, senza toccare le altre impostazioni."""
    try:
        lines = path.read_text().splitlines() if path.exists() else []
    except Exception:                     # noqa: BLE001
        lines = []
    out, done = [], False
    for ln in lines:
        if ln.strip().startswith(prefix):
            out.append(newline); done = True
        else:
            out.append(ln)
    if not done:
        out.append(newline)
    path.parent.mkdir(parents=True, exist_ok=True)
    # SCRITTURA ATOMICA (file temporaneo + rename). Con write_text il file
    # viene prima TRONCATO e poi riempito: chi lo sta leggendo in quel preciso
    # istante lo trova vuoto o a meta. GTK sorveglia settings.ini e lo rilegge
    # a ogni modifica, quindi all avvio - dove il pannello parte mentre
    # "nxs-tool apply" riscrive questo stesso file - poteva ricavarne un tema
    # icone vuoto e ripiegare sul default: le icone NOSTRE (nxs-logo,
    # nxs-browser) sparivano dalla barra, mentre quelle di Adwaita restavano.
    # Era il "alcune si vedono e altre no". Con rename() il file passa da una
    # versione completa all altra senza stati intermedi.
    import os as _os
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("\n".join(out) + "\n")
    _os.replace(str(tmp), str(path))


# Temi icone disponibili e loro colore (build/make-icons.py): la skin
# dell'Aspetto coordinato prende quello col colore piu' vicino al suo accento.
ICON_THEMES = {"NexusSec-Base": "#00e5ff", "NexusSec-Pentest": "#ff3b5c",
               "NexusSec-Forensics": "#ffb000", "NexusSec-Osint": "#23d18b",
               "NexusSec-Web": "#a06bff", "NexusSec-Blu": "#1a73e8"}


def icon_theme_for_color(hexcol: str) -> str:
    """Tema icone installato col colore piu' vicino a hexcol."""
    def rgb(h):
        h = h.lstrip("#")
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    c = rgb(hexcol)
    best, dist = "NexusSec-Base", 1e9
    for name, col in ICON_THEMES.items():
        if not any((d / name).is_dir() for d in (Path("/usr/local/share/icons"),
                                                   HOME / ".icons")):
            continue
        dd = sum((a - b) ** 2 for a, b in zip(c, rgb(col)))
        if dd < dist:
            best, dist = name, dd
    return best


ICONE_RIAVVIATE = False      # True se l'ultima set_icon_theme ha riavviato pcmanfm
_ICONE_CARICATE = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / \
    ("nxs-desktop-icone-%d" % os.getuid())


def _riavvia_desktop() -> None:
    """Riavvia pcmanfm --desktop (rilegge il tema icone). Si ASPETTA che il
    vecchio sia uscito (max 3 s, poi KILL): prima il nuovo partiva mentre il
    vecchio era ancora vivo, si agganciava a lui (istanza unica) e le icone
    restavano del colore precedente fino al cambio successivo."""
    def vivo():
        return subprocess.run(["pgrep", "-f", "pcmanfm --desktop"],
                              stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode == 0
    subprocess.run(["pkill", "-f", "pcmanfm --desktop"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(30):
        if not vivo():
            break
        time.sleep(0.1)
    else:
        subprocess.run(["pkill", "-KILL", "-f", "pcmanfm --desktop"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.2)
    subprocess.Popen(["pcmanfm", "--desktop", "--profile=NexusSec"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def set_icon_theme(key: str | None = None, refresh: bool = False,
                   name: str | None = None) -> str:
    """Imposta il tema icone GTK2/GTK3 sul profilo (icone tinte con l'accent),
    o il tema 'name' se dato (skin dell'Aspetto coordinato).
    Con refresh=True riavvia il desktop pcmanfm per ricaricarle a caldo."""
    global ICONE_RIAVVIATE
    theme = name or icon_theme_name(key)
    ICONE_RIAVVIATE = False
    _replace_line(HOME / ".config" / "gtk-3.0" / "settings.ini",
                  "gtk-icon-theme-name", f"gtk-icon-theme-name={theme}")
    _replace_line(HOME / ".gtkrc-2.0",
                  "gtk-icon-theme-name", f'gtk-icon-theme-name="{theme}"')
    # 2026-12-05: si riavvia il desktop solo se il tema che pcmanfm ha DAVVERO
    # caricato (annotato in _ICONE_CARICATE a ogni riavvio) e' diverso; se non
    # si sa (es. pcmanfm partito dall'autostart) si riavvia sempre.
    if refresh and shutil.which("pcmanfm"):
        try:
            caricato = _ICONE_CARICATE.read_text().strip()
        except OSError:
            caricato = None
        if caricato != theme:
            _riavvia_desktop()
            ICONE_RIAVVIATE = True
            try:
                _ICONE_CARICATE.write_text(theme + "\n")
            except OSError:
                pass
    return theme


# ---------------------------------------------------------------- attivazione
def _have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def _forensic_writeblock(key: str, log=print) -> None:
    """Write-blocker forense agganciato al profilo (nxs-writeblock).

    In 'forensics' mette in sola lettura a livello di BLOCCO i dischi/partizioni
    fisici non in uso dal sistema, per impedire scritture accidentali sulle prove
    (anche il replay del journal al mount). In OGNI altro profilo rilascia
    l'eventuale blocco: la distro resta polifunzionale, nessuna collisione.

    Best-effort e NON bloccante: non deve mai far fallire il cambio profilo.
    Inerte se il comando non c'e' (host di sviluppo)."""
    if not _have("nxs-writeblock"):
        return
    action = "on" if key == "forensics" else "off"
    try:
        subprocess.run(["nxs-writeblock", action],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=30)
        if action == "on":
            log("[*] write-blocker forense ATTIVO: dischi esterni in sola lettura "
                "(sblocco destinazione: nxs-writeblock unlock <dev>).")
    except Exception:                        # noqa: BLE001
        pass


# "Mantieni il mio aspetto" (richiesta utente 2026-11-23): se attivo, il cambio
# profilo cambia SOLO menu e strumenti; colori, finestre, sfondo e icone restano
# quelli del profilo/skin in uso quando l'opzione e' stata attivata
# (LOOK_PROFILE_FILE), anche ai riavvii.
KEEP_LOOK_FILE = CONF_DIR / "keep-look"
LOOK_PROFILE_FILE = CONF_DIR / "look-profile"


def keep_look() -> bool:
    return KEEP_LOOK_FILE.exists()


def set_keep_look(on: bool) -> None:
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    try:
        if on:
            if not keep_look():
                LOOK_PROFILE_FILE.write_text(current_profile() + "\n")
            KEEP_LOOK_FILE.write_text("1\n")
        else:
            KEEP_LOOK_FILE.unlink()
    except OSError:
        pass


def look_profile() -> str:
    """Profilo che decide l'ASPETTO: quello corrente, o quello 'congelato'."""
    if keep_look():
        try:
            k = LOOK_PROFILE_FILE.read_text().strip()
            if k in profiles():
                return k
        except OSError:
            pass
    return current_profile()


def _aspetto_segue_profilo() -> None:
    try:
        (CONF_DIR / "panel-theme").write_text("profile\n")
    except OSError:
        pass
    try:
        WALLPAPER_CONF.unlink()
    except OSError:
        pass
    try:
        if theme_family() == "mac":
            THEME_FAMILY_FILE.write_text("mac-scuro\n")
    except OSError:
        pass


def activate_profile(key: str, clean_previous: bool = False, log=print) -> bool:
    """Attiva un profilo: installa il meta-pacchetto apk, poi applica
    sfondo + accent e salva lo stato.

    clean_previous=True rimuove prima il meta-pacchetto del profilo
    precedente (modalita' "monomissione": sistema sempre pulito).
    """
    if key not in profiles():
        log(f"[!] profilo sconosciuto: {key}")
        return False

    meta = profile_data(key).get("meta")
    prev = current_profile()
    prev_meta = profile_data(prev).get("meta")

    if _have("apk"):
        if clean_previous and prev_meta and prev != key:
            log(f"[*] rimuovo profilo precedente: {prev_meta}")
            subprocess.run(["apk", "del", prev_meta])
        if meta:
            log(f"[*] attivo profilo: apk add --no-cache {meta}")
            r = subprocess.run(["apk", "add", "--no-cache", meta])
            if r.returncode != 0:
                log(f"[!] apk add {meta} fallito (continuo con sfondo/accent).")
    else:
        log("[*] apk non disponibile (dev/host): salto l'installazione tool.")

    # VINCE L'ULTIMA SCELTA (decisione utente 2026-11-23): scegliere un profilo
    # riporta l'ASPETTO al profilo, anche se prima c'era una skin fissa
    # dell'Aspetto coordinato: barra "segui il profilo", sfondo del profilo,
    # finestre macOS scuro nel colore del profilo (le altre famiglie restano).
    if keep_look():
        # solo menu e strumenti: l'aspetto resta com'e'
        set_current(key)
        _forensic_writeblock(key, log)
        return True
    _aspetto_segue_profilo()
    set_current(key)
    # Tema icone PRIMA dello sfondo: set_icon_theme(refresh) riavvia pcmanfm
    # --desktop, e set_wallpaper ne ha bisogno attivo per disegnare lo sfondo.
    # Breve attesa per dare tempo al daemon pcmanfm di ripartire.
    set_icon_theme(key, refresh=True)
    time.sleep(0.8)
    set_wallpaper(wallpaper_path(key))
    write_accent_css(key)
    set_window_theme(key)          # bordi/decorazioni finestra col profilo
    _forensic_writeblock(key, log)
    return True


def apply_current() -> dict:
    """Riapplica sfondo + accent del profilo gia' corrente (uso all'avvio,
    senza reinstallare nulla)."""
    key = look_profile()
    # Sincronizza il tema icone col profilo (senza refresh: a boot pcmanfm
    # parte gia' col tema scritto qui/nel default; lo switch a caldo avviene
    # quando l'utente cambia profilo via activate_profile).
    set_icon_theme(key)
    set_wallpaper(wallpaper_path(key))
    write_accent_css(key)
    set_window_theme(key)          # bordi/decorazioni finestra col profilo
    _forensic_writeblock(current_profile())
    return profile_data(current_profile())


# Compatibilita': il selettore chiama apply_profile.
def apply_profile(key: str) -> dict:
    activate_profile(key)
    return profile_data(key)
