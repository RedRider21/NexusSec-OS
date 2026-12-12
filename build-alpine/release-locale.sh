#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# release-locale.sh VECCHIA NUOVA VERSIONE - immagini di una release SENZA
# scaricare nulla (2026-11-29), dalle immagini della release precedente in out/:
#
#   x86_64   fast-boot ricostruita dalla ISO di base (out/base/*-base.iso)
#            con l'overlay attuale (fastboot-locale.sh: squashfs, dm-verity,
#            firme di avvio Secure Boot)
#   aarch64  remaster: nuovo apkovl dentro la ISO precedente (remaster-apkovl.py)
#   RPi      nuovo apkovl nella FAT dell'immagine (mtools) + tar.gz rigenerato
#   SHA256SUMS-NUOVA.txt  (poi: build-alpine/firma-release.sh NUOVA)
#
# Ogni apkovl = overlay attuale + repository dei pacchetti NexusSec (var/)
# dell'immagine precedente della STESSA architettura + (solo x86_64) pacchetti extra firmati
# Alpine (out/extra-apks/<arch>, es. lyrebird). ARM/RPi: senza grub-disco,
# icone NexusSec-Blu e splash/pulse.bin (spazio della ISO aarch64).
#
# es.: build-alpine/release-locale.sh 261128-2 261129 v2026.11.29
# SOLO_X86=1 davanti: rifa' solo la ISO x86_64 (bastano la vecchia x86_64 e out/base)
# NXS_BASE=out/base/....iso davanti: usa quella base x86_64 invece dell'ultima
set -eu
[ $# -eq 3 ] || { sed -n '4,18p' "$0"; exit 2; }
VEC="$1"; NUO="$2"; VER="$3"
R="$(cd "$(dirname "$0")/.." && pwd)"
O="$R/out"
X="$R/.tools/xorriso.sh"
W="${NXS_TMP:-$(mktemp -d)}"
VD="${VEC%%-*}"; ND="${NUO%%-*}"          # date AAMMGG nell'etichetta
mkdir -p "$W"
echo "[release] lavoro in $W"

# NXS_BASE=ISO davanti: base x86_64 diversa dall'ultima (es. la riserva col
# kernel precedente, per provare se un blocco su hardware dipende dal kernel)
BASE="${NXS_BASE:-$(ls "$O"/base/*-x86_64-base.iso | tail -1)}"
# SOLO_X86=1: solo la ISO x86_64 (es. per una prova in VM), niente ARM/RPi
if [ -n "${SOLO_X86:-}" ]; then _serve="$O/alpine-nexussec-$VEC-x86_64.iso $BASE"
else _serve="$O/alpine-nexussec-$VEC-x86_64.iso $O/alpine-nexussec-$VEC-aarch64.iso $O/nexussec-rpi-$VEC-aarch64.img.gz $O/nexussec-rpi-$VEC-aarch64.tar.gz $BASE"; fi
for f in $_serve; do
	[ -f "$f" ] || { echo "manca $f" >&2; exit 1; }
done

# apkovl ARCH VECCHIO_APKOVL USCITA
apkovl() {
	_a="$1" _old="$2" _out="$3" _d="$W/ovl-$1"
	chmod -R u+w "$_d" 2>/dev/null || true; rm -rf "$_d"; mkdir -p "$_d"
	cp -a "$R/overlay/." "$_d/"
	tar xzf "$_old" -C "$_d" var
	if [ "$_a" != x86_64 ]; then
		rm -rf "$_d/usr/local/share/nexussec/grub-disco" \
		       "$_d/usr/local/share/icons/NexusSec-Blu" \
		       "$_d"/usr/local/share/icons/NexusSec-Skin-* \
		       "$_d"/usr/local/share/nexussec/menu-icons-skin-* \
		       "$_d/usr/local/share/nexussec/splash/pulse.bin"
	fi
	find "$_d" -name __pycache__ -prune -exec rm -rf {} +
	# x86_64: nexussec-base RIFATO dall'APKBUILD attuale (2026-12-12): prima
	# il repository restava quello della ISO precedente (r13, con pcmanfm).
	# ARM/RPi: il meta sta nel repository della ISO, che il remaster non tocca.
	if [ "$_a" = x86_64 ]; then
		python3 "$R/build-alpine/rifai-meta-apk.py" "$R/aports/nexussec-base" \
			"$_d/var/lib/nexussec-repo/x86_64" x86_64
	fi
	mkdir -p "$W/g-$_a"
	# pacchetti extra (lyrebird) SOLO su x86_64: sulla ISO aarch64 lo spazio
	# dell'apkovl e' ~12,8 MB e lyrebird (6,3 MB) non ci sta (2026-11-29); su
	# ARM/RPi resta installabile al primo uso
	_extra=""; [ "$_a" = x86_64 ] && _extra="$O/extra-apks/x86_64"
	( cd "$W/g-$_a" && NXS_VERSION="$VER" NXS_OVERLAY="$_d" NXS_REPO_ROOT="$R" \
	  NXS_EXTRA_APKS="$_extra" sh "$R/build-alpine/genapkovl-nexussec.sh" nexussec )
	mv "$W/g-$_a/nexussec.apkovl.tar.gz" "$_out"
	ls -l "$_out" | awk '{printf "  apkovl %s: %.1f MB\n", "'"$_a"'", $5/1048576}'
}

if [ -n "${SALTA_X86:-}" ] && [ -f "$O/alpine-nexussec-$NUO-x86_64.iso" ]; then
echo "[release] 1/4 x86_64: gia' pronta (SALTA_X86)"
else
echo "[release] 1/4 x86_64 (fast-boot)"
"$X" -osirrox on -indev "$O/alpine-nexussec-$VEC-x86_64.iso" -extract /nexussec.apkovl.tar.gz "$W/old-x86.tgz" >/dev/null 2>&1
apkovl x86_64 "$W/old-x86.tgz" "$W/apkovl-x86_64.tgz"
bash "$R/build-alpine/fastboot-locale.sh" "$BASE" "$W/apkovl-x86_64.tgz" \
	"$O/alpine-nexussec-$NUO-x86_64.iso" x86_64 "$W/fb" > "$W/fastboot.log" 2>&1 \
	|| { tail -30 "$W/fastboot.log"; exit 1; }
grep -E "verity|firm|preinstall|FATTO" "$W/fastboot.log" | sed 's/^/  /'
fi

if [ -n "${SOLO_X86:-}" ]; then
	chmod -R u+w "$W" 2>/dev/null || true; rm -rf "$W"
	echo "[release] FATTO (solo x86_64, SOLO_X86)"; exit 0
fi
echo "[release] 2/4 aarch64 (remaster)"
"$X" -osirrox on -indev "$O/alpine-nexussec-$VEC-aarch64.iso" -extract /nexussec.apkovl.tar.gz "$W/old-arm.tgz" >/dev/null 2>&1
apkovl aarch64 "$W/old-arm.tgz" "$W/apkovl-aarch64.tgz"
if ! python3 "$R/build-alpine/remaster-apkovl.py" "$O/alpine-nexussec-$VEC-aarch64.iso" \
	"$O/alpine-nexussec-$NUO-aarch64.iso" "$W/apkovl-aarch64.tgz" "$VD" "$ND"; then
	# apkovl troppo grande per lo spazio della vecchia ISO (2026-12-11, +851
	# byte): xorriso replay (come kernel-swap.sh, avvio ibrido identico) rifa'
	# la ISO con l'apkovl nuovo gia' dentro, poi il remaster cambia solo la data
	# dell'etichetta (stesso apkovl: lo spazio ora basta). Niente funzioni tolte.
	echo "  spazio insufficiente: ISO aarch64 rifatta con xorriso replay"
	rm -f "$O/alpine-nexussec-$NUO-aarch64.iso" "$W/arm-largo.iso"
	"$X" -indev "$O/alpine-nexussec-$VEC-aarch64.iso" -outdev "$W/arm-largo.iso" \
		-boot_image any replay \
		-map "$W/apkovl-aarch64.tgz" /nexussec.apkovl.tar.gz 2>&1 \
		| grep -E "completed|FAILURE|SORRY" || true
	[ -s "$W/arm-largo.iso" ] || { echo "xorriso replay aarch64 fallito" >&2; exit 1; }
	python3 "$R/build-alpine/remaster-apkovl.py" "$W/arm-largo.iso" \
		"$O/alpine-nexussec-$NUO-aarch64.iso" "$W/apkovl-aarch64.tgz" "$VD" "$ND" \
		|| { rm -f "$O/alpine-nexussec-$NUO-aarch64.iso"; echo "remaster aarch64 fallito" >&2; exit 1; }
	rm -f "$W/arm-largo.iso"
fi

echo "[release] 3/4 Raspberry Pi"
gzip -dc "$O/nexussec-rpi-$VEC-aarch64.img.gz" > "$W/rpi.img"
mcopy -n -i "$W/rpi.img@@1M" ::/nexussec.apkovl.tar.gz "$W/old-rpi.tgz"
apkovl rpi "$W/old-rpi.tgz" "$W/apkovl-rpi.tgz"
mcopy -o -i "$W/rpi.img@@1M" "$W/apkovl-rpi.tgz" ::/nexussec.apkovl.tar.gz \
	|| { echo "l'apkovl non entra nella FAT del Raspberry" >&2; exit 1; }
gzip -9n -c "$W/rpi.img" > "$O/nexussec-rpi-$NUO-aarch64.img.gz"
rm -f "$W/rpi.img"
mkdir -p "$W/rpitar"
tar xzf "$O/nexussec-rpi-$VEC-aarch64.tar.gz" -C "$W/rpitar"
cp "$W/apkovl-rpi.tgz" "$W/rpitar/nexussec.apkovl.tar.gz"
( cd "$W/rpitar" && tar czf "$O/nexussec-rpi-$NUO-aarch64.tar.gz" --owner=0 --group=0 . )

echo "[release] 4/4 impronte"
( cd "$O" && sha256sum "alpine-nexussec-$NUO-x86_64.iso" "alpine-nexussec-$NUO-aarch64.iso" \
	"nexussec-rpi-$NUO-aarch64.img.gz" "nexussec-rpi-$NUO-aarch64.tar.gz" > "SHA256SUMS-$NUO.txt" )
cat "$O/SHA256SUMS-$NUO.txt"
chmod -R u+w "$W" 2>/dev/null || true
rm -rf "$W"
echo "[release] FATTO. Firma: build-alpine/firma-release.sh $NUO"
