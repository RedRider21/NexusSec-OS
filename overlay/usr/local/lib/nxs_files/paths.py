# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Percorsi del file manager in NexusSec (al posto di vesper.paths).

Tutto in ~/.config/nxs come il resto della distro; NXS_CONF_DIR lo sposta
(prove su una copia isolata)."""
from __future__ import annotations

import os
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
CONF = Path(os.environ.get("NXS_CONF_DIR") or (HOME / ".config" / "nxs"))

DESKTOP_ITEMS = CONF / "desktop-items.json"   # posizioni icone + allineamento
# allineamento automatico "1"/"0" (desktop + sottomenu "Icone del desktop")
DESKTOP_ARRANGE = CONF / "desktop-arrange"
# Sfondo DAVVERO mostrato dal desktop: lo scrive nxs_profiles.model.set_wallpaper
# (profilo, skin o scelta manuale) e il desktop lo sorveglia (ridisegno a caldo).
DESKTOP_WALLPAPER = CONF / "desktop-wallpaper"
PROFILE_CONF = CONF / "profile"
GTK3_SETTINGS = HOME / ".config" / "gtk-3.0" / "settings.ini"   # tema icone


def desktop_dir() -> Path:
    """Cartella del desktop. XDG la dichiara in ~/.config/user-dirs.dirs,
    ma quel file puo' mancare (home nuova, o creata da un altro sistema): in
    quel caso GLib risponde comunque "$HOME/Desktop", che potrebbe NON
    esistere mentre esiste la cartella nella lingua dell'utente. Quindi:
    prima la scelta XDG SE esiste davvero, poi i nomi tradotti piu' comuni,
    infine si crea quella XDG (un desktop senza cartella non serve).
    Usata dal desktop e da "Aggiungi al desktop" del menu della barra."""
    xdg = None
    try:
        from gi.repository import GLib
        p = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
        if p:
            xdg = Path(p)
            if xdg.is_dir():
                return xdg
    except Exception:                      # noqa: BLE001
        pass
    for name in ("Scrivania", "Desktop", "Bureau", "Escritorio",
                 "Schreibtisch", "Área de Trabalho"):
        p = HOME / name
        if p.is_dir():
            return p
    target = xdg or (HOME / "Desktop")
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return target
