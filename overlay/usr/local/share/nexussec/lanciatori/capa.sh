#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Lanciatore di capa: il pacchetto pip NON contiene le regole. Al primo uso
# scarica capa-rules della STESSA versione di capa in una cartella fissa,
# poi passa -r da solo (a meno che tu non l'abbia gia' indicato).
D="@DIR@"
B="$D/@BIN@"
R="$D/rules"
if [ ! -d "$R" ]; then
	v=$("$B" --version 2>/dev/null | awk '{print $NF}')
	echo "[*] capa: primo uso, scarico le regole v$v in $R ..." >&2
	t="$D/.regole.tar.gz"
	if curl -fsSL -o "$t" "https://github.com/mandiant/capa-rules/archive/refs/tags/v$v.tar.gz" \
	   && mkdir -p "$R.tmp" && tar --no-same-owner --no-same-permissions -xzf "$t" -C "$R.tmp" --strip-components=1; then
		mv "$R.tmp" "$R"
	else
		rm -rf "$R.tmp"
		echo "[!] regole non scaricate (rete?): capa partira' senza regole." >&2
	fi
	rm -f "$t"
fi
for a in "$@"; do
	case "$a" in -r|--rules|--rules=*|-h|--help|--version) exec "$B" "$@" ;; esac
done
[ -d "$R" ] && exec "$B" -r "$R" "$@"
exec "$B" "$@"
