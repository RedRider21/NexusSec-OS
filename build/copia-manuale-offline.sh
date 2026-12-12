#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Copia nella distro il manuale del sito (branch main, docs/) per leggerlo
# OFFLINE dal menu (voce «Manuale di NexusSec», comando nxs-manuale).
# Il manuale e' autonomo (stile, script e immagini dentro il file): servono
# solo la pagina di copertura dell'arsenale (collegata) e l'icona.
# Rilanciarlo dopo ogni modifica del manuale su main, prima della release.
set -e
cd "$(dirname "$0")/.."
DEST=overlay/usr/local/share/nexussec/manuale
mkdir -p "$DEST"
for f in manuale.html copertura-arsenale.html favicon-32.png; do
  git show "main:docs/$f" > "$DEST/$f"
done
chmod 644 "$DEST"/*
ls -l "$DEST"
