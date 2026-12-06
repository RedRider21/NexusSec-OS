#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Istantanea OFFLINE degli attori delle minacce per HORUS.

Uso: python3 build/make-horus-actors.py DIR
DIR contiene i file scaricati (NON li scarica: il download si chiede prima):
  misp-threat-actor.json  (MISP Galaxy clusters/threat-actor.json)
  misp-ransomware.json    (MISP Galaxy clusters/ransomware.json)
  enterprise-attack.json  (MITRE attack-stix-data enterprise-attack.json)
  paesi.json              (Wikidata: vedi nxs_horus.attori.WD_QUERY)
Scrive overlay/usr/local/lib/nxs_horus/data/attori.json.gz
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "overlay/usr/local/lib"))
from nxs_horus import attori  # noqa: E402


def main():
    d = Path(sys.argv[1])
    snap = attori.build(json.loads((d / "misp-threat-actor.json").read_text()),
                        json.loads((d / "misp-ransomware.json").read_text()),
                        json.loads((d / "enterprise-attack.json").read_text()),
                        json.loads((d / "paesi.json").read_text()))
    out = ROOT / "overlay/usr/local/lib/nxs_horus/data/attori.json.gz"
    attori.save(snap, out)
    print("[attori] %d attori, %d tecniche, %d Paesi -> %s (%d KB)" % (
        len(snap["actors"]), len(snap["techniques"]), len(snap["countries"]),
        out.relative_to(ROOT), out.stat().st_size // 1024))


if __name__ == "__main__":
    main()
