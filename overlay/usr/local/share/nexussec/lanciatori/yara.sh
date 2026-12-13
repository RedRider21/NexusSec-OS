#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Lanciatore di yara. Uso normale invariato (yara REGOLE BERSAGLIO).
# In piu': `yara --firme CARTELLA` = analisi con le regole pubbliche
# signature-base (Neo23x0), scaricate al primo uso, con i dati per file
# (filename, filepath, extension, filetype, owner) che quelle regole usano.
D="@DIR@"
B="@BIN@"
F="$D/signature-base"
C="$D/firme.yarc"

prepara() {
	[ -s "$C" ] && return 0
	if [ ! -d "$F/yara" ]; then
		echo "[*] primo uso: scarico le regole signature-base (~2 MB) in $F ..." >&2
		t="$D/.firme.tar.gz"; mkdir -p "$D"
		curl -fsSL -o "$t" https://github.com/Neo23x0/signature-base/archive/refs/heads/master.tar.gz \
		  && mkdir -p "$F.tmp" \
		  && tar --no-same-owner --no-same-permissions -xzf "$t" -C "$F.tmp" --strip-components=1 \
		  && mv "$F.tmp" "$F" || { rm -rf "$F.tmp" "$t"; echo "[!] download non riuscito (rete?)." >&2; return 1; }
		rm -f "$t"
	fi
	echo "[*] preparo le regole (una volta sola)..." >&2
	ext="-d filename=x -d filepath=x -d extension=x -d filetype=x -d owner=x"
	: > "$D/.buone"; n=0; s=0
	for r in "$F"/yara/*.yar; do
		# shellcheck disable=SC2086
		if "$B"c $ext "$r" /dev/null >/dev/null 2>&1; then echo "$r" >> "$D/.buone"; n=$((n+1)); else s=$((s+1)); fi
	done
	# shellcheck disable=SC2046,SC2086
	"$B"c $ext $(cat "$D/.buone") "$C" 2>/dev/null || { echo "[!] regole non compilate." >&2; return 1; }
	echo "[+] $n file di regole pronti ($s scartati perche' non compatibili)." >&2
}

if [ "$1" = "--firme" ]; then
	shift
	T="${1:-.}"
	[ -e "$T" ] || { echo "[!] non trovo: $T" >&2; exit 2; }
	prepara || exit 1
	echo "[*] analizzo $T con signature-base (i file oltre 64 MB vengono saltati)..." >&2
	trovati=0
	tmp=$(mktemp)
	find "$T" -type f -size -65536k 2>/dev/null > "$tmp"
	while IFS= read -r f; do
		nome=${f##*/}; est=""; case "$nome" in *.*) est=".${nome##*.}" ;; esac
		tipo=$(head -c 4 "$f" 2>/dev/null | od -An -tx1 | tr -d ' \n')
		case "$tipo" in 4d5a*) tipo=EXE ;; 7f454c46) tipo=ELF ;; *) tipo=UNKNOWN ;; esac
		ris=$("$B" -C -w -d filename="$nome" -d filepath="${f%/*}" -d extension="$est" \
		      -d filetype="$tipo" -d owner="$(stat -c %U "$f" 2>/dev/null)" "$C" "$f" 2>/dev/null)
		[ -n "$ris" ] && { echo "$ris"; trovati=$((trovati+1)); }
	done < "$tmp"
	rm -f "$tmp"
	echo "[=] fatto: $trovati file con corrispondenze." >&2
	exit 0
fi

if [ $# -eq 0 ]; then
	cat >&2 <<'TXT'
yara - riconosce file sospetti con regole (malware, strumenti d'attacco).

  yara --firme CARTELLA      analizza CARTELLA con le regole pubbliche
                             signature-base (scaricate al primo uso)
  yara REGOLE.yar BERSAGLIO  uso classico con regole tue
  yara --help                tutte le opzioni
TXT
	exit 0
fi
exec "$B" "$@"
