# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# nxs-slot.sh - funzioni comuni del sistema INSTALLATO a due slot (A/B), usate
# da nxs-install-disco e nxs-update (2026-11-29). Da includere con ".".
#
# Disco installato:  NXSEFI (GRUB + grub.cfg + grubenv)  NXS_SYS_A  NXS_SYS_B
# Un solo slot e' quello attivo; l'altro riceve l'aggiornamento successivo.
# Avvio A/B (grub.cfg scritto da nxs_slot_grubcfg):
#   grubenv  nxs_slot=A|B   slot da avviare
#            nxs_trial=1    lo slot e' "in prova" (appena aggiornato)
#            nxs_tries=3..0 avvii rimasti; a 0 GRUB torna allo slot precedente
#            nxs_rollback=1 GRUB e' tornato indietro (lo si segnala all'utente)
# All'avvio riuscito `nxs-update conferma` toglie la prova (nexussec.start).

# file del sistema dentro uno slot (gli stessi della chiavetta fast-boot)
NXS_SLOT_FILES="boot/vmlinuz-lts boot/initramfs-lts boot/modloop-lts nxs-rootfs.squashfs"
# piccoli file che servono all'avvio (riconoscere il disco, dm-verity, splash)
NXS_SLOT_EXTRA=".alpine-release nexussec.apkovl.tar.gz nxs-rootfs.verity nxs-verity.cfg fbsplash.ppm"

nxs_slot_cmdline() {
	echo "modules=loop,squashfs,sd-mod,usb-storage,ext4,nvme,ahci blacklist=sdhci,sdhci_pci,sdhci_acpi,mmc_block,mmc_core vt.global_cursor_default=0 cgroup_no_v1=all page_poison=1 loglevel=3 panic=10 nxs_installed=1"
}

# slot avviato adesso (A/B), vuoto se non e' un sistema installato a slot
nxs_slot_corrente() {
	for _o in $(cat /proc/cmdline 2>/dev/null); do
		case "$_o" in nxs_slot=A|nxs_slot=B) echo "${_o#nxs_slot=}"; return 0 ;; esac
	done
	# installazioni precedenti alla 2026-11-29: niente nxs_slot, solo slot A
	grep -qw nxs_installed=1 /proc/cmdline 2>/dev/null && echo A
}

nxs_slot_altro() { [ "$1" = A ] && echo B || echo A; }

# controlla che SORGENTE (cartella: chiavetta montata o ISO montata) contenga un
# sistema NexusSec fast-boot completo
nxs_slot_sorgente_ok() {
	for _f in $NXS_SLOT_FILES .alpine-release nexussec.apkovl.tar.gz; do
		[ -f "$1/$_f" ] || { echo "manca $_f in $1" >&2; return 1; }
	done
}

# dm-verity: verifica TUTTO lo squashfs con l'albero di hash (se presente).
# 0 = verificato, 2 = senza albero (sistemi vecchi), 1 = ROVINATO/alterato
nxs_slot_verity_verifica() {
	_d="$1"
	[ -f "$_d/nxs-rootfs.verity" ] && [ -f "$_d/nxs-verity.cfg" ] || return 2
	command -v veritysetup >/dev/null 2>&1 || return 2
	( . "$_d/nxs-verity.cfg"
	  veritysetup verify --no-superblock "$_d/nxs-rootfs.squashfs" "$_d/nxs-rootfs.verity" \
		"$NXS_ROOTHASH" --salt "$NXS_SALT" --hash "$NXS_HASH_ALG" \
		--data-block-size "$NXS_DATA_BLOCK_SIZE" --hash-block-size "$NXS_HASH_BLOCK_SIZE" \
		--data-blocks "$NXS_DATA_BLOCKS" >/dev/null 2>&1 ) && return 0
	return 1
}

