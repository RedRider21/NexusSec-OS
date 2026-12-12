#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# fastboot-locale.sh - converte una ISO NexusSec nel formato FAST-BOOT, tutto
# IN LOCALE e SENZA RETE (container con --network none, nessun download).
#
# Normale: a ogni avvio la live installa in RAM ~595 pacchetti presi da apks/
# (circa 2 minuti, ~1,5 GB di RAM occupati). Fast-boot: il sistema e' GIA'
# installato in nxs-rootfs.squashfs; l'init lo monta in sola lettura + uno
# strato tmpfs per le modifiche (overlay). Misurato il 2026-11-21: squashfs
# 309 MB contro 374 MB di apks/ -> la ISO DIMAGRISCE.
#
#   1. estrae apks/<arch> dalla ISO (i pacchetti ci sono gia')
#   2. li installa in una cartella eseguendo gli script dei pacchetti, in un
#      container della STESSA architettura (alpine:3.22 amd64 / alpine:edge
#      arm64 emulato), con --network none
#   3. applica l'apkovl NexusSec (overlay), crea l'utente nexus, sfoltisce le
#      traduzioni
#   4. squashfs zstd -> nxs-rootfs.squashfs
#   5. initramfs: ACCODA un piccolo cpio con l'init patchato
#      (fastboot-init-patch.py). Il kernel scompatta gli archivi in sequenza e
#      l'ultimo "init" vince: il resto dell'initramfs resta identico (nodi di
#      device compresi, che da utente non si potrebbero ricreare)
#   6. xorriso -boot_image any replay: toglie apks/, aggiunge lo squashfs,
#      sostituisce l'initramfs. L'avvio ibrido (MBR+GPT, El Torito BIOS/EFI)
#      viene RIPRODOTTO identico (codice MBR verificato byte per byte).
#
# Uso:  build-alpine/fastboot-locale.sh ISO_IN APKOVL ISO_OUT ARCH [CARTELLA_LAVORO]
#   APKOVL = nexussec.apkovl.tar.gz gia' generato per quella arch (overlay +
#            var/lib/nexussec-repo), vedi README > remaster.
# Richiede: podman (immagini alpine gia' presenti), mksquashfs, cpio, gzip,
# .tools/xorriso.sh. Spazio temporaneo ~2,5 GB, cancellato alla fine.
set -eu

ISO="$1"; OVL="$2"; OUT="$3"; ARCH="$4"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
W="${5:-$(mktemp -d)}"
XORRISO="$REPO/.tools/xorriso.sh"
case "$ARCH" in
  x86_64)  IMG=docker.io/library/alpine:3.22; PARCH=amd64 ;;
  aarch64) IMG=docker.io/library/alpine:edge; PARCH=arm64 ;;
  *) echo "arch non supportata: $ARCH" >&2; exit 2 ;;
esac
[ -x "$XORRISO" ] || { echo "manca $XORRISO" >&2; exit 2; }
[ "$(podman image inspect "$IMG" --format '{{.Architecture}}' 2>/dev/null)" = "$PARCH" ] \
  || { echo "immagine $IMG ($PARCH) non presente in locale: non la scarico." >&2; exit 2; }

mkdir -p "$W"
echo "[fastboot] cartella di lavoro: $W"

echo "[fastboot] 1/6 estraggo i pacchetti dalla ISO..."
chmod -R u+w "$W/repo" "$W/nxsrepo" 2>/dev/null || true   # resti in sola lettura di un giro interrotto
rm -rf "$W/repo" "$W/nxsrepo"; mkdir -p "$W/repo" "$W/nxsrepo"
"$XORRISO" -osirrox on -indev "$ISO" -extract /apks "$W/repo/apks" >/dev/null 2>&1
tar xzf "$OVL" -C "$W/nxsrepo" var/lib/nexussec-repo
cp "$OVL" "$W/apkovl.tar.gz"
# gruppi di nexus dall'apkovl (stessa lista della live normale)
GRUPPI="$(tar xzOf "$OVL" etc/group | awk -F: '$4 ~ /(^|,)nexus(,|$)/ {print $1}' | tr '\n' ' ')"

