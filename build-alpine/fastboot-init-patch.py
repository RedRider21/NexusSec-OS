#!/usr/bin/env python3
"""Patcha l'init dell'initramfs Alpine (mkinitfs) per il boot NexusSec "fast":
se sul media c'e' nxs-rootfs.squashfs, monta il ROOT gia' pronto come
squashfs (ro) + overlay tmpfs e SALTA l'installazione pacchetti in RAM
(i ~30s). Altrimenti si comporta come l'init standard.

Tre modifiche mirate, replicando lo schema overlaytmpfs gia' presente in Alpine
(mountpoint /media/root-ro e /media/root-rw + creazione dentro $sysroot, cosi'
il loop finale "move mounts" li sposta correttamente prima di switch_root).

Uso:  python3 fastboot-init-patch.py /usr/share/mkinitfs/initramfs-init
"""
import sys

path = sys.argv[1]
s = open(path).read()


def repl(old, new, why):
    n = s.count(old)
    if n != 1:
        print(f"PATCH FAIL ({why}): trovato {n} volte, atteso 1:\n  {old!r}")
        sys.exit(1)
    return s.replace(old, new)


# --- 1) sysroot: overlay(squashfs ro + tmpfs) se c'e' nxs-rootfs.squashfs ------
old1 = '$MOCK mount -t tmpfs -o "$rootflags" tmpfs "$sysroot"'
new1 = '''# NexusSec SPLASH VERA (2026-11-22): appena il supporto e' montato, se c'e'
# un framebuffer (/dev/fb0: UEFI/GOP via simpledrm) e l'immagine fbsplash.ppm,
# la mostriamo SUBITO su una VT dedicata (16, modo grafico: il testo non la
# copre), PRIMA della copia in RAM. Senza framebuffer NON si fa nulla: l'avvio
# resta testuale ESATTAMENTE come prima (mai schermo nero). splash=no la
# disattiva. Resta a schermo finche' X non prende la sua VT.
NXS_SPLASH=
if [ -e /dev/fb0 ] && ! grep -qw "splash=no" /proc/cmdline; then
	for _nxsi in "$ROOT"/media/*/fbsplash.ppm; do
		[ -f "$_nxsi" ] || continue
		echo "IMG_ALIGN=CM" > /tmp/nxs-fbsplash.cfg
		setsid fbsplash -T 16 -s "$_nxsi" -i /tmp/nxs-fbsplash.cfg >/dev/null 2>&1 &
		NXS_SPLASH=1
		break
	done
fi
# NexusSec A/B (2026-11-29): sul disco INSTALLATO GRUB passa nxs_slot=A|B.
# Si usa SOLO quello slot (l'altro, se nlplug-findfs l'ha montato, si smonta:
# modloop e nxs_boot_disk non devono confondersi). Se lo slot non c'e' o non e'
# integro si RIAVVIA: GRUB ha gia' scalato un tentativo e dopo tre torna allo
# slot precedente (nessuna shell d'emergenza muta su un PC installato).
NXS_SLOT= NXS_SLOTDIR=
for _nxso in $(cat /proc/cmdline); do
	case "$_nxso" in nxs_slot=A|nxs_slot=B) NXS_SLOT="${_nxso#nxs_slot=}" ;; esac
done
nxs_slot_ko() {
	echo "NexusSec: slot $NXS_SLOT non utilizzabile ($1): riavvio fra 10 secondi,"
	echo "          dopo tre tentativi falliti si torna alla versione precedente."
	sleep 10; reboot -f
}
if [ -n "$NXS_SLOT" ]; then
	# resta montato SOLO lo slot scelto: altri supporti trovati da nlplug-findfs
	# (l'altro slot, una chiavetta NexusSec inserita) si smontano, cosi' il
	# modloop viene solo dallo slot verificato (il servizio modloop prende il
	# primo che trova)
	for _nxsd in "$ROOT"/media/*; do
		mountpoint -q "$_nxsd" 2>/dev/null || continue
		if [ -f "$_nxsd/nxs-slot" ] && grep -qx "slot=$NXS_SLOT" "$_nxsd/nxs-slot"; then
			NXS_SLOTDIR="$_nxsd"
		else
			$MOCK umount "$_nxsd" 2>/dev/null && rmdir "$_nxsd" 2>/dev/null
		fi
	done
	if [ -z "$NXS_SLOTDIR" ]; then
		_nxsdev=$(findfs LABEL=NXS_SYS_$NXS_SLOT 2>/dev/null)
		[ -n "$_nxsdev" ] || nxs_slot_ko "partizione NXS_SYS_$NXS_SLOT assente"
		NXS_SLOTDIR="$ROOT/media/${_nxsdev##*/}"
		mkdir -p "$NXS_SLOTDIR"
		$MOCK modprobe -q ext4 2>/dev/null
		$MOCK mount -t ext4 -o ro "$_nxsdev" "$NXS_SLOTDIR" || nxs_slot_ko "non si monta"
	fi
	[ -f "$NXS_SLOTDIR/nxs-rootfs.squashfs" ] || nxs_slot_ko "sistema assente"
	# moduli del kernel (modloop): impronta dal nxs-boot.cfg FIRMATO (GRUB la
	# passa come nxs_modloop_sha256=). Senza firma questo controllo non c'e'.
	for _nxso in $(cat /proc/cmdline); do
		case "$_nxso" in nxs_modloop_sha256=?*)
			ebegin "NexusSec: verifico i moduli del kernel"
			if [ "$(sha256sum "$NXS_SLOTDIR/boot/modloop-lts" | cut -d' ' -f1)" = "${_nxso#*=}" ]; then
				eend 0
			else
				eend 1; nxs_slot_ko "moduli del kernel alterati"
			fi ;;
		esac
	done
fi
# NexusSec fast-boot: root GIA' pronto in squashfs -> overlay ro+tmpfs
NXS_PREBUILT=
if [ -n "$NXS_SLOTDIR" ]; then
	NXS_PREBUILT="$NXS_SLOTDIR/nxs-rootfs.squashfs"
else
	for _nxsf in "$ROOT"/media/*/nxs-rootfs.squashfs; do
		[ -f "$_nxsf" ] && NXS_PREBUILT="$_nxsf" && break
	done
fi
# Copia IN RAM del solo squashfs (compresso, ~310 MB): poi nessuna lettura
# dalla chiavetta durante l'uso e i file si scompattano al volo dalla RAM.
# Automatica con >= 4 GB (MemTotal >= ~3,5 GB); parametro di avvio
# nxs_toram=yes|no per forzare. Se la copia non riesce si usa la chiavetta.
if [ -n "$NXS_PREBUILT" ]; then
	# 2026-11-23: di default NIENTE copia qui (rallentava l'avvio da chiavetta):
	# la fa nxs-toram IN SOTTOFONDO a desktop avviato. nxs_toram=yes la forza
	# qui come prima.
	_nxs_ram=no
	case " $(cat /proc/cmdline) " in
		*" nxs_toram=yes "*|*" nxs_toram=1 "*) _nxs_ram=yes ;;
		*" nxs_toram=no "*|*" nxs_toram=0 "*) _nxs_ram=no ;;
	esac
	_nxs_mem=$(awk '/^MemTotal:/{print $2}' /proc/meminfo)
	if [ "$_nxs_ram" = yes ] || { [ "$_nxs_ram" = auto ] && [ "${_nxs_mem:-0}" -ge 3500000 ]; }; then
		_nxs_kb=$(( $(wc -c < "$NXS_PREBUILT") / 1024 + 16384 ))
		mkdir -p /media/nxs-ram
		ebegin "NexusSec: copio il sistema in RAM ($((_nxs_kb / 1024)) MB)"
		if $MOCK mount -t tmpfs -o size=${_nxs_kb}k,mode=0755 nxs-ram /media/nxs-ram \
		   && cp "$NXS_PREBUILT" /media/nxs-ram/nxs-rootfs.squashfs; then
			NXS_PREBUILT=/media/nxs-ram/nxs-rootfs.squashfs
			eend 0
		else
			$MOCK umount /media/nxs-ram 2>/dev/null
			eend 1 "copia in RAM non riuscita: uso la chiavetta"
		fi
	fi
fi
if [ -n "$NXS_PREBUILT" ]; then
	ebegin "NexusSec: monto il root pre-costruito (squashfs + overlay)"
	$MOCK modprobe -q squashfs 2>/dev/null
	$MOCK modprobe -q loop 2>/dev/null
	$MOCK modprobe -q overlay 2>/dev/null
	mkdir -p /media/root-ro /media/root-rw "$sysroot"/media/root-ro "$sysroot"/media/root-rw
	# dm-verity (2026-11-29): se accanto allo squashfs c'e' l'albero di hash
	# (nxs-rootfs.verity + nxs-verity.cfg) ogni blocco letto viene verificato
	# dal kernel: un sistema modificato o rovinato NON si avvia. Moduli e dmsetup
	# sono nell'initramfs (/nxs-verity). La radice dell'albero arriva da GRUB
	# (nxs_roothash=, file firmato) o, in mancanza, dal file accanto allo slot.
	_nxsv="${NXS_SLOTDIR:-${NXS_PREBUILT%/*}}"
	NXS_VERITY=
	if [ -f "$_nxsv/nxs-verity.cfg" ] && [ -f "$_nxsv/nxs-rootfs.verity" ] && [ -x /nxs-verity/dmsetup ]; then
		. "$_nxsv/nxs-verity.cfg"
		for _nxso in $(cat /proc/cmdline); do
			# radice FIRMATA (da GRUB) se c'e', altrimenti quella del file
			case "$_nxso" in nxs_roothash=?*) NXS_ROOTHASH="${_nxso#nxs_roothash=}" ;; esac
		done
		for _nxsm in reed_solomon dm-mod dm-bufio dm-verity; do
			insmod /nxs-verity/$_nxsm.ko 2>/dev/null
		done
		_nxsl1=$(losetup -f); losetup -r "$_nxsl1" "$NXS_PREBUILT"
		_nxsl2=$(losetup -f); losetup -r "$_nxsl2" "$_nxsv/nxs-rootfs.verity"
		# niente udev nell'initramfs (mdev): senza --noudevsync dmsetup aspetterebbe
		export DM_DISABLE_UDEV=1
		_nxst="0 $((NXS_DATA_BLOCKS * NXS_DATA_BLOCK_SIZE / 512)) verity 1 $_nxsl1 $_nxsl2"
		_nxst="$_nxst $NXS_DATA_BLOCK_SIZE $NXS_HASH_BLOCK_SIZE $NXS_DATA_BLOCKS 0"
		_nxst="$_nxst $NXS_HASH_ALG $NXS_ROOTHASH $NXS_SALT"
		LD_LIBRARY_PATH=/nxs-verity /nxs-verity/dmsetup create nxsroot --readonly \\
			--noudevsync --table "$_nxst" 2>/dev/null
		LD_LIBRARY_PATH=/nxs-verity /nxs-verity/dmsetup mknodes nxsroot 2>/dev/null
		if [ -b /dev/mapper/nxsroot ]; then
			NXS_VERITY=1
			$MOCK mount -t squashfs -o ro /dev/mapper/nxsroot /media/root-ro \\
				|| { [ -n "$NXS_SLOT" ] && nxs_slot_ko "verifica dm-verity fallita"; }
		elif [ -n "$NXS_SLOT" ]; then
			nxs_slot_ko "dm-verity non attivabile"
		fi
	fi
	# radice firmata ricevuta da GRUB = dm-verity OBBLIGATORIO (niente ripiego)
	if [ -z "$NXS_VERITY" ] && [ -n "$NXS_SLOT" ] && grep -q "nxs_roothash=[0-9a-f]" /proc/cmdline; then
		nxs_slot_ko "dm-verity richiesto ma non attivo"
	fi
	if [ -z "$NXS_VERITY" ]; then
		$MOCK mount -t squashfs -o ro,loop "$NXS_PREBUILT" /media/root-ro \
			|| { [ -n "$NXS_SLOT" ] && nxs_slot_ko "il sistema non si monta"; }
	fi
	$MOCK mount -t tmpfs -o mode=0755,rw root-tmpfs /media/root-rw
	mkdir -p /media/root-rw/work /media/root-rw/root
	$MOCK mount -t overlay -o lowerdir=/media/root-ro,upperdir=/media/root-rw/root,workdir=/media/root-rw/work overlayfs "$sysroot"
	eend $?
	# NexusSec LOCKDOWN (2026-12-05): con Secure Boot ATTIVO il kernel passa in
	# lockdown "integrity" (come Ubuntu/Fedora): niente moduli senza firma, niente
	# scrittura su /dev/mem, /dev/port, MSR, kexec non firmato, ibernazione.
	# Tutti i moduli del modloop sono firmati da Alpine (MODULE_SIG_ALL). Senza
	# Secure Boot non cambia nulla. Il livello si puo' solo ALZARE, mai abbassare
	# fino al riavvio: per tool che toccano l'hardware (chipsec, flashrom...) si
	# avvia con Secure Boot spento.
	_nxssb=
	if [ -d /sys/firmware/efi ]; then
		_nxsev=/sys/firmware/efi/efivars
		_nxsem=
		mountpoint -q $_nxsev 2>/dev/null || { $MOCK mount -t efivarfs efivarfs $_nxsev 2>/dev/null && _nxsem=1; }
		# SecureBoot = 4 byte di attributi + 1 byte di valore (1 = attivo); con busybox
		# `od -j4 -N1` legge il byte SBAGLIATO (ignora -j): si usa tail -c 1
		_nxsf=$_nxsev/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c
		[ -r "$_nxsf" ] && [ "$(tail -c 1 "$_nxsf" 2>/dev/null | od -An -tu1 | tr -d ' ')" = 1 ] && _nxssb=1
		[ -n "$_nxsem" ] && $MOCK umount $_nxsev 2>/dev/null
		# ripiego: il kernel lo scrive nel log all'avvio
		[ -z "$_nxssb" ] && dmesg 2>/dev/null | grep -q "Secure boot enabled" && _nxssb=1
	fi
	if [ -n "$_nxssb" ]; then
		ebegin "NexusSec: Secure Boot attivo, kernel in lockdown"
		_nxssm=
		[ -e /sys/kernel/security/lockdown ] || { $MOCK mount -t securityfs securityfs /sys/kernel/security 2>/dev/null && _nxssm=1; }
		echo integrity > /sys/kernel/security/lockdown 2>/dev/null
		grep -qE "\\[(integrity|confidentiality)\\]" /sys/kernel/security/lockdown 2>/dev/null
		eend $?
		[ -n "$_nxssm" ] && $MOCK umount /sys/kernel/security 2>/dev/null
	fi
else
	$MOCK mount -t tmpfs -o "$rootflags" tmpfs "$sysroot"
fi'''
s = repl(old1, new1, "sysroot overlay")