# scrive il sistema di SORGENTE nella partizione PART come slot SLOT (A/B):
# formatta, copia, verifica impronte (e dm-verity), scrive nxs-slot.
# Stampa righe "  copio ..." per l'avanzamento. Usa la cartella MNT.
nxs_slot_scrivi() {
	_src="$1" _part="$2" _slot="$3" _mnt="$4"
	mkfs.ext4 -q -F -O ^metadata_csum_seed,^orphan_file -L "NXS_SYS_$_slot" "$_part" 2>/dev/null \
		|| mkfs.ext4 -q -F -L "NXS_SYS_$_slot" "$_part" || return 1
	mkdir -p "$_mnt"
	mount -t ext4 "$_part" "$_mnt" || return 1
	mkdir -p "$_mnt/boot"
	for _f in $NXS_SLOT_FILES; do
		echo "  copio $_f"
		cp "$_src/$_f" "$_mnt/$_f" || { umount "$_mnt"; return 1; }
	done
	for _f in $NXS_SLOT_EXTRA; do
		[ -f "$_src/$_f" ] && cp "$_src/$_f" "$_mnt/$_f"
	done
	sync
	echo "  verifico le impronte"
	: > "$_mnt/SHA256SUMS"
	for _f in $NXS_SLOT_FILES; do
		_a="$(sha256sum "$_src/$_f" | cut -d' ' -f1)"
		_b="$(sha256sum "$_mnt/$_f" | cut -d' ' -f1)"
		[ "$_a" = "$_b" ] || { echo "copia ROVINATA: $_f" >&2; umount "$_mnt"; return 1; }
		echo "$_b  $_f" >> "$_mnt/SHA256SUMS"
	done
	nxs_slot_verity_verifica "$_mnt"
	case $? in
		0) echo "  dm-verity: sistema verificato blocco per blocco" ;;
		1) echo "dm-verity: il sistema NON corrisponde al suo albero di hash" >&2
		   umount "$_mnt"; return 1 ;;
	esac
	printf 'slot=%s\ninstallato=%s\norigine=%s\n' "$_slot" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
		"$(tar xzOf "$_src/nexussec.apkovl.tar.gz" etc/nexussec-release 2>/dev/null \
		   || cat "$_src/.alpine-release" 2>/dev/null)" > "$_mnt/nxs-slot"
	sync
	umount "$_mnt"
}

# grub.cfg A/B (stesso file per sempre: gli slot si cercano per ETICHETTA,
# lo stato sta in grubenv). GRUB non sa contare: 3 -> 2 -> 1 -> 0 a mano.
nxs_slot_grubcfg() {
	_cmd="$(nxs_slot_cmdline)"
	cat <<EOF
# NexusSec OS installato: avvio a due slot A/B con ritorno automatico
# (nxs-install-disco / nxs-update). NON modificare: lo stato e' in grubenv.
set timeout=3
set default=0
set fallback=1
load_env
if [ "\$nxs_slot" != "B" ]; then set nxs_slot=A; fi
if [ "\$nxs_trial" = "1" ]; then
	if [ "\$nxs_tries" = "3" ]; then set nxs_tries=2
	elif [ "\$nxs_tries" = "2" ]; then set nxs_tries=1
	elif [ "\$nxs_tries" = "1" ]; then set nxs_tries=0
	else
		# tre avvii senza conferma: si torna alla versione precedente
		if [ "\$nxs_slot" = "B" ]; then set nxs_slot=A; else set nxs_slot=B; fi
		set nxs_trial=0
		set nxs_rollback=1
	fi
	save_env nxs_slot nxs_tries nxs_trial nxs_rollback
fi
if [ "\$nxs_slot" = "B" ]; then set nxs_alt=A; else set nxs_alt=B; fi
menuentry "NexusSec OS" {
	search --no-floppy --label --set=root NXS_SYS_\$nxs_slot
	linux /boot/vmlinuz-lts $_cmd nxs_slot=\$nxs_slot nxs_toram=no
	initrd /boot/initramfs-lts
}
menuentry "NexusSec OS - altra versione (slot \$nxs_alt)" {
	search --no-floppy --label --set=root NXS_SYS_\$nxs_alt
	linux /boot/vmlinuz-lts $_cmd nxs_slot=\$nxs_alt nxs_toram=no
	initrd /boot/initramfs-lts
}
menuentry "NexusSec OS (sistema copiato in RAM)" {
	search --no-floppy --label --set=root NXS_SYS_\$nxs_slot
	linux /boot/vmlinuz-lts $_cmd nxs_slot=\$nxs_slot nxs_toram=yes
	initrd /boot/initramfs-lts
}
EOF
}

# grubenv: blocco di ESATTAMENTE 1024 byte (GRUB lo riscrive sul posto)
nxs_grubenv_scrivi() {
	_f="$1"; shift
	{ echo "# GRUB Environment Block"; for _kv in "$@"; do echo "$_kv"; done; } > "$_f.tmp"
	_n=$(wc -c < "$_f.tmp")
	[ "$_n" -le 1024 ] || { rm -f "$_f.tmp"; return 1; }
	head -c $((1024 - _n)) /dev/zero | tr '\0' '#' >> "$_f.tmp"
	mv -f "$_f.tmp" "$_f"
	sync
}

# valore di una variabile di grubenv
nxs_grubenv_leggi() {
	[ -r "$1" ] || return 0
	sed -n "s/^$2=//p" "$1" | head -1
}
