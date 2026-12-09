#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# rpi-avvio.sh - mette i file di AVVIO del Raspberry Pi nella radice della
# FAT (2026-12-09). Senza questi il Raspberry non parte nemmeno:
#   bootcode.bin, start*.elf, fixup*.dat  (firmware: raspberrypi-bootloader
#                                          + raspberrypi-bootloader-common)
#   config.txt   kernel/initramfs da caricare, 64 bit, include usercfg.txt
#   cmdline.txt  riga del kernel (moduli per trovare il supporto di avvio)
#
# Bug trovato il 2026-12-09: le immagini RPi pubblicate fino alla v2026.12.06
# NON li avevano (il profilo nexussec_rpi eredita profile_rpi, ma le sezioni
# del firmware/config di mkimage non sono finite nel tar.gz). Contenuto di
# config.txt/cmdline.txt come quello del profilo rpi di Alpine.
#
# Uso: rpi-avvio.sh DEST BOOTLOADER.apk BOOTLOADER-COMMON.apk
#   DEST = cartella (radice del tar.gz) oppure immagine .img (FAT da 1 MiB)
#   I .apk devono essere gia' verificati (apk verify): qui niente rete.
set -eu
[ $# -eq 3 ] || { sed -n '4,17p' "$0"; exit 2; }
DEST="$1"; BL="$2"; BLC="$3"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/fw" "$T/root"
for a in "$BL" "$BLC"; do
	tar xzf "$a" -C "$T/fw" --exclude='.SIGN*' --exclude=.PKGINFO boot 2>/dev/null || true
done
for f in bootcode.bin start.elf start4.elf fixup.dat fixup4.dat; do
	[ -f "$T/fw/boot/$f" ] || { echo "manca $f nei pacchetti del firmware" >&2; exit 1; }
	cp "$T/fw/boot/$f" "$T/root/"
done
cat > "$T/root/config.txt" <<'EOF'
# NexusSec OS - avvio Raspberry Pi. Non modificare questo file: viene
# riscritto a ogni aggiornamento. Le impostazioni personali vanno in usercfg.txt.
# https://www.raspberrypi.com/documentation/computers/config_txt.html
kernel=boot/vmlinuz-rpi
initramfs boot/initramfs-rpi
arm_64bit=1
include usercfg.txt
EOF
printf 'modules=loop,squashfs,sd-mod,usb-storage quiet console=tty1\n' > "$T/root/cmdline.txt"

if [ -d "$DEST" ]; then
	cp "$T/root/"* "$DEST/"
else
	MTOOLS_SKIP_CHECK=1 mcopy -o -i "$DEST@@1M" "$T/root/"* ::/
fi
echo "[rpi] file di avvio: $(ls "$T/root" | tr '\n' ' ')"
