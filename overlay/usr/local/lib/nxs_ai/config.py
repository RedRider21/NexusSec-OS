# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Configurazione dell'agente AI: ~/.config/nxs/ai.json.

Le chiavi API vivono SOLO qui (mai nel repo/overlay), come per aisstream/HORUS.
Default 'off': finche' l'admin non sceglie un backend dal pannello, la IA e'
inattiva e non contatta nulla."""
from __future__ import annotations

import json
import os
from pathlib import Path

CONF_DIR = Path(os.environ.get("NXS_CONF_DIR", Path.home() / ".config" / "nxs"))
CONF = CONF_DIR / "ai.json"
AUDIT = CONF_DIR / "ai-audit.log"

# Modelli locali (ollama) proposti nel pannello. Default scelto per la live in
# RAM da 4GB: qwen2.5:3b (~2GB Q4) e' il miglior compromesso; per 4GB "stretti"
# c'e' qwen2.5:1.5b/llama3.2:1b. Terzo campo = RAM consigliata (GB): il pannello
# avvisa se il PC ne ha meno. 2026-11-28: aggiunti i modelli per PC con 16-32 GB
# (sistema installato, meglio con la persistenza: il modello pesa GB). I "MoE"
# (mixture of experts: qwen3:30b = 30B-A3B, gpt-oss:20b) attivano solo pochi
# miliardi di parametri per parola: qualita' da modello grande ma velocita'
# usabile anche SOLO col processore. Valutato e scartato AirLLM (rilegge
# l'intero modello dal disco per ogni parola: minuti per risposta).
# 2026-12-07: aggiunta la famiglia Qwen3.5 (supportata da ollama >= 0.17.5;
# Alpine edge ha 0.17.7). NON aggiunti Gemma 4 (serve ollama >= 0.20) ne'
# Qwen4 35B-A3B (>= 0.40.21): col runtime di Alpine non partirebbero. Per i
# piccoli si usa il tag q4_K_M (il predefinito pesa di piu').
LOCAL_MODELS = [
    ("llama3.2:1b", "Llama 3.2 1B - minimo, molto leggero (~0.8 GB)", 4),
    ("qwen3.5:0.8b", "Qwen3.5 0.8B - nuovissimo e minimo (~1.0-1.3 GB)", 4),
    ("qwen2.5:1.5b", "Qwen2.5 1.5B - leggero, ok con 4GB (~1.0 GB)", 4),
    ("qwen3.5:2b-q4_K_M", "Qwen3.5 2B - recente, ragiona meglio dei 3B vecchi (~1.9 GB)", 4),
    ("qwen2.5:3b", "Qwen2.5 3B - consigliato, buon equilibrio (~2.0 GB)", 4),
    ("llama3.2:3b", "Llama 3.2 3B - alternativa 3B (~2.0 GB)", 4),
    ("gemma2:2b", "Gemma 2 2B - compatto e capace (~1.6 GB)", 4),
    ("qwen3.5:4b-q4_K_M", "Qwen3.5 4B - recente, molto capace per la taglia (~3.3 GB, PC da 8 GB)", 8),
    ("qwen2.5:7b", "Qwen2.5 7B - qualita' alta (~4.7 GB, PC da 8 GB)", 8),
    ("qwen3:8b", "Qwen3 8B - recente, ragiona meglio (~5.2 GB, PC da 8-12 GB)", 12),
    ("qwen3.5:9b-q4_K_M", "Qwen3.5 9B - il migliore fino a 12 GB, legge anche immagini (~6.6 GB)", 12),
    ("qwen3:14b", "Qwen3 14B - molto capace (~9.3 GB, PC da 16 GB)", 16),
    ("gpt-oss:20b", "gpt-oss 20B MoE - veloce anche su CPU (~14 GB, PC da 16-24 GB)", 20),
    ("qwen3:30b", "Qwen3 30B-A3B MoE - qualita' da modello grande, veloce (~19 GB, PC da 32 GB)", 32),
]
DEFAULT_LOCAL_MODEL = "qwen2.5:3b"


def ram_gb():
    """RAM totale del PC in GB (0 se non leggibile)."""
    try:
        with open("/proc/meminfo") as f:
            for r in f:
                if r.startswith("MemTotal:"):
                    return int(r.split()[1]) / 1024 / 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0


def model_ram(mid):
    """RAM consigliata (GB) per un modello dell'elenco; 0 se sconosciuto."""
    for m in LOCAL_MODELS:
        if m[0] == mid:
            return m[2] if len(m) > 2 else 0
    return 0

DEFAULTS = {
    "backend": "off",              # off | local | cloud
    "consent_cloud": False,        # il contesto puo' uscire verso il cloud?
    "allow_exec": False,           # vecchio interruttore (compatibilita'): vedi exec_mode
    "exec_mode": "",               # spenta | perimetro | libera ("" = da allow_exec)
    "cloud": {
        "endpoint": "",            # es. https://api.openai.com  oppure il proprio AIos
        "api_key": "",
        "model": "",
    },
    "local": {
        "model": DEFAULT_LOCAL_MODEL,
        "host": "127.0.0.1:11434",  # server ollama locale
    },
}


def load() -> dict:
    """Carica la config unendo i default (robusto a file assente/corrotto)."""
    data = dict(DEFAULTS)
    data["cloud"] = dict(DEFAULTS["cloud"])
    data["local"] = dict(DEFAULTS["local"])
    try:
        raw = json.loads(CONF.read_text())
        for k, v in raw.items():
            if isinstance(v, dict) and isinstance(data.get(k), dict):
                data[k].update(v)
            else:
                data[k] = v
    except Exception:                          # noqa: BLE001
        pass
    return data


def save(data: dict) -> None:
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    CONF.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    try:
        CONF.chmod(0o600)                      # contiene la chiave API
    except Exception:                          # noqa: BLE001
        pass


MODI_ESECUZIONE = ("spenta", "perimetro", "libera")


def modo_esecuzione(cfg: dict | None = None) -> str:
    """Modalita' di esecuzione dei comandi proposti dall'IA:
    spenta (solo consigli) | perimetro (solo bersagli del perimetro) |
    libera (anche fuori perimetro e senza pratica; i distruttivi restano
    bloccati). Le config vecchie con allow_exec=True valgono «perimetro»."""
    cfg = cfg if cfg is not None else load()
    m = cfg.get("exec_mode")
    if m in MODI_ESECUZIONE:
        return m
    return "perimetro" if cfg.get("allow_exec") else "spenta"


def imposta_modo(modo: str) -> None:
    if modo not in MODI_ESECUZIONE:
        raise ValueError(modo)
    set_values(exec_mode=modo, allow_exec=modo != "spenta")


def get(key: str, default=None):
    return load().get(key, default)


def set_values(**kw) -> dict:
    """Aggiorna e salva; supporta chiavi annidate cloud.* / local.* via dict."""
    data = load()
    for k, v in kw.items():
        if isinstance(v, dict) and isinstance(data.get(k), dict):
            data[k].update(v)
        else:
            data[k] = v
    save(data)
    return data
