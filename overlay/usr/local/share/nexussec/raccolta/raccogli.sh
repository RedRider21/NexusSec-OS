#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
#
# Raccolta di primo intervento per Linux (sh POSIX, niente bash obbligatorio).
# SOLO LETTURE: legge /proc, /etc, i registri e copia gli storici dei browser.
# Meglio da root (sudo sh raccogli.sh): da utente vede solo i propri processi.
# Scrive in risultati/<host>-<data UTC> accanto allo script (o in
# $NXS_RACCOLTA_OUT), con manifesto.tsv delle impronte SHA-256.

set -u
QUI=$(cd "$(dirname "$0")" && pwd)
INIZIO=$(date -u +%Y-%m-%dT%H:%M:%SZ)
H=$(hostname 2>/dev/null || cat /proc/sys/kernel/hostname)
OUT="${NXS_RACCOLTA_OUT:-$QUI/risultati}/$H-$(date -u +%Y%m%d-%H%M%S)"
GIORNI=14
mkdir -p "$OUT/browser" || exit 1
ERR="$OUT/errori.txt"
: > "$ERR"
T=$(printf '\t')

passo() { echo "* $1"; }
pulisci() { tr '\t\n\r' '   '; }
mtime() { stat -c %Y "$1" 2>/dev/null || echo ""; }

passo sistema
{
  printf 'computer\tsistema\tkernel\tavvio\tora_utc\tutente\tamministratore\ttipo\n'
  OS=$(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-Linux}")
  BT=$(awk '/^btime/{print $2}' /proc/stat)
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\tlinux\n' "$H" "$OS" "$(uname -r)" "$BT" "$INIZIO" \
    "$(id -un)" "$([ "$(id -u)" = 0 ] && echo True || echo False)"
} > "$OUT/sistema.tsv"

