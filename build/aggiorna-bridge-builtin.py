#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""aggiorna-bridge-builtin.py - scarica i bridge "builtin" UFFICIALI di Tor
(gli stessi preconfigurati in Tor Browser) dall'API Moat di
bridges.torproject.org e li scrive in
overlay/usr/local/share/nexussec/tor-bridges-builtin.txt.

Da lanciare prima di ogni release: i builtin cambiano di rado ma cambiano.
Pochi KB, nessun dato personale inviato (POST vuoto)."""
import datetime
import json
import os
import sys
import urllib.request

URL = "https://bridges.torproject.org/moat/circumvention/builtin"
DEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "overlay",
                    "usr", "local", "share", "nexussec", "tor-bridges-builtin.txt")
# tipi che usiamo (tutti serviti da lyrebird); "meek-azure" e' un doppione di meek
TIPI = ("obfs4", "snowflake", "meek", "webtunnel")


def main():
    req = urllib.request.Request(URL, data=b"{}", method="POST",
                                 headers={"Content-Type": "application/vnd.api+json",
                                          "User-Agent": "NexusSec-build"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    righe = ["# Bridge 'builtin' ufficiali di Tor (gli stessi di Tor Browser).",
             "# Fonte: %s" % URL,
             "# Aggiornato: %s (build/aggiorna-bridge-builtin.py)" % datetime.date.today(),
             "# Sezioni [tipo]: le usa 'nxs-anon bridges builtin <tipo>'.", ""]
    tot = 0
    for t in TIPI:
        v = [x.strip() for x in d.get(t, []) if x.strip()]
        if not v:
            continue
        righe.append("[%s]" % t)
        righe += v
        righe.append("")
        tot += len(v)
        print("%-10s %d" % (t, len(v)))
    if tot == 0:
        sys.exit("nessun bridge ricevuto: file NON modificato")
    with open(DEST, "w") as f:
        f.write("\n".join(righe))
    print("scritto", os.path.normpath(DEST))


if __name__ == "__main__":
    main()
