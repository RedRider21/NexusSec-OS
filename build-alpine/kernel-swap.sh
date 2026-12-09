#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# kernel-swap.sh - cambia SOLO il kernel di una ISO NexusSec (2026-12-09),
# senza rifare la build in container (che riscaricherebbe tutto).
#
#   ISO_IN = ISO di base x86_64 (out/base/*-base.iso) oppure ISO aarch64
#   APK    = pacchetto linux-lts firmato Alpine, GIA' scaricato e verificato
#            (apk verify) dall'utente o da chi lancia lo script: qui niente rete
#
#   1. kernel: boot/vmlinuz-lts, config-*, System.map-* (e dtbs se ci sono)
#   2. moduli decompressi (.ko.gz -> .ko, come nel modloop di mkimage; la firma
#      del modulo sta dentro il .ko e resta valida) + depmod
#   3. modloop: moduli NUOVI + firmware del modloop VECCHIO (stessa selezione
#      nexussec-firmware), squashfs zstd come mkimage
#   4. initramfs: STESSI moduli di prima presi dal kernel nuovo, con le loro
#      dipendenze (initramfs-moduli.py: l'archivio non si scompatta)
#   5. xorriso replay: avvio ibrido identico, cambiano solo i file di boot/
#
# Poi, per x86_64, la ISO esce come nuova base: release-locale.sh prende
# l'ultima di out/base/ e rifa' fast-boot, dm-verity e firme di avvio.
# Raspberry Pi: ISO_IN = immagine .img NON compressa (FAT da 1 MiB, mtools) e
# APK = linux-rpi; i .dtb vanno nella radice della FAT e gli overlay in
# overlays/ (come li cerca il firmware del Raspberry).
#
# Uso: build-alpine/kernel-swap.sh ISO_IN APK ISO_OUT [CARTELLA_LAVORO]
set -euo pipefail
[ $# -ge 3 ] || { sed -n '4,22p' "$0"; exit 2; }
ISO="$1"; APK="$2"; OUT="$3"
REPO="$(cd "$(dirname "$0")/.." && pwd)"; export REPO
X="$REPO/.tools/xorriso.sh"
W="${4:-$(mktemp -d)}"
mkdir -p "$W"
IMG=""; case "$ISO" in *.img) IMG=1 ;; esac
# leggi PERCORSO DESTINAZIONE: un file di boot/ dalla ISO o dalla FAT
leggi() {
	if [ -n "$IMG" ]; then mcopy -n -i "$ISO@@1M" "::$1" "$2"
	else "$X" -osirrox on -indev "$ISO" -extract "$1" "$2" >/dev/null 2>&1; fi
	chmod u+w "$2"
}
for c in depmod mksquashfs unsquashfs python3; do
	command -v "$c" >/dev/null || { echo "manca $c" >&2; exit 2; }
done
echo "[kernel] cartella di lavoro: $W"

echo "[kernel] 1/5 pacchetto del kernel"
rm -rf "$W/k"; mkdir -p "$W/k"
tar xzf "$APK" -C "$W/k" --exclude='.SIGN*' --exclude=.PKGINFO 2>/dev/null || true
KNEW="$(ls "$W/k/lib/modules")"
FL="$(ls "$W/k/boot" | sed -n 's/^vmlinuz-//p' | head -1)"      # lts / rpi
[ -n "$FL" ] && [ -n "$KNEW" ] || { echo "pacchetto del kernel non valido" >&2; exit 1; }
[ -n "$IMG" ] && KOLD="$(mdir -b -i "$ISO@@1M" ::/boot | sed -n 's|.*/config-||p' | head -1)" ||
KOLD="$("$X" -indev "$ISO" -find /boot -name 'config-*' 2>/dev/null | sed -n "s|.*/boot/config-\(.*\)'$|\1|p" | head -1)"
[ -n "$KOLD" ] || { echo "versione del kernel della ISO non trovata" >&2; exit 1; }
echo "  $KOLD -> $KNEW"

echo "[kernel] 2/5 moduli decompressi + depmod"
find "$W/k/lib/modules" -name '*.ko.gz' -exec gunzip -f {} +
find "$W/k/lib/modules" -name '*.ko.xz' -exec unxz -f {} +
find "$W/k/lib/modules" -name '*.ko.zst' -exec unzstd -q --rm -f {} +
depmod -b "$W/k" -F "$W/k/boot/System.map-$KNEW" "$KNEW"
echo "  moduli: $(find "$W/k/lib/modules" -name '*.ko' | wc -l)"

echo "[kernel] 3/5 modloop (moduli nuovi + firmware di prima)"
leggi "/boot/modloop-$FL" "$W/modloop.old"
leggi "/boot/initramfs-$FL" "$W/initramfs.old"
rm -rf "$W/ml" "$W/mlold"; mkdir -p "$W/ml/modules"
unsquashfs -q -n -d "$W/mlold" "$W/modloop.old" modules/firmware >/dev/null
cp -a "$W/k/lib/modules/$KNEW" "$W/ml/modules/"
mv "$W/mlold/modules/firmware" "$W/ml/modules/firmware"
rm -rf "$W/mlold"
mksquashfs "$W/ml" "$W/modloop-$FL" -comp zstd -Xcompression-level 19 -b 262144 \
	-all-root -noappend -quiet -no-progress >/dev/null