passo processi
BT=$(awk '/^btime/{print $2}' /proc/stat)
HZ=$(getconf CLK_TCK 2>/dev/null || echo 100)
VISTI="$OUT/.visti"
: > "$VISTI"
printf 'pid\tppid\tutente\tpercorso\tcomando\tavvio\n' > "$OUT/processi.tsv"
printf 'percorso\tsha256\tcancellato\n' > "$OUT/eseguibili.tsv"
for d in /proc/[0-9]*; do
  p=${d#/proc/}
  st=$(cat "$d/stat" 2>/dev/null) || continue
  resto=${st##*) }
  # shellcheck disable=SC2086
  set -- $resto
  ppid=$2
  shift 19
  avv=$(( BT + $1 / HZ ))
  exe=$(readlink "$d/exe" 2>/dev/null || true)
  cmd=$(tr '\0' ' ' < "$d/cmdline" 2>/dev/null | pulisci)
  ut=$(stat -c %U "$d" 2>/dev/null)
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$p" "$ppid" "$ut" "$exe" "$cmd" "$avv" >> "$OUT/processi.tsv"
  if [ -n "$exe" ] && ! grep -qxF "$exe" "$VISTI"; then
    echo "$exe" >> "$VISTI"
    h=$(sha256sum "$d/exe" 2>/dev/null | cut -d' ' -f1)
    canc=False
    case "$exe" in *" (deleted)") canc=True ;; esac
    printf '%s\t%s\t%s\n' "$exe" "$h" "$canc" >> "$OUT/eseguibili.tsv"
  fi
done
rm -f "$VISTI"

passo connessioni
if command -v ss >/dev/null 2>&1; then
  { printf 'proto\tstato\tlocale\tremoto\tprocesso\n'
    ss -tunapH 2>/dev/null | awk -v OFS='\t' '{p=""; for(i=7;i<=NF;i++) p=p $i " "; print $1,$2,$5,$6,p}'
  } > "$OUT/connessioni.tsv"
fi
(netstat -tunap 2>/dev/null || true) > "$OUT/netstat.txt"

passo utenti
{
  printf 'nome\tuid\tgid\thome\tshell\tamministratore\n'
  ADM=$(awk -F: '$1=="sudo"||$1=="wheel"||$1=="admin"{print $4}' /etc/group | tr ',' ' ')
  while IFS=: read -r n _ uid gid _ home sh; do
    a=False
    [ "$uid" = 0 ] && a=True
    for x in $ADM; do [ "$x" = "$n" ] && a=True; done
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$n" "$uid" "$gid" "$home" "$sh" "$a"
  done < /etc/passwd
} > "$OUT/utenti.tsv"
(who 2>/dev/null || true) > "$OUT/sessioni.txt"
(last --time-format iso -n 500 2>/dev/null || last -F -n 500 2>/dev/null || true) > "$OUT/accessi.txt"

passo avvio
{
  printf 'dove\tnome\tcomando\tdata\n'
  for f in /etc/crontab /etc/cron.d/* /var/spool/cron/crontabs/* /var/spool/cron/*; do
    [ -f "$f" ] || continue
    m=$(mtime "$f")
    grep -v '^[[:space:]]*#' "$f" 2>/dev/null | grep -v '^[[:space:]]*$' | grep -v '^[A-Z_]*=' |
      while IFS= read -r r; do printf 'cron\t%s\t%s\t%s\n' "$f" "$(echo "$r" | pulisci)" "$m"; done
  done
  for f in /etc/systemd/system/*.service /etc/systemd/system/*/*.service /etc/systemd/system/*.timer \
           /home/*/.config/systemd/user/*.service /root/.config/systemd/user/*.service; do
    [ -f "$f" ] || continue
    [ -L "$f" ] && continue
    c=$(grep -m1 '^ExecStart=' "$f" 2>/dev/null | cut -d= -f2- | pulisci)
    printf 'systemd\t%s\t%s\t%s\n' "$f" "$c" "$(mtime "$f")"
  done
  for f in /etc/rc.local /etc/local.d/*.start /etc/profile.d/*.sh /etc/ld.so.preload; do
    [ -f "$f" ] || continue
    printf 'sistema\t%s\t%s\t%s\n' "$f" "$(head -c 400 "$f" 2>/dev/null | pulisci)" "$(mtime "$f")"
  done
  for f in /home/*/.config/autostart/*.desktop /root/.config/autostart/*.desktop /etc/xdg/autostart/*.desktop; do
    [ -f "$f" ] || continue
    printf 'autostart\t%s\t%s\t%s\n' "$f" "$(grep -m1 '^Exec=' "$f" | cut -d= -f2- | pulisci)" "$(mtime "$f")"
  done
  for f in /home/*/.ssh/authorized_keys /root/.ssh/authorized_keys; do
    [ -f "$f" ] || continue
    m=$(mtime "$f")
    grep -v '^[[:space:]]*#' "$f" 2>/dev/null | grep -v '^[[:space:]]*$' |
      while IFS= read -r r; do printf 'ssh\t%s\t%s\t%s\n' "$f" "$(echo "$r" | awk '{print $1, $NF}' | pulisci)" "$m"; done
  done
} > "$OUT/avvio.tsv" 2>>"$ERR"

passo registri
if command -v journalctl >/dev/null 2>&1; then
  journalctl -q --no-pager -o short-iso --since "-${GIORNI}d" \
    SYSLOG_FACILITY=4 SYSLOG_FACILITY=10 2>>"$ERR" | tail -n 50000 > "$OUT/registri.txt"
fi
for f in /var/log/auth.log /var/log/secure /var/log/messages; do
  [ -r "$f" ] && tail -n 50000 "$f" > "$OUT/$(basename "$f").txt"
done

passo browser
for home in /home/* /root; do
  [ -d "$home" ] || continue
  u=$(basename "$home")
  for base in .config/google-chrome:Chrome .config/chromium:Chromium .config/microsoft-edge:Edge \
              .config/BraveSoftware/Brave-Browser:Brave .mozilla/firefox:Firefox \
              snap/firefox/common/.mozilla/firefox:Firefox; do
    dir=${base%%:*}; nome=${base##*:}
    for prof in "$home/$dir"/*/; do
      [ -d "$prof" ] || continue
      pn=$(basename "$prof")
      for f in History places.sqlite; do
        [ -f "$prof$f" ] || continue
        dest=$(printf '%s_%s_%s_%s' "$u" "$nome" "$pn" "$f" | tr -c 'A-Za-z0-9._\n-' '_')
        cp "$prof$f" "$OUT/browser/$dest" 2>>"$ERR"
        [ -f "$prof$f-wal" ] && cp "$prof$f-wal" "$OUT/browser/$dest-wal" 2>>"$ERR"
      done
    done
  done
done

FINE=$(date -u +%Y-%m-%dT%H:%M:%SZ)
{
  printf 'computer\ttipo\tinizio\tfine\tscript_sha256\tgiorni\n'
  printf '%s\tlinux\t%s\t%s\t%s\t%s\n' "$H" "$INIZIO" "$FINE" "$(sha256sum "$0" | cut -d' ' -f1)" "$GIORNI"
} > "$OUT/raccolta.tsv"
( cd "$OUT" && { printf 'file\tbyte\tsha256\n'
  find . -type f ! -name manifesto.tsv | sed 's|^\./||' | sort | while IFS= read -r f; do
    printf '%s\t%s\t%s\n' "$f" "$(stat -c %s "$f")" "$(sha256sum "$f" | cut -d' ' -f1)"
  done; } > manifesto.tsv )
echo
echo "Raccolta completata: $OUT"
