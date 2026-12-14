# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Pratica aperta e cartelle di lavoro.

Una sola pratica aperta alla volta (numero in ~/.config/nxs/pratica-aperta).
Mentre e' aperta:
  loot()            -> <pratica>/risultati   (output degli strumenti, /loot)
  registro_dir()    -> <pratica>/registro    (registro dei lanci)
  perimetro_file()  -> <pratica>/perimetro.json
  relazione_dir()   -> <pratica>/relazione
Senza pratica aperta tutto torna come prima (~/NexusSec-loot, perimetro in
~/.config/nxs/perimetro.json): esercitazione libera.

Modulo minuscolo e SOLO stdlib: lo leggono isolation/registro/perimetro a
ogni lancio. Mai eccezioni verso chi chiama: in caso di dubbio = nessuna
pratica aperta.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
LOOT_LIBERO = HOME / "NexusSec-loot"


def conf_dir() -> Path:
    return Path(os.environ.get("NXS_CONF_DIR") or HOME / ".config" / "nxs")


def base() -> Path:
    return Path(os.environ.get("NXS_PRATICHE_DIR") or LOOT_LIBERO / "pratiche")


def file_aperta() -> Path:
    return conf_dir() / "pratica-aperta"


def aperta() -> str | None:
    """Numero della pratica aperta, se esiste davvero e non e' chiusa."""
    try:
        num = file_aperta().read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not num or "/" in num or num.startswith("."):
        return None
    try:
        d = json.loads((base() / num / "pratica.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("stato") == "chiusa":
        return None
    return num


def cartella() -> Path | None:
    num = aperta()
    return base() / num if num else None


def _sotto(nome: str) -> Path | None:
    c = cartella()
    return c / nome if c else None


def loot() -> Path:
    return _sotto("risultati") or LOOT_LIBERO


def registro_dir() -> Path:
    return _sotto("registro") or LOOT_LIBERO / "registro"


def perimetro_file() -> Path:
    return _sotto("perimetro.json") or conf_dir() / "perimetro.json"


def relazione_dir() -> Path:
    return _sotto("relazione") or LOOT_LIBERO / "relazione"


def etichetta() -> str:
    """Testo breve per il pannello: 'P-2026-014 · Cliente · Tipologia' o ''."""
    c = cartella()
    if not c:
        return ""
    try:
        d = json.loads((c / "pratica.json").read_text(encoding="utf-8"))
        cl = json.loads((base() / "clienti.json").read_text(encoding="utf-8"))
        nome = next((x.get("ragione", "") for x in cl.get("clienti", [])
                     if x.get("id") == d.get("cliente")), "")
    except (OSError, ValueError, AttributeError):
        return c.name
    tip = d.get("tipologia", "")
    try:
        from nxs_i18n import t as _t
        tip = _t("pt.t." + tip) if tip else ""
    except Exception:                                   # noqa: BLE001
        pass
    parti = [c.name, nome[:28], tip]
    return " · ".join(p for p in parti if p)