# --- 1b) splash di Alpine: NON una seconda volta, e mai senza framebuffer --
#   (lo start di Alpine non controlla /dev/fb0: senza framebuffer resterebbe
#   una VT vuota = schermo nero). Se la condizione e' falsa Alpine mette
#   KOPT_splash=no e non scrive piu' nella fifo (che non esisterebbe).
old1b = '''if [ -n "$fbsplash" ] && [ -e "$fbsplash" ]; then
	ebegin "Starting bootsplash"'''
new1b = '''if [ -z "$NXS_SPLASH" ] && [ -e /dev/fb0 ] && [ -n "$fbsplash" ] && [ -e "$fbsplash" ]; then
	ebegin "Starting bootsplash"'''
s = repl(old1b, new1b, "splash Alpine con controllo framebuffer")

# --- 2) NON scompattare l'apkovl sul root pre-costruito (il suo apk --initdb
#        svuoterebbe il db pacchetti dell'overlay) ------------------------------
old2 = '''# load apkovl or set up a minimal system
if [ -f "$ovl" ]; then'''
new2 = '''# load apkovl or set up a minimal system
if [ -z "$NXS_PREBUILT" ] && [ -f "$ovl" ]; then'''
s = repl(old2, new2, "skip apkovl unpack")

# --- 3) salta l'installazione pacchetti in RAM sul root pre-costruito ----------
old3 = 'mkdir -p "$sysroot"/sys "$sysroot"/proc "$sysroot"/dev'
new3 = 'if [ -z "$NXS_PREBUILT" ]; then\nmkdir -p "$sysroot"/sys "$sysroot"/proc "$sysroot"/dev'
s = repl(old3, new3, "wrap install (start)")

old4 = '''$MOCK umount "$sysroot"/sys "$sysroot"/proc "$sysroot"/dev
eend 0'''
new4 = '''$MOCK umount "$sysroot"/sys "$sysroot"/proc "$sysroot"/dev
eend 0
fi'''
s = repl(old4, new4, "wrap install (end)")

open(path, "w").write(s)
print("[fastboot] init patchato:", path)
