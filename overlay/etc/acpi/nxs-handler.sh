#!/bin/sh
# nxs-handler.sh - gestione eventi ACPI (chiamato da acpid, come root).
#
# La live non ha logind: qui gestiamo gli eventi hardware "a mano".
#   - chiusura coperchio -> blocca lo schermo della sessione X dell'utente;
#   - tasto di accensione -> spegnimento PULITO (nxs-shutdown fa lbu commit).
#
# acpid gira da root: per agire sulla sessione grafica dell'utente 'nexus'
# eseguiamo il comando come lui, con DISPLAY/XAUTHORITY della sessione startx.
KIND="${1:-}"; shift 2>/dev/null || true

# C'e' un monitor esterno collegato? (uscite DRM diverse dal pannello interno
# eDP/LVDS/DSI con status "connected"; letto dal kernel, senza X)
esterno_collegato() {
  for f in /sys/class/drm/card*-*/status; do
    [ -r "$f" ] || continue
    case "${f%/status}" in *-eDP-*|*-LVDS-*|*-DSI-*) continue ;; esac
    [ "$(cat "$f" 2>/dev/null)" = connected ] && return 0
  done
  return 1
}
EVENT="$*"

U=nexus
run_x() {  # esegue "$@" nella sessione X dell'utente
  su "$U" -c "DISPLAY=:0 XAUTHORITY=/home/$U/.Xauthority $*" 2>/dev/null || true
}

case "$KIND" in
  lid)
    # Coperchio chiuso CON un monitor esterno collegato = si lavora sull'esterno
    # (2026-12-12): niente salvaschermo/blocco e disposizione degli schermi
    # applicata SUBITO (prima la applicava solo nxs-screens-watch dopo 3-4 s:
    # nel frattempo sull'esterno si vedeva una parte del desktop e partiva il
    # salvaschermo). Senza esterno: blocco alla chiusura come prima. In ogni
    # caso (anche alla riapertura) si riallineano gli schermi.
    if esterno_collegato; then
      run_x nxs-screens policy
    else
      case "$EVENT" in
        *close*) run_x nxs-screensaver ;;
        *)       run_x nxs-screens policy ;;
      esac
    fi
    ;;
  power)
    # spegnimento pulito; se nxs-shutdown non c'e', poweroff diretto
    if command -v nxs-shutdown >/dev/null 2>&1; then
      run_x nxs-shutdown poweroff || poweroff
    else
      poweroff
    fi
    ;;
esac
exit 0
