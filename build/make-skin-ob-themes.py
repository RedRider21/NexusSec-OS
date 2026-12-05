#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Temi Openbox per le SKIN dell'Aspetto coordinato (2026-12-05).

Il menu del tasto destro sul desktop e il selettore Alt+Tab li disegna
Openbox col suo tema, che seguiva solo il PROFILO: con una skin coordinata
(Chiaro, Nord, Ambra...) restavano nel colore del profilo. Per ogni skin si
genera NexusSec-Skin-<id>: copia del macOS chiaro (skin chiare) o scuro
(skin scure) con i colori di menu e OSD presi dalla palette della skin
(build/make-panel-themes.py). La decorazione delle finestre resta quella macOS.
Genera anche le iconette del menu nel colore della skin (menu-icons-skin-<id>).

Uso: python3 build/make-skin-ob-themes.py   (dopo make-mac-themes.py)
Scelto a runtime da nxs_profiles.model.resolve_ob_theme se la skin attiva non
e' "Segui il profilo" e la famiglia e' macOS (chiaro o scuro).
"""
import importlib.util
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEMES_DIR = ROOT / "overlay/home/nexus/.themes"
CHIARE = ("light", "white")


def _palette():
    spec = importlib.util.spec_from_file_location(
        "nxs_panel_themes", ROOT / "build/make-panel-themes.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.THEMES


def _imposta(txt, chiave, valore):
    nuovo, n = re.subn(r"^%s:.*$" % re.escape(chiave), "%s: %s" % (chiave, valore),
                       txt, flags=re.M)
    return nuovo if n else txt + "%s: %s\n" % (chiave, valore)


MENU_ICONS = ROOT / "overlay/usr/local/share/nexussec/menu-icons"
MENU_ICON_TINT = "#33b5d1"      # tinta delle icone di serie (make-menu-icons.py)


def icone_menu(sid, accent):
    """Iconette del menu del tasto destro nel colore della skin:
    menu-icons-skin-<id>/ (scelte da model.tint_menu_icons)."""
    dest = MENU_ICONS.parent / ("menu-icons-skin-" + sid)
    dest.mkdir(exist_ok=True)
    for f in sorted(MENU_ICONS.glob("*.svg")):
        svg = f.read_text(encoding="utf-8")
        svg = svg.replace(MENU_ICON_TINT, accent).replace(MENU_ICON_TINT.upper(), accent)
        (dest / f.name).write_text(svg, encoding="utf-8")


def main():
    for sid, p in _palette().items():
        base = THEMES_DIR / ("NexusSec-Mac-base" if sid in CHIARE
                             else "NexusSec-Mac-Scuro-base")
        dest = THEMES_DIR / ("NexusSec-Skin-" + sid)
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(base, dest)
        rc = dest / "openbox-3" / "themerc"
        txt = rc.read_text()
        valori = {
            "menu.border.color": p["border"],
            "menu.title.bg.color": p["bg"],
            "menu.title.text.color": p["accent"],
            "menu.items.bg.color": p["pop"],
            "menu.items.text.color": p["text"],
            "menu.items.disabled.text.color": p["dim"],
            "menu.items.active.bg.color": p["accent"],
            "menu.items.active.text.color": p["on_accent"],
            "menu.separator.color": p["border"],
            "osd.border.color": p["border"],
            "osd.bg.color": p["pop"],
            "osd.label.text.color": p["text"],
            "osd.hilight.bg.color": p["accent"],
            "osd.unhilight.bg.color": p["border"],
        }
        for k, v in valori.items():
            txt = _imposta(txt, k, v)
        txt = "# NexusSec-Skin-%s: generato da build/make-skin-ob-themes.py, NON modificare a mano\n" % sid + txt
        rc.write_text(txt)
        icone_menu(sid, p["accent"])
        print("[skin-ob] %-10s -> %s (+ menu-icons-skin-%s)" % (sid, dest.relative_to(ROOT), sid))


if __name__ == "__main__":
    main()
