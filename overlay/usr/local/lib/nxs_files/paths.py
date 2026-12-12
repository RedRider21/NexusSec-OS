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
