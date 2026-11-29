#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# firma-avvio.sh - firme della catena di avvio del sistema installato (2026-11-29)
#   firma-avvio.sh --pe FILE...    firma Authenticode (sbsign, chiave MOK) sul posto
#   firma-avvio.sh --gpg FILE...   FILE.sig: firma GPG staccata BINARIA (SHA256),
#                                  il formato che GRUB verifica (check_signatures)
#   firma-avvio.sh --pronto        esce 0 se le chiavi ci sono (build-secureboot)
# Chiavi create da build/secureboot-chiavi.sh in privato/firma/ (mai in git).
set -eu
R="$(cd "$(dirname "$0")/.." && pwd)"
SB="$R/privato/firma/secureboot"
export GNUPGHOME="$R/privato/firma/gnupg"
pronto() { [ -f "$SB/MOK.key" ] && [ -f "$SB/MOK.crt" ] && [ -f "$SB/boot-gpg.fpr" ]; }
modo="${1:-}"; shift || true
case "$modo" in
	--pronto) pronto ;;
	--pe) pronto || { echo "chiavi di avvio assenti (build/secureboot-chiavi.sh)" >&2; exit 1; }
	      for f; do
		sbsign --key "$SB/MOK.key" --cert "$SB/MOK.crt" --output "$f.firmato" "$f" 2>/dev/null
		sbverify --cert "$SB/MOK.crt" "$f.firmato" >/dev/null 2>&1 || { echo "sbsign fallito: $f" >&2; exit 1; }
		mv -f "$f.firmato" "$f"
	      done ;;
	--gpg) pronto || { echo "chiavi di avvio assenti (build/secureboot-chiavi.sh)" >&2; exit 1; }
	      for f; do
		gpg --batch --yes --quiet --local-user "$(cat "$SB/boot-gpg.fpr")" --digest-algo SHA256 \
			--detach-sign --output "$f.sig" "$f"
		gpg --batch --quiet --verify "$f.sig" "$f" 2>/dev/null || { echo "firma GPG fallita: $f" >&2; exit 1; }
	      done ;;
	*) echo "uso: firma-avvio.sh --pe|--gpg FILE... | --pronto" >&2; exit 2 ;;
esac
