#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# secureboot-chiavi.sh - crea (UNA volta, solo se mancano) le chiavi di avvio
# del sistema installato (2026-11-29):
#
#  MOK  X.509 RSA 2048  privato/firma/secureboot/MOK.{key,crt,cer}
#       firma GRUB e kernel (sbsign). Il certificato pubblico (.cer) si
#       registra una volta in MokManager: da li' lo shim firmato Microsoft
#       accetta il NOSTRO GRUB, e GRUB solo il nostro kernel.
#  GPG  RSA 4096  "NexusSec OS Boot Signing Key" (portachiavi privato/firma/gnupg)
#       GRUB verifica con questa (pgp, RSA: la chiave di release ed25519 GRUB
#       2.06 non la conosce) grub.cfg, initramfs e la radice dm-verity.
#
# Le parti PRIVATE restano in privato/ (mai in git); le pubbliche vanno in
# overlay/usr/local/share/nexussec/grub-disco/ (le usa make-grub-disco.py).
set -eu
R="$(cd "$(dirname "$0")/.." && pwd)"
SB="$R/privato/firma/secureboot"
export GNUPGHOME="$R/privato/firma/gnupg"
PUB="$R/overlay/usr/local/share/nexussec/grub-disco"
UID_BOOT="NexusSec OS Boot Signing Key"
umask 077
mkdir -p "$SB" "$GNUPGHOME"

if [ ! -f "$SB/MOK.key" ]; then
	openssl req -new -x509 -newkey rsa:2048 -nodes -sha256 -days 3650 \
		-subj "/CN=NexusSec OS Secure Boot (MOK)/O=NexusSec OS/" \
		-keyout "$SB/MOK.key" -out "$SB/MOK.crt" 2>/dev/null
	openssl x509 -in "$SB/MOK.crt" -outform DER -out "$SB/MOK.cer"
	echo "creata la chiave MOK"
fi

if ! gpg --list-secret-keys "$UID_BOOT" >/dev/null 2>&1; then
	gpg --batch --pinentry-mode loopback --passphrase '' \
		--quick-generate-key "$UID_BOOT" rsa4096 sign 5y
	echo "creata la chiave GPG di avvio"
fi
FPR="$(gpg --list-secret-keys --with-colons "$UID_BOOT" | awk -F: '/^fpr/{print $10; exit}')"
echo "$FPR" > "$SB/boot-gpg.fpr"

umask 022
mkdir -p "$PUB"
gpg --export "$FPR" > "$PUB/nexussec-boot.gpg"           # binaria: per grub-mkimage --pubkey
install -m 644 "$SB/MOK.cer" "$PUB/NexusSec-SecureBoot.cer"   # da registrare in MokManager
echo "MOK : $(openssl x509 -in "$SB/MOK.crt" -noout -fingerprint -sha256 | cut -d= -f2)"
echo "GPG : $FPR"
