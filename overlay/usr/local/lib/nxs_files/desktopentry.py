# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Lettura minima dei file .desktop (dal parser di Vesper), senza GTK."""
from __future__ import annotations

try:
    from nxs_i18n import current_lang as _current_lang
    LANG = _current_lang()
except Exception:                 # noqa: BLE001
    LANG = "it"


def _read_desktop(path):
    """Parsa la sola sezione [Desktop Entry] di un file .desktop -> dict."""
    entry = {}
    in_main = False
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\n")
                if line.startswith("["):
                    in_main = (line.strip() == "[Desktop Entry]")
                    continue
                if not in_main or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                entry[k.strip()] = v.strip()
    except OSError:
        return None
    return entry