ls -l "$W/modloop.old" "$W/modloop-$FL" | awk '{printf "  %s: %.0f MB\n", $9, $5/1048576}'

echo "[kernel] 4/5 initramfs (stessi moduli, kernel nuovo)"
python3 - "$W" "$KNEW" <<'EOF'
import os, subprocess, sys, shutil
w, knew = sys.argv[1:]
src = os.path.join(w, "k/lib/modules", knew)
vecchi = subprocess.run([sys.executable, os.path.join(os.environ.get("REPO", "."), "build-alpine/initramfs-moduli.py"),
                         "--elenco", os.path.join(w, "initramfs.old")], capture_output=True, text=True, check=True).stdout.split()
per_nome = {}
for r, _d, fs in os.walk(os.path.join(src, "kernel")):
    for f in fs:
        per_nome.setdefault(f, os.path.relpath(os.path.join(r, f), src))
dep = {}
for riga in open(os.path.join(src, "modules.dep")):
    a, _, b = riga.partition(":")
    dep[a.strip()] = b.split()
scelti, mancanti = set(), []
for rel in vecchi:
    rel = rel.split("/", 1)[1] if not rel.startswith("kernel/") else rel   # toglie la versione
    if os.path.exists(os.path.join(src, rel)):
        scelti.add(rel)
    elif os.path.basename(rel) in per_nome:
        scelti.add(per_nome[os.path.basename(rel)])
    else:
        mancanti.append(rel)
coda = list(scelti)
while coda:
    m = coda.pop()
    for d in dep.get(m, []):
        if d not in scelti:
            scelti.add(d); coda.append(d)
dst = os.path.join(w, "ir/lib/modules", knew)
shutil.rmtree(os.path.join(w, "ir"), ignore_errors=True)
for rel in scelti:
    os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
    shutil.copy2(os.path.join(src, rel), os.path.join(dst, rel))
for f in ("modules.order", "modules.builtin", "modules.builtin.modinfo", "kernel-suffix"):
    if os.path.exists(os.path.join(src, f)):
        shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
print("  moduli nell'initramfs: %d prima, %d ora (dipendenze comprese)" % (len(vecchi), len(scelti)))
if mancanti:
    print("  NON piu' presenti nel kernel nuovo (forse integrati):", " ".join(sorted(mancanti)))
EOF
depmod -b "$W/ir" -F "$W/k/boot/System.map-$KNEW" "$KNEW"
python3 "$REPO/build-alpine/initramfs-moduli.py" "$W/initramfs.old" "$W/initramfs-$FL" "$W/ir" "$KOLD"
ls -l "$W/initramfs.old" "$W/initramfs-$FL" | awk '{printf "  %s: %.1f MB\n", $9, $5/1048576}'

if [ -n "$IMG" ]; then
	echo "[kernel] 5/5 nuova immagine (FAT del Raspberry)"
	cp "$ISO" "$OUT"
	F="$OUT@@1M"
	mdel -i "$F" "::/boot/config-$KOLD" "::/boot/System.map-$KOLD"
	mcopy -o -i "$F" "$W/k/boot/vmlinuz-$FL" "$W/k/boot/config-$KNEW" \
		"$W/k/boot/System.map-$KNEW" "$W/modloop-$FL" "$W/initramfs-$FL" ::/boot/
	if ls "$W/k/boot/"*.dtb >/dev/null 2>&1; then mcopy -o -i "$F" "$W/k/boot/"*.dtb ::/; fi
	if [ -d "$W/k/boot/overlays" ]; then
		mmd -i "$F" ::/overlays 2>/dev/null || true
		mcopy -o -s -i "$F" "$W/k/boot/overlays/"* ::/overlays/
	fi
	mdir -b -i "$F" ::/boot | sed 's/^/  /'
else
echo "[kernel] 5/5 nuova ISO (xorriso replay)"
DTB=""
if [ -d "$W/k/boot/dtbs-$FL" ]; then DTB="-rm_r /boot/dtbs-$FL -- -map $W/k/boot/dtbs-$FL /boot/dtbs-$FL"; fi
rm -f "$OUT"
"$X" -indev "$ISO" -outdev "$OUT" -boot_image any replay \
	-rm "/boot/config-$KOLD" "/boot/System.map-$KOLD" -- \
	-map "$W/k/boot/vmlinuz-$FL" /boot/vmlinuz-$FL \
	-map "$W/k/boot/config-$KNEW" "/boot/config-$KNEW" \
	-map "$W/k/boot/System.map-$KNEW" "/boot/System.map-$KNEW" \
	-map "$W/modloop-$FL" /boot/modloop-$FL \
	-map "$W/initramfs-$FL" /boot/initramfs-$FL $DTB 2>&1 | grep -E "completed|FAILURE|SORRY" || true
fi
[ -s "$OUT" ] || { echo "immagine non creata" >&2; exit 1; }
ls -l "$ISO" "$OUT" | awk '{printf "  %s: %.0f MB\n", $9, $5/1048576}'

chmod -R u+w "$W" 2>/dev/null || true
rm -rf "$W/k" "$W/ml" "$W/ir" "$W/modloop.old" "$W/initramfs.old" "$W/modloop-$FL" "$W/initramfs-$FL"
rmdir "$W" 2>/dev/null || true
echo "[kernel] FATTO: $OUT (kernel $KNEW)"
