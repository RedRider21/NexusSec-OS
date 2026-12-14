# NexusSec - profilo shell utente 'nexus'.
# I tool installati via pip (pipx) finiscono in ~/.local/bin: lo mettiamo nel
# PATH PRIMA di startx, cosi' lo ereditano la sessione X, il pannello e i tool
# lanciati dal menu (altrimenti i tool pip risultano "non trovati").
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) PATH="$HOME/.local/bin:$PATH"; export PATH ;;
esac

# Shim dei tool del catalogo (generati a boot in /run/nxs-shims): messi in
# FONDO al PATH, fanno partire l'installazione on-demand quando si digita in
# terminale il nome di un tool non ancora installato (come dal menu). Se il
# tool e' gia' installato vince il binario reale; i comandi non in catalogo
# restano "non trovati".
case ":$PATH:" in
  *":/run/nxs-shims:"*) ;;
  *) PATH="$PATH:/run/nxs-shims"; export PATH ;;
esac

# Perimetro autorizzato: con il limite acceso, ~/.cache/nxs/perimetro-guardia
# contiene un piccolo controllo per ogni strumento di rete del catalogo (sta in
# TESTA al PATH, prima di tutto). Con il limite spento la cartella e' vuota e
# non cambia nulla. Rigenerata qui (veloce) e a ogni modifica del perimetro.
case ":$PATH:" in
  *":$HOME/.cache/nxs/perimetro-guardia:"*) ;;
  *) PATH="$HOME/.cache/nxs/perimetro-guardia:$PATH"; export PATH ;;
esac
if { [ -f "$HOME/.config/nxs/perimetro.json" ] || [ -f "$HOME/.config/nxs/pratica-aperta" ]; } \
   && command -v nxs-perimetro >/dev/null 2>&1; then
  nxs-perimetro guardia >/dev/null 2>&1
fi

# Prompt commutabile: busybox ash legge $ENV a ogni shell interattiva. Lo
# esportiamo QUI (prima di startx) cosi' lo ereditano X, i terminali e le shell
# figlie -> il prompt scelto (nxs-prompt) vale ovunque. bash usa invece ~/.bashrc
# (che sorgia lo stesso shrc). Vedi ~/.config/nxs/shrc.
export ENV="$HOME/.config/nxs/shrc"

# XDG_RUNTIME_DIR per PipeWire/WirePlumber (la live non ha logind/elogind).
# La dir /run/user/<uid> la crea local.d (di proprieta' nexus). Lo esportiamo
# qui, PRIMA di startx, cosi' X, il pannello e i tool audio lo ereditano.
export XDG_RUNTIME_DIR="/run/user/$(id -u)"

# Lingua interfaccia (scelta con nxs-lang, salvata in ~/.config/nxs/lang):
# esportata QUI prima di startx cosi' il desktop (nxs-files) e le app che leggono i
# file .desktop scelgono i Name[xx]/Comment[xx] della lingua giusta. I messaggi
# propri di NexusSec passano da nxs_i18n (indipendente); LANGUAGE/LANG servono
# ai .desktop e alle app di terze parti. Cambiando lingua a runtime il pannello
# si riaggiorna subito; le icone del desktop seguono al prossimo login.
_nxslang="$(cat "$HOME/.config/nxs/lang" 2>/dev/null || echo it)"
case "$_nxslang" in
  en) export LANGUAGE=en LANG=en_US.UTF-8 ;;
  fr) export LANGUAGE=fr LANG=fr_FR.UTF-8 ;;
  es) export LANGUAGE=es LANG=es_ES.UTF-8 ;;
  de) export LANGUAGE=de LANG=de_DE.UTF-8 ;;
  *)  export LANGUAGE=it LANG=it_IT.UTF-8 ;;
esac
# Menu del tasto destro di Openbox nella stessa lingua (solo se e' ancora
# quello di serie: le modifiche dell'utente non si toccano).
command -v nxs-lang >/dev/null 2>&1 && nxs-lang sync-menu >/dev/null 2>&1 || true

# Avvia la sessione grafica sulla prima console. Se X FALLISCE, NON va in loop:
# mostra l'errore di Xorg + stato driver/DRM e lascia una shell (diagnostica).
if [ -z "$DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ]; then
  # Persistenza CIFRATA (LUKS): se presente e non ancora sbloccata, chiedi la
  # passphrase QUI (tty interattiva) prima di startx. Se assente, non fa nulla.
  command -v nxs-unlock-data >/dev/null 2>&1 && nxs-unlock-data login
  # Sessione grafica in LOOP: al logout (uscita pulita di startx) la sessione X
  # riparte e si torna al LOGIN GRAFICO (come un display manager), sia con il
  # gate di login attivo (/etc/nxs/greeter.on) sia sulla live normale. La
  # console testuale resta su tty2 (Ctrl+Alt+F2).
  while :; do
    # messaggi di X in un file, non sulla console (restava testo a vista tra
    # una sessione e l'altra); gli errori veri stanno comunque in Xorg.0.log
    startx >"${XDG_RUNTIME_DIR:-/tmp}/nxs-startx.log" 2>&1
    ec=$?
    [ "$ec" = "0" ] || break                 # X fallito -> diagnostica sotto
    # Logout: si riparte dal LOGIN GRAFICO (nxs-greeter) per rientrare oppure
    # riavviare/spegnere, come con un display manager, sia sulla live sia col
    # gate attivo. Il segnale e' questo file: .xinitrc mostra il login PRIMA di
    # costruire il desktop, l'autostart salta splash/benvenuto/selettore.
    : > "${XDG_RUNTIME_DIR:-/tmp}/nxs-relogin" 2>/dev/null || true
    clear                                     # niente testo tra le due sessioni
    sleep 1                                   # anti-spin
  done
  clear
  echo "=================================================================="
  echo " NexusSec: avvio grafico (startx) FALLITO  [codice $ec]"
  echo "=================================================================="
  echo "--- Errori Xorg (/var/log/Xorg.0.log) ---------------------------"
  grep -E "\(EE\)|\(WW\)|no screens|Cannot|Fatal|Failed|modeset|vmware|vbox|fbdev|vesa" \
       /var/log/Xorg.0.log 2>/dev/null | tail -30
  echo "--- /dev/dri (KMS/DRM) ------------------------------------------"
  ls -l /dev/dri 2>/dev/null || echo "  NESSUN /dev/dri -> il modulo DRM non si e' caricato"
  echo "--- moduli DRM caricati -----------------------------------------"
  lsmod 2>/dev/null | grep -iE "drm|vmwgfx|vboxvideo|qxl|bochs" || echo "  (nessun modulo drm)"
  echo "--- driver video Xorg installati --------------------------------"
  ls /usr/lib/xorg/modules/drivers/ 2>/dev/null
  echo "=================================================================="
  echo " Riprova grafica:  startx        Spegni:  poweroff"
  echo " (manda uno screenshot di questa schermata)"
  echo "=================================================================="
  exec /bin/sh
fi
