# NexusSec OS — istruzioni per Claude

Distro Linux live x86_64 per la **cybersecurity**, basata su **Alpine Linux**
(musl, `apk`, OpenRC). Desktop **Openbox** con **pannello e Centro di Controllo
nativi in Python (GTK3)** — la barra Python e' riusata dal precedente progetto
TinyCore. Specializzazione a **profili dinamici** (Pen Testing, Forensics,
OSINT, Web): ogni profilo e' un **meta-pacchetto apk** `sec-profile-*`; i tool
pesanti girano in **container Podman**; sandbox leggera con **bubblewrap**.

> Storia: il progetto nasce come clone TinyCore; e' stato **migrato ad Alpine**.
> Tutto cio' che era TinyCore (`deb2tcz`, shim `apt`, `.tcz`, isolinux, utente
> `tc`) e' stato rimosso. Non reintrodurlo.

L'obiettivo finale resta incapsulare un **agente AI Python** al cuore del
sistema (non ancora presente). Tutto deve restare **minimale, estetico, a basso
consumo**.

## Lingua e stile

- Contenuti user-visible (README, menu, log, messaggi) in **italiano** con
  accenti corretti. Commenti nei sorgenti in italiano informale.
- **i18n** (`nxs_i18n`): l'italiano e' la lingua SORGENTE (chiavi in
  `strings/it.json`); traduzioni in en/fr/es/de. Le stringhe UI nuove vanno
  aggiunte come chiave `it` + traduzioni e usate via `t("chiave")` (fallback
  lingua->en->it->chiave: non rompe mai la UI). Lingua attiva in
  `~/.config/nxs/lang`, cambiabile da menu (voce Lingua) o `nxs-lang set`.
- UI **flat**, niente emoji nei file salvo richiesta. Palette: `#050a14`
  (sfondo), `#0a1a26` (pannello), `#00e5ff` (accent), `#c8f5ff` (testo),
  `#5a8a9a` (tenue), `#1a3a52` (bordi), `#ff5a8a` (allarme). L'accent puo'
  cambiare col profilo (vedi sotto).

## Architettura

```
NexusSec-OS/
├── overlay/                         # payload iniettato nella live (apkovl)
│   ├── usr/local/bin/nxs-*          # launcher shell (panel, profile, tool, browser, ...)
│   ├── usr/local/lib/nxs_cc/        # pannello (panel.py) + Centro di Controllo (GTK3)
│   ├── usr/local/lib/nxs_i18n/      # i18n condiviso (t(), strings/{it,en,fr,es,de}.json)
│   ├── usr/local/lib/nxs_profiles/  # model, isolation, selector, cli
│   ├── usr/local/share/nexussec/    # profiles.json + repo.json
│   ├── home/nexus/                  # .xinitrc, .config/openbox/{rc,autostart,menu}, .themes, sfondi
│   └── etc/local.d/nexussec.start   # init runtime (servizio OpenRC 'local')
├── aports/                          # APKBUILD: nexussec-base + sec-profile-{pentest,forensics,osint,web}
├── build-alpine/                    # genapkovl-nexussec.sh + mkimg.nexussec.sh + README build
├── build/make-wallpaper.sh          # sfondi per profilo (ImageMagick)
└── Makefile                         # wallpaper / check / apkovl / iso / clean
```

## Sistema profili (nxs_profiles) — il cuore

Pacchetto Python **senza dipendenze GTK in model/isolation/cli** (importabili da
CLI e pannello); solo `selector.py` usa GTK.

- **model.py** — carica `profiles.json`/`repo.json` da
  `/usr/local/share/nexussec/`; profilo attivo in `/etc/sec_os/state.json`
  (fallback `~/.config/nxs/profile`). `activate_profile(key, clean_previous)`:
  `apk add --no-cache sec-profile-<key>` (+ opzionale `apk del` del precedente),
  poi applica **sfondo** (feh) e **accent** (scrive `~/.config/nxs/accent.css`,
  caricato da `nxs_cc.common.apply_css`). `apply_current()` riapplica sfondo+accent
  all'avvio senza reinstallare. Percorsi override via env (`NXS_PREFIX`,
  `NXS_STATE`, `NXS_CONF_DIR`, `NXS_BG_DIR`) per test su host.
- **isolation.py** — per ogni tool sceglie il `method` (repo.json):
  - `apk` : `apk add` (+ sandbox bwrap se `NXS_ISOLATE=1`);
  - `container` : **Podman** (`podman pull` / `podman run --rm -it -v ~/NexusSec-loot:/loot [--net host] [--entrypoint X]`); per Metasploit, ZAP, WPScan, Volatility3, ...;
  - `pip` : `pipx install` (fallback `pip --user --break-system-packages`);
  - `git` : `git clone` + venv dedicato + launcher in `~/.local/bin` (tool che NON
    sono pacchetti PyPI, es. metagoofil; campi `git`,`entry`,`bin`);
  - `kali` : esegue dentro `kalilinux/kali-rolling` (`apt install` + `podman commit
    localhost/nxs-kali-<tool>`); canale Debian mantenuto per i tool Kali non
    disponibili come apk su musl (campo opz. `apt`). NB: i repo APT Parrot/Kali
    NON si usano direttamente (.deb glibc incompatibili con musl) ma via container.
  `install/run/launch/uninstall/is_installed`. `launch` = installa-se-serve +
  esegue in foreground (per girare in terminale). **Verifica fonti**:
  `python3 build/nxs-sources-check.py` controlla che ogni link sia vivo e genera
  `build/SOURCES.txt` (esce !=0 se rotto: usabile in CI periodica).
- **selector.py** — GTK3, riusa il CSS di `nxs_cc.common`. Schede profilo +
  spunta "Pulisci profilo precedente". Su Applica: `activate_profile` e riavvia
  il pannello.
- **cli.py** — backend di `nxs-tool` (`profile`/`apply`/`profiles`/`list`/
  `install`/`run`/`launch`/`uninstall`).

Dati: `profiles.json` (6 profili + base: accent, wallpaper, icon, meta, tools; Red/Blue Team anche `fasi`)
e `repo.json` (catalogo: category, method, apk/image/pip, bin, description).
Set di tool allineato per categoria a Kali/Parrot.

Integrazione pannello (`nxs_cc/panel.py`): import "morbido" di
`nxs_profiles.model` (try/except). Il menu start mostra "Profilo: <Nome>
(cambia)" -> `nxs-profile`, poi una voce per tool che apre
`lxterminal -e "nxs-tool launch <tool>"` (**stringa singola** dopo `-e`, niente
`sh -c` annidato).

## Sfondi per profilo

