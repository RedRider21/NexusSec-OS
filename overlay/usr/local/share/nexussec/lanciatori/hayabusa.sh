#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Lanciatore di hayabusa: le regole stanno in una cartella FISSA (non in ./rules
# della cartella da cui lo lanci). Al primo uso le scarica da sole; poi passa
# -r/-c ai comandi che le usano, a meno che tu non li abbia gia' indicati.
D="@DIR@"
B="$D/@BIN@"
if [ ! -d "$D/rules/config" ] && [ "$1" != "update-rules" ]; then
	echo "[*] hayabusa: primo uso, scarico le regole in $D/rules ..." >&2
	"$B" update-rules -q -r "$D/rules" >&2 || echo "[!] regole non scaricate (rete?): riprova con: hayabusa update-rules" >&2
fi
[ $# -eq 0 ] && exec "$B"
sub="$1"; shift
case "$sub" in -*|help) exec "$B" "$sub" "$@" ;; esac
for a in "$@"; do
	case "$a" in -r|--rules|--rules=*) exec "$B" "$sub" "$@" ;; esac
done
aiuto=$("$B" "$sub" -h 2>&1)
set -- "$sub" "$@"
if [ "$sub" = update-rules ]; then
	shift; exec "$B" update-rules -r "$D/rules" "$@"
fi
extra=""
case "$aiuto" in *"--rules <"*) extra="-r $D/rules" ;; esac
case "$aiuto" in *"--rules-config"*) extra="$extra -c $D/rules/config" ;; esac
shift
# shellcheck disable=SC2086  (extra = percorsi senza spazi sotto la home)
exec "$B" "$sub" $extra "$@"