echo "[fastboot] 2-3/6 installo il sistema (offline) e applico l'overlay..."
# --arch SOLO per un'architettura diversa dal PC: podman 3.4 con --arch
# RISCARICA l'immagine dal registro anche se e' gia' in locale (visto il
# 2026-11-29), e --pull=never non basta
ARCHOPT=""; [ "$(uname -m)" = "$ARCH" ] || ARCHOPT="--arch $PARCH"
podman run --rm --pull=never --network none $ARCHOPT -e GRUPPI="$GRUPPI" -e ARCH="$ARCH" \
  -v "$W":/w:Z "$IMG" sh -euc '
  R=/w/rootfs
  rm -rf "$R"; mkdir -p "$R"
  apk add --root "$R" --initdb --allow-untrusted --arch "$ARCH" \
      --repositories-file /dev/null \
      -X /w/repo/apks -X /w/nxsrepo/var/lib/nexussec-repo \
      alpine-base nexussec-base sfdisk partx openssl >/w/apk.log 2>&1 \
    || { tail -20 /w/apk.log; exit 1; }
  tail -1 /w/apk.log
  # overlay NexusSec, ma NON passwd/group/shadow: li ha creati apk (utenti di
  # servizio: messagebus, polkitd...). Sovrascriverli rompe dbus & co.
  tar xzf /w/apkovl.tar.gz -C "$R" --exclude=etc/passwd --exclude=etc/group \
      --exclude=etc/shadow
  # pacchetti extra firmati Alpine inclusi nell apkovl (lyrebird per i bridge
  # Tor): nel fast-boot si preinstallano, cosi sono pronti senza attese
  for f in "$R"/var/lib/nexussec-pt/*.apk; do
    [ -e "$f" ] || continue
    apk add --root "$R" --no-network --allow-untrusted --arch "$ARCH" \
        --repositories-file /dev/null "$f" >>/w/apk.log 2>&1 \
      && echo "  preinstallato: ${f##*/}" || echo "  ATTENZIONE: ${f##*/} non installato"
  done
  chroot "$R" /bin/sh -c "adduser -D -h /home/nexus -s /bin/sh -u 1000 nexus 2>/dev/null || true
    for g in $GRUPPI; do addgroup nexus \$g 2>/dev/null || true; done
    passwd -l root >/dev/null 2>&1 || true; passwd -d nexus >/dev/null 2>&1 || true"
  # repository a runtime: tool on-demand da edge + repo nexussec locale
  cat > "$R"/etc/apk/repositories <<EOF
http://dl-cdn.alpinelinux.org/alpine/edge/main
http://dl-cdn.alpinelinux.org/alpine/edge/community
http://dl-cdn.alpinelinux.org/alpine/edge/testing
/var/lib/nexussec-repo
EOF
  [ -f "$R"/etc/fstab ] || printf "tmpfs /tmp tmpfs nosuid,nodev 0 0\n" > "$R"/etc/fstab
  sh "$R"/usr/local/lib/nxs-prune-locales.sh "$R" >/dev/null 2>&1 || true
  rm -rf "$R"/var/cache/apk/* 2>/dev/null || true
  du -sh "$R"
'

echo "[fastboot] 4/6 squashfs (zstd)..."
rm -f "$W/nxs-rootfs.squashfs"
podman unshare mksquashfs "$W/rootfs" "$W/nxs-rootfs.squashfs" -comp zstd \
  -Xcompression-level 19 -b 262144 -noappend -quiet -no-progress >/dev/null
ls -l "$W/nxs-rootfs.squashfs" | awk '{printf "  squashfs: %.0f MB\n", $5/1048576}'

# dm-verity (2026-11-29): albero di hash dello squashfs (file a parte, senza
# superblocco: la tabella si costruisce dai valori in nxs-verity.cfg). L'init
# lo usa sul disco installato (e sulla live, se presente): ogni blocco letto
# viene verificato dal kernel. veritysetup del PC, nessun download.
echo "[fastboot] 4b/6 dm-verity (albero di hash)..."
rm -f "$W/nxs-rootfs.verity" "$W/nxs-verity.cfg"
veritysetup format --no-superblock "$W/nxs-rootfs.squashfs" "$W/nxs-rootfs.verity" > "$W/verity.out"
awk -F: '
  /^Root hash/       {gsub(/[ \t]/,"",$2); print "NXS_ROOTHASH=" $2}
  /^Salt/            {gsub(/[ \t]/,"",$2); print "NXS_SALT=" $2}
  /^Data blocks/     {gsub(/[ \t]/,"",$2); print "NXS_DATA_BLOCKS=" $2}
  /^Data block size/ {gsub(/[ \t]/,"",$2); print "NXS_DATA_BLOCK_SIZE=" $2}
  /^Hash block size/ {gsub(/[ \t]/,"",$2); print "NXS_HASH_BLOCK_SIZE=" $2}
  /^Hash algorithm/  {gsub(/[ \t]/,"",$2); print "NXS_HASH_ALG=" $2}
' "$W/verity.out" > "$W/nxs-verity.cfg"
[ "$(grep -c . "$W/nxs-verity.cfg")" = 6 ] || { cat "$W/verity.out"; echo "dm-verity: uscita inattesa" >&2; exit 1; }
veritysetup verify --no-superblock "$W/nxs-rootfs.squashfs" "$W/nxs-rootfs.verity" \
  "$(sed -n 's/^NXS_ROOTHASH=//p' "$W/nxs-verity.cfg")" \
  --salt "$(sed -n 's/^NXS_SALT=//p' "$W/nxs-verity.cfg")" && echo "  verity: verificato"
ls -l "$W/nxs-rootfs.verity" | awk '{printf "  albero di hash: %.1f MB\n", $5/1048576}'

echo "[fastboot] 5/6 initramfs: accodo l'init patchato..."
INITRD=boot/initramfs-lts
"$XORRISO" -osirrox on -indev "$ISO" -extract /$INITRD "$W/initramfs.orig" >/dev/null 2>&1
rm -rf "$W/initpatch"; mkdir -p "$W/initpatch"
( cd "$W/initpatch" && gzip -dc "$W/initramfs.orig" | cpio -i --quiet init 2>/dev/null )
python3 "$REPO/build-alpine/fastboot-init-patch.py" "$W/initpatch/init"
chmod 755 "$W/initpatch/init"
# strumenti per dm-verity nell'initramfs: moduli dm (dal modloop della STESSA
# ISO, quindi dello stesso kernel) + dmsetup e libdevmapper (dal rootfs)
mkdir -p "$W/initpatch/nxs-verity"
"$XORRISO" -osirrox on -indev "$ISO" -extract /boot/modloop-lts "$W/modloop" >/dev/null 2>&1
rm -rf "$W/ml"; unsquashfs -q -n -d "$W/ml" "$W/modloop" 'modules/*/kernel/drivers/md/dm-mod.ko' \
  'modules/*/kernel/drivers/md/dm-bufio.ko' 'modules/*/kernel/drivers/md/dm-verity.ko' \
  'modules/*/kernel/lib/reed_solomon/reed_solomon.ko' >/dev/null
for m in dm-mod dm-bufio dm-verity reed_solomon; do
  find "$W/ml" -name "$m.ko" -exec cp {} "$W/initpatch/nxs-verity/" \;
  [ -f "$W/initpatch/nxs-verity/$m.ko" ] || { echo "manca il modulo $m" >&2; exit 1; }
done
podman unshare cat "$W/rootfs/sbin/dmsetup" > "$W/initpatch/nxs-verity/dmsetup"
podman unshare cat "$W/rootfs/usr/lib/libdevmapper.so.1.02" > "$W/initpatch/nxs-verity/libdevmapper.so.1.02"
chmod 755 "$W/initpatch/nxs-verity/dmsetup"
MODLOOP_SHA="$(sha256sum "$W/modloop" | cut -d' ' -f1)"
rm -rf "$W/ml" "$W/modloop"
( cd "$W/initpatch" && find init nxs-verity | cpio -o --quiet -H newc -R 0:0 | gzip -9n > "$W/init.cpio.gz" )
cat "$W/initramfs.orig" "$W/init.cpio.gz" > "$W/initramfs.new"

# Catena di avvio FIRMATA (Secure Boot, 2026-11-29) se ci sono le chiavi di
# privato/firma (build/secureboot-chiavi.sh): kernel firmato MOK (lo esige lo
# shim_lock di GRUB con Secure Boot attivo) + firme GPG .sig che il GRUB del
# disco installato verifica (check_signatures=enforce): kernel, initramfs e
# nxs-boot.cfg (radice dm-verity + impronta del modloop -> riga del kernel).
FIRMATI=""
if "$REPO/build/firma-avvio.sh" --pronto; then
  echo "[fastboot] 5b/6 firme di avvio (Secure Boot + GPG)..."
  "$XORRISO" -osirrox on -indev "$ISO" -extract /boot/vmlinuz-lts "$W/vmlinuz-lts" >/dev/null 2>&1
  chmod u+w "$W/vmlinuz-lts"
  "$REPO/build/firma-avvio.sh" --pe "$W/vmlinuz-lts"
  { echo "set nxs_roothash=$(sed -n 's/^NXS_ROOTHASH=//p' "$W/nxs-verity.cfg")"
    echo "set nxs_modloop_sha256=$MODLOOP_SHA"; } > "$W/nxs-boot.cfg"
  "$REPO/build/firma-avvio.sh" --gpg "$W/vmlinuz-lts" "$W/initramfs.new" "$W/nxs-boot.cfg"
  FIRMATI="-map $W/vmlinuz-lts /boot/vmlinuz-lts -map $W/vmlinuz-lts.sig /boot/vmlinuz-lts.sig
    -map $W/initramfs.new.sig /$INITRD.sig -map $W/nxs-boot.cfg /nxs-boot.cfg
    -map $W/nxs-boot.cfg.sig /nxs-boot.cfg.sig"
  echo "  kernel firmato MOK; firme GPG di kernel, initramfs e nxs-boot.cfg"
else
  echo "[fastboot] ATTENZIONE: chiavi di avvio assenti, immagine SENZA firme (Secure Boot)"
fi

# riga di avvio: loglevel=3 (il kernel stampa solo gli errori: meno testo prima
# della splash; senza framebuffer i messaggi dell'avvio restano visibili come
# prima). Vale per syslinux (BIOS) e GRUB (UEFI).
"$XORRISO" -osirrox on -indev "$ISO" -extract /boot/syslinux/syslinux.cfg "$W/syslinux.cfg" \
  -extract /boot/grub/grub.cfg "$W/grub.cfg" >/dev/null 2>&1
chmod u+w "$W/syslinux.cfg" "$W/grub.cfg"
grep -q "loglevel=" "$W/syslinux.cfg" || sed -i 's|^\(APPEND .*\)$|\1 loglevel=3|' "$W/syslinux.cfg"
grep -q "loglevel=" "$W/grub.cfg" || sed -i 's|^\(linux[[:space:]].*\)$|\1 loglevel=3|' "$W/grub.cfg"
# blacklist di battery nell'initramfs (2026-12-12): su alcuni portatili (HP
# 15s-fq5xxx) la batteria manda uevent a raffica e nlplug-findfs aspetta per
# sempre il silenzio ("Mounting boot media" bloccato). Le basi vecchie non ce
# l'hanno: si accoda alla lista blacklist= esistente (solo x86_64).
if [ "$ARCH" = x86_64 ]; then
  for _c in "$W/syslinux.cfg" "$W/grub.cfg"; do
    grep -q "blacklist=[^ ]*battery" "$_c" || sed -i -E 's/(blacklist=[^ ]+)/\1,battery/' "$_c"
    grep -q "blacklist=[^ ]*battery" "$_c" || { echo "blacklist battery non applicata in $_c" >&2; exit 1; }
  done
fi
SPLASH="$REPO/build-alpine/fbsplash.ppm"     # da build/make-plymouth-theme.py
MAPSPLASH=""
# splash sul framebuffer dall'avvio: SPENTA di default (2026-11-23: in
# VirtualBox EFI schermo nero per ~25 s; l'utente preferisce il testo di avvio
# e poi la splash sotto X). Si riaccende con NXS_FBSPLASH=1.
if [ "${NXS_FBSPLASH:-0}" = 1 ] && [ -f "$SPLASH" ]; then MAPSPLASH="-map $SPLASH /fbsplash.ppm"
else echo "[fastboot] ATTENZIONE: manca $SPLASH, niente splash di avvio"; fi

echo "[fastboot] 6/6 nuova ISO (xorriso replay: avvio identico)..."
rm -f "$OUT"
"$XORRISO" -indev "$ISO" -outdev "$OUT" -boot_image any replay \
  -rm_r /apks -- \
  -map "$W/nxs-rootfs.squashfs" /nxs-rootfs.squashfs \
  -map "$W/nxs-rootfs.verity" /nxs-rootfs.verity -map "$W/nxs-verity.cfg" /nxs-verity.cfg \
  -map "$W/initramfs.new" /$INITRD \
  -map "$W/syslinux.cfg" /boot/syslinux/syslinux.cfg -map "$W/grub.cfg" /boot/grub/grub.cfg \
  $MAPSPLASH $FIRMATI \
  -map "$OVL" /nexussec.apkovl.tar.gz 2>&1 | grep -E "completed|FAILURE|SORRY" || true
ls -l "$ISO" "$OUT" | awk '{printf "  %s: %.0f MB\n", $9, $5/1048576}'

echo "[fastboot] pulizia..."
chmod -R u+w "$W" 2>/dev/null || true
podman unshare rm -rf "$W/rootfs"
rm -rf "$W/repo" "$W/nxsrepo" "$W/initpatch" "$W/initramfs.orig" "$W/initramfs.new" \
       "$W/init.cpio.gz" "$W/nxs-rootfs.squashfs" "$W/apkovl.tar.gz" "$W/apk.log" \
       "$W/syslinux.cfg" "$W/grub.cfg" "$W/nxs-rootfs.verity" "$W/nxs-verity.cfg" "$W/verity.out" \
       "$W/vmlinuz-lts" "$W/vmlinuz-lts.sig" "$W/initramfs.new.sig" "$W/nxs-boot.cfg" "$W/nxs-boot.cfg.sig"
rmdir "$W" 2>/dev/null || true
echo "[fastboot] FATTO: $OUT"