`build/make-wallpaper.sh` genera `nebula.png` (base) +
`pentest/forensics/osint/web.png` in
`overlay/home/nexus/.themes/NexusSec-Core/backgrounds/`. **Gotcha ImageMagick**:
lo starfield usa `-threshold 99.75%` (solo lo 0.25% piu' luminoso = stella); con
`0.25%` l'immagine diventa quasi bianca.

## Avvio (Alpine)

- `genapkovl-nexussec.sh` crea l'apkovl: utente `nexus` (wheel + doas),
  autologin tty1 (inittab `agetty --autologin`), servizi OpenRC, e inietta tutto
  `overlay/`.
- `.profile` di nexus: su tty1 esegue `startx` -> `.xinitrc` -> `openbox-session`.
- autostart Openbox: `nxs-tool apply` (sfondo+accent), `nxs-files --desktop`,
  `nxs-panel`, poi `nxs-profile` (selettore).

## Build

**Aggiornamenti normali: REMASTER locale** (vedi gotcha "ISO in LOCALE" e
README > Build). Build completa da zero solo se cambiano kernel/pacchetti:
su host NON-Alpine si usa **`build-alpine/build-in-container.sh`** (serve solo
podman/docker): compila i meta-pacchetti con `abuild` e crea l'ISO con
`mkimage` dentro un container `alpine:edge` **detached** (`nexussec-build`),
output in `out/`. Su Alpine si puo' usare direttamente abuild + mkimage
(vedi `build-alpine/README.md`). `make check`/`make wallpaper` girano ovunque.

Test: `qemu-system-x86_64 -m 4096 -enable-kvm -cdrom out/*.iso -boot d`
(headless: `-display none -qmp unix:...` + screendump via QMP; serve >=2-3GB
RAM perche' la live installa il desktop in tmpfs al boot).

### Gotcha build ISO (DURAMENTE imparati - non re-derivare)

- **`/etc/apk/world` nell'apkovl = cuore di tutto.** L'init dell'initramfs al
  boot installa SOLO `alpine-base` + i pacchetti in `/etc/apk/world`. La lista
  `apks=` di mkimage riempie solo il *repo sul media* (disponibilita'), NON
  decide cosa si installa. `genapkovl` DEVE scrivere `etc/apk/world` con
  `nexussec-base`, altrimenti boot minimale -> loop `can't run /sbin/agetty`.
- **Servizi base: NON scriverli a mano.** Creare `etc/.default_boot_services`
  (vuoto): l'init aggiunge il set standard, inclusi i CRITICI `modloop` (monta
  i moduli del kernel) e `hwdrivers`. Senza `modloop` -> nessun modulo -> niente
  DRM/grafica/rete. Aggiungere a mano solo gli extra in `runlevels/default`
  (local, dbus, udev, udev-trigger, networking).
- **`/home/nexus` finisce root** (il tar apkovl usa `--owner=0`): `local.d`
  fa `chown -R nexus:nexus /home/nexus` + crea `~/.local/share/xorg` ecc.,
  altrimenti Xorg/xauth non scrivono in home e startx fallisce.
- **`/etc/group` dell'apkovl SOVRASCRIVE quello di sistema**: deve essere la
  lista standard Alpine COMPLETA + `nexus` in video/input/audio/kvm/netdev/...
  (senza `video`+`input` Xorg non accede a /dev/dri e /dev/input).
- **Xorg**: `etc/X11/Xwrapper.config` con `needs_root_rights=yes` -> Xorg gira
  da root, funziona con qualsiasi driver (modesetting/vmware/qxl/vesa/fbdev) su
  VirtualBox/VMware/QEMU/HW senza logind/seatd. Driver in `nexussec-base`.
- **Boot BIOS+EFI**: il profilo (`mkimg.nexussec.sh`) DEVE settare
  `output_format="iso"` (non solo `image_ext`), altrimenti `section_syslinux`
  viene saltata e l'ISO esce SOLO-EFI (VirtualBox/SeaBIOS: "no bootable
  medium"). BIOS=isolinux (pkg `syslinux`), EFI=grub-efi. `grub-bios` NON serve.
- **alpine:edge usa apk-tools 3**: in `mkimage.sh` `--no-chown` e' alias di
  `--usermode` (vietato da root) -> il build script lo rimuove via sed.
- **Niente apostrofi** nel blocco `sh -ec '...'` di build-in-container.sh
  (chiuderebbero gli apici e farebbero "leakare" comandi sull'host).
- **Firmware**: il meta `linux-firmware` (~400MB, blob GPU) e `-intel` (122MB)
  gonfiano l'ISO. Usiamo il meta `nexussec-firmware` (subset wireless USB) nel
  MODLOOP via sed sulla sezione kernel (token CORTO: la lista finisce nel
  nome-dir della sezione, limite 255 char). ISO risultante ~725MB (0.7 GB): il salto da ~523MB e' dovuto al browser
  webkit2gtk preinstallato, non a una regressione.
- **Clone aports**: gitlab.alpinelinux.org va spesso in overload -> retry +
  mirror github.com/alpinelinux/aports nel build script.

### Gotcha pacchetti tool C in aports/ (DURAMENTE imparati, NON re-derivare)

I tool non in Alpine sono compilati come piccoli `.apk` del repo `nexussec`
(generati da `scratch/gen-apkbuilds.sh`, collaudati da `scratch/tooltest.sh`).
**Verifica le cause a monte, non a tentativi** (vedi feedback utente). Pattern
ricorrenti su **musl + gcc 15**:

- **podman rootless + tar**: non puo' ripristinare perm/owner all'unpack
  ("Operation not permitted"). Serve `export TAR_OPTIONS="--no-same-owner
  --no-same-permissions"` (gia' in build-in-container.sh e nell'harness).
  Effetto collaterale: toglie il bit exec -> `chmod +x configure` prima di
  lanciarlo per i sorgenti autotools.
- **gcc >=14 promuove a ERRORE**: implicit-function-declaration, int-conversion,
  incompatible-pointer-types, implicit-int. Declassare con `-Wno-error=...`.
- **gcc >=10 usa `-fno-common`** -> "multiple definition" di globali in header
  senza `extern`. Fix: `-fcommon` (es. dirb).
- **musl non ha le `*64` glibc** (`fopen64`...) -> `-Dfopen64=fopen` ecc.;
  `strcasestr`/`u_int` richiedono `-D_GNU_SOURCE` (+ `-include sys/types.h`);
  header glibc-only assenti (`error.h`, `sys/cdefs.h`) -> **shim** via `-I` con
  header creato al volo (es. scalpel error.h, bulk-extractor sys/cdefs.h).
- **Makefile fatti a mano IGNORANO `$CFLAGS`** dell'ambiente. Passare le flag
  sulla riga di `make` (override) o, per autotools, via `CFLAGS=... ./configure`.
  ATTENZIONE: alcune regole usano solo `${LDFLAGS}` (es. `chkdirs` di
  chkrootkit) -> i force-include vanno messi DENTRO `CC` per raggiungere OGNI
  regola. Non sovrascrivere CC se porta `-DVERSION` (foremost): appendere a
  `RAW_FLAGS` via sed.
- **OpenSSL 3**: ha RIMOSSO `SSLv2/SSLv3_client_method` e reso opaca `struct DH`
  -> patch sed dei metodi a `SSLv23` e disabilitare i moduli che accedono ai
  campi (medusa `--enable-module-vnc=no`).
- **man page non compresse**: `abuild` le rifiuta ("Found uncompressed man
  pages"). Per la live: NON installarle o `rm -rf "$pkgdir"/usr/share/man`.
- **symlink nei tarball**: tar (rootless) aborta sul chmod del link (es. medusa
  `README` -> `README.md`). Override `unpack()` con `tar --exclude=...`.
- **URL sorgente**: verificare i TAG reali via API GitHub (dmitry usa `v1.4.0`,
  non `1.3a`; chkrootkit/Magentron non ha tag -> branch `master`). Un 404 al
  checksum NON e' un errore di build: l'harness fa retry e mostra l'output.
- **mhash-dev NON esiste in Alpine** -> stegseek non e' apk: e' `container`
  (`docker.io/rickdejager/stegseek`).

### Gotcha runtime / desktop (testati su VirtualBox, non re-derivare)

- **CSS GTK3, NON GTK4**: `nxs_cc/common.py` (CSS) gira su GTK3. Proprieta'
  come `text-transform`, `letter-spacing` (e altre CSS web/GTK4) NON esistono in
  GTK3: `Gtk.CssProvider.load_from_data` SOLLEVA un'eccezione sul CSS invalido.
  Siccome `apply_css()` e' chiamata all'avvio da TUTTE le app NexusSec, un CSS
  rotto le fa crashare tutte -> niente barra, niente menu, le icone desktop non
  lanciano nulla (sintomo: sfondo+icone visibili ma nulla parte). `apply_css`
  ora avvolge il load in try/except (difensivo), ma evitare comunque proprieta'
  GTK4. Per l'uppercase usare `.upper()` in Python, non `text-transform`.
- **Xorg su VirtualBox VMSVGA**: il driver `xf86-video-vmware` va in SEGFAULT
  ("Unable to map BAR"). RIMOSSO dai depends: Xorg usa `modesetting` via
  `vmwgfx` (DRM gia' presente). Tenere vboxvideo/qxl/vesa/fbdev come alternative.
- **Xorg gira da root**: `etc/X11/Xwrapper.config` con `needs_root_rights=yes`.
- **`/etc/hosts` deve risolvere l'hostname** (`nexussec`): senza, xinit/xauth
  falliscono con `bad display name "nexussec:0"`. Lo scrive genapkovl.
- **Pannello che spariva applicando un profilo**: bug del riavvio barra. NON
  fare `sh -c "pkill -f nxs_cc.panel; ... nxs-panel"`: "nxs_cc.panel" e'
  nell'argv di quella shell e `pkill -f` la suicida. Fix: `pkill` DIRETTO (si
  auto-esclude) + launcher separato il cui argv non contiene il pattern
  (selector.py, panelcfg.py, views.py).
- **Finestre non gestibili** (no move/min/max/close): `rc.xml` deve essere il
  default Openbox COMPLETO (sezione `<mouse>` con tutti i context Frame/
  Titlebar/Close/...). Personalizzati solo theme(NexusSec-Core)/margins(bottom
  34)/desktops/keybind. Un rc.xml ridotto rompe la gestione finestre.
- **Desktop = `nxs-files --desktop` (2026-12-12, PCManFM TOLTO).** Pacchetto
  `nxs_files` portato da Vesper (desktop.py, window.py, launcher.py, paths.py).
  Sfondo: `model.set_wallpaper` SCRIVE il percorso in
  `~/.config/nxs/desktop-wallpaper` e il desktop lo sorveglia (feh solo se il
  desktop non gira); tema icone: il desktop sorveglia gtk-3.0/settings.ini e
  ricarica a caldo (niente piu' riavvio del desktop al cambio icone; solo
  `nxs-lang` lo riavvia, pattern `nxs_files [-]-desktop`). Allineamento in
  `~/.config/nxs/desktop-arrange` ("1"/"0"), posizioni in desktop-items.json.
  Tasto destro sul vuoto: Openbox NON vede i clic sulla finestra DESKTOP ->
  il desktop simula la scorciatoia RISERVATA `C-A-S-F12` (rc.xml, ShowMenu
  root-menu) con xdotool: non cambiarla. Il contesto `Desktop` di rc.xml NON
  deve avere mousebind sul tasto destro (con ShowMenu Openbox si prendeva il
  clic anche sopra le icone: niente menu dell'icona, visto in VM). Sottomenu "Icone del desktop" =
  pipe menu `nxs-files --desktop-menu`. I `.desktop` sul desktop partono
  senza conferma (niente libfm.conf). Prova sul PC: Xephyr + HOME e
  NXS_CONF_DIR temporanei, DBUS_SESSION_BUS_ADDRESS finto (se no le notifiche
  vanno sul desktop vero); senza Openbox il desktop copre la barra
  (abbassarlo con Xlib). "Aggiungi al desktop" del menu della barra:
  `nxs_files.launcher.add_to_desktop` (copia il .desktop delle app, crea
  `nxs-menu-*.desktop` per comandi/tool, icona non -symbolic, niente doppioni).
- **Meta-pacchetti nella release locale (2026-12-12)**: il repository NexusSec
  nell'apkovl veniva COPIATO dalla ISO precedente -> le dipendenze cambiate
  negli APKBUILD non arrivavano mai (c'era nexussec-base r13 con APKBUILD r15).
  Ora `release-locale.sh` (solo x86_64) rifa' nexussec-base con
  `build-alpine/rifai-meta-apk.py` (apk v2 firmato con la chiave arsenal,
  APKINDEX con `apk index` in alpine:3.22 offline). Su aarch64/RPi il meta sta
  nel repository DELLA ISO (il remaster non lo tocca): li' pcmanfm resta
  installato (non avviato) finche' non si rifa' la build completa.
- **Barra sotto supervisionata (2026-12-12)**: `nxs-panel` rilancia
  `nxs_cc.panel` se esce per errore (max 5 volte in 60 s); 0/143/130 o X
  morto = uscita voluta, niente rilancio. stderr in `~/.cache/nxs/panel.log`.
- **Coperchio (2026-12-12)**: `etc/acpi/nxs-handler.sh` con monitor esterno
  collegato (`/sys/class/drm/*/status`, esclusi eDP/LVDS/DSI) NON blocca: fa
  `nxs-screens policy` (pannello interno spento). Senza esterno: blocca.
- **Tool dal menu che chiudevano il terminale**: `nxs-run-tool` (wrapper) tiene
  aperto il terminale lasciando una shell dopo `nxs-tool launch`.
- **Browser**: il pacchetto Alpine NON e' `webkit2gtk` (inesistente) ma
  `webkit2gtk-4.1` (typelib WebKit2-4.1, che app.py richiede). DAL 2026.08.25 e'
  **PREINSTALLATO** (dep di `nexussec-base`, con `gst-plugins-bad`+`gst-libav`):
  NON rimuoverli. Motivo (causa a monte del "browser non parte / ci mette un
  secolo"): l'install on-demand via apk (a) NON parte OFFLINE da chiavetta (serve
  rete) e (b) online scarica ~50MB al primo avvio (lentissimo). Preinstallandolo
  l'avvio e' istantaneo e offline-ready, ed e' compilato contro la stessa base
  congelata (niente deriva di versione dell'edge rolling). Costo: ISO +~60MB,
  RAM +~220MB. I blocchi `apk add` in `nxs-browser` restano solo come fallback
  (no-op se gia' presente). Idem `nxs-player`: le sue dep gst sono ora nella base.
- **Audio: in VM va, su HW reale NO** (nessun suono ne' speaker ne' cuffie pur
  con un sink "Analog Stereo" presente). Causa a monte: mancavano `sof-firmware`
  (DSP audio dei portatili Intel/AMD moderni; senza, il kernel crea un nodo
  fantoccio che non pilota il codec) e `alsa-ucm-conf` (instradamento UCM per
  PipeWire). `sof-firmware` sta nel MODLOOP (dep di `nexussec-firmware`),
  `alsa-ucm-conf` nel root (dep di `nexussec-base`). In VM non servono (HDA
  emulata). NON rimuoverli. Lo sblocco mixer (`nxs-audio-unmute`, ALSA+wpctl con
  ritentativi, in autostart) copre l'auto-mute ma NON basta senza il firmware.

- **Logout = display manager, non finestra sopra al desktop** (2026-09-24).
  `.profile` fa girare `startx` in loop; al logout crea
  `$XDG_RUNTIME_DIR/nxs-relogin`. `.xinitrc` vede il flag e mostra
  `nxs-greeter` su **X nudo** (sfondo del profilo con feh sulla radice, NESSUN
  Openbox/pannello/pcmanfm dietro) e solo dopo l'accesso avvia la sessione;
  l'autostart salta splash/benvenuto/selettore e NON ripete il greeter. Prima
  il greeter partiva dall'autostart a desktop gia' costruito: si rivedeva il
  desktop per un attimo e il login sembrava finto. Senza WM `fullscreen()` non
  basta: il greeter si dimensiona e prende il fuoco da se'. Codici d'uscita:
  0 accesso, 3 Riavvia/Spegni (non aprire la sessione), altro = fail-open.

- **User namespace OBBLIGATORI per bwrap E Podman rootless (2026-10-07).** Sia la
  sandbox `bwrap` (tool apk/pip) sia Podman rootless (tool container/kali) aprono
  uno user namespace da utente NON privilegiato. Se il kernel della live li tiene
  a zero (`user.max_user_namespaces=0`) l'`unshare` fallisce con un messaggio
  FUORVIANTE: `bwrap: unshare user ns: No space left on device` (NON e' spazio
  disco: e' il limite dei namespace). Sintomo reale in VM: un tool gia' installato
  (es. enum4linux) stampa "sandbox bwrap attiva" e poi l'errore, e non parte mai;
  e qualsiasi install via container fallisce. Fix a monte: `nexussec.start` alza
  `user.max_user_namespaces` a 15000 a boot (+ `net.ipv4.ping_group_range`), e
  c'e' `etc/sysctl.d/00-nexussec.conf` per i sistemi installati. In piu'
  `isolation.bwrap_works()` COLLAUDA bwrap una volta sola: se non funziona, il
  tool gira SENZA sandbox (con avviso) invece di bloccarsi/ripetere (fallback con
  grazia). `NXS_ISOLATE=0` disattiva comunque la sandbox.

- **Installer (`nxs-install`): menu a CICLO + selezione disco a NUMERO
  (2026-10-07).** Prima era una passata singola: dopo "mostra dischi" (o qualsiasi
  voce) lo script finiva e `nxs-term` CHIUDEVA il terminale di colpo -> sembrava un
  errore. Ora e' un `while :` con `pausa()`: le voci informative e gli annullamenti
  tornano al menu; solo `exec ...` (installa) o `q` escono. Inoltre le voci
  "disco intero"/"a fianco" NON fanno piu' DIGITARE `/dev/sdX` (fonte di errori):
  si sceglie il disco/partizione da un elenco NUMERATO (`scegli_disco`/
  `scegli_destinazione`), con il supporto di avvio della live ESCLUSO
  (`_e_supporto_live`: iso9660/squashfs o montato sotto /media//.modloop). La
  persistenza (`nxs-persist` senza argomenti) aveva gia' il suo menu numerato.

- **FORK BOMB dagli shim del catalogo = sessione X che crasha (2026-10-10,
  DURAMENTE imparato).** Gli shim in `/run/nxs-shims` (uno per tool del catalogo,
  generati a boot da `nxs-gen-shims`, cartella in CODA al PATH) NON vanno mai
  scambiati per il tool installato. `isolation.is_installed()` e `build_cmd()`
  (e il pallino del menu in `panel.py`) facevano `shutil.which(<id/bin>)`: con gli
  shim nel PATH, `which` li trovava -> is_installed FALSO POSITIVO -> saltava
  l'installazione ed ESEGUIVA lo shim, che richiama `nxs-tool launch` -> ritrova
  lo shim -> **ricorsione infinita** = fork bomb (python+bwrap+sh a ripetizione)
  -> PID/RAM esauriti -> l'OOM killer ammazza Xorg -> **ritorno al login**.
  Sintomi: tool dato per "gia' installato" su live pura, messaggi a raffica,
  "ciclare", crash della sessione. Fix: **`isolation._which_real(name)`** fa
  `which` ma SCARTA i risultati dentro `/run/nxs-shims` (uno shim non e'
  un'installazione). Usato in `is_installed`, `build_cmd` e
  `panel._tool_installed_fast`. Regola: per sapere se un tool del catalogo e'
  installato, NON usare `have()`/`which()` nudo -> usa `_which_real()`.

- **Bluetooth "mostra solo MAC" (2026-11-20).** La risoluzione dei nomi in
  `nxs-bluetooth` FUNZIONA (verificata su host BlueZ 5.64: inquiry 12s + 2o giro,
  Alias->Name, produttore dal Company ID). Le voci "senza nome" sono dispositivi
  BLE che NON trasmettono un nome (indirizzo casuale: iPhone/orologi/beacon):
  nessun sistema puo' mostrarlo. Per questo `_list_devices` emette una 6a
  colonna `named` (1/0) e pannello + Gestione Bluetooth li NASCONDONO di default
  (come Android/iOS), con conteggio e casella "Mostra anche i dispositivi senza
  nome"; abbinati/connessi sempre visibili. Non togliere la colonna `named`.

- **Persistenza sulla chiavetta di avvio: MAI `parted` per lo spazio libero
  (2026-11-20, bug che CANCELLAVA la distro).** La ISO ibrida (xorriso) ha in MBR
  la partizione 1 (ISO9660) che parte dal SETTORE 0 e si sovrappone alla EFI (p2):
  `parted` non la vede e riporta "libero" tutto da 1.6MiB -> `nxs-persist`
  proponeva di creare NXSDATA SOPRA la distro. Fix: `free_area()` usa
  `sfdisk -F` (+ limite inferiore = fine dell'occupato letto da /sys,
  `_used_end_sect`), la partizione si crea con `sfdisk --append` (cambia solo la
  nuova voce: verificato 10 byte diversi sull'immagine) e `partx -a` (il disco
  di avvio e' in uso, partprobe fallirebbe). Dep `sfdisk`+`partx` in
  nexussec-base. Lo spazio dopo la distro e' il candidato CONSIGLIATO (rec=2).

- **HORUS: regole apprese il 2026-11-20 (non re-derivare).**
  - *Multi-finestra*: `app.py` = UN processo/server, tante finestre WebKit;
    porta in `$XDG_RUNTIME_DIR/nxs-horus-<uid>.port`; seconda invocazione ->
    POST `/api/open-window` (gancio `server.OPEN_WINDOW`), in ripiego browser
    apre una scheda sullo stesso server. `__main__` esce con `os._exit` (thread
    di servizio tenevano vivo il processo). Viste: `?vista=` + `VIEWS` in app.js.
  - *Guardia server* (`Handler._guard`): Host solo 127.0.0.1/localhost; POST
    solo Origin propria + `Content-Type: application/json`. Ogni nuova fetch
    POST della pagina DEVE mandare quell'header, o riceve 415.
  - *Barre di scorrimento*: in Chrome >=121 `scrollbar-width`/`scrollbar-color`
    fanno IGNORARE `::-webkit-scrollbar` (torna la barra di sistema con frecce):
    le proprieta' standard stanno SOLO nel blocco `@supports (-moz-appearance)`.
  - *Finestre trascinabili*: coordinate relative a `#stage` (offsetLeft), MAI
    getBoundingClientRect + innerWidth (saltavano di 340px fuori schermo).
  - *"use strict"* in app.js: ogni variabile va dichiarata (scanVia non lo era:
    barra di stato sempre "backend non raggiungibile").
  - *Menu Openbox*: si modifica SOLO `home/nexus/.config/openbox/menu.xml` +
    traduzioni in `build/make-openbox-menus.py`, poi si rigenera.

- **HORUS minacce, sala operativa, lingue (2026-12-06, non re-derivare).**
  - *Attori*: `nxs_horus/attori.py` + snapshot `data/attori.json.gz` generato da
    `build/make-horus-actors.py DIR` (MISP Galaxy threat-actor+ransomware,
    enterprise-attack.json, paesi Wikidata). Copia aggiornata dall'utente in
    `~/.config/nxs/horus-attori.json.gz` (vince sulla distro). Avviso MITRE
    obbligatorio nella scheda. API `/api/actors*`.
  - *Sala*: `sala.py` (pareti/disposizioni in `~/.config/nxs/horus-sala.json`,
    coda in `horus-sala-coda.json`, stato a long-poll con Condition, thread
    sorveglianze ogni 300 s che interroga l'API LOCALE di HORUS; al primo giro una
    sorveglianza memorizza i casi presenti e NON da' allarme). `?parete=<id>` =
    modalita' parete (ricarica con `&vista=` della parete; #map spostata nel
    riquadro). `app.py`: una finestra per monitor (Gdk + fullscreen_on_monitor);
    MAI chiamare `sala.config()` dal main thread (screens() aspetta il main loop:
    deadlock) -> usare `sala._load()`.
  - *LAN*: `lan.py`, TLS 47231/tcp (cert EC openssl in `~/.config/nxs/horus-lan`),
    scoperta UDP 47232, codice 6 cifre ogni 600 s (`compare_digest`), token
    `X-Horus-Token`, impronta fissata in `sale-note.json`; l'impronta va letta
    PRIMA di `getresponse()` (dopo il socket e' chiuso). Postazioni unite =
    sola lettura (`_SALA_RW` -> {"error":"readonly"}). Collaudo su una sola
    macchina: `NXS_HORUS_LAN_BIND=127.0.0.1` (niente firewall, niente rete).
  - *i18n*: `web/i18n.js` stile gettext (chiave = testo italiano, spazi
    normalizzati), dizionari `web/i18n/{en,fr,es,de}.json`, modelli con {0}.
    Testi composti da icona+nome vanno in DUE span (se no la chiave non combacia).
    `HorusLang.missing()` in console elenca le frasi senza traduzione: usarla
    dopo ogni modifica dell'interfaccia. `class="notr"` = non tradurre.
- **HORUS A1-A8 e semplificazione (2026-12-06, non re-derivare).**
  - *Prove (A1)*: `prove.py`; ogni `_fetch` registra la risposta nella
    raccolta CORRENTE (`prove.corrente()`/`prove.usa(rac)`): nei thread
    (ThreadPoolExecutor) va ripassata a mano con `with prove.usa(rac)`,
    altrimenti le prove si perdono. Le rotte avvolgono con
    `with prove.Raccolta("nome") as rac` e restituiscono `_prove: rac.ids`.
  - *Pivot (A2)*: `pivot.esegui(kind, value, pivot, S)` -> nodi/archi/righe;
    errori 401/403/429 tradotti in frasi chiare (rimandano al Centro di
    Controllo). Pivot delle fonti con chiave: `fonti.pivot_extra`.
  - *Canali (A4)*: catalogo UNICO `fonti.CANALI` (gruppi libero/chiave/
    pagamento/organizzazione); le fonti a pagamento sono attive solo con
    chiave **e** interruttore (`attivo()`), spente di serie. Chiavi in
    `~/.config/nxs/<file>.key` (600), scelte in `horus-canali.json`.
    `elenco(lingua)` non restituisce MAI il valore delle chiavi e traduce
    i testi da `data/fonti-lingue.json` (chiave = frase italiana: se cambi
    una frase del catalogo, aggiorna anche quel file). ACLED = OAuth
    password grant, si salvano solo i token (`acled-token.json`).
    Vista CC: `nxs_cc/horus_canali.py`, tessera `horuscanali`, vista `canali`.
  - *CTI (A5)*: `cti.py`; connessioni dirette (non Tor) alle piattaforme
    dell'organizzazione; `misp-invia` richiede `conferma:true` dal corpo.
  - *Squadra (A6)*: `squadra.py` + `lan.py`: chi si unisce resta in attesa
    (HTTP 202) finche' la principale non approva con un ruolo. Collaudo su
    una macchina: due HORUS con `NXS_HORUS_LAN_BIND=127.0.0.1` e
    `NXS_HORUS_NO_NOTIFY=1`, HOME diverse.
  - *Livelli (A7)*: `geo7.py` si registra in `extra.BUILDERS`; gli errori
    che iniziano con "serve " arrivano alla pagina come 400 con `canale`
    (la pagina apre il Centro di Controllo). GDELT SOLO via https.
  - *Scheda soggetto (A8)*: `soggetto.py`, POST `/api/soggetto`; motivo
    obbligatorio -> `registro.annota("horus-scheda-soggetto")`. Wikidata
    risponde 429 senza `S._WD_UA` (User-Agent descrittivo). GDELT DOC accetta
    una richiesta ogni 5 s: per le notizie si usa `S._news` (Google News +
    GDELT). Le ricerche web e la ricerca inversa sono solo COLLEGAMENTI
    (nessuna interrogazione nascosta dei motori).
  - *Semplificazione*: `web/inizio.js` (passi numerati `PASSI` per pannello,
    «Da dove comincio?», pulsante «?», `HORUS_guida.apri(argomento)`).
    La porta di HORUS e' EFFIMERA: il localStorage si perde a ogni avvio,
    quindi le scelte da ricordare vanno su disco (es. `/api/inizio` ->
    `~/.config/nxs/horus-inizio-visto`). Guida = pagine statiche
    `web/guida/<lingua>/index.html` (+ `guida.css`), ancore = argomenti;
    NON passano da i18n.js: ogni modifica va fatta nelle 5 lingue.
  - *Traduzioni*: `i18n/*.json` sono ORDINATI per chiave, una voce per riga
    (niente `indent=1` di json.dump: riformatterebbe tutto il file).
  - *Cambio di lingua (2026-12-06)*: `doText` ritraduce quando cambia `gen`
    (contatore incrementato in `load()`); i testi che il codice scrive GIA'
    tradotti (`_t`, `HorusLang.tr`) risalgono alla frase italiana con
    `toIt()` (dizionario e modelli al contrario), altrimenti al cambio
    successivo restavano bloccati. MISS si azzera a ogni lingua. Mai simboli
    (↗, ·) nello stesso nodo di testo di una frase: span `notr` a parte.
    Collaudo: Chrome headless + DevTools (giro di tutte le schede, catena
    it->en->fr->de->es->it, il testo finale deve essere identico all'iniziale).
  - *Finestre native (app.py)*: strumenti di sviluppo e menu completo del
    tasto destro solo con `NXS_HORUS_DEBUG=1`; la pagina chiude la propria
    finestra con `window.webkit.messageHandlers.horus.postMessage("chiudi")`
    (window.close() e' ignorato da WebKit); se e' l'ULTIMA finestra non la
    chiude ma torna a `_horus_home` (chiuderla spegnerebbe HORUS). Pareti:
    monitor -1 = «Apri in una finestra» (finestra normale ingrandita), >=0 =
    tutto schermo su quel monitor (Avvia). Mai `location.search=?parete` nella
    finestra principale della distro. Mappa su canvas (`preferCanvas`):
    i cerchi non sono nel DOM, per collaudarli si clicca alle coordinate.
- **HORUS fonti e mappa (2026-12-07, non re-derivare).**
  - *Mappa*: `noWrap` NON basta, Leaflet chiede comunque i tasselli x=-1 e
    x=2^z quando la finestra e' piu' larga del mondo (Esri risponde con
    l'immagine "Map data not yet available"): serve `bounds: WORLD_BOUNDS`
    su OGNI tileLayer.
  - *Cache feed*: i feed semplici passano da `server._feed_fetch` (TTL per
    fonte in `_FEED_TTL`, un download per volta per fonte, ultima copia buona,
    fallimenti ricordati 60 s / 300 s se 429). `extra.get` fa lo stesso per i
    layer extra; gli errori "serve ..." (chiave mancante) NON si ricordano.
  - *Coordinate Paesi*: `extra.centroids` usa PRIMA i 259 Paesi del catalogo
    attori (`attori.load(conf_dir)["countries"]`); qlever.dev solo riserva
    (dava 429 e svuotava ransomware/C2/blackout nella live senza cache).
  - *ISS*: se wheretheiss.at non risponde la pagina calcola la posizione dal
    TLE 25544 (`issDaOrbita()` in app.js, satellite.js) con gli stessi campi.
  - Collaudo: giro Chrome headless di schede/viste/lingue; gli errori 4xx/5xx
    delle API e `HorusLang.missing()` (esclusi i titoli delle notizie) a zero.
- **HORUS Bollettini CERT (2026-12-12)**: `nxs_horus/bollettini.py` (dal 14/12 CSIRT Italia = feed del portale ACN
  `acn.gov.it/portale/feedrss/...`, ACSC = `cyber.gov.au/rss/{alerts,advisories}`; CISA e CCN-CERT ancora 403; FONTI con
  `stato: "verifica"` = mai interrogate: 403/timeout al controllo, NON aggirare
  con User-Agent da browser). `/api/bollettini` = elenco (finestra a parte,
  `openBollettini` in app.js); il livello mappa `bollettini` passa da
  `extra.BUILDERS` (anelli: proprieta' `ring` in renderUniform). `extra._kev`
  espone anche `ids` (tutte le CVE KEV) per l'incrocio. Gravita' "critico" dalle
  parole della fonte, ESCLUSO "critical infrastructure" & co. (`_INFRA`).
  Scelta dell'utente: queste informazioni stanno in una finestra separata o in
  un livello che si accende a scelta; MAI cambiare menu/schede di HORUS.
- **HORUS fronte/avvisi/crisi (2026-12-15)**: `nxs_horus/geo8.py` (registrato
  come geo7 in `extra.BUILDERS`, tutti e tre in `extra.SLOW` con cache su file).
  Confini: Natural Earth 50m semplificati in `horus-paesi.json` (90 gg). Chiavi
  Paese: ADM0_A3 (Kosovo KOS); USA = codice ISO3 nel LINK della voce RSS
  (`destination.omn.html`, alias xks/xgz/xwb) e FIPS nel `dc:identifier` ->
  mappa FIPS->A3 salvata nei dati `avvisi` (serve per GDELT, che usa FIPS:
  proprieta' `cc`/`nn` aggiunte ai punti di `conflitti`). Canada/Germania = ISO2.
  Scala comune 1-5 (`LIVELLI`). Farnesina = SOLO al clic (`/api/farnesina?p=ISO3`,
  JSON pubblici del sito viaggiaresicuri.it, frase con "sconsigli"). Crisi: storico
  orario di 24 h in `horus-crisi-storico.json` (GDELT da' solo l'ultima ora);
  regole in `_crisi` (violenza = >=10 notizie/24 h o >=20 ACLED). DeepState: si
  tengono SOLO status occupied/unknown/dismissed + attack_direction (MAI unita'
  ne' geoJSON.territories.*). `renderUniform` accetta `fo`/`dash`/`w`; i feed
  con `scala` mostrano i livelli nella legenda. Testi: privato/horus/tr_geo8.py.
- **HORUS analisi email/file (2026-12-14)**: `nxs_horus/analisi.py` (stdlib:
  lettore OLE/CFB minimo + decompressione MS-OVBA per le macro, `email` per le
  .eml) + `web/analisi.js` (riquadro #reader come i Bollettini, classe
  `an-mode` nasconde Traduci/Cattura/apri; MutationObserver sul titolo la toglie
  quando il riquadro mostra altro). Rotte `/api/analisi/{email,file,conserva}`
  (body JSON con `dati` base64, max 40 MB); `_ANALISI_ULTIMI` tiene in memoria
  gli ultimi campioni (anche gli allegati: `_raw` tolto prima di rispondere).
  Spiegazioni = codici `{k,a,w}` tradotti dalla pagina (FRASI in analisi.js):
  testi composti in nodi `notr`. Online SOLO con la casella (RDAP via `S._rdap`,
  `S._geoip`, VirusTotal con `fonti.chiave`). Campione: `<loot>/horus-analisi/
  <sha256>.campione` 0400 + `.analisi.json` + registro. Collaudo: vbaProject.bin
  finto con `gsf createole` (dir nel ministream, modulo nei settori normali).
- **HORUS Reti Wi-Fi e celle (2026-12-12)**: `nxs_horus/reti.py` + `web/reti.js`
  (finestra a parte dal pulsante `#wf-open` in GEOINT, rotte `/api/reti/*`).
  Archivio SQLite `horus-reti.sqlite` (una riga per rete+fonte, `_salva` unisce)
  e `horus-celle.sqlite`. Disco: SOLO lettura, password MAI lette (solo
  `password_salvata`). Livelli `wifi`/`celle` = kind "reti" in FEEDS del server
  (bbox obbligatorio, `hint` se la zona e' troppo ampia). Download OpenCelliD:
  `celle-info` (HEAD, dimensione) poi `celle-scarica` con `conferma:true`.
  Sorveglianza sala tipo `wifi` (interroga `/api/reti/vista`, solo archivio
  locale). Canali `wigle`/`opencellid` in `fonti.CANALI` (testi tradotti in
  `data/fonti-lingue.json`). Il grafo ignora i nomi di file come domini
  (`BAD_TLD` in graph.js). MAI servizio di localizzazione Apple ne' CellMapper.
- **Presidio NIS2 (2026-12-12)**: pacchetto `nxs_presidio` (model, rete,
  misure, perimetro, notifiche, rapporto, view, `__main__` con `--perimetro
  [--se-serve]` e `--rapporto`), launcher `nxs-presidio`, tessera CC
  `presidio` (vista `presidio`/`nis2`), voce barra e menu Openbox, autostart
  giornaliero (`--se-serve`: solo con controllo automatico ACCESO +
  autorizzazione + >20 h). Dati in `~/NexusSec-loot/presidio/<sigla>/`
  (override `NXS_PRESIDIO_DIR`), ente in uso in `~/.config/nxs/presidio-ente`.
  Rete: Python puro (nmap non e' nella live), SOLO letture, mai password
  provate; reti pubbliche e oltre /22 rifiutate; VPN (tailscale/wg) escluse
  dalle proposte. Il router si riconosce dal gateway predefinito. Perimetro:
  DoH Cloudflare, crt.sh, InternetDB, KEV (cache 24 h in presidio/kev-ids.json);
  primo giro = memorizza senza "nuovo" (come la sala). Testi: chiavi `pr.*` in
  nxs_i18n (fonte in privato/presidio/tr_presidio.py); bozze e rapporto SEMPRE
  in italiano (destinati ad ACN/Garante; il rapporto legge i testi da
  `nxs_i18n._load("it")`). Riferimenti: determinazione ACN 379907/2025
  (sostituisce la 164179/2025), art. 25 D.Lgs. 138/2024, GDPR art. 33/34/33.5.
  Collaudo: servizi finti su 127.0.0.x + broadway (`GDK_BACKEND=broadway`)
  per fotografare i dialoghi senza mostrarli. MAI scansionare la rete
  dell'ufficio (SOC).
- **Casi forensi: Primo intervento e Linea temporale (2026-12-12)**: logica in
  `nxs_case/primo.py` e `tempo.py`, interfaccia in `schede.py` (pagine inserite
  da view.open_case; `ctx["aggiorna"]` = funzioni richiamate da aggiorna_caso,
  `ctx["sel_primo"]` = raccolta da selezionare dopo l'importazione). Script di
  raccolta in `share/nexussec/raccolta/` (ps1 TUTTO ASCII: PowerShell 5.1 legge
  senza BOM come ANSI; sh POSIX, collaudato con busybox sh -n). Formati: .csv
  (Windows, utf-8-sig) o .tsv (Linux) con le STESSE colonne; manifesto +
  raccolta.(csv|tsv) = segno di una raccolta. La copia importata in
  `<caso>/primo-intervento/<nome>/` non si tocca mai; l'esame va in
  `<nome>.esito.json` (rifatto quando si aggiungono indicatori). Regole:
  la cartella sospetta si guarda SOLO sul programma lanciato (`programma()`),
  non su tutta la riga di comando (bash con /tmp/ negli argomenti dava un
  falso positivo). Storici browser: si apre una COPIA temporanea (SQLite
  scrive anche solo per applicare il -wal). Linea temporale in
  `analisi/linea-temporale.sqlite`, ricostruita conservando i segni.
  `model.analizza`: fls per partizione (prefisso /pN, mappa in
  `<base>-partizioni.json` per icat). Indicatori via `nxs_horus.cti`
  (import morbido). Il Windows script NON e' collaudato su Windows vero (niente
  PowerShell sul PC): collaudo con finta raccolta (stesse colonne).
  **Lo sleuthkit di Alpine NON legge le E01** (`mmls -i list` = solo raw):
  fino al 12/12 l'analisi delle E01 nella live non trovava nulla.
  `model.immagine_raw()` monta la E01 con `ewfmount -X allow_other` (via doas,
  FUSE, sola lettura) e lavora su `ewf1`, poi smonta; ripiego `ewfexport` in
  `analisi/<base>.raw` solo se c'e' spazio. Usato da analizza ed estrai_browser.
  Collaudo: container alpine con sleuthkit+libewf+python3
  (`--device /dev/fuse --cap-add SYS_ADMIN`; senza = ripiego).
- **Guide offline e manuale (2026-12-12)**: testi in `build/guide/<app>.py`
  (TITOLO/SUB/SEZIONI per lingua, ancore UGUALI nelle 5 lingue, il generatore
  lo controlla) -> `python3 build/make-guide-strumenti.py` scrive
  `share/nexussec/guide/<app>/<lingua>/index.html` + `guida.css` (copia dello
  stile della guida HORUS). Non modificare gli html a mano. Pulsante «?»:
  `nxs_cc.guida.pulsante(win, app, ancora_fn)` (ancora dalla scheda in uso;
  apre nxs-browser con file://...#ancora). Pulsanti citati con le etichette
  VERE di nxs_i18n. Manuale offline = copia di main:docs/manuale.html (+
  copertura-arsenale.html) via `build/copia-manuale-offline.sh`: RILANCIARLO
  prima di ogni release se il manuale e' cambiato. Comando `nxs-manuale`.
  Percorsi di lavoro (2026-12-15): `build/guide/percorsi.py` (6 percorsi,
  ancore rete/web/incidente/disco/osint/nis2), comando `nxs-percorsi [ancora]`,
  voce di menu accanto al manuale; versione ONLINE su main in
  `docs/guide/percorsi/<lingua>/` con l'aspetto del manuale (indice laterale,
  lingue+tema in alto, pulsante in cima): `python3 build/make-percorsi-web.py
  <worktree-main>/docs` a ogni modifica dei testi + capitolo 12 nel manuale.
- **Perimetro autorizzato (2026-12-13)**: `nxs_profiles/perimetro.py` (stdlib,
  config `~/.config/nxs/perimetro.json` 600; `limite` = `nessuno`/`perimetro`;
  `limite_ia` resta nel file ma dal 14/12 NON conta: per l'IA vale
  `exec_mode` dell'Assistente, vedi sotto). Agganci: `isolation.launch` e
  `launch_kali_pkg` (`perimetro.controlla`), `nxs_ai/executor.valuta`,
  `nxs_ai/agent._context`. MAI far fallire un lancio per un errore
  del perimetro (try/except). Guardia del terminale: `aggiorna_guardia()` scrive
  in `~/.cache/nxs/perimetro-guardia/` un wrapper per ogni tool di
  CATEGORIE_RETE; la cartella sta IN TESTA al PATH (`.profile`), il wrapper
  esegue il binario vero cercandolo nel PATH SENZA la guardia e SENZA
  /run/nxs-shims (niente ricorsione, vedi fork bomb degli shim); con limite
  `nessuno` la cartella si svuota. I valori di `--exclude`/`--excludefile` NON
  sono bersagli. Vista CC `perimetro_view.py`, testi `pe.*` (fonte
  privato/perimetro/tr_perimetro.py).
- **Relazione di pentest (2026-12-13)**: pacchetto `nxs_relazione` (model =
  lettori riconosciuti dal CONTENUTO, unione per `regola|host|porta`; report =
  HTML autonomo, testi `rl.*` da nxs_i18n nella lingua scelta, fonte
  privato/relazione/tr_relazione.py). Revisione in
  `~/NexusSec-loot/relazione/revisione.json`; la relazione va nel registro
  (`relazione-pentest` con sha256). Password di hydra SEMPRE mascherate
  (`model.maschera`). Vista CC `relazione_view.py` (tessera/vista
  `relazione`), comando `nxs-relazione`.
- **Mappa dell'incarico (2026-12-14)**: `nxs_relazione/mappa.py` (`dati()` ->
  nodi/archi da `model.raccogli` + revisione, falsi esclusi, max 600 reperti;
  `salva()` -> `cartella_rel()/mappa-incarico-*.html` + registro
  `mappa-incarico`). Pagina AUTONOMA: SVG + JS a forze nel file, niente CDN.
  Il grafo si ASSESTA prima del primo disegno (passi limitati a 4e7/n^2) e la
  vista si adatta subito: nel Chrome headless requestAnimationFrame non avanza
  (la foto mostrava la disposizione iniziale). Etichette a dimensione costante
  (`--fs` = 11*zs limitato / zs). Testi `rl.map.*` (fonte
  privato/relazione/tr_relazione.py: quello script RIORDINA in fondo tutte le
  chiavi rl.*; per aggiunte piccole inserire solo le chiavi nuove). Lo stato
  «relazione fatta» della pratica conta solo `relazione-pentest-*.html`.
  Pulsanti: relazione_view (`b_map`) e scheda pratica (linguetta Relazione).
  Lettore hydra: il file deve cominciare con «# Hydra» (se inizia con «[»
  viene preso per JSON).
- **Assistente IA fase 2 (2026-12-14)**: modalita' in `ai.json` `exec_mode`
  (`config.modo_esecuzione()`: spenta|perimetro|libera; vecchio `allow_exec`
  True = perimetro) e' l'UNICA regola per i comandi dell'IA (`limite_ia` del
  perimetro non si usa piu': la vista Perimetro mostra solo la modalita').
  `executor.valuta(cmd)` = semaforo (livello/rete/motivo/strumento/installato);
  `perimetro` -> verifica con `limite_ia` forzato, perimetro vuoto + bersagli =
  `senza-perimetro`. `Esecuzione` (thread, `start_new_session`, Interrompi =
  killpg TERM poi KILL, limite 2 h): tool SEMPLICE del catalogo ->
  `isolation.build_cmd(interactive=False)` (+ `-w /loot` ai podman), altro ->
  `nxs-ai-sandbox --dir <loot>` (`sh -c`). cwd = `corrente.loot()`, uscita in
  `<loot>/ia/`, `registro.Lancio(origine="ia")` (`Lancio.prodotti`). Finestra
  `nxs_cc/ia_view.py` (vista CC `assistente`, `nxs-ai finestra`, voce barra):
  widget `no_show_all` si mostrano con `_mostra()` (show_all li IGNORA, anche
  chiamato su di loro: pulsanti vuoti). Dopo un comando l'IA riceve l'uscita e
  risponde da sola (`auto`, spento da «Fine»). Testi `ia.*` (fonte
  privato/ia/tr_ia.py: valori al loro posto, chiavi nuove in fondo).
  nmap del catalogo e' `privileged` -> doas (sul PC sudo chiede la password).
- **Purple team (2026-12-15)**: pacchetto `nxs_purple` (model = catalogo 12
  tecniche ATT&CK con cmd+regole e stato esercizio; esegui = attacco in thread
  come executor IA, perimetro+registro origine "purple"; verifica = Suricata
  eve.json con latenza / Hayabusa sui .evtx / manuale; rapporto = capitolo
  nella relazione + esporto regole). Vista `nxs_cc/purple_view.py` (4 fasi in
  Notebook, vista CC `purple`, `nxs-purple`), tessera `purple`, fa.purple nelle
  fasi Red/Blue. Capitolo agganciato in `nxs_relazione/report.py` (sez. 7,
  appendice ora 8). Esercizio in `<pratica>/purple/` (config/stato.json,
  wordlist di prova create da sole, MAI password reali). Testi pu.* (fonte
  privato/purple/tr_purple.py). Le tecniche NON sono distruttive: generano
  telemetria rilevabile. CyberSec Control Room (progetto cybersec-control/, SIEM
  PHP con API /api/alerts) = aggancio automatico previsto come passo a parte.
- **Casi certificabili (2026-12-15)**: `nxs_case/certifica.py` (logica) +
  `verbale.py` (verbale/ricevuta, SEMPRE italiano) + `scheda_cert.py` (dialogo
  «Nuovo caso» con il tipo, fascia, scheda «Certificazione»). Il tipo si sceglie
  ALL'APERTURA (`Caso.crea(..., certificabile=True, qualifica, luogo, presenti,
  tsa)`, anche da `nxs_pratiche.model._crea_caso` con `dati["certificabile"]`) e
  NON si attiva dopo (scelta dell'utente: una catena a meta' non regge): i casi di
  lavoro passano a un caso NUOVO con `certifica.collegato()` (vecchio in
  `preliminare/`, 0444 + manifesto). `Caso.registra(azione, dettagli, file=)`
  scrive SEMPRE il .log e, se certificabile, la voce in `catena-certificata.jsonl`
  (prev+hash del JSON canonico senza hash/firma, firma Ed25519 dell'hash con la
  chiave di `nxs_disks.cancella._chiave_postazione`); se la catena fallisce scrive
  «CATENA CERTIFICATA NON AGGIORNATA» nel .log e la verifica lo segnala (log piu'
  lungo della catena). Marche RFC 3161 in `marche/NNNNNN.tsr` (mai toccare le
  righe), `aggiungi_marche` con urllib verso `tsa_url` (FreeTSA di serie,
  `NXS_TSA_URL`); controllo marca<->voce con `openssl asn1parse` (nel testo di
  `ts -reply -text` l'impronta e' spezzata). Collaudo: TSA finta locale
  (`openssl ts -reply` + http.server su 127.0.0.1), MAI la TSA vera nei test.
  Pacchetto zip: tutto il caso tranne file >50 MB + COME-VERIFICARE.txt +
  verifica-catena.py autonomo. openssl in nexussec-base (pkgrel 16); su ARM
  fino alla build completa potrebbe mancare -> errore chiaro, pratica non creata.
- **Pratiche (2026-12-14)**: pacchetto `nxs_pratiche` (model = clienti/pratiche
  solo stdlib, `corrente` = pratica aperta, view GTK3, `__main__` testo+finestre),
  comando `nxs-pratiche`, tessera CC `pratiche`, indicatore in `panel.py`
  (`_refresh_pratica`/`_menu_pratica`). Dati in `~/NexusSec-loot/pratiche/`
  (`NXS_PRATICHE_DIR`), pratica aperta in `~/.config/nxs/pratica-aperta`.
  `corrente.loot()/registro_dir()/perimetro_file()/relazione_dir()` sono il
  PUNTO UNICO: isolation `_loot()`, registro `_loot()/_dir()/_file()`,
  perimetro `_file()`, relazione `loot()/cartella_rel()` li ricalcolano a
  ogni chiamata (HORUS e CC restano aperti a lungo). MAI riusare le vecchie
  costanti LOOT/FILE/DIR per scrivere. `registro.annota(..., _in=FILE)` scrive
  nel registro di una pratica precisa (chiusura, allegati); `voci(file)` e
  `verifica(file)` leggono quello di una pratica non aperta. Con pratica aperta
  `istantanea_loot` NON esclude `pratiche/` (loot e' li' dentro).
  Guardia del terminale attiva anche a limite spento se c'e' una pratica
  aperta: gli script chiamano `nxs-perimetro esegui` (controllo + `Lancio`
  origine "terminale", SIGINT al figlio). Spenta: restano passaggi diretti
  (le shell gia' aperte hanno il percorso in hash: cancellarli = "File o
  directory non esistente"). `shrc`: terminale nuovo nella cartella della
  pratica + `[P-...]` nel prompt (statico: «Sospendi» vale per i terminali
  nuovi). Pratiche chiuse = 0400 + `impronte.sha256`: MAI riscriverne i file
  (anche i collegamenti). Forense: `Caso.crea(pratica, "caso")`. Collaudo
  finestre: broadwayd :7 (porta 8087) + `GTK_THEME=NexusSec-Core` con
  `~/.themes` copiato, foto con Chrome headless; senza tema schede e liste
  risultano bianche (non e' un difetto della live).
- **Campi nuovi di repo.json (collaudo tool 2026-12-14, non re-derivare)**:
  `lanciatore` (script in share/nexussec/lanciatori/<nome>.sh, @DIR@/@BIN@;
  il comando vero va in ~/.local/share/nexussec/tools/<tool>/: hayabusa e capa
  scaricano le regole al primo uso), `build_deps` (header temporanei pip, es.
  sigma-cli re2-dev/abseil-cpp-dev/py3-pybind11-dev; le librerie runtime in
  `apk_deps`), `user` (container: plaso gira come `ubuntu` e con podman
  rootless NON scrive in /loot -> "root"), `workdir` (zeek scrive i log nella
  cartella corrente -> /loot), `root` (doas podman: da podman rootless NON si
  cattura traffico dalle interfacce, nemmeno con --privileged -> ntopng).
  `_runnable` ora LANCIA il binario glibc (`_parte_davvero`): gcompat non ha
  tutto (loki2: `__res_init`). Web dei container MAI su 0.0.0.0: `ports`
  127.0.0.1:... o opzione del tool (ntopng `-w 127.0.0.1:3000`). Collaudo:
  container alpine edge AMD64 (attenzione: `alpine:edge` locale era arm64!)
  con ramo testing come la live; container con podman sul PC e
  `_make_cli_shim` disattivato (scrive in ~/.local/bin vero).
  Lanciatori anche per apk (yara: binario di sistema richiamato per percorso
  assoluto, script in ~/.local/bin; `build_cmd` preferisce lo script se c'e').
  La sandbox bwrap monta ~/.local in SOLA LETTURA: TOOLS_DATA e' l'unica parte
  scrivibile (bind in `_bwrap_argv`), senza i lanciatori non salvano le regole.
  Collaudo con bwrap: container `--user root --privileged` (bwrap_works True).
  Tool kali `privileged` (20: cattura/wireless/raw socket): ambiente Kali di
  ROOT separato (stesso nome `localhost/nxs-kali`, storage di root via
  `_pod(True)` = doas podman; stato in `kali_installed_root.txt`;
  `kali_env_pkgs()` e `model.kali_installed()` uniscono i due). `pid: host`
  per unhide. Lo storage di root (/var/lib/containers) NON e' nella
  persistenza: dopo un riavvio si riscarica (lo stato lo rileva). Cookie X
  per i container: `_xauth_flags` (copia "ffff" in ~/.cache/nxs/xauth-container,
  600, montata ro). DA PROVARE IN VM: cattura vera (darkstat/netsniff-ng) e
  finestra di un tool grafico dal container di root (driftnet).
- **Procedure guidate modificabili (2026-12-14)**: nella scelta (`gui.show_chooser`)
  ogni riga ha «Modifica» -> `show_builder(wid)`. `recipes.for_edit(wid)` da' la
  copia per il costruttore (testi standard TRADOTTI via `wtr`); salvando con lo
  STESSO id la copia personale in `~/.config/nxs/wizards/<id>.json` sostituisce
  la standard (`_merged`: i personali vincono). `is_override` -> etichetta
  «(modificata)» + «Ripristina originale» (= `delete_custom`). Prima il
  costruttore accettava solo `is_custom` e nessun pulsante lo apriva in modifica.
- **Profili Red Team / Blue Team (2026-12-13)**: in `profiles.json` con
  `"meta": ""` (NESSUN meta-pacchetto: `activate_profile` salta `apk add`, cosi'
  attivarli non installa nulla; richiesta esplicita dell'utente: tutto su
  richiesta). Campo `fasi` = [{n, id, azioni:[[chiave_i18n, icona, cmd]],
  tools:[...]}]: se presente, `panel._on_menu` mostra le fasi NUMERATE e aperte
  (titoli `fase.<id>`, azioni `fa.*`; fonte privato/profili-team/tr_team.py)
  al posto delle categorie. Ogni tool delle fasi deve stare anche in `tools`.
  Asset generati: sfondi (make-wallpaper.py), icone NexusSec-Redteam/
  -Blueteam (make-icons.py + `model.ICON_THEMES`), temi Openbox/mac e
  menu-icons (leggono profiles.json), logo-*.ans (make-logo-truecolor.py).
  Collaudo del menu fuori dalla barra: `Panel.__new__` + `_geo`/`position`
  finti, `_spawn_popup` intercettato, OffscreenWindow in broadway,
  `NXS_PREFIX` = share dell'overlay.
- **Modelli IA locali (2026-12-07)**: `nxs_ai/config.LOCAL_MODELS`. Il runtime e'
  ollama di Alpine edge (0.17.7, marzo 2026): mettere in lista SOLO modelli che
  quella versione supporta (Qwen3.5 >= 0.17.5 ok; Gemma 4 >= 0.20 e Qwen4 >=
  0.40.21 NO finche' Alpine non aggiorna). Verificare sulle release di ollama.
- **Avvio bloccato a "Mounting boot media" su portatili (2026-12-12).**
  `nlplug-findfs` dell'initramfs aspetta un attimo di SILENZIO negli uevent,
  senza limite di tempo: una sorgente continua (lettore SD, batteria BAT0 di
  un HP 15s Alder Lake con "power_supply change" a raffica) lo blocca per
  sempre. Diagnosi: `debug_init` sulla riga del kernel (mostra le righe
  `nlplug-findfs: uevent ...`). Fix: `battery` in `blacklist=` (mkimg,
  fastboot-locale.sh per le ISO gia' fatte, nxs-slot.sh per l'installato).
  `blacklist=` scrive modprobe.d SOLO dentro l'initramfs: dopo switch_root il
  modulo si carica normalmente (livello batteria ok). Non toglierlo.
- **Kernel e Raspberry (2026-12-09, non re-derivare).**
  - *Cambio kernel*: `build-alpine/kernel-swap.sh` (ISO o .img del RPi);
    l'initramfs NON si scompatta (`initramfs-moduli.py` riscrive il cpio voce
    per voce); i moduli stanno in `usr/lib/modules` (usr unificato). I pacchetti
    del kernel di edge hanno moduli `.ko.gz`: si decomprimono (il modloop di
    mkimage li ha `.ko`). `depmod: ERROR: fstatat(3, vmlinuz)` e' innocuo
    (modules.dep viene rigenerato). Moduli spariti nel 7.3: sata_inic162x,
    mmc_test, hkdf/xor-neon (integrati).
  - *Firme apk aarch64* dal container x86_64: `apk verify --keys-dir
    /usr/share/apk/keys/aarch64` (senza: "UNTRUSTED" anche se valide).
  - *Etichetta*: la ISO aarch64 col kernel nuovo si chiama `-261206-k-` per
    tenere la data interna 261206 (remaster-apkovl.py la cerca nel GRUB).
  - *Raspberry*: fino alla v2026.12.06 la FAT NON aveva firmware/config.txt/
    cmdline.txt e overlays/ era vuota (non partiva). `rpi-avvio.sh` li mette;
    build-sd-rpi.sh lo chiama se mancano. Dopo mdel/mcopy lo spazio libero
    della FAT tiene i dati vecchi: per l'img.gz ricreare la FAT pulita
    (mkfs.vfat + mcopy), altrimenti +90 MB compressi.
- **ISO in LOCALE senza scaricare nulla = REMASTER (2026-11-21, regola utente).**
  NON rifare la build in container (riscarica ~1,5 GB per arch). Si parte
  dall'ultima ISO in `out/` e `build-alpine/remaster-apkovl.py` sostituisce SOLO
  `nexussec.apkovl.tar.gz` dentro l'estensione del vecchio file + la data
  nell'etichetta (avvio ibrido xorriso intatto; genisoimage/isohybrid
  cambierebbero MBR/GPT). L'apkovl va generato con l'overlay + `var/` (repo
  pacchetti NexusSec) estratto dalla ISO della STESSA arch (il RPi ha un repo
  suo). RPi: `mcopy -o -i img@@1M` nella FAT + rigenerare il tar.gz. Collaudo:
  QEMU BIOS/UEFI (OVMF) + chiavetta USB virtuale (`-device usb-storage`),
  aarch64 con qemu-system-aarch64 + AAVMF (lento, ~15 min). ATTENZIONE: il
  GRUB EFI ha una config INCORPORATA `search --label "alpine-nexussec DATA
  ARCH"`: se si cambia l'etichetta vanno cambiate anche quelle stringhe (lo fa
  remaster-apkovl.py), altrimenti aarch64 resta al prompt `grub>`.
  tastiera della live ITALIANA (sendkey: `/`=shift-7, `-`=slash, `>`=shift-less).
- **Registro incarichi (punto 6, 2026-11-21)**: `nxs_profiles/registro.py`
  (append-only JSONL concatenato da sha256, in ~/NexusSec-loot/registro/);
  agganciato in `isolation.launch`, `launch_kali_pkg` e HORUS `_recon`. MAI far
  fallire un lancio per il registro (try/except ovunque). CLI `nxs-registro`;
  vista CC "Registro e log" (open_logs). `nxs-shutdown` salva i log se c'e'
  la persistenza.
- **Collaudo automatico: `build-alpine/collaudo-iso.py ISO [--arm ISO]`** prima di
  OGNI release (BIOS/UEFI/doas/persistenza con riavvio/chiavetta estranea/arm).
  La VM scrive gli esiti su un disco ext2 NXSTEST che lo script legge con
  debugfs. Primo giro 2026-11-21: tutto OK.
- **Collaudo VELOCE (2026-12-05)**: niente attese fisse. Il desktop si aspetta
  a SEGNALE (`attendi_desktop`: barra in basso visibile, con pixel ciano, e
  schermata ferma), gli esiti pure (`esito`: marcatore FINE-ESITO-n sul disco
  NXSTEST letto ogni 3 s); i vecchi tempi restano solo come limite massimo. Due
  corsie x86 in parallelo (thread; 2 VM da 4 GB, tre non entrano): A =
  bios/uefi/persist/usabilita/doaspw/bridges + ARM in coda, B = disco/ab/
  installa/anon. `--seriale` = una VM alla volta. Giro completo con ARM: 30,8 min
  (prima ~60). `ab-ritorno` resta ad attesa piena: i tre avvii falliti fanno
  sembrare "ferma" la schermata.
- **Permessi dell'apkovl (2026-11-21)**: generato su un host con umask 002 i
  file uscivano scrivibili dal gruppo e **doas rifiutava doas.conf** -> nessun
  comando root nella live. `genapkovl` ora fa `umask 022` + `chmod -R go-w`.
- **`/sbin/blkid` e' BUSYBOX**: ignora `-L/-t/-o`, non stampa nulla ed esce 0
  (`blkid -L X && ...` SEMPRE vero). Usare `nxs-findlabel ETICHETTA [TIPO]`
  (lsblk). `/bin/mount` e' busybox: SEMPRE `-t <fs>` (senza, ext4/vfat danno
  "Invalid argument" finche' il modulo non e' caricato).
- **lsblk da utente nella live NON vede FSTYPE/LABEL** (udev non li registra,
  dischi non leggibili da nexus): `nxs_disks.model._lsblk`, `nxs-findlabel`,
  `nxs-persist`, `nxs-install` usano `doas -n lsblk` (sola lettura) da utente.
- **La live monta l'INTERO disco di avvio** (`/dev/sda` a /media/sda, a volte
  sda1): il kernel vieta l'uso esclusivo delle sue partizioni (mkfs "apparently
  in use", mount/cryptsetup EBUSY). `nxs-partdev PART` restituisce un loop
  ESATTO (ioctl LOOP_SET_STATUS64 con sizelimit: il losetup di busybox non lo
  sa fare) o la partizione stessa se il disco non e' montato per intero. Usato
  da nxs-persist (mkfs/LUKS/mount), nexussec.start e nxs-unlock-data.
- **Persistenza legata alla chiavetta di avvio (2026-11-21)**: `nexussec.start`
  monta la NXSDATA in chiaro solo via `nxs_pick_nxsdata` (nxs-persist-setup.sh):
  deve stare sul disco di `nxs_boot_disk` (ricavato dal file del modloop);
  altrove solo LUKS; `nxs_persist=any` in cmdline per l'eccezione. Le ignorate
  finiscono in `/run/nxs/persist-ignored`. Collaudato con chiavetta estranea.
- **Mai chiamare funzioni interattive dentro `while read ... done < FILE`**: le
  loro `read` leggono il file (nxs-persist faceva cosi': risposte casuali).
- **Cancellazione certificata (2026-12-14)**: `nxs_disks/cancella.py` (logica,
  senza GTK) + `cancella_view.py` (pulsante in Gestione dischi, `nxs-disks
  cancella`). Il lavoro distruttivo lo fa SOLO `bin/nxs-cancella-disco` lanciato
  con doas, che RIPETE i controlli (`motivo_escluso`: persistenza, montato via
  /proc/mounts o swap, supporto di un loop = disco di avvio, iso9660/squashfs)
  e confronta il numero di serie; stampa AVANZ/PASSO/VERIFICA ed `ESITO {json}`
  (non scrive file: l'attestato lo scrive l'utente con `attestato()`, chiave
  Ed25519 della postazione in `$NXS_CONF_DIR/attestati/`, openssl -rawin).
  Collaudo SOLO con `--file-di-collaudo` su un file immagine (rifiuta /dev).
  ATA: verifica "frozen" e password temporanea NXS; hdparm di busybox non basta
  (`_hdparm_vero`). L'IA lo tratta come distruttivo (`_DANGER`). DA PROVARE IN
  VM con un secondo disco virtuale (doas, sovrascrittura vera).
- **Gestore dischi**: `model.motivo_sistema(node)` ('live'/'persist'/'mount')
  blocca smonta/monta/protezione/installatore su live e persistenza. Spazio
  libero con `sfdisk -F` (parted solo ripiego).

### Gotcha stile finestre / bytecode (2026-08-26, DURAMENTE imparati)

- **`.pyc` stale nell'apkovl = codice VECCHIO eseguito.** Non committare/impac-
  chettare MAI `__pycache__/*.pyc`. La build e' deterministica (SOURCE_DATE_EPOCH
  azzera i mtime): un `.pyc` obsoleto finisce con lo STESSO mtime del `.py`, e
  Python (3.10) si fida della cache ed esegue il bytecode vecchio -> le modifiche
  ai sorgenti "non si vedono" a runtime. Sintomo reale: lo stile finestre non
  cambiava mai. `genapkovl-nexussec.sh` ora ELIMINA ogni `.pyc/__pycache__`
  prima di impacchettare; `.gitignore` li esclude. Python li rigenera a runtime.
- **Decorazione finestre = TEMA OPENBOX STATICO, non generato.** La barra del
  titolo / bordo / pulsanti li disegna Openbox dal themerc
  `~/.themes/NexusSec-Core/openbox-3/themerc` (file FISSO e curato). NON
  rigenerarlo a runtime: la vecchia generazione dinamica (`write_openbox_theme`)
  era fragile e per giunta `set_window_theme` la sovrascriveva ritingendo il
  bordo con l'accent (`_OB_ACCENT_KEYS` includeva `window.active.border.color`).
  Entrambe sono ora **no-op**. Il font titolo (Chakra Petch) sta in `rc.xml`.
  La parte INTERNA delle finestre resta GTK (`window-style.css`): i 3 stili
  vetro/telaio/flat agiscono SOLO sul contenuto, non sulla decorazione.
- **Temi finestre COORDINATI col profilo (2026-09-03).** Oltre al default
  `NexusSec-Core` (HUD scuro fisso) ci sono due FAMIGLIE che seguono il colore
  del profilo: `NexusSec-Retro-<profilo>` (flat chiaro, dal tema "1977" di
  Thayer Williams) e `NexusSec-Cards-<profilo>` (stile "scheda" iOS, header a
  tinta piena). Sono file STATICI generati a BUILD time da
  `build/make-openbox-themes.py` (template in `build/openbox-templates/`, un solo
  `@ACCENT@` per colore) → `make themes`. NON si generano a runtime: si CAMBIA
  soltanto quale tema statico e' attivo. La famiglia scelta sta in
  `~/.config/nxs/theme` (`core`/`retro`/`cards`/`raw:<nome>`); `model.py`:
  `theme_family`/`set_theme_family`/`resolve_ob_theme`/`set_window_theme`.
  **`set_window_theme` NON e' piu' no-op**: risolve `famiglia+profilo` → nome del
  tema, riscrive `<theme><name>` in `rc.xml` e fa `openbox --reconfigure`
  (chiamato gia' da `activate_profile`/`apply_current`, quindi la decorazione
  segue il profilo). `write_openbox_theme` resta no-op. CLI `nxs-theme`; GUI in
  Centro di Controllo → "Aspetto coordinato" (`views.open_appearance`). Gli
  originali `1977-*` sono installati in `~/.themes` e selezionabili come `raw:`.
- **Prompt del terminale COMMUTABILE (2026-09-03).** Stile in
  `~/.config/nxs/prompt` (`default` HUD una riga / `parrot` due righe stile
  Parrot / `plain`), letto da `~/.config/nxs/shrc` (sorgiato da bash via
  `~/.bashrc` e da busybox ash via `$ENV`, esportato in `~/.profile` PRIMA di
  startx cosi' lo ereditano tutti i terminali). CLI `nxs-prompt`; stesso pannello
  "Aspetto coordinato". Nota: alcune busybox espandono male `\u`/`\h` nel PS1 →
  `shrc` incorpora utente/host calcolati una volta e lascia dinamico solo `\w`.

### Gotcha fast-boot / installazione su disco / temi (2026-11-22, collaudati)

- **ISO x86_64 = fast-boot** (`build-alpine/fastboot-locale.sh` dalla ISO base
  con `apks/`, tenuta in `out/base/`). Senza `apks/` l'installer di Alpine
  (`setup-disk`) NON funziona: usare `nxs-install-disco` / `nxs-installer`.
- `setup-disk -m sys` offline si ferma subito (manca `syslinux` in apks/).
- **GRUB del disco** precostruito sul PC (`build/make-grub-disco.py`, grub 2.06
  Ubuntu): in UEFI serve il modulo **`linuxefi`**; le ext4 degli slot vanno
  create con `-O ^metadata_csum_seed,^orphan_file` (GRUB 2.06 non le legge).
  Core BIOS nella partizione BIOS boot che inizia al settore **2048**.
- Il disco installato si avvia come la live (init patchato + squashfs nello
  slot `NXS_SYS_A`, `nxs_installed=1 nxs_toram=no`); dati = LUKS `NXSCRYPT`
  con ext4 `NXSDATA` (stessa persistenza della chiavetta, sblocco al login).
- Immagini ARM: l'apkovl NON deve contenere `grub-disco` (spazio della ISO).
- **Openbox 3.6.1 di Alpine ignora i pulsanti PNG**: solo maschere xbm a 1
  bit (temi macOS da `build/make-mac-themes.py`). Bordo 3 px + maniglia 5 px
  servono per ridimensionare. picom: SOLO GLX; MAI ripiego `--backend
  xrender` (in VirtualBox finestre BIANCHE e a scatti, v2026.11.22); picom
  parte SOLO con GPU vera (`model._gpu_3d`: i915/xe/amdgpu/radeon/nouveau),
  perche' con OpenGL software (QEMU) HORUS e browser (WebKit) diventano NERI. Verificare in una
  VirtualBox vera (VBoxManage, VM temporanea `nxs-collaudo-tmp`).
- Collaudo: `build-alpine/collaudo-iso.py ISO --solo bios,uefi,persist,disco,usabilita`
  (controlla anche che la richiesta della passphrase sia LEGGIBILE).
- **Splash sul framebuffer dall'accensione: SPENTA** (2026-11-23): in VirtualBox
  EFI schermo nero ~25 s e la VT 16 copriva la passphrase. Codice tenuto
  (fbanim.py, nxs-splash, init patch) ma attivo solo con `NXS_FBSPLASH=1` in
  build. Avvio = testo (loglevel=3) + splash X animata (bootsplash.py).
- **Copia in RAM in sottofondo** (`nxs-toram`, da nexussec.start dopo X):
  copia squashfs + modloop in /media/nxs-ram e LOOP_CHANGE_FD; fumetto
  `nxs-ram-avviso` (stato in /run/nxs-toram.state). Init: niente copia di
  default (nxs_toram=yes la forza).
- **Aspetto coordinato**: le skin (build/make-panel-themes.py) colorano anche
  l'interno delle finestre con regole `window:not(.nxs-panel) ...` (in GTK3 la
  priorita' del foglio vince sulla specificita': mai regole generiche che
  tocchino la barra). `views._coordina_con_skin`: famiglia mac chiaro/scuro,
  icone (`model.icon_theme_for_color`, tema NexusSec-Blu), sfondo dopo 2 s.
  Vince l'ultima scelta (`model._aspetto_segue_profilo` in activate_profile);
  `keep-look`/`look-profile` = "Mantieni il mio aspetto".
- **Password utente sul sistema installato (passo 6a, 2026-11-28)**: l'installatore
  (`--utentefile`, pagina "utente" della GUI) salva SOLO l'hash sha512-crypt
  (`cryptpw -m sha512 -P 3`, busybox) in `NXSDATA:/nxs/utente.shadow` + il
  segreto PBKDF2 del blocco schermo in `nxs-state/screensaver.secret`.
  `nexussec.start` con `nxs_installed=1` fa `passwd -l nexus` (niente
  nexus/nexus); `nxs_persist_password` (in `nxs_persist_setup`) lo applica con
  `chpasswd -e` dopo lo sblocco; `nxs-users passwd` lo riscrive. **root e'
  bloccato ovunque** (prima vuoto: login root da tty2 senza password).
- **Password di doas dalla grafica (6a-bis, 2026-11-28)**: `/usr/local/bin/doas`
  e' un INTERMEDIARIO (prima di /usr/bin nel PATH): opzioni, terminale /dev/pts,
  root o niente DISPLAY -> doas vero; `doas -C conf CMD` dice "permit nopass" ->
  doas vero; "permit" -> `nxs-doas-gui` (finestrella GTK, doas vero su pty, pw
  mai in argv/file, Annulla = no per 30 s). Regole: `nxs-harden doas pass`
  (persist + eccezioni nopass: poweroff/reboot/lbu/wpa_cli/ip/iw/rfkill/
  udhcpc/dhcpcd/lsblk/brightnessctl/nft list/nxs-panic wipe/nxs-authcheck/
  nxs-partdev/nxs-wifi-conf). Sul sistema installato le applica
  `nxs_persist_password` dopo lo sblocco. MAI piu' `doas sh -c` da azioni
  automatiche (finestrella a ogni avvio): helper root dedicato + eccezione.
  Collaudo: `--solo doaspw`.
- **Firma release**: `build-alpine/firma-release.sh AAMMGG` (chiave in
  privato/firma/gnupg, MAI in git).
- **Modalita' anonima `nxs-anon` (2026-11-28, al livello di AnonSurf 6)**: in
  OUTPUT del kill-switch NIENTE `ct state established accept` (le connessioni
  aperte prima uscivano in chiaro): esce solo l'utente tor + loopback + DHCP,
  il TCP resto -> `reject with tcp reset`. ControlPort 9052 + cookie per
  `newnym`; `check`; `boot on` (flag in ~/.config/nxs/anon-boot, applicato da
  `nxs_persist_setup`); bridge in ~/.config/nxs/tor-bridges. `nxs-firewall` NON tocca nulla se esiste /run/nxs-anon.on (prima
  il suo flush all'avvio cancellava il kill-switch). pkill nel root-script:
  pattern `[t]or -f ...` (il testo dello script e' nell'argv di sh -c).
  Collaudo: `collaudo-iso.py ISO --solo anon` (serve rete nella VM).
- **Bridge Tor integrati (2026-11-29)**: `nxs-tor-pt` (helper unico per
  nxs-anon E nxs-tor) = find/install/lines/torrc/builtin. Elenco ufficiale in
  `share/nexussec/tor-bridges-builtin.txt` (aggiornarlo prima di ogni release con
  `build/aggiorna-bridge-builtin.py`, API Moat). lyrebird 0.8 serve obfs4,
  webtunnel, meek_lite E snowflake (come Tor Browser). Il .apk ORIGINALE Alpine
  (firmato) sta in `out/extra-apks/<arch>/` (non in git) e finisce in
  `/var/lib/nexussec-pt/` via `NXS_EXTRA_APKS` di genapkovl; install offline con
  `apk add --no-network FILE`; nel fast-boot x86_64 e' preinstallato.
  Eccezione doas nopass `nxs-tor-pt install`. Snowflake usa UDP+DNS diretti
  dell'utente tor: gia' permessi dal kill-switch (skuid tor accept). sed con
  alternanza: SEMPRE `sed -E` (BRE `\|` non va con musl). Collaudo:
  `--solo bridges` (offline).
- **A/B + dm-verity + Secure Boot (2026-11-29)**: funzioni comuni in
  `lib/nxs-slot.sh` (scrittura slot, grub.cfg A/B, grubenv, catena EFI);
  `nxs-update da|stato|conferma|torna-indietro`; `nexussec.start` chiama
  `conferma` sul sistema installato. GRUB: `load_env --skip-sig` solo di
  nxs_slot/trial/tries/rollback, conta 3->2->1->0 a mano (GRUB non sa
  contare), `fallback=1`, `panic=10`. grubenv = 1024 byte esatti. L'init
  (fastboot-init-patch.py) monta SOLO lo slot di `nxs_slot=` (smonta ogni
  altro supporto: il servizio modloop prende il primo che trova) e se lo slot
  non va fa `reboot -f` (mai shell muta). dm-verity con `dmsetup` (+moduli dm
  dal modloop della STESSA ISO) in /nxs-verity dell'initramfs, `--noudevsync`
  (mdev, niente udev), albero `--no-superblock`, valori in nxs-verity.cfg.
  Chiavi di avvio: `build/secureboot-chiavi.sh` (MOK X.509 + GPG RSA4096: GRUB
  2.06 NON verifica ed25519), firme con `build/firma-avvio.sh`; shim/MokManager
  da /usr/lib/shim del PC; SBAT come il GRUB firmato di Ubuntu (grub,5).
  grub.cfg STATICO firmato (make-grub-disco.py). nxs-boot.cfg firmato per
  slot = radice dm-verity + sha256 modloop -> riga del kernel -> con radice
  firmata dm-verity OBBLIGATORIO. podman 3.4 con `--arch` RISCARICA l'immagine
  anche con `--pull=never`: niente --arch sulla stessa architettura.
  Collaudo: `--solo ab` (A/B + ritorno automatico).
- **Centro di Controllo sobrio (2026-12-05)**: stile in `common._sobrio_css`,
  vale per le finestre con classe `.nxs-sobrio` (build_window e panel_window),
  priorita' APPLICATION+7 (sopra skin +4 e disabled +6); accento = accento del
  profilo mescolato a meta' col grigio. Scelta in `~/.config/nxs/cc-style`
  (`sobrio` predefinito / `hud` = stile di prima), dalla pagina Aspetto
  (`views.open_look`, vista `aspetto`). Tessere = `common.cc_tile` (icona
  simbolica + titolo + descrizione; `nxs_cerca` per la ricerca). Le voci di
  Aspetto stanno in `main._aspetto_voci`. Icone: SOLO simboliche presenti
  nella Adwaita della live (`preferences-desktop-appearance-symbolic` manca
  sull'host). Titoli finestre `v.*.title` = nomi delle tessere `cc.t.*`.
  Barra e icone desktop NON toccate (scelta dell'utente).
  I COLORI sobri valgono SOLO con skin "Segui il profilo" + famiglia scura
  (mac-scuro/core) + stile finestre non aero (`_sobrio_colori_ok`); altrimenti
  il sobrio da' solo la disposizione (`_SOBRIO_STRUTTURA`) e i colori restano
  della skin/tema (bug 2026-12-05: col coordinato Chiaro tutto restava scuro).
  Ricalcolato a ogni cambio di skin/accento/stile finestre.
- **Skin coordinate complete (2026-12-05)**: icone = `NexusSec-Skin-<id>`
  (make-icons.py SKINS, glifo scuro su accent chiari; hud/light/amber riusano
  Base/Blu/Forensics; ARM senza, ripiego al colore piu' vicino:
  `views._tema_icone_skin`). Menu tasto destro/Alt+Tab = tema Openbox
  `NexusSec-Skin-<id>` (make-skin-ob-themes.py, `make panel-themes`), scelto da
  `resolve_ob_theme` se panel-theme != profile e famiglia mac/mac-scuro.
  Desktop: dal 2026-12-12 (nxs-files) le icone si ricaricano a caldo, niente
  riavvio (prima pcmanfm andava riavviato aspettando l'uscita del vecchio). Iconette del menu:
  `menu-icons-skin-<id>` (stesso generatore) scelte da `tint_menu_icons` se
  c'e' una skin; regex dei percorsi `(-[a-z-]+)?` (anche in nxs-lang); ARM senza. Skin Chiaro:
  testi #0b3d91 e sfondo chiaro (make_light).
- **Lockdown con Secure Boot (2026-12-05)**: l'init (fastboot-init-patch.py)
  legge la variabile EFI SecureBoot (efivarfs montato e smontato al volo;
  ripiego `dmesg | grep "Secure boot enabled"`) e scrive `integrity` in
  /sys/kernel/security/lockdown (securityfs). I moduli del modloop Alpine sono
  firmati (MODULE_SIG_ALL, coda "~Module signature appended~"): se un giorno si
  aggiungono moduli NOSTRI vanno firmati o con Secure Boot non si caricano.
  Mai `lockdown=` fisso nella riga del kernel (varrebbe anche senza SB).
  Stato in `nxs-update stato`. Pulsanti :disabled: foglio DISABLED_CSS a
  priorita' APPLICATION+6 in common.apply_css (skin/stile/accent coprivano la
  regola base). Edizione della splash: disegnata da bootsplash.py leggendo
  /etc/nexussec-release (version.png solo ripiego).
- **Release locale (2026-11-29)**: `build-alpine/release-locale.sh VECCHIA NUOVA
  vVERSIONE` fa tutte le immagini dalle precedenti in out/ (x86_64 fast-boot
  da out/base, aarch64 remaster, RPi img+tar.gz, SHA256SUMS), poi
  `firma-release.sh NUOVA`. Collaudo SB manuale: OVMF_CODE_4M.secboot.fd +
  OVMF_VARS_4M.ms.fd con `-machine q35,smm=on -global
  driver=cfi.pflash01,property=secure,value=on`; in MokManager "premi un
  tasto" accetta la freccia giu' (non spazio). Nel collaudo NIENTE `[ ] { } ^`
  nei comandi digitati (tastiera virtuale italiana). MAI `pkill -f`/`pgrep -f`
  con un pattern che compare nel proprio comando (uccide la shell stessa).
- Apkovl ARM/RPi: escludere `grub-disco`, `icons/NexusSec-Blu`, `splash/pulse.bin`
  (spazio della ISO aarch64: ~12,8 MB disponibili).
  Se il remaster aarch64 dice "il nuovo apkovl non entra nello spazio del
  vecchio" (2026-12-06, +422 KB di attori.json.gz): NON togliere funzioni.
  Prima `python3 build/ottimizza-png.py overlay` (ricompressione PNG SENZA
  perdita, verifica pixel per pixel: -1 MB la prima volta); i generatori di
  sfondi e icone salvano gia' con `optimize=True`.
- **Emoji/simboli VUOTI nella live (2026-12-06)**: la live ha solo DejaVu, niente
  font emoji -> icone dei pulsanti vuote (HORUS, mappe, lingua...). Font di
  sistema `usr/share/fonts/nexussec/NotoColorEmoji-NexusSec.ttf` generato da
  `build/make-emoji-font.py` (simboli di TUTTO l'overlay + tutte le bandiere,
  bitmap a 40 ppem a palette: ~330 KB compressi). Dopo aver aggiunto un'emoji o
  un simbolo nuovo: rilanciarlo, e `--controlla` esce 1 se un simbolo non ha
  glifo ne' li' ne' in DejaVu (es. ⛶ ⧉ ⤢ ＋: sostituiti). In WebKit i pulsanti
  NON ereditano il font: in HORUS c'e' `button, input, select, textarea
  { font-family: inherit; }`. Le tendine native (<option>) le disegna GTK:
  niente simboli dentro le option.

## Vincoli (Alpine)

- **musl libc** (Alpine), **non** glibc. Attenzione ai binari pensati per glibc
  (preferire pacchetti apk o container).
- **OpenRC**, niente systemd. Servizi via `rc-update` / `/etc/local.d`.
- Pacchetti via **`apk`** (main/community/testing); privilegi via **`doas`**.
- Tool non in apk -> **container Podman** (preferito, robusto) o **pip/pipx**.
- Mantenere **minimale**, ma il pavimento reale con kernel linux-lts (modloop
  ~300MB) + desktop GTK + Podman + firmware wireless e' **~500-540MB** (scelta
  "Bilanciata"). I ~150-200MB iniziali erano una stima irrealistica per questo
  stack; solo un kernel `linux-virt` (solo VM) si avvicina a ~300MB.
- La barra/CC/selettore sono **Python GTK3**: mantenerli (richiesta esplicita).

## Sicurezza / hardening (2026-08-25)

Modello: **una immagine, due modalità**. La live resta comoda (autologin,
`doas nopass`, credenziali predefinite `nexus`/`nexus` impostate a boot da
`nexussec.start`); il sistema **installato** si irrobustisce con `nxs-harden`.

- **`nxs-harden`** (installato): `passwd`, disattiva autologin (edita
  `/etc/inittab` + `kill -HUP 1`), `doas permit persist` (con password), blocco
  VT/Zap via `/etc/X11/xorg.conf.d/50-nxs-lock.conf` (lock schermo non
  aggirabile con Ctrl+Alt+Fn). GUI: `views.open_security`.
- **`nxs-firewall`** (nftables, dep in base): inbound default-deny, outbound
  libero; attivo a boot (`nxs-firewall boot` in `nexussec.start`), opt-out con
  `/etc/nxs/firewall.disabled`; porte in `/etc/nxs/firewall.allow`. GUI:
  `open_firewall`. NB pentest: per METTERSI IN ASCOLTO serve `allow`/`off`.
- **LUKS persistenza** (dep `cryptsetup`): `nxs-persist` opzione cifra
  (LUKS2 label **NXSCRYPT**); non si monta a boot (serve passphrase) →
  `nxs-unlock-data login` chiamato da `~/.profile` PRIMA di `startx`.
  Setup post-mount condiviso in `/usr/local/lib/nxs-persist-setup.sh` (sorgiato
  da `nexussec.start` e `nxs-unlock-data`).
- **`nxs-users`** (list/passwd/add/del): password **via stdin** (mai in argv).
  GUI `open_users`. **WiFi** PSK idem via stdin + `wpa_passphrase` (niente
  password in `ps`).
- **Pin container per digest**: `isolation._image` usa `image@<digest>` se
  repo.json ha `digest` (opt-in per-tool; NON pinnare kali-rolling in blocco:
  romperebbe il modello rolling).
- **`nxs-ai-sandbox`**: wrapper bubblewrap per il futuro agente AI (root ro,
  home isolata, `--unshare-net` di default).
- GUI privilegiate: le azioni sensibili (utenti/harden/persist) girano in un
  **terminale** (`_run_priv_term`), così `doas` può chiedere la password quando
  il sistema è hardenizzato; sul live (nopass) sono immediate.

## Cosa NON fare

- Non reintrodurre TinyCore: `deb2tcz`, shim `apt`, `.tcz`, `tce-load`,
  isolinux, utente `tc`, `bootlocal.sh`.
- Non usare Docker: l'isolamento a container e' **Podman**.
- Non gonfiare la live: i tool sono **on-demand**, non preinstallati.
- I `depends` dei meta-pacchetti devono usare **nomi di pacchetti apk reali**
  (validare disponibilita' in community/testing); i tool container/pip NON vanno
  nei meta-pacchetti (li gestisce `nxs-tool`).

## Roadmap

1. Migrazione a base **Alpine** (FATTO): apk + OpenRC + Podman/bwrap.
2. Profili dinamici + sfondi + accent + menu (FATTO).
3. Catalogo tool allineato a Kali/Parrot (FATTO).
4. Build `abuild` + `mkimage` (scaffold FATTO; ISO da costruire su Alpine).
5. Persistenza tool (con chiavetta NXSDATA) — FATTO per la live: `~/.local`
   (pip/pipx/git) via bind mount; tool `apk` registrati in
   `/var/nxs-data/tool-state/apk-tools` (hook in `isolation.install`) e
   reinstallati OFFLINE dalla cache al boot (`nxs_persist_reinstall_tools`,
   background); container/kali gia' persistenti (storage Podman). Tutto GATED su
   NXSDATA montato: live nuda invariata. CLI: `nxs-tool persisted|forget`.
6. **Agente AI Python** al cuore del sistema (prossimo step,
   `overlay/usr/local/lib/nxs-ai/`).
7. **Immagine SD per SBC (Raspberry Pi 4/5)** — la ISO aarch64 e' SOLO-UEFI e non
   fa boot sugli SBC (U-Boot / boot proprietario, non UEFI standard). Serve un
   formato diverso: immagine per **scheda SD** con la partizione FAT32 di boot del
   RPi (bootcode/firmware + kernel + initramfs) e il rootfs Alpine + apkovl/overlay
   NexusSec. Build: `build-alpine/build-sd-rpi.sh` (genera `out/nexussec-rpi-*.img.gz`,
   profilo `mkimg.nexussec-rpi.sh`). COSTRUITA e PUBBLICATA come asset nella release
   piu' recente accanto alle due ISO. DA TESTARE su hardware reale (build "alla
   cieca", nessun RPi in sviluppo): trattare come beta finche' non validata.
8. **Immagine installabile per Mac Apple Silicon (bare metal, non solo VM)** —
   sessione futura: oggi su M1/M2/M3 si avvia solo in VM (UTM/Parallels); un boot
   nativo richiederebbe l'approccio Asahi (m1n1 + device tree + kernel patchato).
   Da valutare fattibilita' e portata.
