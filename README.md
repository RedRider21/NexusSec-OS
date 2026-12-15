# NexusSec OS

Distro Linux live x86_64 per la **cybersecurity**, basata su **Alpine Linux**
(musl, `apk`, OpenRC — niente systemd), desktop **Openbox** con **pannello e
Centro di Controllo nativi in Python (GTK3)**, finestre in stile **macOS scuro**
nel colore del profilo (o il classico **NexusSec-Core**, cyan su nero).

L'idea centrale: invece dell'approccio monolitico di Kali/Parrot (600+ tool
preinstallati), NexusSec e' **modulare e a profili dinamici**. All'avvio scegli
la **modalita' operativa** — *Pen Testing, Digital Forensics, OSINT, Web
Pentest* — e il sistema adatta **menu** (solo i tool pertinenti) e **sfondo**
(inerente alla modalita'). I tool si ottengono **on-demand** e non sporcano il
sistema base.

Dimensioni: **ISO ~0.7 GB** (kernel linux-lts + desktop GTK + Podman + browser
webkit2gtk preinstallato); a regime con un profilo attivo ~400-600 MB in RAM
(contro i ~4 GB di Kali, ~2.2 GB di Parrot).

## Novità — v2026.12.11

- **Kernel Linux 7.3.8** (ultimo LTS di Alpine) su x86_64 e aarch64.
- **Raspberry Pi**: l'immagine microSD ora contiene i file di avvio del
  Raspberry (firmware, `config.txt`, `cmdline.txt`) che fino alla v2026.12.06
  mancavano; kernel Raspberry 6.18.66.
- **HORUS più affidabile**: dati condivisi fra tutte le finestre e le pareti
  (niente più «troppe richieste» dalle fonti), coordinate dei Paesi incluse
  nella distro, ISS calcolata dall'orbita quando il servizio non risponde,
  mappa senza riquadri «not available» ai bordi.
- **Assistente IA**: nuovi modelli locali Qwen3.5 (da 0.8B a 9B), accanto
  ai MoE gpt-oss 20B e Qwen3 30B-A3B.
- **Bridge Tor integrati** aggiornati all'elenco ufficiale.

## Novità — v2026.12.06

- **HORUS diventa una sala operativa**: gruppi di attaccanti con le tecniche
  MITRE ATT&CK e la mappa di chi colpisce chi; una **parete** per ogni schermo
  (o in una finestra normale) con riquadri a scelta; **sorveglianze** con
  allarmi; più postazioni unite in rete locale.
- **HORUS per principianti**: «Da dove comincio?», passi numerati in cima alle
  schede, guida con glossario in cinque lingue.
- **Lavoro da professionisti**: prove con impronta SHA-256 e catena di
  custodia, rapporto professionale, grafo d'indagine con pivot, canali dati
  (gratuiti, con chiave, a pagamento facoltativi), scambio CTI col SOC,
  squadra con ruoli, nuovi livelli geopolitici, scheda persona/gruppo.
- **Interfaccia in cinque lingue** con cambio di lingua completo.
- **Icone e simboli sempre visibili**: font emoji di sistema ridotto (prima
  molte icone dei pulsanti restavano vuote).

## Novità — v2026.12.05

- **Centro di Controllo rinnovato**: stile sobrio, **ricerca** in alto, una
  riga di descrizione per ogni voce, sezioni riordinate (Profilo e aspetto ·
  Sistema · Rete e dispositivi · Sicurezza e privacy · Personale e strumenti) e
  nomi più chiari. Le voci sull'aspetto sono riunite nella pagina **Aspetto**,
  dove si può tornare allo stile di prima (*NexusSec HUD*).
- Icone del desktop nel colore **esatto** di ogni tema coordinato; il cambio
  colore delle icone avviene sempre al primo colpo.
- Con un tema coordinato anche il **menu del tasto destro** (iconette
  comprese) e Alt+Tab ne prendono i colori.
- Tema coordinato **Chiaro**: testi blu come la barra e sfondo chiaro abbinato;
  cambiando skin lo sfondo si aggiorna subito.
- **Lockdown del kernel con Secure Boot**: se il PC si avvia con Secure Boot
  attivo, il kernel passa in modalità *lockdown integrity* (come Ubuntu e
  Fedora): niente moduli senza firma, niente scrittura diretta su memoria e
  porte hardware (`/dev/mem`, MSR), niente kexec non firmato né ibernazione.
  Tutti i moduli della distro sono firmati, quindi i driver funzionano come
  prima. Senza Secure Boot non cambia nulla; per strumenti che lavorano a basso
  livello sull'hardware (chipsec, flashrom…) si avvia con Secure Boot spento.
- `nxs-update stato` e il pannello **Aggiornamenti** mostrano anche Secure
  Boot, lockdown e dm-verity.
- I pulsanti **disattivati** si riconoscono con ogni skin e stile.
- Schermata di avvio: l'**edizione** si legge meglio ed è sempre quella della
  versione installata.

## Novità — v2026.11.29

- **Aggiornamenti del sistema installato (A/B) con ritorno automatico.**
  Centro di Controllo → **Aggiornamenti**: cerca e installa la nuova versione
  da Internet (accettata solo se **firmata con la chiave di release
  NexusSec**), oppure da una chiavetta. Il nuovo sistema va nello slot libero;
  se dopo il riavvio non parte per 3 volte, **torna da solo quello di prima**.
  Da terminale `nxs-update`. I dati cifrati restano dove sono.
- **dm-verity**: il kernel verifica ogni blocco del sistema mentre lo legge;
  un sistema alterato o rovinato non si avvia.
- **Secure Boot** sul sistema installato: shim firmato Microsoft → GRUB e
  kernel firmati NexusSec, con firme verificate anche di initramfs,
  configurazione e radice dm-verity. Al primo avvio con Secure Boot attivo si
  registra **una volta** la chiave in MokManager (*Enroll key from disk* →
  NXSEFI → `NexusSec-SecureBoot.cer`).
- **Bridge Tor integrati** (obfs4, snowflake, meek, gli stessi di Tor Browser)
  con il trasporto **lyrebird già nella distro**: funzionano anche dove Tor è
  bloccato, senza scaricare nulla. Valgono per la modalità anonima, il browser
  e HORUS.
- **HORUS**: telecamere in **Italia** (Alto Adige, Trentino, Alpi, A22
  Autobrennero), **Spagna**, **Islanda** e **Hong Kong** (~10 000 in tutto);
  gruppo **Meteo e aria** (meteo mondiale, radar pioggia, qualità dell'aria);
  **chiavi facoltative** NASA FIRMS e YouTube con guida e verifica.
- Logo del terminale a colori pieni; scheda **Guida** al primo avvio; modelli
  IA per PC da 8–32 GB.
- Verifica delle immagini:
  ```sh
  gpg --import nexussec-release-key.asc
  gpg --verify SHA256SUMS-261129.txt.asc SHA256SUMS-261129.txt
  sha256sum -c SHA256SUMS-261129.txt
  ```

## Novità — v2026.11.28.1

- **Immagini firmate (GPG).** Il file delle impronte è firmato con la chiave
  **NexusSec OS Release Signing Key**
  (`AFA3 88D5 E411 BE57 5422  1E12 C3C4 D5BF A5DD A9BE`). Per verificare:
  ```sh
  gpg --import nexussec-release-key.asc
  gpg --verify SHA256SUMS-261128-2.txt.asc SHA256SUMS-261128-2.txt
  sha256sum -c SHA256SUMS-261128-2.txt
  ```
- **Modalità anonima al livello di AnonSurf 6 (Parrot) e oltre**: le
  connessioni aperte prima dell'attivazione non escono più in chiaro;
  **nuova identità** e **verifica anonimato** dal pannello (uscita Tor, DNS,
  IPv6, kill-switch); **anonimo a ogni avvio**; **bridge obfs4/webtunnel** per
  le reti che bloccano Tor. IPv6 e UDP restano bloccati e, se Tor cade, la rete
  si chiude.
- **Password di amministratore da una finestrella**: le azioni lanciate dalla
  grafica chiedono la password in una finestrella invece di fallire. Sul
  sistema installato `doas` chiede la password dell'utente; le azioni di tutti
  i giorni (spegnere, Wi-Fi, luminosità, dischi) restano immediate.
- Corretto: il firewall all'avvio poteva cancellare le regole della modalità
  anonima.

## Novità — v2026.11.28

- **Password dell'utente scelta durante l'installazione su disco.** Nuova
  pagina dell'installatore grafico (di serie è la stessa passphrase dei dati,
  una sola parola da ricordare). Sul sistema installato non esiste più
  `nexus/nexus`: la password vale per l'accesso, la console (Ctrl+Alt+F2) e lo
  sblocco dello schermo. Viene salvato solo il suo hash, dentro la parte
  cifrata, e si applica dopo lo sblocco dei dati; cambiandola da *Gestione
  utenti* resta anche dopo il riavvio. Da terminale:
  `nxs-install-disco --disco /dev/sdX --utentefile FILE`.
- **Root bloccato.** Prima aveva la password vuota: da Ctrl+Alt+F2 chiunque
  entrava come amministratore, sia sulla live sia sul sistema installato. Ora
  si amministra solo con `doas`.
- **Installazione su disco dopo la copia in RAM.** Se il sistema si era già
  copiato in RAM (dopo il fumetto «puoi togliere la chiavetta»), l'installatore
  non trovava il kernel e, in un secondo caso, il disco installato non si
  avviava («Mounting boot media: failed»). Ora la copia in RAM porta con sé
  tutto il necessario: si può installare anche dopo aver tolto la chiavetta.
- Logo nel terminale (`nxs-fetch`): mostra il profilo davvero attivo (prima
  sempre «base»); `nxs-editor --help` corretto.

## Novità — v2026.11.23 (comprende la v2026.11.22)

- **Installazione su disco sicura (immutabile), con installatore grafico.**
  Icona *Installa su disco* → procedura guidata: controllo della chiavetta,
  scelta del disco (quello di avvio e quelli in uso non compaiono), passphrase,
  riepilogo con conferma esplicita, avanzamento a passi. Funziona **senza
  Internet** (copia il sistema già pronto della chiavetta) e avvia sia i PC con
  **BIOS** sia quelli **UEFI**. Sul disco: il **sistema in sola lettura**
  (torna sempre pulito a ogni avvio), uno slot di riserva per gli aggiornamenti
  futuri e una **parte dati cifrata (LUKS)** con home, strumenti scaricati,
  container, loot e reti salvate, sbloccata con la passphrase all'accensione.
  Le impronte dei file copiati vengono verificate. Da terminale:
  `nxs-install-disco --disco /dev/sdX`. Il vecchio installatore di Alpine
  (`setup-disk`) senza rete si fermava subito: resta solo come opzione per
  esperti.
- **ISO x86_64 «fast-boot»**: il sistema è già installato in un unico file
  compresso, invece di ~600 pacchetti da installare a ogni avvio. ISO più
  piccola (~690 MB) e **circa 700 MB di RAM in più liberi** a desktop pronto (VM
  da 4 GB: 3,1 GB disponibili contro 2,4).
- **Avvio rapido + copia in RAM in sottofondo**: il sistema parte leggendo
  dalla chiavetta; a desktop pronto, a bassa priorità, sistema e moduli vengono
  copiati in RAM e scambiati «a caldo» (i programmi aperti non se ne accorgono).
  Poi un fumetto al centro dello schermo avvisa che la chiavetta si può
  togliere (o che va lasciata, se la persistenza è su di essa). Solo con RAM
  sufficiente (in pratica da 4 GB); `nxs_toram=yes` copia già all'avvio,
  `nxs_toram=no` non copia mai.
- **Temi finestre in stile macOS** (chiaro e scuro, predefinito lo scuro):
  pulsanti a semaforo a sinistra con il simbolo al passaggio del mouse, titolo
  centrato, angoli arrotondati e ombre, nel **colore del profilo** attivo.
  Bordi e angoli afferrabili per il ridimensionamento (il puntatore mostra le
  frecce); l'icona del programma a destra nella barra del titolo (il logo
  NexusSec sulle finestre NexusSec). Angoli arrotondati e ombre solo con una
  **scheda video vera** (Intel, AMD, NVIDIA/nouveau): nelle macchine virtuali
  il compositor resta spento e le finestre sono squadrate (con l'OpenGL
  software rendeva bianche le finestre in VirtualBox e nere HORUS e il browser).
  A finestra massimizzata il pulsante verde mostra il simbolo di ripristino.
- **Aspetto coordinato completo**: la skin scelta in *Centro di Controllo →
  Aspetto coordinato* colora barra, menu **e l'interno di tutte le finestre
  NexusSec** (Centro di Controllo, sessione, Wi-Fi, Bluetooth…, contrasti
  verificati per ogni skin) e, con la casella *Coordina* (attiva), cambia anche
  tema delle finestre (macOS chiaro/scuro), **sfondo** e **icone** del desktop.
  **Vince l'ultima scelta**: cambiando profilo l'aspetto torna al profilo;
  nella scelta del profilo la casella **«Mantieni il mio aspetto»** cambia solo
  menu e strumenti.
- **Avvio**: il testo di Linux che scorre (meno messaggi del kernel), poi la
  splash animata con l'edizione aggiornata da sola, poi il desktop. Mai
  schermo nero; la richiesta della passphrase dei dati resta sempre visibile.
- **Terminale**: logo NexusSec con versione, profilo, rete (normale/anonima),
  stato dei dati (persistenza/installato) e i colori dei cinque profili.
- **Barra in basso come in MATE**: tasto destro sul pulsante di una finestra
  (riduci/ripristina, massimizza, sempre in primo piano, sposta su un altro
  desktop, chiudi); la barra mostra solo le finestre del desktop corrente.
- **Registro degli incarichi**: ogni strumento lanciato lascia una traccia
  concatenata con impronte SHA-256 dei file prodotti (vedi
  [Registro degli incarichi](#registro-degli-incarichi)).
- **Collaudo automatico** esteso: installazione su disco con riavvio dal disco
  in BIOS e UEFI, tempo fino al desktop e RAM libera, e **usabilità** (apre i
  programmi principali, installa uno strumento dal catalogo, cambia profilo e
  lingua, controlla che le finestre web non siano vuote e cerca errori nei
  log); verifica anche in una VirtualBox vera.
- Logo del progetto e materiali grafici in `branding/`.

## Novità — v2026.11.21

- **Persistenza sulla stessa chiavetta della distro, funzionante e collaudata**
  (creazione, scrittura, riavvio, dati ritrovati). `nxs-persist` propone per
  prima una piccola partizione `NXSDATA` nello spazio **dopo** la distro (nome
  predefinito, dimensione a scelta, INVIO conferma) e la distro non viene
  toccata. Corretti cinque difetti che la rendevano impossibile o pericolosa:
  spazio libero calcolato sopra la distro, falsa «persistenza già configurata»,
  domande che non leggevano la tastiera, partizione EFI della chiavetta proposta
  da formattare, e il disco della live montato per intero che impediva di
  formattare e montare le sue partizioni (ora si usa un loop esatto,
  `nxs-partdev`).
- **Persistenza cifrata (LUKS)**: la passphrase ora viene chiesta davvero al
  login (prima il controllo usciva sempre subito).
- **`doas` funzionante** anche nelle immagini rigenerate: i file di
  configurazione hanno ora permessi indipendenti dal PC che crea l'immagine.
- **Gestore dischi più sicuro**: la chiavetta della live e la persistenza si
  vedono ma non si possono smontare, montare due volte o proteggere in
  scrittura (la finestra spiega perché); l'installatore non propone più di
  formattare partizioni montate o la persistenza; filesystem ed etichette sono
  visibili anche da utente; il montaggio non fallisce più su ext4/vfat appena
  avviata la live.
- **HORUS**: 13 nuovi layer gratuiti e senza chiave, **viste** specializzate per
  più monitor (Cyber, Disastri, Trasporti, Geopolitica) con modalità parete,
  vulnerabilità sfruttate (CISA KEV) con scheda CVE, protezione del server
  locale contro le richieste di altri siti.
- **Bluetooth**: nome **e** MAC di ogni dispositivo; quelli che non trasmettono
  un nome sono nascosti di default.
- **`write-usb.sh`** più sicuro: propone per prima la ISO adatta al PC, riconosce
  schede SD/NVMe, elenca anche le chiavette USB «non rimovibili», protegge il
  disco di sistema anche con root cifrata.

Tre immagini (x86_64, aarch64, Raspberry Pi) nella
[release più recente](https://github.com/RedRider21/NexusSec-OS/releases).

## Novità — v2026.10.10

Release di **stabilità**, dopo le prove su VM:

- **I tool del catalogo ora partono in modo affidabile.** Risolta la causa per cui
  lanciare un tool (es. `enum4linux`) poteva "ciclare" e far cadere la sessione
  grafica: gli *shim* dei comandi venivano scambiati per il tool già installato,
  innescando una ricorsione (`_which_real` ora li ignora).
- **Sandbox bubblewrap robusta**: il collaudo usa gli stessi parametri del lancio
  reale e, dove la sandbox non è disponibile, il tool parte comunque senza di essa.
- **User namespace attivati presto all'avvio** (prima del desktop): niente più
  finestra in cui i primi tool non trovavano i namespace pronti.
- **Installer su disco** a menu ciclico con **scelta disco/partizione da elenco
  numerato** (niente `/dev/sdX` digitato a mano).
- Ritocchi: trattino basso dei nomi file non più tagliato nel gestore file;
  `nxs-diag` mostra lo stato di sandbox/user namespace/Podman.

Tre immagini (x86_64, aarch64, Raspberry Pi) nella
[release più recente](https://github.com/RedRider21/NexusSec-OS/releases).

## Funzionalità in breve

Tutto ciò che offre NexusSec, a colpo d'occhio (dettagli nelle sezioni seguenti):

- **Profili operativi dinamici** — Pen Testing / Forensics / OSINT / Web: cambiano
  menu, sfondo e accent in un clic (`nxs-profile`).
- **Arsenale on-demand** — **505 tool curati** su 16 categorie **+ l'intero
  arsenale Kali** raggiungibile a richiesta (`nxs-tool kali <pkg>`), ciascuno in
  **sandbox** (Podman/bubblewrap). Niente preinstallato, ISO piccola.
- **Procedure guidate (wizard)** — catene di tool con installazione al volo ed
  eventuale instradamento via Tor (`nxs-wizard`). Ogni procedura, anche quelle
  già pronte, si può **modificare**: per quelle della distro si salva una tua
  copia che le sostituisce, e «Ripristina originale» torna alla versione di
  NexusSec.
- **HORUS** — dashboard **OSINT/GEOINT** locale: mappa + feed mondiali, recon,
  correlazioni, grafo relazioni, fascicoli d'indagine, news 360° (`nxs-horus`).
- **Assistente IA** — spiega comandi e output e **propone** i comandi; nella
  finestra di conversazione (menu → Assistente IA, `nxs-ai finestra`) ogni
  comando ha un semaforo e parte **solo col tuo clic** su «Esegui». Modalità di
  esecuzione: **spenta** (predefinita, solo consigli), **con perimetro** o
  **libera** (anche senza pratica; i comandi distruttivi restano bloccati). Con
  una pratica aperta conosce tipologia, perimetro e reperti; uscita e lanci
  finiscono nella pratica (registro, relazione, mappa). Backend **selezionabile**
  dal Centro di Controllo: **locale** (`ollama`, offline) o **cloud** (endpoint
  compatibile OpenAI, anche un proprio AIos, con consenso). Nessun download
  automatico; il modello locale può risiedere nella **persistenza** (NXSDATA).
- **Sicurezza & privacy** — firewall default-deny (`nxs-firewall`), **Tor SOCKS**
  (`nxs-tor`), **Modalità Anonima globale + kill-switch** (`nxs-anon`), **MAC
  spoofing** (`nxs-macspoof`), **rimozione metadati MAT2** (`nxs-metadata`),
  **panico/wipe** con anti cold-boot (`nxs-panic`), **hardening** del sistema
  installato (`nxs-harden`). Stessi interruttori nel pannello **e** nel Centro di
  Controllo.
- **Anti-forensics** — dischi **mai montati/scritti in automatico** (sola lettura,
  write-blocking); persistenza opzionale anche **cifrata LUKS** (NXSDATA).
- **Cancellazione certificata** — Gestione dischi → «Cancellazione certificata»:
  cancella un disco secondo **NIST SP 800-88** (sovrascrittura con verifica,
  ATA Secure Erase, NVMe format), conferma scrivendo il **numero di serie**,
  disco di avvio, persistenza e dischi montati esclusi; produce un **attestato**
  HTML + JSON firmato (Ed25519) che finisce nel registro della pratica.
- **Desktop curato (Python/GTK3 su Openbox)** — pannello con applet (audio,
  **microfono on-demand**, batteria, Bluetooth, Wi-Fi, schermi, orologio+fuso,
  **monitor risorse**, scudo sicurezza), **notifiche** (dunst), **registratore
  vocale** (`nxs-recorder`), **filtro luce blu** (`nxs-nightlight`), **gestore
  appunti** (`nxs-clipboard`), **gestione energetica** (coperchio/accensione/
  batteria via acpid), screenshot, blocco schermo, browser WebKit.
- **Aspetto coordinato** — temi finestre (Core/Retro/Cards) e prompt del terminale
  che seguono il profilo; **multilingua** it/en/fr/es/de.
- **Efficienza** — `zram` (swap compresso in RAM zstd), avvio rapido delle app
  (launcher caldo), OpenRC senza daemon systemd.
- **Immagini** — **x86_64** e **aarch64** (ISO) + **microSD Raspberry Pi 4/5**.

## Profili operativi (il cuore)

| Profilo | Colore/sfondo | Esempi di tool |
|---|---|---|
| **Base** | cyan `nebula.png` | solo sistema NexusSec |
| **Pen Testing** | rosso `pentest.png` | nmap, masscan, hydra, john, hashcat, sqlmap, metasploit, netexec, bettercap, aircrack-ng, wifite... |
| **Digital Forensics** | ambra `forensics.png` | sleuthkit, autopsy, volatility3, binwalk, foremost, testdisk, yara, clamav, rkhunter, steghide... |
| **OSINT** | verde `osint.png` | theharvester, recon-ng, spiderfoot, sherlock, amass, subfinder, dnsrecon, whois, holehe, shodan... |
| **Web Pentest** | viola `web.png` | nikto, sqlmap, wpscan, zaproxy, burpsuite, gobuster, ffuf, feroxbuster, nuclei, dalfox... |
| **Red Team** | rosso scuro `redteam.png` | fasi numerate: 0 perimetro · 1 scopri (nmap, masscan, amass) · 2 entra (metasploit, hydra, responder) · 3 Active Directory (netexec, impacket, bloodhound, certipy) · 4 controllo e movimento (sliver, empire, villain) · 5 password · 6 relazione |
| **Blue Team** | blu `blueteam.png` | fasi numerate: 1 guarda la rete (suricata, snort, zeek, ntopng) · 2 cerca negli eventi con Sigma (chainsaw, hayabusa, sigma-cli, loki) · 3 rispondi (velociraptor, Casi forensi) · 4 analizza (capa, yara, plaso, volatility3, cyberchef) · 5 integrità (aide, rkhunter, lynis, audit, fail2ban) · 6 Presidio NIS2, HORUS |

Il set di strumenti per categoria e' allineato a Kali/Parrot
(`overlay/usr/local/share/nexussec/profiles.json` + `repo.json`).

**Red Team e Blue Team: le due modalità di lavoro.** Il **Red Team** attacca
(con autorizzazione) per trovare dove si entra; il **Blue Team** difende:
sorveglia, rileva, risponde e verifica. Nei due profili il menu non è diviso
per categorie ma in **fasi numerate**, nell'ordine in cui si lavora, con le
funzioni della distro dentro la fase giusta (Perimetro autorizzato all'inizio
del Red Team, Relazione di pentest alla fine; Casi forensi, Presidio NIS2 e
HORUS nel Blue Team). Attivare uno dei due profili **non installa nulla**: ogni
strumento si scarica solo quando lo apri, come tutti gli altri.

### Come funziona

- **Selettore** `nxs-profile` (GTK3): mostrato all'avvio e richiamabile da
  pannello / icona desktop / `Super+P`. Schede con nome, descrizione, colore.
- Scelto un profilo, NexusSec:
  1. installa il **meta-pacchetto apk** del profilo: `apk add --no-cache
     sec-profile-<chiave>` (tira i tool del profilo disponibili in apk);
  2. cambia **sfondo** e **accent** (tinta di pannello/CC) della modalita';
  3. salva lo stato in `/etc/sec_os/state.json` e ripopola il **menu del
     pannello** coi soli tool del profilo.
- Opzione **"Pulisci profilo precedente"** (monomissione): `apk del` del
  meta-pacchetto precedente -> sistema sempre pulito e mono-scopo.

### Aspetto coordinato: temi finestre + prompt

- **Temi finestre coordinati col profilo.** Il predefinito è **macOS scuro**
  (`mac-scuro`; c'è anche `mac`, chiaro): semafori a sinistra, titolo
  centrato, angoli arrotondati via picom, tinta del profilo attivo. Le altre
  famiglie: `NexusSec-Core` (HUD scuro, fisso), **Retro** (flat chiaro,
  derivato dal tema "1977") e **Cards** (stile "scheda" iOS, barra del titolo a
  tinta piena), tutte nel **colore del profilo attivo**. Selezione da *Centro
  di Controllo → Aspetto coordinato* o `nxs-theme set
  <mac-scuro|mac|core|retro|cards>`. I temi macOS si rigenerano con
  `build/make-mac-themes.py` (Openbox accetta per i pulsanti solo maschere a
  1 bit: niente sfumature, per questo a bassa risoluzione i cerchi appaiono
  un po' squadrati). Sono temi Openbox **statici** generati per profilo
  (`make themes`); si puo' anche usare un tema Openbox qualsiasi con `raw:<nome>`
  (inclusi gli originali `1977-*` preinstallati).
- **Prompt del terminale commutabile.** `default` (una riga, accent NexusSec),
  `parrot` (due righe stile Parrot/Kali: `┌──[user@host]─[dir]` / `└──╼`) o
  `plain`. Da *Aspetto coordinato* o `nxs-prompt set <stile>`; vale sui nuovi
  terminali (bash e busybox ash).

### Pacchetti e isolamento dei tool

`nxs-tool` e' un sottile "direttore d'orchestra" che sceglie il metodo giusto
per ogni tool (campo `method` in `repo.json`):

- **`apk`** — pacchetto nativo Alpine (`apk add`). Il caso piu' semplice e
  integrato; **sandbox bubblewrap ATTIVA DI DEFAULT** (filesystem di sistema in
  sola lettura — il core non si tocca; disattivabile solo con `NXS_ISOLATE=0`).
- **`container`** — immagine **Podman** (daemonless, rootless: piu' robusto e
  sicuro di Docker, niente conflitti di dipendenze). Usato per i tool pesanti o
  non in apk: **Metasploit, OWASP ZAP, WPScan, Autopsy, Volatility3, ...**
- **`pip`** — pacchetto Python via `pipx` (netexec, sublist3r, holehe, ...).

```sh
nxs-tool profiles                 # elenca i profili
nxs-tool profile web --clean      # attiva un profilo (apk add meta) [+ pulizia]
nxs-tool list                     # tool del profilo + metodo + stato
nxs-tool install nmap             # apk add / podman pull / pipx install
nxs-tool launch metasploit        # installa-se-serve ed esegue (in terminale)
```

> **Perche' Podman e non Docker?** Niente daemon root sempre attivo, supporto
> rootless, OCI-compatibile, ed e' di prima classe su Alpine. Piu' adatto e
> sicuro per una live di security.

### Dove finiscono i pacchetti scaricati (live in VirtualBox)

La live gira **in RAM** (root su `tmpfs`). Senza persistenza, tutto cio' che
scarichi e' **volatile** (si perde al riavvio):

- pacchetti **apk** -> installati in `/` (RAM); con `--no-cache` non resta
  nemmeno il `.apk` in `/var/cache/apk`;
- immagini **Podman** -> `/var/lib/containers` (root) o
  `~/.local/share/containers` (rootless), in RAM;
- tool **pip** -> `~/.local/` (pipx), in RAM.

E' il comportamento "monomissione/stealth" voluto. In VirtualBox dai alla VM
**>= 2 GB di RAM** (3-4 per Forensics/Web con container).

**Persistenza sulla stessa chiavetta della distro.** Una ISO scritta con `dd`
occupa solo ~750 MB: `nxs-persist` (senza argomenti) propone PER PRIMA una piccola
partizione `NXSDATA` nello spazio libero **dopo** la distro (dimensione a scelta,
INVIO = tutto lo spazio libero). La distro **non viene toccata**: si aggiunge solo
una voce alla tabella partizioni (`sfdisk --append`). Fino alla v2026.10.10 lo
spazio libero era calcolato male sulle chiavette scritte dalla ISO e la proposta
poteva sovrapporsi alla distro: corretto.

**Sicurezza della persistenza.** All'avvio la live monta da sola una `NXSDATA`
**in chiaro solo se sta sulla chiavetta da cui si è avviata**: una chiavetta
altrui preparata con la stessa etichetta viene ignorata (altrimenti i programmi
nel suo `~/.local` girerebbero col tuo utente). Su un **altro** disco la
persistenza si usa solo **cifrata** (LUKS: la passphrase è la prova che è tua).
`nxs-persist` propone la cifratura **di default** (INVIO = sì) e avvisa se crei
una persistenza in chiaro fuori dalla chiavetta di avvio. Eccezione voluta:
parametro di avvio `nxs_persist=any`.

**Con la chiavetta persistente (`NXSDATA`, `nxs-persist`)** i tool installati al
volo **sopravvivono al riavvio**, senza complicare la live "nuda" (tutto e'
attivo solo se `NXSDATA` e' montato):

- **container / Kali** -> lo storage Podman e' su `NXSDATA`: restano;
- **pip / pipx / git** -> vivono in `~/.local`, reso **persistente** (bind mount):
  tornano **senza reinstallare nulla**;
- **apk** (es. `nmap`) -> vengono **registrati** (`/var/nxs-data/tool-state/apk-tools`)
  e **reinstallati al boot, offline dalla cache**, in background (il desktop non
  aspetta). Gestione: `nxs-tool persisted` / `nxs-tool forget <pkg>`.
- **modello IA locale** (`ollama`) -> scaricato una volta, risiede su `NXSDATA`
  e viene **mmap-ato dal disco**: resta disponibile offline **senza occupare la
  RAM** della live e senza riscaricarlo a ogni avvio. Ideale per usare un modello
  3B+ anche su macchine con RAM limitata.

Per una persistenza **totale** come un PC normale resta l'installazione su disco
(`nxs-install` -> `setup-disk -m sys`).

## Confronto con Kali / Parrot Security

Stessa **copertura di strumenti** delle due distro di riferimento, ma con un
modello opposto: **niente preinstallato**, tutto **on-demand** col metodo piu'
adatto. Risultato: ISO molto piu' piccola e sistema piu' flessibile.

Il catalogo conta **488 strumenti** distribuiti su 16 categorie (incluse le nuove
**Crypto/Stego** e **Hardware/SDR**) **piu' l'intero arsenale Kali raggiungibile
on-demand** (`nxs-tool kali <pkg>`, decine di migliaia di pacchetti). Rispetto ai
metapacchetti `kali-linux-everything` / `parrot-tools-full`, la copertura sugli
strumenti reali e' **153/154**: le uniche voci non incluse sono librerie Python o
CLI di base (`aadict`, `aardwolf`, `aio*`, `libfuzzer`, `openssl`...), non
programmi da menu. Le ultime **19 aggiunte** nascono da un confronto serio con
**BlackArch** (vedi sotto) e colmano **mobile** (MobSF, objection, Androwarn) e
**cloud/Kubernetes** (Prowler, ScoutSuite, kube-hunter), oltre a OSINT/AD/web.

Legenda metodo NexusSec: `apk` nativo Alpine · `kali` container Kali condiviso
on-demand · `pip` (pipx) · `ctr` container Podman · `git` clone + venv.
Vista completa navigabile (HTML): [`docs/copertura-arsenale.html`](docs/copertura-arsenale.html).

### Tabella comparativa delle feature

Confronto onesto con le distro di riferimento. Legenda: ✅ integrato/nativo ·
✅✅ punto di forza (predefinito) · ➖ assente o non nativo (add-on di terze parti).

| Caratteristica | **NexusSec** | Kali | Parrot | Tails | CAINE | BlackArch |
|---|---|---|---|---|---|---|
| Base / init | Alpine · OpenRC | Debian · systemd | Debian · systemd | Debian · systemd | Ubuntu · systemd | Arch · systemd |
| Dimensione ISO | **~0,7 GB** | ~4 GB | ~2–5,5 GB | ~1,5 GB | ~4 GB | ~14–20 GB (full) |
| Modello strumenti | on-demand curato **+ Kali completo** | preinstallati | preinstallati | minimale | forensic | ~2800 preinstallabili |
| N. strumenti | 488 curati + arsenale Kali | ~600 | ~600 | pochi (mirati) | forensic | ~2800 |
| Desktop | Openbox + pannello **Python nativo** | Xfce/GNOME/KDE | MATE/KDE | GNOME | MATE | vari |
| Isolamento tool (sandbox/container) | ✅✅ Podman + bubblewrap | ➖ (root) | ➖ (root) | ➖ | ➖ | ➖ |
| Proxy Tor SOCKS | ✅ `nxs-tor` | ✅ | ✅ | ✅ | ➖ | ✅ |
| Anonimato **globale** Tor + kill-switch | ✅ `nxs-anon` | ➖ (add-on) | ✅ AnonSurf | ✅✅ (forzato) | ➖ | ➖ |
| MAC spoofing | ✅ auto al boot `nxs-macspoof` | manuale | ✅ | ✅ | ➖ | manuale |
| Rimozione metadati (MAT2) | ✅ integrato `nxs-metadata` | pacchetto | ✅ | ✅ | ➖ | pacchetto |
| Panico / anti cold-boot | ✅ `nxs-panic` + `page_poison` | ➖ | ➖ | ✅✅ | ➖ | ➖ |
| Anti-forensics (no automount, write-block) | ✅✅ | ➖ | ➖ | N/A | ✅✅ | ➖ |
| Live amnesica (RAM) | ✅ | ✅ | ✅ | ✅✅ | ✅ | ✅ |
| Persistenza cifrata LUKS | ✅ NXSDATA | ✅ | ✅ | ✅ | ➖ | ✅ |
| Firewall inbound default-deny | ✅ `nxs-firewall` | ➖ | ✅ | ✅ | ➖ | ➖ |
| Dashboard OSINT/GEOINT integrata | ✅✅ HORUS | ➖ | ➖ | ➖ | ➖ | ➖ |
| App Android compagna | ✅ Termux-NexusSEC-OS | ➖ | ➖ | ➖ | ➖ | ➖ |
| RAM a riposo (live) | ~0,3–0,4 GB | ~1 GB | ~0,5 GB | ~0,5 GB | ~0,5 GB | ~0,5 GB |

> **Sul confronto con BlackArch (~2800 tool).** La differenza "2800 contro 488" e'
> in gran parte di misura: BlackArch e' un repo **Arch** (non installabile su
> Alpine) e conta *ogni script* come un tool, inclusi molti PoC abbandonati e
> doppioni. Un'analisi seria (2857 tool BlackArch confrontati con il nostro
> catalogo **piu' l'intero archivio Kali** raggiungibile on-demand, ~71.000
> pacchetti) mostra che i gap **realmente utili e mantenuti** sono ~60: ne abbiamo
> integrati subito 19 (mobile, cloud/K8s, OSINT/AD/web). La nostra scelta resta
> **curata, non un limite**.

### Software per categoria (sintesi)

Legenda metodo: `apk` nativo Alpine · `pip` (pipx) · `ctr` container Podman · `kali` container Kali.

| Categoria | Kali | Parrot | NexusSec | Strumenti principali (NexusSec) |
|---|:--:|:--:|:--:|---|
| Information Gathering / OSINT | ✅ | ✅ | ✅ | nmap·masscan `apk`, theHarvester·sublist3r·holehe `pip`, amass·subfinder·recon-ng·spiderfoot·sherlock·assetfinder·findomain `kali`, dnsrecon·dnsenum·dmitry `apk` |
| Web Application | ✅ | ✅ | ✅ | sqlmap·nikto·gobuster·ffuf·nuclei·dirb `apk`, wfuzz·wafw00f·commix `pip`, wpscan·burpsuite·feroxbuster·dirsearch·arjun·caido `kali` |
| Password / Brute force | ✅ | ✅ | ✅ | john·hashcat·hydra·medusa `apk`, ncrack·patator `kali` |
| Wireless | ✅ | ✅ | ✅ | aircrack-ng `apk`, wifite `pip`, airgeddon·wash·sparrow-wifi `kali` |
| Exploitation / Post | ✅ | ✅ | ✅ | metasploit `ctr`, netexec·responder `pip`, empire·crackmapexec·bloodhound·evil-winrm `kali` |
| Sniffing / Spoofing | ✅ | ✅ | ✅ | bettercap·ettercap `apk`, dsniff·arpspoof·urlsnarf `kali` |
| Reverse / Crypto / Stego | ✅ | ✅ | ✅ | radare2·ghidra·retdec·honggfuzz `kali`, steghide `apk`, cryptcat·outguess·stegcracker·veracrypt `kali` |
| Digital Forensics | ✅ | ✅ | ✅ | sleuthkit·binwalk·testdisk·yara·foremost·bulk-extractor `apk`, autopsy·volatility3·rekall `ctr`/`kali` |
| Hardware / SDR | ✅ | ✅ | ✅ | arduino·gtkterm·minicom·simtrace·libnfc `kali` |

> Catalogo completo in `overlay/usr/local/share/nexussec/{profiles,repo}.json`
> (**505 tool**). I tool non presenti nei repo Alpine sono forniti on-demand via
> container Kali condiviso, container Podman, pip, o compilati come piccoli
> pacchetti apk nel repo `nexussec`. Nessuno e' preinstallato: la ISO resta ~0.7 GB.

<details>
<summary><b>Mostra tutti i 488 strumenti del catalogo</b> (per categoria, con metodo e presenza in Kali/Parrot)</summary>

| Categoria / Strumento | Metodo | Kali | Parrot |
|---|---|:--:|:--:|
| **Ricognizione** (39) | | | |
| `0trace` | container Kali | ✅ | ✅ |
| `2ping` | container Kali | ✅ | ✅ |
| `adidnsdump` | pip/pipx | ✅ | ❌ |
| `amap` | container Kali | ✅ | ✅ |
| `arp-scan` | apk nativo | ✅ | ✅ |
| `arping` | container Kali | ✅ | ✅ |
| `autorecon` | pip/pipx | ✅ | ✅ |
| `braa` | container Kali | ✅ | ✅ |
| `cameradar` | container Podman | ✅ | ❌ |
| `certsync` | pip/pipx | ✅ | ❌ |
| `dnswalk` | container Kali | ✅ | ✅ |
| `enum4linux` | pip/pipx | ✅ | ✅ |
| `firewalk` | container Kali | ✅ | ✅ |
| `fping` | apk nativo | ✅ | ✅ |
| `fragrouter` | container Kali | ✅ | ✅ |
| `fscan` | binario Go | ❌ | ❌ |
| `hping3` | apk nativo | ✅ | ✅ |
| `ike-scan` | container Kali | ✅ | ✅ |
| `intrace` | container Kali | ✅ | ✅ |
| `irpas` | container Kali | ✅ | ✅ |
| `ldapdomaindump` | pip/pipx | ✅ | ✅ |
| `masscan` | apk nativo | ✅ | ✅ |
| `massdns` | container Kali | ✅ | ✅ |
| `naabu` | apk nativo | ✅ | ✅ |
| `nbtscan` | apk nativo | ✅ | ✅ |
| `netdiscover` | apk nativo | ✅ | ✅ |
| `nmap` | apk nativo | ✅ | ✅ |
| `onesixtyone` | container Kali | ✅ | ✅ |
| `p0f` | container Kali | ✅ | ✅ |
| `pywerview` | pip/pipx | ✅ | ❌ |
| `rustscan` | binario Rust | ✅ | ✅ |
| `sipvicious` | container Kali | ✅ | ✅ |
| `smbmap` | pip/pipx | ✅ | ✅ |
| `snmpwalk` | apk nativo | ✅ | ✅ |
| `thc-ipv6` | container Kali | ✅ | ✅ |
| `tlsx` | binario Go | ✅ | ✅ |
| `uncover` | binario Go | ✅ | ✅ |
| `unicornscan` | container Kali | ✅ | ✅ |
| `zenmap` | container Kali | ✅ | ✅ |
| **OSINT** (42) | | | |
| `altdns` | container Kali | ✅ | ✅ |
| `amass` | container Podman | ✅ | ✅ |
| `assetfinder` | container Kali | ✅ | ✅ |
| `bbot` | pip/pipx | ✅ | ❌ |
| `dmitry` | apk nativo | ✅ | ✅ |
| `dnsenum` | container Kali | ✅ | ✅ |
| `dnsmap` | container Kali | ✅ | ✅ |
| `dnsrecon` | apk nativo | ✅ | ✅ |
| `dnstracer` | container Kali | ✅ | ✅ |
| `email2phonenumber` | container Kali | ✅ | ✅ |
| `emailharvester` | container Kali | ✅ | ✅ |
| `fierce` | container Kali | ✅ | ✅ |
| `findomain` | container Kali | ✅ | ✅ |
| `gau` | binario Go | ✅ | ✅ |
| `ghunt` | pip/pipx | ❌ | ❌ |
| `h8mail` | pip/pipx | ✅ | ✅ |
| `holehe` | pip/pipx | ✅ | ✅ |
| `instaloader` | container Kali | ✅ | ✅ |
| `linkedin2username` | container Kali | ✅ | ✅ |
| `maigret` | pip/pipx | ✅ | ✅ |
| `metabigor` | binario Go | ❌ | ❌ |
| `metagoofil` | git+venv | ✅ | ✅ |
| `netmask` | container Kali | ✅ | ✅ |
| `phoneinfoga` | container Podman | ✅ | ✅ |
| `photon` | container Kali | ✅ | ✅ |
| `recon-ng` | apk nativo | ✅ | ✅ |
| `sherlock` | container Podman | ✅ | ✅ |
| `shodan` | apk nativo | ✅ | ✅ |
| `smtp-user-enum` | container Kali | ✅ | ✅ |
| `sn0int` | apk nativo | ✅ | ✅ |
| `snmp-check` | container Kali | ✅ | ✅ |
| `snscrape` | pip/pipx | ❌ | ❌ |
| `spiderfoot` | container Kali | ✅ | ✅ |
| `subfinder` | container Podman | ✅ | ✅ |
| `sublist3r` | container Kali | ✅ | ✅ |
| `swaks` | container Kali | ✅ | ✅ |
| `theharvester` | container Podman | ✅ | ✅ |
| `tookie-osint` | container Kali | ✅ | ✅ |
| `twofi` | container Kali | ✅ | ✅ |
| `urlcrazy` | container Kali | ✅ | ✅ |
| `waybackurls` | binario Go | ✅ | ✅ |
| `whois` | apk nativo | ✅ | ✅ |
| **Web** (80) | | | |
| `apache-users` | container Kali | ✅ | ✅ |
| `arjun` | container Kali | ✅ | ✅ |
| `burpsuite` | container Kali | ✅ | ✅ |
| `cadaver` | container Kali | ✅ | ✅ |
| `caido` | container Kali | ✅ | ✅ |
| `cariddi` | binario Go | ❌ | ❌ |
| `commix` | pip/pipx | ✅ | ✅ |
| `corsy` | git+venv | ✅ | ✅ |
| `crlfuzz` | container Kali | ✅ | ✅ |
| `cutycapt` | container Kali | ✅ | ✅ |
| `dalfox` | container Podman | ✅ | ✅ |
| `davtest` | container Kali | ✅ | ✅ |
| `dirb` | container Kali | ✅ | ✅ |
| `dirbuster` | container Kali | ✅ | ✅ |
| `dirsearch` | container Kali | ✅ | ✅ |
| `dotdotpwn` | container Kali | ✅ | ✅ |
| `feroxbuster` | container Kali | ✅ | ✅ |
| `ffuf` | apk nativo | ✅ | ✅ |
| `ftester` | container Kali | ✅ | ✅ |
| `gobuster` | apk nativo | ✅ | ✅ |
| `gospider` | container Kali | ✅ | ✅ |
| `graphw00f` | pip/pipx | ✅ | ❌ |
| `hakrawler` | container Kali | ✅ | ✅ |
| `heartleech` | container Kali | ✅ | ✅ |
| `httprint` | container Kali | ✅ | ✅ |
| `httpx` | binario Go | ✅ | ✅ |
| `httrack` | apk nativo | ✅ | ✅ |
| `interactsh-client` | binario Go | ✅ | ✅ |
| `jboss-autopwn` | container Kali | ✅ | ✅ |
| `joomscan` | container Kali | ✅ | ✅ |
| `jsql-injection` | container Kali | ✅ | ✅ |
| `jwt-tool` | git+venv | ✅ | ✅ |
| `lbd` | container Kali | ✅ | ✅ |
| `linkfinder` | git+venv | ✅ | ✅ |
| `nikto` | apk nativo | ✅ | ✅ |
| `nuclei` | apk nativo | ✅ | ✅ |
| `oscanner` | container Kali | ✅ | ✅ |
| `owasp-mantra-ff` | container Kali | ✅ | ✅ |
| `padbuster` | container Kali | ✅ | ✅ |
| `paros` | container Kali | ✅ | ✅ |
| `parsero` | container Kali | ✅ | ✅ |
| `proxytunnel` | container Kali | ✅ | ✅ |
| `qsslcaudit` | container Kali | ✅ | ✅ |
| `redsocks` | container Kali | ✅ | ✅ |
| `secretfinder` | git+venv | ✅ | ✅ |
| `sidguesser` | container Kali | ✅ | ✅ |
| `siege` | container Kali | ✅ | ✅ |
| `skipfish` | container Kali | ✅ | ✅ |
| `slowhttptest` | container Kali | ✅ | ✅ |
| `sqlmap` | apk nativo | ✅ | ✅ |
| `sqlninja` | container Kali | ✅ | ✅ |
| `sqlsus` | container Kali | ✅ | ✅ |
| `ssldump` | container Kali | ✅ | ✅ |
| `sslscan` | apk nativo | ✅ | ✅ |
| `sslyze` | container Kali | ✅ | ✅ |
| `ssrfmap` | git+venv | ✅ | ✅ |
| `sstimap` | container Kali | ✅ | ✅ |
| `subjack` | container Kali | ✅ | ✅ |
| `thc-ssl-dos` | container Kali | ✅ | ✅ |
| `tinja` | container Kali | ✅ | ✅ |
| `tlssled` | container Kali | ✅ | ✅ |
| `tnscmd10g` | container Kali | ✅ | ✅ |
| `uniscan` | container Kali | ✅ | ✅ |
| `uniscan-gui` | container Kali | ✅ | ✅ |
| `uro` | container Kali | ✅ | ✅ |
| `wafw00f` | pip/pipx | ✅ | ✅ |
| `wapiti` | container Kali | ✅ | ✅ |
| `watobo` | container Kali | ✅ | ✅ |
| `wcvs` | binario Go | ✅ | ✅ |
| `webanalyze` | binario Go | ✅ | ✅ |
| `webscarab` | container Kali | ✅ | ✅ |
| `webshells` | container Kali | ✅ | ✅ |
| `weevely` | container Kali | ✅ | ✅ |
| `wfuzz` | container Kali | ✅ | ✅ |
| `whatweb` | container Podman | ✅ | ✅ |
| `wpprobe` | container Kali | ✅ | ✅ |
| `wpscan` | container Podman | ✅ | ✅ |
| `x8` | binario Rust | ❌ | ❌ |
| `xsser` | container Kali | ✅ | ✅ |
| `zaproxy` | apk nativo | ✅ | ✅ |
| **Password** (38) | | | |
| `cewl` | container Kali | ✅ | ✅ |
| `chntpw` | container Kali | ✅ | ✅ |
| `cisco-auditing-tool` | container Kali | ✅ | ✅ |
| `cmospwd` | container Kali | ✅ | ✅ |
| `crunch` | container Kali | ✅ | ✅ |
| `donpapi` | pip/pipx | ✅ | ❌ |
| `fcrackzip` | container Kali | ✅ | ✅ |
| `freerdp3-x11` | container Kali | ✅ | ✅ |
| `gpp-decrypt` | container Kali | ✅ | ✅ |
| `hash-identifier` | container Kali | ✅ | ✅ |
| `hashcat` | apk nativo | ✅ | ✅ |
| `hashid` | container Kali | ✅ | ✅ |
| `hydra-gtk` | container Kali | ✅ | ✅ |
| `john` | apk nativo | ✅ | ✅ |
| `johnny` | container Kali | ✅ | ✅ |
| `kerbrute` | binario Go | ✅ | ✅ |
| `maskprocessor` | container Kali | ✅ | ✅ |
| `oclgausscrack` | container Kali | ✅ | ✅ |
| `ophcrack` | container Kali | ✅ | ✅ |
| `pack` | container Kali | ✅ | ✅ |
| `pack2` | container Kali | ✅ | ✅ |
| `passing-the-hash` | container Kali | ✅ | ✅ |
| `pdfcrack` | apk nativo | ✅ | ✅ |
| `pipal` | container Kali | ✅ | ✅ |
| `rainbowcrack` | container Kali | ✅ | ✅ |
| `rarcrack` | container Kali | ✅ | ✅ |
| `rcracki-mt` | container Kali | ✅ | ✅ |
| `rsmangler` | container Kali | ✅ | ✅ |
| `samdump2` | container Kali | ✅ | ✅ |
| `seclists` | container Kali | ✅ | ✅ |
| `sipcrack` | container Kali | ✅ | ✅ |
| `sqldict` | container Kali | ✅ | ✅ |
| `statsprocessor` | container Kali | ✅ | ✅ |
| `sucrack` | container Kali | ✅ | ✅ |
| `thc-pptp-bruter` | container Kali | ✅ | ✅ |
| `trevorspray` | pip/pipx | ✅ | ❌ |
| `truecrack` | container Kali | ✅ | ✅ |
| `wordlists` | container Kali | ✅ | ✅ |
| **Brute force** (5) | | | |
| `crowbar` | container Kali | ✅ | ✅ |
| `hydra` | apk nativo | ✅ | ✅ |
| `medusa` | apk nativo | ✅ | ✅ |
| `ncrack` | container Kali | ✅ | ✅ |
| `patator` | container Kali | ✅ | ✅ |
| **Wireless** (43) | | | |
| `aircrack-ng` | apk nativo | ✅ | ✅ |
| `airgeddon` | container Kali | ✅ | ✅ |
| `asleap` | container Kali | ✅ | ✅ |
| `blue-hydra` | container Kali | ✅ | ✅ |
| `bluelog` | container Kali | ✅ | ✅ |
| `blueranger` | container Kali | ✅ | ✅ |
| `bluesnarfer` | container Kali | ✅ | ✅ |
| `btscanner` | container Kali | ✅ | ✅ |
| `bully` | container Kali | ✅ | ✅ |
| `chirp` | container Kali | ✅ | ✅ |
| `cowpatty` | container Kali | ✅ | ✅ |
| `crackle` | container Kali | ✅ | ✅ |
| `eapmd5pass` | container Kali | ✅ | ✅ |
| `fern-wifi-cracker` | container Kali | ✅ | ✅ |
| `freeradius-wpe` | container Kali | ✅ | ✅ |
| `gnuradio` | container Kali | ✅ | ✅ |
| `gqrx-sdr` | container Kali | ✅ | ✅ |
| `gr-air-modes` | container Kali | ✅ | ✅ |
| `gr-osmosdr` | container Kali | ✅ | ✅ |
| `hackrf` | container Kali | ✅ | ✅ |
| `hostapd-wpe` | container Kali | ✅ | ✅ |
| `inspectrum` | container Kali | ✅ | ✅ |
| `iw` | container Kali | ✅ | ✅ |
| `kalibrate-rtl` | container Kali | ✅ | ✅ |
| `kismet` | apk nativo | ✅ | ✅ |
| `mdk3` | container Kali | ✅ | ✅ |
| `mdk4` | container Kali | ✅ | ✅ |
| `multimon-ng` | container Kali | ✅ | ✅ |
| `pixiewps` | apk nativo | ✅ | ✅ |
| `proxmark3` | container Kali | ✅ | ✅ |
| `reaver` | container Kali | ✅ | ✅ |
| `redfang` | container Kali | ✅ | ✅ |
| `rfcat` | container Kali | ✅ | ✅ |
| `rfdump` | container Kali | ✅ | ✅ |
| `rfkill` | container Kali | ✅ | ✅ |
| `sakis3g` | container Kali | ✅ | ✅ |
| `sparrow-wifi` | container Kali | ✅ | ✅ |
| `spooftooph` | container Kali | ✅ | ✅ |
| `ubertooth` | container Kali | ✅ | ✅ |
| `uhd-host` | container Kali | ✅ | ✅ |
| `wash` | container Kali | ✅ | ✅ |
| `wifiphisher` | container Kali | ✅ | ✅ |
| `wifite` | pip/pipx | ✅ | ✅ |
| **Sniffing/Spoofing** (34) | | | |
| `above` | container Kali | ✅ | ✅ |
| `arpspoof` | container Kali | ✅ | ✅ |
| `arpwatch` | container Kali | ✅ | ✅ |
| `bettercap` | apk nativo | ✅ | ✅ |
| `darkstat` | container Kali | ✅ | ✅ |
| `dnschef` | container Kali | ✅ | ✅ |
| `driftnet` | container Kali | ✅ | ✅ |
| `dsniff` | container Kali | ✅ | ✅ |
| `ettercap` | apk nativo | ✅ | ✅ |
| `ettercap-graphical` | container Kali | ✅ | ✅ |
| `ferret-sidejack` | container Kali | ✅ | ✅ |
| `fiked` | container Kali | ✅ | ✅ |
| `hamster-sidejack` | container Kali | ✅ | ✅ |
| `hexinject` | container Kali | ✅ | ✅ |
| `isr-evilgrade` | container Kali | ✅ | ✅ |
| `mitm6` | container Kali | ✅ | ✅ |
| `mitmproxy` | apk nativo | ✅ | ✅ |
| `msgsnarf` | container Kali | ✅ | ✅ |
| `netsniff-ng` | container Kali | ✅ | ✅ |
| `ngrep` | apk nativo | ✅ | ✅ |
| `rebind` | container Kali | ✅ | ✅ |
| `responder` | apk nativo | ✅ | ✅ |
| `sniffjoke` | container Kali | ✅ | ✅ |
| `sslsniff` | container Kali | ✅ | ✅ |
| `sslsplit` | container Kali | ✅ | ✅ |
| `tcpdump` | apk nativo | ✅ | ✅ |
| `tcpflow` | container Kali | ✅ | ✅ |
| `tcpreplay` | container Kali | ✅ | ✅ |
| `tshark` | apk nativo | ✅ | ✅ |
| `urlsnarf` | container Kali | ✅ | ✅ |
| `voiper` | container Kali | ✅ | ✅ |
| `webspy` | container Kali | ✅ | ✅ |
| `wifi-honey` | container Kali | ✅ | ✅ |
| `wireshark` | apk nativo | ✅ | ✅ |
| **Analisi vulnerabilita** (33) | | | |
| `afl++` | container Kali | ✅ | ✅ |
| `bed` | container Kali | ✅ | ✅ |
| `cisco-global-exploiter` | container Kali | ✅ | ✅ |
| `cisco-ocs` | container Kali | ✅ | ✅ |
| `cisco-torch` | container Kali | ✅ | ✅ |
| `copy-router-config` | container Kali | ✅ | ✅ |
| `cvemap` | binario Go | ✅ | ❌ |
| `dhcpig` | container Kali | ✅ | ✅ |
| `enumiax` | container Kali | ✅ | ✅ |
| `iaxflood` | container Kali | ✅ | ✅ |
| `inviteflood` | container Kali | ✅ | ✅ |
| `kube-hunter` | pip/pipx | ✅ | ✅ |
| `legion` | container Kali | ✅ | ✅ |
| `lynis` | apk nativo | ✅ | ✅ |
| `ohrwurm` | container Kali | ✅ | ✅ |
| `peass` | container Kali | ✅ | ✅ |
| `protos-sip` | container Kali | ✅ | ✅ |
| `prowler` | pip/pipx | ✅ | ✅ |
| `rtpbreak` | container Kali | ✅ | ✅ |
| `rtpflood` | container Kali | ✅ | ✅ |
| `rtpinsertsound` | container Kali | ✅ | ✅ |
| `rtpmixsound` | container Kali | ✅ | ✅ |
| `scoutsuite` | pip/pipx | ✅ | ✅ |
| `sctpscan` | container Kali | ✅ | ✅ |
| `sfuzz` | container Kali | ✅ | ✅ |
| `siparmyknife` | container Kali | ✅ | ✅ |
| `sipp` | container Kali | ✅ | ✅ |
| `sipsak` | container Kali | ✅ | ✅ |
| `spike` | container Kali | ✅ | ✅ |
| `t50` | container Kali | ✅ | ✅ |
| `unix-privesc-check` | container Kali | ✅ | ✅ |
| `voiphopper` | container Kali | ✅ | ✅ |
| `yersinia` | container Kali | ✅ | ✅ |
| **Exploitation** (25) | | | |
| `armitage` | container Kali | ✅ | ✅ |
| `beef-xss` | container Kali | ✅ | ✅ |
| `bloodhound` | container Kali | ✅ | ✅ |
| `bloodhound-python` | pip/pipx | ✅ | ✅ |
| `bloodyAD` | pip/pipx | ✅ | ❌ |
| `certipy` | pip/pipx | ✅ | ✅ |
| `coercer` | pip/pipx | ✅ | ❌ |
| `crackmapexec` | container Kali | ✅ | ✅ |
| `empire` | container Kali | ✅ | ✅ |
| `evil-winrm` | container Podman | ✅ | ✅ |
| `exploitdb` | container Kali | ✅ | ✅ |
| `honggfuzz` | container Kali | ✅ | ✅ |
| `impacket` | container Kali | ✅ | ✅ |
| `metasploit` | container Podman | ✅ | ✅ |
| `msfpc` | container Kali | ✅ | ✅ |
| `netexec` | container Podman | ✅ | ✅ |
| `nishang` | container Kali | ✅ | ✅ |
| `powersploit` | container Kali | ✅ | ✅ |
| `routersploit` | container Kali | ✅ | ✅ |
| `set` | container Kali | ✅ | ✅ |
| `shellnoob` | container Kali | ✅ | ✅ |
| `shellter` | container Kali | ✅ | ✅ |
| `termineter` | container Kali | ✅ | ✅ |
| `veil` | container Kali | ✅ | ✅ |
| `villain` | git+venv | ❌ | ❌ |
| **Pivoting/Tunnel** (18) | | | |
| `cymothoa` | container Kali | ✅ | ✅ |
| `dbd` | container Kali | ✅ | ✅ |
| `dns2tcp` | container Kali | ✅ | ✅ |
| `exe2hexbat` | container Kali | ✅ | ✅ |
| `iodine` | container Kali | ✅ | ✅ |
| `laudanum` | container Kali | ✅ | ✅ |
| `mimikatz` | container Kali | ✅ | ✅ |
| `miredo` | container Kali | ✅ | ✅ |
| `ncat` | apk nativo | ✅ | ✅ |
| `netcat` | apk nativo | ✅ | ✅ |
| `proxychains4` | container Kali | ✅ | ✅ |
| `ptunnel` | container Kali | ✅ | ✅ |
| `pwnat` | container Kali | ✅ | ✅ |
| `sbd` | container Kali | ✅ | ✅ |
| `socat` | apk nativo | ✅ | ✅ |
| `sslh` | container Kali | ✅ | ✅ |
| `udptunnel` | container Kali | ✅ | ✅ |
| `webacoo` | container Kali | ✅ | ✅ |
| **Reverse engineering** (18) | | | |
| `androwarn` | git+venv | ✅ | ❌ |
| `apktool` | container Kali | ✅ | ✅ |
| `binutils` | apk nativo | ✅ | ✅ |
| `clang` | container Kali | ✅ | ✅ |
| `dex2jar` | container Kali | ✅ | ✅ |
| `flare-floss` | pip/pipx | ✅ | ✅ |
| `gdb` | apk nativo | ✅ | ✅ |
| `ghidra` | container Kali | ✅ | ✅ |
| `jadx` | apk nativo | ✅ | ✅ |
| `jd-gui` | container Kali | ✅ | ✅ |
| `ltrace` | apk nativo | ✅ | ✅ |
| `mobsf` | container Podman | ✅ | ✅ |
| `pev` | apk nativo | ✅ | ✅ |
| `radare2` | apk nativo | ✅ | ✅ |
| `retdec` | container Kali | ✅ | ✅ |
| `rizin` | container Kali | ✅ | ✅ |
| `strace` | apk nativo | ✅ | ✅ |
| `upx` | container Kali | ✅ | ✅ |
| **Crypto/Stego** (9) | | | |
| `age` | apk nativo | ❌ | ❌ |
| `cryptcat` | container Kali | ✅ | ✅ |
| `cryptsetup` | apk nativo | ❌ | ❌ |
| `gnupg` | apk nativo | ❌ | ❌ |
| `gpa` | container Kali | ✅ | ✅ |
| `outguess` | container Kali | ✅ | ✅ |
| `seahorse` | container Kali | ✅ | ✅ |
| `stegcracker` | container Kali | ✅ | ✅ |
| `veracrypt` | container Kali | ✅ | ✅ |
| **Hardware/SDR** (5) | | | |
| `arduino` | container Kali | ✅ | ✅ |
| `gtkterm` | container Kali | ✅ | ✅ |
| `libnfc` | container Kali | ✅ | ✅ |
| `minicom` | container Kali | ✅ | ✅ |
| `simtrace` | container Kali | ✅ | ✅ |
| **Forensics** (88) | | | |
| `7zip` | container Kali | ✅ | ✅ |
| `aesfix` | container Kali | ✅ | ✅ |
| `aeskeyfind` | container Kali | ✅ | ✅ |
| `afflib-tools` | container Kali | ✅ | ✅ |
| `autopsy` | container Kali | ✅ | ✅ |
| `binwalk` | apk nativo | ✅ | ✅ |
| `binwalk3` | container Kali | ✅ | ✅ |
| `bulk-extractor` | apk nativo | ✅ | ✅ |
| `bytecode-viewer` | container Kali | ✅ | ✅ |
| `cabextract` | container Kali | ✅ | ✅ |
| `ccrypt` | container Kali | ✅ | ✅ |
| `chkrootkit` | apk nativo | ✅ | ✅ |
| `clamav` | apk nativo | ✅ | ✅ |
| `creddump7` | container Kali | ✅ | ✅ |
| `dc3dd` | container Kali | ✅ | ✅ |
| `dcfldd` | container Kali | ✅ | ✅ |
| `ddrescue` | apk nativo | ✅ | ✅ |
| `dumpzilla` | container Kali | ✅ | ✅ |
| `edb-debugger` | container Kali | ✅ | ✅ |
| `ewf-tools` | container Kali | ✅ | ✅ |
| `exifprobe` | container Kali | ✅ | ✅ |
| `exiftool` | apk nativo | ✅ | ✅ |
| `exiv2` | container Kali | ✅ | ✅ |
| `ext3grep` | container Kali | ✅ | ✅ |
| `ext4magic` | container Kali | ✅ | ✅ |
| `extundelete` | apk nativo | ✅ | ✅ |
| `foremost` | apk nativo | ✅ | ✅ |
| `forensics-colorize` | container Kali | ✅ | ✅ |
| `galleta` | container Kali | ✅ | ✅ |
| `ghex` | apk nativo | ✅ | ✅ |
| `gpart` | container Kali | ✅ | ✅ |
| `gparted` | container Kali | ✅ | ✅ |
| `grokevt` | container Kali | ✅ | ✅ |
| `guymager` | container Kali | ✅ | ✅ |
| `hashdeep` | container Kali | ✅ | ✅ |
| `hexedit` | apk nativo | ✅ | ✅ |
| `inetsim` | container Kali | ✅ | ✅ |
| `javasnoop` | container Kali | ✅ | ✅ |
| `lvm2` | container Kali | ✅ | ✅ |
| `mac-robber` | container Kali | ✅ | ✅ |
| `magicrescue` | container Kali | ✅ | ✅ |
| `mdbtools` | container Kali | ✅ | ✅ |
| `memdump` | container Kali | ✅ | ✅ |
| `metacam` | container Kali | ✅ | ✅ |
| `missidentify` | container Kali | ✅ | ✅ |
| `myrescue` | container Kali | ✅ | ✅ |
| `nasm` | container Kali | ✅ | ✅ |
| `nasty` | container Kali | ✅ | ✅ |
| `ollydbg` | container Kali | ✅ | ✅ |
| `parted` | container Kali | ✅ | ✅ |
| `pasco` | container Kali | ✅ | ✅ |
| `pdf-parser` | container Kali | ✅ | ✅ |
| `pdfid` | container Kali | ✅ | ✅ |
| `polenum` | container Kali | ✅ | ✅ |
| `pst-utils` | container Kali | ✅ | ✅ |
| `readpe` | container Kali | ✅ | ✅ |
| `recoverdm` | container Kali | ✅ | ✅ |
| `recoverjpeg` | container Kali | ✅ | ✅ |
| `reglookup` | container Kali | ✅ | ✅ |
| `regripper` | container Kali | ✅ | ✅ |
| `rephrase` | container Kali | ✅ | ✅ |
| `rifiuti` | container Kali | ✅ | ✅ |
| `rifiuti2` | container Kali | ✅ | ✅ |
| `rizin-cutter` | container Kali | ✅ | ✅ |
| `rkhunter` | apk nativo | ✅ | ✅ |
| `rsakeyfind` | container Kali | ✅ | ✅ |
| `safecopy` | container Kali | ✅ | ✅ |
| `scalpel` | container Kali | ✅ | ✅ |
| `scrounge-ntfs` | container Kali | ✅ | ✅ |
| `sleuthkit` | apk nativo | ✅ | ✅ |
| `sqlitebrowser` | container Kali | ✅ | ✅ |
| `ssdeep` | container Kali | ✅ | ✅ |
| `steghide` | apk nativo | ✅ | ✅ |
| `stegosuite` | container Kali | ✅ | ✅ |
| `stegseek` | container Podman | ✅ | ✅ |
| `stegsnow` | container Kali | ✅ | ✅ |
| `tcpick` | container Kali | ✅ | ✅ |
| `testdisk` | apk nativo | ✅ | ✅ |
| `undbx` | container Kali | ✅ | ✅ |
| `unhide` | container Kali | ✅ | ✅ |
| `unrar` | container Kali | ✅ | ✅ |
| `vinetto` | container Kali | ✅ | ✅ |
| `volatility3` | apk nativo | ✅ | ✅ |
| `wce` | container Kali | ✅ | ✅ |
| `winregfs` | container Kali | ✅ | ✅ |
| `xmount` | container Kali | ✅ | ✅ |
| `xplico` | container Kali | ✅ | ✅ |
| `yara` | apk nativo | ✅ | ✅ |
| **Reporting** (7) | | | |
| `cherrytree` | apk nativo | ✅ | ✅ |
| `dradis` | container Kali | ✅ | ✅ |
| `eyewitness` | container Kali | ✅ | ✅ |
| `faraday` | container Kali | ✅ | ✅ |
| `freemind` | container Kali | ✅ | ✅ |
| `maltego` | container Kali | ✅ | ✅ |
| `recordmydesktop` | container Kali | ✅ | ✅ |
| **Anonimato** (4) | | | |
| `macchanger` | apk nativo | ✅ | ✅ |
| `proxychains-ng` | apk nativo | ✅ | ✅ |
| `tor` | apk nativo | ✅ | ✅ |
| `torsocks` | apk nativo | ✅ | ✅ |
</details>

### Risorse di sistema (valori indicativi)

| Risorsa | Kali (default) | Parrot Security | **NexusSec** |
|---|---|---|---|
| Dimensione ISO | ~3.8–4 GB | ~2.0–2.2 GB | **~0.7 GB** (Bilanciata) |
| Tool preinstallati | 600+ | 600+ | **0** (on-demand) |
| RAM minima | 2 GB (8 consigliati) | 2 GB | **2 GB** |
| RAM a riposo (live) | ~1 GB | ~0.5 GB | **~0.3–0.4 GB** |
| RAM con profilo attivo | n/d (tutto già presente) | n/d | ~0.4–0.6 GB (fino a 1–3 GB con container) |
| Desktop | Xfce/GNOME/KDE | MATE/KDE | **Openbox + pannello GTK3** (leggerissimo) |
| Init | systemd | systemd | **OpenRC** (no daemon) |
| Base | Debian (glibc) | Debian (glibc) | **Alpine** (musl) |
| Isolamento tool | nessuno (root) | nessuno (root) | **sandbox di default** (bwrap/Podman) |

**Gestione RAM — zram (zstd).** La live gira in `tmpfs` (tutto in RAM). All'avvio
NexusSec attiva uno **swap compresso in RAM** (`zram`, algoritmo **zstd** con
fallback lz4/lzo, dimensione ~50% della RAM, `vm.swappiness=100`): il kernel
comprime in RAM le pagine "fredde" (~2-3×) invece di scrivere su disco o far
scattare l'OOM killer. Risultato: **più RAM effettiva** e sistema reattivo anche
sotto pressione (molti tool aperti, pull di container), senza toccare il disco.
Con RAM abbondante resta quasi inattivo. Configurato in `/etc/local.d/zram.start`
(best-effort: se il kernel non ha `zram` si esce senza conseguenze).

## Desktop

- **Openbox** + tema finestre *NexusSec-Core*; avvio via `~/.xinitrc` ->
  `openbox-session` (autologin utente `nexus` su tty1 -> `startx`).
- **Pannello inferiore GTK3 nativo** (`nxs-panel`, la barra Python riusata dal
  progetto TinyCore): menu start con i tool del profilo, lista finestre
  (`wmctrl`), orologio/calendario, spostabile alto/basso. La sotto-etichetta
  mostra il profilo attivo, l'accent segue il colore del profilo.
- **Autoprotezione** (applet "scudo", un solo slot sulla barra): interruttori
  **Firewall**, **Tor** (`nxs-tor`, SOCKS 9050), **Anonimo — tutto via Tor**
  (`nxs-anon`, routing trasparente + kill-switch), **MAC casuale a ogni avvio**
  (`nxs-macspoof`) e **Panico se rimuovi la chiavetta** (`nxs-panic`), piu' i
  pulsanti **Screenshot** (intero/area), **Blocco schermo** e **Panico: cancella e
  spegni** (con conferma); l'icona dello scudo riflette lo stato del firewall e,
  con priorità, quello della **Modalità Anonima** (quando è attiva lo mostra a
  colpo d'occhio). **Gli stessi interruttori sono anche nel Centro di Controllo →
  Sicurezza** (blocco "Privacy e anonimato"), così pannello e Centro di Controllo
  restano allineati.
- **Multilingua completo** (it / en / fr / es / de): tutta l'interfaccia e'
  tradotta — Centro di Controllo e viste, pannello (menu, tooltip di
  rete/batteria/Bluetooth, stati) e le app (Browser, Dischi, Casi forensi,
  selettore **Profilo operativo**). Il cambio lingua e' **al volo** dall'applet
  del pannello, dalla voce **Lingua** del menu o dal Centro di Controllo (CLI
  `nxs-lang`): pannello, servizio delle finestre e icone del desktop si
  riallineano subito. Layer i18n condiviso (`nxs_i18n`), italiano lingua sorgente
  con fallback lingua->inglese->italiano. I registri della catena di custodia dei
  **Casi forensi** restano in italiano di proposito (riproducibilita' probatoria).
- **Centro di Controllo** (`nxs-control-center`): info sistema, monitor, rete,
  **gestore pacchetti apk**, temi, sfondo, pannello, autostart, e tile
  **Profilo operativo**.
- **NexusSec Browser** (GTK3 + WebKit2, `webkit2gtk-4.1` preinstallato) con le
  funzioni di Firefox: anonimato via Tor (ricollegato da solo quando Tor e'
  pronto), **Traduci pagina** come Chrome (Google o LibreTranslate, via Tor in
  modalita' anonima), **download** con avanzamento, **lucchetto** con certificato
  e **permessi per sito**, **solo HTTPS**, **antitracciamento** (elenco curato
  in `nxs_browser/trackers.txt`), cronologia con suggerimenti, trova, stampa/PDF,
  salva pagina, sorgente, riapri scheda, silenzia scheda, riordino schede,
  sessione, scorciatoie di Firefox, Impostazioni. Moduli in `nxs_browser/`.
- **Prova senza ISO**: `build/prova-xephyr.sh` apre il desktop NexusSec in una
  finestra Xephyr da un container che legge `overlay/usr/local` dal progetto:
  si modifica, si riapre l'app, si vede subito (`--stop` per chiudere).
- **Desktop e file manager nostri** (`nxs-files`, Python/GTK3, portato da
  Vesper; dal 2026-12-12 al posto di PCManFM): icone in **posizione libera**
  (trascinandone una le altre non si spostano, ridisegno immediato) oppure
  **allineate** a scelta (tasto destro sul desktop → *Icone del desktop* →
  *Allinea automaticamente*, o `nxs-files --arrange on|off|toggle`); tasto
  destro sul vuoto = menu di Openbox; sfondo e icone seguono profilo e aspetto
  senza riavvii; multi-monitor. File manager con schede, elenco/icone,
  cestino, *Pulisci metadati (MAT2)* sul tasto destro dei file; apre le
  cartelle di tutti i programmi (`inode/directory`).
- **Aggiungi al desktop**: tasto destro su una voce del menu della barra
  (applicazioni, comandi NexusSec, strumenti del catalogo) → lanciatore sul
  desktop, senza doppioni.
- **Notifiche desktop** (`dunst`, a tema): feedback delle **installazioni
  on-demand** ("Installo *tool*… / pronto / fallita", anche durante i wizard) e
  avviso di **batteria scarica**.
- **Gestione energetica** (portatili, via `acpid`): chiusura coperchio → **blocca
  schermo** (con un **monitor esterno collegato** invece il desktop passa solo
  sul monitor esterno, senza blocco); tasto accensione → **spegnimento pulito**; avviso di **batteria
  scarica** (≤10% in scarica).
- **Filtro luce blu** (`nxs-nightlight`, tasto **Super+N** o menu): gamma calda via
  `xrandr`, stato persistente e riapplicato all'avvio. Su **hardware reale** attenua
  il blu; su alcune **GPU virtuali** (VM) il driver la ignora (nessun effetto, ma
  senza coprire lo schermo).
- **Gestore appunti** con cronologia (`nxs-clipboard`, tasto **Super+V** o menu):
  finestra con gli ultimi testi copiati, riseleziona per ricopiare (Python/GTK,
  nessuna dipendenza extra).
- **Editor delle scorciatoie** (Centro di Controllo → *Scorciatoie da tastiera*,
  backend `nxs-keys`): modifica il comando, **cambia il tasto** (cattura la
  combinazione), **aggiungi/rimuovi** scorciatoie; applicate al volo.
- **Dialogo di sessione grafico** (`nxs-session`, menu → *Esci / Spegni…*):
  Blocca / Esci / Riavvia / Spegni con conferma, brandizzato.
- **Login grafico (greeter)** — `nxs-greeter`: schermata di accesso in
  Python/GTK **in stile Linux Mint** (slick-greeter): barra sottile in alto con
  host, tastiera, rete, batteria, data/ora e menu Riavvia/Spegni; sfondo del
  **profilo attivo**; riquadro compatto a sinistra con nome utente, cambio utente
  / *Altro utente…*, password con mostra/nascondi e avviso Bloc Maiusc; colori del
  profilo. Compare all'**uscita dalla sessione** (anche sulla live: niente più
  console testuale; al rientro non si ripetono splash, benvenuto e selettore) e,
  sul sistema installato, **dopo la splash** con `nxs-harden greeter on`.
  Autentica contro `/etc/shadow` (Alpine non usa PAM) tramite l'helper setuid
  **`nxs-chkpwd`**, così funziona anche con `doas` protetto.
- **Finestra di benvenuto** (`nxs-welcome`, stile Mint) al primo accesso, sopra
  il selettore di profilo: primi passi, **licenze** (NexusSec AGPL; arsenale non
  incluso, scaricato dalle fonti degli autori alle loro licenze), uso
  responsabile, informazioni. Segue il cambio lingua; disattivabile, si richiama
  dal menu.
- **Rotazione dello schermo** (`nxs-screens rotate`, Centro di Controllo →
  Schermi → *Orientamento*): normale/sinistra/destra/capovolto, con rimappatura di
  touch e penna. Portata da Vesper.
- **Visualizzatore di immagini** (`nxs-viewer`, da Vesper): doppio clic su
  un'immagine; zoom, rotazione, scorrimento nella cartella, imposta come sfondo.
- **Menu del tasto destro** (Openbox) curato: icone, intestazione, font del
  tema e traduzione nella lingua attiva.
- **Terminale**: prompt immediato (riepilogo di sistema in ~0,06 s); cornici e
  nome utente del prompt (anche stile Kali/Parrot) nel **colore del profilo**.
- **Cambia sfondo** dal menu tasto-destro del desktop.

> Nota (live): le modifiche a scorciatoie/sfondo/impostazioni valgono per la
> sessione; persistono al riavvio solo con la **persistenza dati** (NXSDATA).

## Casi forensi

**Casi forensi** (`nxs-case [cartella del caso]`, menu Strumenti, Centro di
Controllo) fa quello che Autopsy aggiunge sopra The Sleuth Kit (caso, catena
di custodia, relazione) senza Java. Ogni operazione si scrive da sola nella
catena di custodia con orario UTC, strumento e impronta. Le schede seguono il
lavoro:

- **Primo intervento**: per un computer **acceso** e sospetto, prima di
  spegnerlo. «Prepara la chiavetta» copia gli script di raccolta (solo letture:
  `raccogli.cmd`/`raccogli.ps1` per Windows con PowerShell di serie,
  `raccogli.sh` per Linux) su una chiavetta montata in scrittura. Sul computer
  raccolgono processi ed eseguibili (impronta e firma), servizi, connessioni,
  cache DNS, utenti, attività pianificate e avvio automatico (anche WMI),
  registri eventi degli ultimi 14 giorni (accessi, utenti creati, servizi
  installati, registri cancellati, PowerShell, Defender, Sysmon se c'è) e
  storici dei browser, con il manifesto delle impronte SHA-256. In NexusSec
  «Importa la raccolta» la copia nel caso, riconfronta ogni file con il
  manifesto e segnala gli **elementi da guardare** con regole spiegate
  (programmi da cartelle temporanee, falsi processi di sistema, PowerShell
  codificato, porte da controllo remoto, utenti creati, registri cancellati,
  download di eseguibili...). **Indicatori** (IP, domini, URL, impronte;
  incollati o da file STIX/MISP/elenco, anche esportati da HORUS) confrontati
  con tutto; esportazione STIX per HORUS o il SOC; «Apri incidente nel
  Presidio» crea l'incidente NIS2 con i termini delle notifiche.
- **Acquisizione**: immagine E01 del disco protetto in scrittura, verifica,
  analisi (mmls, fls **partizione per partizione**, mactime). Lo sleuthkit di
  Alpine non legge le E01: per l'analisi l'immagine viene aperta in sola
  lettura con `ewfmount` (o, se non si può, copiata in raw quando c'è spazio).
- **Linea temporale**: una sola cronologia UTC con i file delle immagini, gli
  storici dei browser estratti dalle immagini (icat) e tutto il primo
  intervento. Filtri per periodo, tipo e parola; gli eventi **segnati** (stella)
  vanno nella relazione, e segnare resta nella catena di custodia. Esporta CSV.
- **Verbale** (note e catena di custodia) e **Relazione** HTML autonoma.

I testi dei reperti (catena di custodia, elementi da guardare, eventi)
restano in italiano di proposito: sono atti del caso.

### Caso certificabile («valigetta forense certificabile»)

Il **tipo di caso** si sceglie **all'apertura** («Nuovo caso», o «Nuova
pratica» forense, dove è proposto già attivo) e **non si cambia più**: una
catena di custodia vale solo se non ha buchi (ISO/IEC 27037 la fa partire
dall'identificazione del reperto).

- **Caso certificabile**: dal primo istante ogni passo entra in
  `catena-certificata.jsonl`, **concatenato** all'impronta del precedente e
  **firmato** Ed25519 con la chiave della postazione (la stessa degli attestati
  di cancellazione). Con Internet si aggiunge la **marca temporale RFC 3161**
  (FreeTSA di serie); senza rete le marche restano «in attesa» e si aggiungono
  dopo. Scheda **Certificazione**: verifica d'integrità (catena, firme, file,
  marche), **sigilli** con foto, **consegne** con ricevuta da firmare,
  allegati, **verbale di acquisizione** stampabile e **pacchetto per il
  perito**: uno zip verificabile da chiunque **senza NexusSec**
  (`COME-VERIFICARE.txt` con sha256sum e openssl, script autonomo
  `verifica-catena.py`; le immagini grandi restano fuori, con l'impronta).
- **Caso di lavoro**: registro e impronte come prima (triage, esercitazioni).
  Se diventa importante non si promuove: «Apri un caso certificabile
  collegato» lo porta in un nuovo caso come **attività preliminare
  documentata** (non certificata) e il reperto originale si riacquisisce da lì.

NexusSec aiuta a rispettare ISO/IEC 27037 e L. 48/2008; la validità come prova
la valuta sempre il giudice. Verbale e ricevute sono in italiano (atti del caso).

## Guide offline degli strumenti e manuale

Il pulsante **«?»** in alto a destra nelle finestre di **Presidio NIS2**,
**Casi forensi**, **Perimetro autorizzato** e **Relazione di pentest** apre la guida offline (5 lingue, quella attiva) alla sezione
della scheda in uso: passi numerati, cosa significano gli esiti, glossario
delle sigle e regole. Sono pagine statiche in
`/usr/local/share/nexussec/guide/<strumento>/<lingua>/`, generate da
`build/make-guide-strumenti.py` (testi in `build/guide/*.py`); HORUS ha la sua
guida da sempre. Il **manuale completo** del sito si legge anche senza rete:
menu → «Manuale di NexusSec» (`nxs-manuale`); la copia si aggiorna con
`build/copia-manuale-offline.sh` dopo ogni modifica del manuale.

### Percorsi di lavoro

Sei lavori tipici dall'inizio alla fine, a passi numerati, con il profilo da
scegliere, le finestre e gli strumenti da usare e il documento da consegnare:
**1. pentest di rete**, **2. pentest di un'applicazione web**, **3. incidente su
un PC Windows**, **4. analisi forense di un disco**, **5. indagine OSINT con
HORUS**, **6. Presidio NIS2 di un ente**. Si aprono dal menu → «Percorsi di
lavoro» o con `nxs-percorsi [rete|web|incidente|disco|osint|nis2]` (lingua
attiva), sono un capitolo del manuale e si leggono anche online sul sito
(`percorsi/<lingua>/`). Testi in `build/guide/percorsi.py`.

## Presidio NIS2 (conformità)

**Presidio NIS2** (`nxs-presidio`, menu Strumenti, barra, Centro di Controllo →
Strumenti) aiuta un ente pubblico o un'azienda a stare dentro la direttiva NIS2
(D.Lgs. 138/2024). Non sostituisce un consulente né gli obblighi verso ACN, e
**non modifica nulla** sui computer dell'ente: solo letture. Dati in
`~/NexusSec-loot/presidio/<ente>/` (più enti, «Cambia ente»). I controlli
partono solo dopo aver confermato, nei dati dell'ente, di essere **autorizzati**;
ogni giro finisce nel registro degli incarichi.

- **Controlli di base**: inventario della rete locale (Python puro, nessun
  accesso tentato, nessuna password provata: connessioni alle porte, benvenuto
  SSH, intestazioni e titolo delle pagine, scadenza dei certificati). Segnala
  Telnet/FTP, desktop remoto e VNC, database aperti a tutta la rete, pannelli
  di gestione solo HTTP, certificati scaduti o in scadenza, OpenSSH e server
  web vecchi, apparati di famiglie con vulnerabilità sfruttate (CISA KEV).
  Più un'**autovalutazione** di 17 domande (backup, MFA, aggiornamenti, piano
  di risposta...). Ogni esito ha il codice della sottocategoria del Framework
  nazionale richiamata dalle specifiche di base ACN (determinazione
  n. 379907/2025) e «come rimediare». Inventario esportabile in CSV.
- **Perimetro**: ciò che l'ente espone su Internet, da fonti pubbliche senza
  chiave: SPF e DMARC, certificati, sottodomini dai certificati pubblici
  (crt.sh), porte esposte e vulnerabilità degli indirizzi pubblici (Shodan
  InternetDB + CISA KEV), domini simili registrati (possibile phishing). Dal
  secondo giro le differenze sono segnate come **nuove**; con «Controllo
  automatico» un giro al giorno all'avvio e un avviso sul desktop.
- **Notifiche**: per ogni incidente i termini dell'art. 25 (preallarme a CSIRT
  Italia entro 24 ore, notifica entro 72 ore, relazione finale entro un mese
  dalla notifica) e del GDPR (Garante entro 72 ore), i criteri di incidente
  significativo IS-1…IS-4, la valutazione GDPR e le **bozze** dei documenti
  (in italiano, da controllare e inviare a mano: il Presidio non invia nulla).
  **Registro delle violazioni** (GDPR art. 33.5) a righe concatenate.
- **Rapporto**: HTML autonomo per la direzione e l'audit (sintesi, piano di
  rimedio con scadenze proposte, autovalutazione, inventario, perimetro,
  storico, incidenti, stato del registro).
- Da terminale: `nxs-presidio --perimetro`, `nxs-presidio --rapporto`.

## Pratiche (clienti e commesse)

**Pratiche** (menu, Centro di Controllo, indicatore nella barra, `nxs-pratiche`)
è l'archivio di tutti i lavori. Il **cliente** si inserisce una volta sola; a
ogni cliente si possono aprire più pratiche, di tipologie diverse (Pentest, Red
Team, Blue Team / incidente, Forense, Verifica NIS2), nella stessa data o in
date diverse. Nella **Nuova pratica** le tipologie si scelgono con pulsanti a
scelta multipla: nasce una pratica per tipologia, con cliente, oggetto, date e
riferimento già copiati e il perimetro chiesto una volta sola. Le pratiche nate
insieme restano collegate («stesso incarico»), ma ognuna si gestisce da sola.

Una pratica alla volta è **aperta** (la barra mostra numero e cliente). Mentre è
aperta:

- gli strumenti (menu, `nxs-tool`, container, Kali, procedure guidate) salvano
  nella **sua** cartella dei risultati e vale il **suo** perimetro;
- ogni **terminale nuovo** parte nella cartella della pratica e il prompt ne
  mostra il numero; gli strumenti di rete digitati a mano passano dalla guardia
  e finiscono nel **registro della pratica** (comando, esito, file prodotti);
- la relazione legge solo i risultati della pratica.

**Sospendi** la stacca (i comandi tornano liberi) e la si riprende quando si
vuole con «Apri la pratica». **Chiudi la pratica** calcola le impronte SHA-256
di tutti i file (`impronte.sha256`) e la rende di sola lettura; «Esporta
pacchetto» crea un `.tar.gz` con la sua impronta. Senza pratica aperta tutto
funziona come prima (esercitazione libera in `~/NexusSec-loot`).

La scheda della pratica ha Riepilogo (fasi numerate, dati, allegati come la
lettera d'incarico firmata), Cliente, Perimetro, Registro, Risultati e
Relazione; per la Forense il **caso** (catena di custodia, reperti, linea
temporale) nasce dentro la pratica. Dati in `~/NexusSec-loot/pratiche/`
(cartelle 700, file 600: sono dati dei clienti, meglio con la persistenza
cifrata). Da terminale: `nxs-pratiche stato|apri NUMERO|sospendi|elenco`.

## Perimetro autorizzato

Con una pratica aperta vale il perimetro **della pratica** (si modifica dalla
sua scheda); senza, quello dell'esercitazione libera.

**Pratiche → scheda → Perimetro** (anche `nxs-perimetro`): si scrivono l'incarico (committente, chi autorizza,
riferimento, periodo, orario) e i bersagli (reti, domini con i sottodomini,
esclusioni). Poi si sceglie, **separatamente per gli strumenti e per l'IA**:

- **Nessun limite**: tutto come prima, il registro continua a scrivere ogni lancio.
- **Solo nel perimetro autorizzato**: prima del lancio il comando viene letto
  (IP, reti, intervalli, domini, URL, `utente@host`, elenchi `-iL`/`-l`); un
  bersaglio fuori, escluso o fuori periodo/orario **blocca** il lancio e il
  motivo finisce nel registro. Vale per menu, `nxs-tool`, arsenale Kali,
  strumenti di rete del catalogo digitati in terminale (una «guardia» in testa
  al PATH, attiva col limite acceso o con una pratica aperta). I comandi
  proposti dall'IA seguono la modalità scelta nell'Assistente IA (spenta / con
  perimetro / libera).

Nota onesta: un programma lanciato col percorso completo non passa dal
controllo. Il perimetro protegge da errori di bersaglio, non è una gabbia.

## Relazione di pentest

**Pratiche → scheda → Relazione** (`nxs-relazione`) legge i
risultati della pratica aperta (senza pratica: `~/NexusSec-loot`) (nmap/masscan `-oX` anche con lo script
vulners, nuclei `-jsonl`, naabu e httpx `-json`, nikto xml/json, sslscan
`--xml`, wpscan json, hydra `-o`), li unisce in **reperti** (lo stesso problema
visto da due strumenti diventa uno) e li ordina per gravità (CVSS). Si
rivedono i reperti (confermato / falso positivo / da verificare, con nota) e si
genera una relazione HTML in 5 lingue, da stampare in PDF:

- copertina con incarico e impronta del perimetro, sintesi per gravità;
- **piano di rimedio** con scadenze proposte (7/30/90/180 giorni);
- reperti con prova, rimedio, riferimenti e **fonti con impronta SHA-256**;
- inventario di host e servizi, credenziali deboli **mascherate**;
- attività dal registro degli incarichi (con verifica della catena).

Ogni relazione generata entra nel registro con la sua impronta. Da terminale:
`nxs-relazione reperti`, `nxs-relazione genera --lingua en -o FILE`.

**Mappa dell'incarico** (pulsante nella finestra della relazione e nella scheda
della pratica, o `nxs-relazione mappa`): gli stessi dati disegnati come grafo,
con l'incarico al centro e poi host, servizi, reperti e credenziali (mascherate).
Colore dell'host = reperto più grave; host fuori dal perimetro col bordo rosso
tratteggiato; clic per i dettagli, doppio clic su un host per i suoi reperti,
filtri per gravità, zoom e trascinamento. È una pagina HTML che funziona senza
rete, salvata nella cartella della relazione e annotata nel registro con
l'impronta. I falsi positivi della revisione non compaiono.

## Purple team

**Centro di Controllo → Purple team** (`nxs-purple`, anche dal menu delle fasi
dei profili **Red Team** e **Blue Team**) mette attacco e difesa nello stesso
esercizio: provi una tecnica e verifichi subito se le difese l'hanno vista.
Sempre dentro una pratica e il suo perimetro. Quattro fasi:

1. **Scegli** fra 12 tecniche ATT&CK comuni (scansione porte, forza bruta,
   Kerberoasting, PowerShell codificato, SMB remoto, esfiltrazione DNS…): per
   ognuna il comando d'attacco (strumenti del profilo Red) e le regole che
   dovrebbero vederla (Suricata per la rete, Sigma per i registri). I bersagli
   (rete, host, dominio, utenti/password di prova) si impostano una volta.
2. **Attacca**: le prove partono solo verso il perimetro, una alla volta o
   tutte di fila con una pausa; nulla di distruttivo; ogni lancio nel registro.
3. **Verifica** il rilevamento in tre modi: Suricata locale in ascolto (con il
   tempo di rilevamento), i registri eventi del bersaglio passati a Hayabusa,
   o a mano dal SOC del cliente.
4. **Esito**: copertura dei rilevamenti (rilevate/parziali/non rilevate, tempo
   medio), **regole mancanti** da consegnare al SOC (`Esporta le regole`) e un
   capitolo «Copertura dei rilevamenti» che entra nella relazione di pentest.

Le regole citate vengono dai pacchetti liberi (SigmaHQ, Emerging Threats Open)
e sono copiate nella pratica, così l'esito resta verificabile. Il collegamento
automatico a CyberSec Control Room è previsto come passo successivo.

## Registro degli incarichi

Ogni strumento lanciato da NexusSec (menu, terminale, ricognizioni di HORUS,
pacchetti Kali) lascia una traccia in `~/NexusSec-loot/registro/registro-incarichi.jsonl`:
orario **UTC** e locale, strumento, comando, esito, durata, profilo, modalità di
rete (normale o anonima via Tor) e **impronte SHA-256 dei file prodotti** in
`NexusSec-loot`. Le righe sono **concatenate** (ognuna contiene l'impronta della
precedente): una riga modificata o tolta viene segnalata dalla verifica, e la
verifica dei file dice se un risultato è stato alterato dopo il lancio. Con la
persistenza il registro sopravvive ai riavvii e, allo spegnimento, vi vengono
copiati anche i log NexusSec (che altrimenti stanno in RAM).

- **Centro di Controllo → Registro e log**: elenco filtrabile dei lanci, verifica
  d'integrità, esportazione HTML da allegare alla relazione, salvataggio dei log,
  e una scheda per ogni log NexusSec presente.
- Da terminale: `nxs-registro` (elenco), `nxs-registro verifica`,
  `nxs-registro verifica-file`, `nxs-registro esporta rapporto.html`,
  `nxs-registro salva-log`.
- Per la parte forense resta la **catena di custodia** di ogni caso in `nxs-case`.

Nota onesta: la catena rende evidenti le modifiche fatte "a mano"; chi ha pieno
accesso alla chiavetta potrebbe riscriverla per intero. Per una prova forte,
esporta il rapporto e conservane l'impronta fuori dalla chiavetta.

## Sicurezza, anonimato e anti-forensics

Tutto è **opt-in** e reversibile: la live resta comoda, ma con un clic diventa
riservata. Ogni funzione ha un comando `nxs-*` (usabile anche da terminale/menu)
e un interruttore nell'applet **Autoprotezione** del pannello.

- **Tor come proxy SOCKS** — `nxs-tor` (porta `127.0.0.1:9050`). Passano da Tor le
  app *proxy-aware* (HORUS, browser stealth, `torsocks`/`proxychains`). Il `torrc`
  è ottimizzato per la reattività (timeout di stream/circuito più svelti,
  `MaxCircuitDirtiness`, keep-alive) **senza** pinning di nodi/paesi, che
  peggiorerebbe l'anonimato.
- **Modalità Anonima globale** — `nxs-anon on|off` (switch "Anonimo — tutto via
  Tor"). Instrada **tutto** il traffico TCP e le richieste DNS del sistema dentro
  Tor in modo **trasparente** (TransPort 9040 + DNSPort 5353, Tor come utente
  `tor`) e attiva un **kill-switch** nftables: ciò che non passa da Tor viene
  **bloccato** (niente leak se Tor cade); UDP e IPv6 disattivati. Fail-safe: il
  kill-switch si applica **solo** dopo che Tor è confermato attivo; `nft -f` è
  atomico. Stile AnonSurf/Tails.
- **Bridge Tor integrati** (per le reti che bloccano Tor) — Centro di Controllo →
  Privacy → *Bridge*, pulsanti **obfs4 / snowflake / meek**, oppure
  `nxs-anon bridges builtin obfs4|snowflake|meek`. Sono i bridge **ufficiali di
  Tor Browser** e il trasporto **lyrebird** (pacchetto Alpine originale, firmato)
  è **dentro la distro**: funzionano **senza scaricare nulla**, anche dove Tor è
  bloccato fin dal primo collegamento. Si possono incollare anche bridge propri
  da bridges.torproject.org (obfs4, webtunnel, snowflake). Valgono sia per la
  modalità anonima sia per il Tor di browser e HORUS (`nxs-tor`).
- **Rimozione metadati (MAT2)** — `nxs-metadata show|clean|gui`: ripulisce EXIF e
  metadati da immagini/PDF/documenti creando copie `*.cleaned` (gli originali non
  si toccano). Anche come azione **tasto destro** nel file manager e voce di menu.
- **Panico / spegnimento d'emergenza** — `nxs-panic wipe`: **sospende le mappature
  LUKS** (la chiave di cifratura esce dalla RAM del kernel → la persistenza cifrata
  torna illeggibile all'istante), chiude le app che tengono segreti in memoria,
  svuota le cache e **spegne forzatamente**. Tasto rapido **Super+Alt+Canc**, voce
  di menu e pulsante nel pannello (con conferma). In più, `nxs-panic arm` sorveglia
  la **chiavetta di boot**: se la estrai, il PC si spegne mettendo al sicuro i dati
  (solo su supporti rimovibili, mai su disco fisso). Contro gli attacchi cold-boot
  il kernel parte con `page_poison=1` (sovrascrive le pagine di RAM liberate).
- **MAC spoofing** — `nxs-macspoof now|on|off`: assegna a ogni scheda un MAC
  casuale *locally-administered* (via `ip link`, niente `macchanger`). Con lo switch
  "MAC casuale a ogni avvio" l'hardware non è tracciabile fra reti diverse.
- **Firewall** — `nxs-firewall` (nftables): inbound *default-deny*, outbound libero,
  attivo al boot; per mettersi in ascolto: `nxs-firewall allow`/`off`.
- **Hardening del sistema installato** — `nxs-harden`: password, disattiva
  autologin e `doas` senza password, blocca i cambi VT, e abilita il **login
  grafico** (`greeter on|off`).
- **Forensics** — i dischi sono **visibili ma mai montati/scritti in automatico**
  (montaggio in sola lettura di default; write-blocking): niente alterazione delle
  prove.

## HORUS — Occhio OSINT globale

**HORUS** (`nxs-horus`) è la plancia OSINT/GEOINT di NexusSec: una **mappa
mondiale** con i feed pubblici in tempo reale e un **pannello di ricognizione**
che pilota gli strumenti già installati nel profilo.

### Da dove nasce il nome

Il progetto prende spunto da **OSIRIS**, la nota dashboard OSINT commerciale. Nel
mito egizio **Horus è il figlio di Osiris** (e di Iside): colui che raccoglie
l'eredità del padre, lo veglia e lo protegge. HORUS è, allo stesso modo, il
**discendente di quell'idea** — ma ripensato per NexusSec: **locale, privato,
senza SaaS né token**. Il simbolo è l'**Occhio di Horus** (il *Wedjat*),
nell'antico Egitto l'occhio che *tutto vede*, emblema di protezione e visione:
esattamente il ruolo di una plancia che osserva il mondo intero. Da qui il logo
— l'occhio di Horus stilizzato in cyan neon con, al posto della pupilla, un
**piccolo globo** con i meridiani: *l'occhio che vede il globo*.

### Perché è meglio di una dashboard in cloud

- Gira **in locale**: gli scan partono dal **tuo** IP (o da **Tor**, se attivo),
  non dai server di terzi che vedrebbero cosa cerchi.
- Le sorgenti sono **pubbliche e per lo più keyless**; le chiavi facoltative
  (gratuite o a pagamento) si gestiscono tutte nel **Centro di Controllo →
  Canali dati di HORUS** e restano **solo sul tuo computer** (`~/.config/nxs`),
  non entrano nella distro e non si condividono.
- **Nessun limite regionale**: i feed coprono **tutto il globo**.

### Da dove comincio (per principianti)

Alla prima apertura HORUS chiede **«Da dove comincio?»** e propone quattro
strade: *un sito o un indirizzo IP*, *una persona, un gruppo o un'azienda*,
*un luogo o una zona*, *lavorare in squadra*. Ognuna apre la scheda giusta.
In cima a ogni scheda ci sono i **passi numerati** (il passo da fare è
acceso, quelli fatti diventano verdi, un clic porta al punto giusto); le
opzioni per esperti restano, chiuse sotto *Opzioni avanzate*.

Il pulsante **?** in alto apre la **guida per principianti** (in italiano,
inglese, francese, spagnolo e tedesco, nella lingua di HORUS): percorsi passo
passo, il modo di lavorare *Trova → Verifica → Fascicolo → Rapporto →
Condividi*, glossario delle sigle con esempi (OSINT, IOC, ASN, TLP, STIX,
codice dell'Ammiragliato…), prove, rapporto, squadra, fonti e chiavi, regole e
privacy.

### Feed globali (mondiali, tutti attivabili)

| Feed | Sorgente | Cosa mostra |
|---|---|---|
| Terremoti (24h) | USGS | sismi mondiali delle ultime 24 ore |
| Voli in tempo reale | OpenSky | aerei ADS-B (campione mondiale) |
| Vulcani attivi | Smithsonian GVP | vulcani con eruzione recente (incl. Etna) |
| Incendi mondiali | NASA EONET | incendi attivi (eventi aperti) |
| Cavi sottomarini | TeleGeography | dorsali dati oceaniche |
| Stazione ISS | wheretheiss.at | posizione attuale della ISS |
| **Satelliti** | CelesTrak (TLE) | orbite calcolate **live nel browser** (stazioni, GPS, Galileo, GLONASS, BeiDou, meteo, GOES, scienza, geostazionari) — ~840 oggetti curati. **Starlink** è un layer **separato opt-in** (~10 000 oggetti, spunta dedicata) |
| **Telecamere del traffico** | reti pubbliche ufficiali (DOT) | webcam stradali **keyless**, migliaia di feed mondiali: TfL Londra (con clip video), Caltrans California (tutti i 12 distretti), DGT Spagna, Open Data Hub Alto Adige/Trentino/Alpi + A22 Autobrennero (Italia), Vegagerðin Islanda, Digitraffic Finlandia, TD Hong Kong, NZTA Nuova Zelanda, LTA Singapore, DriveBC Columbia Britannica e Québec 511 (Canada) (~12 000 telecamere) |
| **Infrastrutture militari** | Wikidata (QLever/WDQS) | basi, aeroporti e installazioni militari **mondiali** |
| **Ospedali** | Wikidata (QLever/WDQS) | strutture sanitarie **mondiali** |
| **Punti strategici** | Wikidata (QLever/WDQS) | infrastrutture critiche (energia, trasporti, comunicazioni) **mondiali** |
| **Navi (AIS)** | aisstream.io | traffico marittimo mondiale **in streaming continuo** (con chiave gratuita); senza chiave, Digitraffic (Nord Europa) |
| **Allerte disastri** | GDACS (UE JRC / ONU) | terremoti, cicloni, alluvioni, siccità, eruzioni, incendi degli ultimi 30 giorni, colorati per gravità |
| **Tempeste e altri eventi** | NASA EONET | tempeste/cicloni, alluvioni, frane, polveri, ghiacci, temperature estreme |
| **Allerte meteo USA** | NOAA NWS | allerte gravi ed estreme con l'area interessata (poligoni) |
| **Aurora** | NOAA SWPC (OVATION) | probabilità di aurora in questo momento + indice Kp |
| **Radioattività** | Safecast (CC0) | sensori in tempo reale, dose stimata in µSv/h (nessun dato personale dei volontari) |
| **Blackout Internet** | IODA (Georgia Tech) | interruzioni e censure di Internet per Paese, ultime 24 ore |
| **Attacchi ransomware** | ransomware.live | vittime rivendicate di recente (posizione = Paese; uso personale libero) |
| **Rete Tor per Paese** | Tor Metrics / Onionoo (CC0) | relay attivi, di uscita e di guardia, banda |
| **Lanci spaziali** | TheSpaceDevs Launch Library 2 | prossimi lanci mondiali con rampa, razzo e missione |
| **Bolidi e meteore** | NASA JPL CNEOS | meteore esplose in atmosfera, con energia d'impatto |
| **Aeroporti** | OurAirports (pubblico dominio) | aeroporti grandi e medi con voli di linea |
| **Meteo** | Open-Meteo | temperatura, vento con direzione, raffiche, pioggia e cielo su una griglia mondiale, ogni ora |
| **Radar pioggia** | RainViewer | precipitazioni in corso, aggiornate ogni 10 minuti |
| **Qualità dell'aria** | Open-Meteo Air Quality (CAMS) | indice europeo e USA, PM2.5, PM10, ozono, NO2 |
| **Scontri dalle notizie** | GDELT 2.0 Events | aggressioni, combattimenti e violenza di massa dell'ultima ora, geolocalizzati dalle notizie del mondo (non verificati) |
| **Conflitti verificati** | ACLED (accesso gratuito) | battaglie, esplosioni, violenza su civili e proteste degli ultimi 30 giorni, verificati da ricercatori |
| **Zone contese** | Natural Earth (pubblico dominio) | territori contesi e separatisti |
| **Linea del fronte** | DeepStateMap.Live | Ucraina: territorio occupato, zona grigia, liberato di recente, direzioni d'attacco (fonte ucraina, dichiarata nel fumetto; esclusi posizioni delle unità e «territori» politici) |
| **Avvisi di viaggio** | governi di USA, Canada, Germania + Farnesina (Viaggiare Sicuri) al clic | Paesi colorati dal livello più severo (scala comune 1-5); confini Natural Earth scaricati una volta e semplificati |
| **Zone di guerra e crisi** | calcolato da HORUS | guerra / crisi grave / tensione con regole fisse spiegate nel fumetto (avvisi, notizie di scontri delle ultime 24 ore, ACLED, zone contese, fronte); non ufficiale |
| **Porti** | Wikidata (CC0) | porti marittimi e fluviali del mondo |
| **Telecamere del Québec** | Québec 511 | telecamere stradali pubbliche (collegamento alla fonte) |
| **AIS satellitare** | Datalastic (a pagamento, facoltativo) | navi anche in mare aperto, aggiunte al livello Navi |

Tutte le fonti sono **gratuite e senza chiave**; licenze verificate una per una
(scartate PeeringDB, gpsjam e le fonti che ora richiedono registrazione, come
Ontario 511 e le altre reti 511 nordamericane).

**Chiavi facoltative** (Impostazioni → «🔑 Chiavi facoltative», con guida passo
passo e pulsante **Verifica**): **NASA FIRMS** (incendi rilevati dai satelliti
VIIRS quasi in tempo reale; senza chiave resta NASA EONET) e **YouTube** (video
pubblicati vicino a un luogo; 100 ricerche al giorno con contatore). Le chiavi
stanno in `~/.config/nxs/<nome>.key` (permessi 0600) e **non vengono mai
inviate alla pagina**: le usa solo il server locale di HORUS. Cliccando un layer
con 🔑 senza chiave si apre direttamente la guida.
Il pulsante **«Vulnerabilità sfruttate (CISA KEV)»** (scheda Feed) apre, nella
stessa finestra flottante delle news, le ultime aggiunte al catalogo **CISA KEV**: vulnerabilità con **prove di sfruttamento in
attacchi reali** (non «in uso in questo istante»), con la data di inserimento e
il segno **RANSOMWARE** se usate in campagne note. Un clic apre la **scheda CVE
dentro HORUS** (CVSS, debolezza CWE, riferimenti da NVD, traducibile).

**Bollettini CERT** (dal 2026-12-12). Il pulsante **«Bollettini CERT»** (scheda
Feed, e scheda Minacce) apre in una **finestra a parte** gli avvisi pubblicati
dai CERT nazionali: **CERT-AgID** (Italia), **CERT-EU**, **CERT-FR**,
**CERT-Bund**, **NCSC** (Regno Unito), **INCIBE-CERT** (Spagna), **CCCS**
(Canada), **JPCERT/CC** (Giappone), dai loro feed ufficiali e senza chiave.
Filtri per Paese, gravità (dichiarata dalla fonte o stimata dalle sue parole) e
periodo, più ricerca per prodotto o CVE. Ogni bollettino si apre col testo
traducibile, le CVE citate con il segno **«sfruttata in attacchi reali»** (CISA
KEV) e la probabilità di sfruttamento **EPSS** (FIRST), e un pulsante che porta
CVE, IP e domini citati nello **Scambio CTI** (mappa, grafo, sorveglianze,
fascicolo, MISP). Sulla mappa la visualizzazione è **a scelta**: il livello
**«Bollettini CERT»** (viste Cyber e Minacce, quindi anche sulle pareti della
sala) è spento di serie e, se lo accendi, mostra **un anello per Paese** (colore
= gravità più alta, grandezza = bollettini degli ultimi 7 giorni); dal fumetto si
apre l'elenco già filtrato su quel Paese. Dal 2026-12-14 ci sono anche
**CSIRT Italia** (feed ufficiale del portale ACN) e **ACSC** (Australia, avvisi e
advisory); gli avvisi CISA e CCN-CERT compaiono ancora come **«da verificare»**: oggi rifiutano le richieste
automatiche e HORUS non aggira le protezioni dei siti. Aggiornamento ogni 30
minuti; se una fonte non risponde resta la sua ultima copia buona.

**Analisi di un'email o di un file sospetto** (dal 2026-12-14). Nella scheda
**Minacce** due pulsanti aprono una **finestra a parte** a passi numerati
(carica, analisi, esito, fascicolo). Tutto in **sola lettura**: il file non si
apre e non si esegue, i link non si visitano. **Email** (.eml o sorgente
incollato): mittente mostrato e reale, «rispondi a», **SPF/DKIM/DMARC**, percorso
dei server, link con testo diverso dalla destinazione, accorciati, con IP, con
caratteri internazionali o che **imitano** il dominio del mittente, toni di
urgenza, allegati analizzati come file; punteggio e frase chiara. **File**:
impronte, **tipo reale** dai primi byte (estensione ingannevole, doppia
estensione), **macro VBA lette** dai documenti Office (vecchio e nuovo formato),
modelli remoti, PDF con JavaScript/azioni, collegamenti LNK che lanciano comandi,
**PowerShell codificato decodificato**, contenuto degli archivi, indicatori
estratti, regole NexusSec e **YARA signature-base** se preparate con
`yara --firme`. **Controlli online facoltativi** (escono solo nomi di dominio, IP
e impronte): età dei domini (RDAP), posizione dei server del percorso, impronta su
**VirusTotal** se c'è la chiave. «Nel fascicolo» conserva una **copia del
campione in sola lettura** (`horus-analisi/<sha256>.campione`) nella pratica
aperta e la annota nel registro; poi grafo, mappa e Scambio CTI. Guida «?» in
5 lingue.

**Reti Wi-Fi e celle telefoniche** (dal 2026-12-12). Nella scheda **GEOINT** il
pulsante **«Reti Wi-Fi e celle telefoniche»** apre una finestra a parte in
quattro passi (Fonte, Cerca, Mappa, Fascicolo). Le reti arrivano da:
**profili Wi-Fi salvati in un disco o un'immagine** montati in sola lettura
(Windows, Linux NetworkManager e wpa_supplicant, Android, macOS; le password
salvate non vengono mai lette, si dice solo se ci sono), dalle **tue scansioni**
(`WARDRIVE.csv` del gadget NexusSec ESP32, CSV di WiGLE o Kismet, database
`.kismet`) e, se lo scegli, da **WiGLE** con la tua chiave gratuita. Le **celle**
vengono da **OpenCelliD** (CC BY-SA 4.0, chiave gratuita): si scarica un Paese
alla volta dopo aver visto la dimensione, poi funziona senza rete; si può cercare
una cella con MCC, MNC, LAC e ID. Ogni ricerca chiede un **motivo**, che finisce
nel registro degli incarichi; i file letti diventano prove con impronta. Dalla
scheda di una rete: sulla mappa (con le celle vicine), nel fascicolo, nel grafo,
**sorveglianza** nella sala operativa (avviso quando la rete compare in una nuova
fonte o posizione). I livelli **«Reti Wi-Fi»** e **«Celle telefoniche»** (gruppo
Reti radio) mostrano la zona visibile e sono spenti di serie. Archivio in
`~/.config/nxs/horus-reti.sqlite` e `horus-celle.sqlite`. Non si usano il
servizio di localizzazione di Apple (vietato dai termini) né i dati di
CellMapper.

### Viste e multi-schermo (sala operativa)

HORUS può specializzare ogni finestra su un tema, da mettere su monitor diversi:
**Completa**, **Cyber**, **Disastri e clima**, **Spazio e trasporti**,
**Geopolitica**, **Minacce**. Ogni vista mostra solo i suoi layer (accesi alla prima apertura)
e ricorda le scelte separatamente.

- Selettore **Vista** in cima alla barra; **⧉ nuova finestra** apre la vista
  scelta in un'altra finestra; da terminale `nxs-horus --vista cyber`
  (o `disastri`, `trasporti`, `geopolitica`); voci nel sottomenu HORUS del menu
  e nelle azioni dell'icona.
- **Un solo processo e un solo server** per tutte le finestre: se HORUS è già
  aperto, le invocazioni successive aprono soltanto un'altra finestra, così i
  dati si scaricano una volta sola anche con 4 schermi. Il processo termina
  alla chiusura dell'ultima finestra.
- **Modalità parete** (tasto **F** o pulsante «parete»): schermo intero, niente
  menu, titolo della vista e orologio; si esce con **✕ Esci** in alto, Esc o F.

**Vista Cyber.** Attaccanti reali dalla rete di honeypot **SANS ISC / DShield**
(i 100 IP più attivi di oggi, con impulso animato, geolocalizzati con cache),
**server di comando di botnet** (abuse.ch Feodo Tracker, CC0; quelli attivi
pulsano), vittime **ransomware** e **blackout** di Internet. Il pannello
«Situazione cyber» mostra il livello **INFOCON**, i contatori, le **porte più
attaccate** con il servizio e le ultime CVE CISA KEV; in modalità parete resta
visibile sopra la mappa. Le fonti aperte dicono **chi attacca** (i sensori-esca),
non chi viene colpito: per questo niente archi sorgente→bersaglio inventati,
come nelle mappe commerciali (Kaspersky, Check Point, Fortinet), che sono chiuse
e in buona parte dimostrative. Licenza dati ISC: CC BY-NC-SA, con uso consentito
anche per proteggere la propria rete (vietata la rivendita).

**Sicurezza del server locale.** Il backend accetta solo richieste con
`Host` 127.0.0.1/localhost (contro il DNS rebinding) e, per le POST, solo dalla
propria origine e con corpo JSON: un sito aperto nel browser non può far
partire di nascosto una ricognizione dal tuo IP (CSRF).

La **mappa nera** (Esri Dark) è quella di default; un selettore in alto a destra
cambia vista in **satellite** (Esri), **strade** (OSM) o **chiara** (Esri).

I fumetti dei punti intel mostrano **subito il nome della singola entità**
(ospedale, base, infrastruttura), risolto da Wikidata. Le schede di dettaglio
(Wikidata, OpenStreetMap, schede satellite N2YO, telecamere) si aprono in una
**finestra integrata ridimensionabile** dentro HORUS — con mappe e immagini
visibili in-linea (proxy lato server che aggira `X-Frame-Options`) e la
possibilità di aprire comunque il link **in un tab esterno**.

### Attori delle minacce (scheda «Minacce»)

Chi sono i gruppi che attaccano, da dove vengono, chi colpiscono e come:
**1650 gruppi** (APT, criminalità, ransomware, hacktivisti) in una scheda con
ricerca per nome, alias, malware o Paese e quattro **domande pronte** (*Chi
colpisce l'Italia?*, *Gruppi ransomware attivi*, *Chi colpisce la sanità?*,
*Novità recenti*). Un cerchio sulla mappa apre un fumetto con i gruppi di quel Paese
(o, nella scheda di un gruppo, *Altri gruppi che colpiscono questo Paese* / *da
questo Paese*). Toccando un gruppo la mappa mostra **origine e Paesi colpiti**
con gli archi, e si apre la scheda: in breve, settori colpiti, tecniche
**MITRE ATT&CK** divise per tattica (con la descrizione ufficiale), malware,
fonti. La scheda è **collegata a quello che HORUS vede in quel momento**: vittime
ransomware rivendicate di recente, server di comando attivi che usano i suoi
malware. Pulsanti: *Aggiungi al fascicolo*, *Mostra nel grafo*, *Notizie su
questo gruppo*, *Avvisami se torna nelle notizie*, *➜ Passa all'analista*. Dai
fumetti della mappa (ransomware, server C2) un clic porta alla scheda del gruppo.

- **Dati**: [MISP Galaxy](https://github.com/MISP/misp-galaxy) (CC0) e
  [MITRE ATT&CK®](https://attack.mitre.org/) (© The MITRE Corporation, riprodotto
  con la loro licenza), Paesi da Wikidata (CC0). Viaggiano **dentro la distro**
  (421 KB compressi): la scheda **funziona offline**. *⟳ Aggiorna i dati* scarica
  le versioni nuove (circa 59 MB, chiede conferma) in `~/.config/nxs/`.
- Le attribuzioni sono **quelle dichiarate dalle fonti**, non di HORUS.

### Sala operativa: pareti, sorveglianze, più postazioni

Pulsante **🖥 Sala operativa** nella barra della vista (`nxs-horus --nosala` apre HORUS normale anche se è scelta la riapertura automatica). È pensata per
chi lavora con più schermi, in un ufficio o in una sala di monitoraggio.

- **Schermi e pareti**: HORUS trova da solo gli schermi collegati e propone
  **una parete per schermo** (Minacce, GEOINT, Notizie e Social, Analisi):
  basta *▶ Avvia la sala operativa*. Per cambiarla si trascina una parete su uno
  schermo. Le disposizioni si salvano con un nome (es. «Turno di notte») e
  possono **riaprirsi da sole all'avvio**. Schermi duplicati (stessa immagine)
  vengono riconosciuti.
- **Pareti a riquadri**: ogni parete è a tutto schermo, senza menu, con titolo,
  INFOCON, orologio e una griglia di riquadri: mappa, allarmi, situazione cyber,
  gruppo in primo piano, notizie, orologi del mondo, coda dell'analista,
  fascicolo aperto, terremoti, vittime ransomware, sorveglianze. *+ Aggiungi un
  riquadro* e *✎ Sistema* (sposta, ingrandisci) la adattano, il ✕ in alto a
  destra di ogni riquadro lo toglie; si possono
  creare pareti nuove. *Apri in una finestra* apre una parete come finestra
  normale (ingrandita, con la X); *▶ Avvia* le mette a tutto schermo, una per
  monitor. *✕ Chiudi* chiude solo la finestra della parete: HORUS resta aperto.
- **Pareti collegate**: toccando un gruppo, un punto o una notizia su una parete,
  le altre seguono (la scheda si apre, la mappa si sposta, le notizie si
  filtrano). Ogni parete si può scollegare con un tocco (🔗).
- **Coda dell'analista**: chi guarda le pareti segnala con **➜ Passa
  all'analista** (sugli allarmi, sulle schede dei gruppi, nei fumetti della
  mappa); chi analizza la prende («Prendo io»), aggiunge una nota, la porta nel
  fascicolo e la chiude.
- **Sorveglianze con allarmi**: si compongono con una frase, *Avvisami se…* c'è
  una nuova vittima ransomware (in Italia, in Europa, ovunque), una parola o un
  gruppo compare nelle notizie, un terremoto forte colpisce una zona, un aereo
  entra nell'area disegnata, un IP o un dominio compare nei feed delle minacce,
  una porta entra tra le 10 più attaccate. HORUS controlla **ogni 5 minuti**; al
  primo controllo memorizza quello che c'è già e poi avvisa solo dei casi nuovi:
  **avviso sul desktop**, suono, la parete lampeggia, campanella con il numero
  nella finestra normale.
- **Più postazioni in rete locale** (spento di serie): sulla postazione
  principale *Condividi la sala in rete locale* mostra un **codice di 6 cifre**
  che cambia ogni 10 minuti; sulle altre *Cerca sale nella rete* → codice →
  *Entra nella sala*. Connessione **cifrata (TLS)** con certificato creato sul
  posto e impronta fissata alla prima connessione; le postazioni unite
  **possono solo guardare** (selezioni, allarmi e coda della principale); la
  principale le vede e può scollegarle. Porte 47231/tcp e 47232/udp aperte nel
  firewall solo mentre la condivisione è accesa. Usarla solo su reti fidate. Con i **ruoli** (2026-12) chi
  si unisce aspetta che la postazione principale lo faccia entrare e gli
  assegni un ruolo: **osservatore** (guarda), **analista** (aggiunge voci al
  **fascicolo di squadra**), **responsabile** (aggiunge e toglie). Ogni voce
  del fascicolo di squadra porta il nome di chi l'ha scritta; le voci tolte
  restano barrate, con chi le ha tolte e perché.

### Prove difendibili

Ogni risposta delle fonti viene salvata **da sola** così com'è, con impronta
**SHA-256**, ora UTC, fonte e uscita (Tor o diretta), in una **catena di
custodia** concatenata (una modifica si nota). Dalla scheda Report: *Verifica
tutto*, **Pacchetto prove** (ZIP con originali, impronte e istruzioni per
verificarli anche senza HORUS), **Cattura pagina** (HTML, WARC, intestazioni,
testo, risorse, schermata). Facoltativa la marca temporale esterna RFC 3161
(FreeTSA), che riceve solo l'impronta.

### Grafo d'indagine e pivot

Dal grafo, ogni nodo apre nuove ricerche (DNS, certificati crt.sh, RDAP,
URLScan, GEOINT, PTR, RIPEstat, email, social, più le fonti con chiave
attivate): i risultati diventano nodi collegati, con le prove e nel
fascicolo. Nodi aggiunti a mano, note, colori, unisci/separa.

### Rapporto professionale

*Report → Rapporto professionale*: ogni voce ha un voto col **codice
dell'Ammiragliato** (lettera per la fonte A–F, numero per l'informazione 1–6:
HORUS lo propone, l'analista lo conferma), classificazione e TLP, modelli
completo / nota breve / tecnico, titoli in cinque lingue, metodo scritto in
automatico; PDF A4 dalla finestra di HORUS.

### Canali dati (gratuiti, con chiave, a pagamento)

Centro di Controllo → **Canali dati di HORUS** (in HORUS: Impostazioni →
*Gestisci*). Quattro gruppi, ognuno con a cosa serve, i passi per avere la
chiave, i limiti e *Verifica*:

| Gruppo | Esempi | Note |
|---|---|---|
| Gratuite, senza chiave | DNS, RDAP, crt.sh, InternetDB, URLScan, RIPEstat, GDELT | sempre attive |
| Gratuite con chiave personale | AbuseIPDB, OTX, VirusTotal, GreyNoise, SecurityTrails, OpenSanctions, OpenCorporates, aisstream, FIRMS, YouTube, ACLED | ACLED: si accede con email e password, HORUS salva solo il permesso |
| **A pagamento** | Shodan, Censys, WhoisXML, AIS satellitare (Datalastic) | **spente di serie**, in un riquadro separato: servono la chiave **e** l'interruttore |
| Della tua organizzazione | MISP, OpenCTI, TAXII 2.1 | indirizzo + chiave del tuo SOC |

La **ricognizione profonda** (scheda Recon) interroga insieme tutte le fonti
attive su un dominio, IP, email, nickname, URL o ASN.

### Scambio CTI con il SOC

Scheda Minacce → **Scambio CTI**: importa file STIX, eventi MISP o elenchi di
indicatori (anche trascinandoli), raccolte TAXII 2.1, MISP e OpenCTI; avvisa
per TLP:AMBER/RED; porta gli indicatori su mappa, grafo, sorveglianze o
fascicolo. Esporta il fascicolo in STIX 2.1; l'invio a MISP crea un evento
nuovo solo dopo una conferma esplicita (visibile di serie solo alla tua
organizzazione). Le connessioni alle piattaforme dell'organizzazione sono
dirette (non via Tor).

### Scheda persona / gruppo

Scheda Social: si sceglie *Una persona* o *Un gruppo o un'azienda*, si scrive
quello che si sa (anche un solo dato: nome e cognome, nickname, email,
telefono, sito, indirizzo web di una foto) e il **motivo** della ricerca, che
è **obbligatorio** (GDPR: finisce nel registro degli incarichi e nel
fascicolo). HORUS cerca tutto insieme, una sezione per fonte: Wikidata,
notizie, profili social, violazioni dell'email e Gravatar, Paese del prefisso
telefonico, dominio; per gruppi e aziende il registro mondiale **GLEIF** (con
la società capogruppo) e i gruppi di minaccia conosciuti; con chiave gratuita
**OpenSanctions** (sanzioni, PEP) e **OpenCorporates** (registri e cariche).
In più ricerche web pronte, nickname possibili ricavati da nome e cognome e
**ricerca inversa della foto** (Google Lens, Yandex, Bing, TinEye: si aprono
nel browser). *Tutto nel grafo* / *Tutto nel fascicolo*. Lo stesso nome non
prova che sia la stessa persona: HORUS lo ricorda.

### Lingua

HORUS è tradotto in **italiano, inglese, francese, spagnolo e tedesco** e segue
la lingua di NexusSec (pannello / Centro di Controllo), anche al volo. Il
pulsante 🌐 in alto la cambia solo per HORUS. Notizie, nomi propri e contenuti
inseriti dall'utente restano come sono (le notizie hanno *Traduci*). Nella
stessa lingua si aprono anche la **guida** (pulsante **?**) e le descrizioni
delle fonti nel Centro di Controllo → Canali dati di HORUS.

### Aggiornamento in tempo reale e persistenza

- Ogni layer è tenuto in **aggiornamento continuo**: un interruttore *master*
  accende/spegne il flusso, uno slider fissa la cadenza (5–60 s) dei layer in
  movimento (navi, voli, ISS, satelliti); gli altri si ri-verificano al loro
  ritmo.
- L'ultima risposta di ogni feed è **memorizzata in IndexedDB** e la mappa viene
  disegnata da lì: all'apertura rivedi **subito** l'ultimo stato (anche offline).
- Le **navi** usano un **flusso WebSocket permanente** lato backend, con
  sottoscrizione mondiale, che **accumula** di continuo (lo store si popola nel
  tempo su tutti i continenti). NB: la rete *gratuita* di aisstream vive di
  ricevitori volontari, quindi alcune aree (es. Golfo Persico) restano scoperte:
  per coprirle serve una **chiave AIS satellitare a pagamento**, che ognuno può
  inserire nelle Impostazioni (mai distribuita).
- I **satelliti** sono propagati dai TLE **nel browser** con `satellite.js`
  (nessun WebGL): niente carico sul backend e movimento fluido.
- **Mappa offline**: le tile viste online vengono salvate in **IndexedDB** e
  riproposte senza rete; dalle Impostazioni puoi **precaricare il mondo a basso
  zoom** (poche centinaia di tile) e **svuotare la cache**. Utile su una distro
  spesso offline, senza incorporare immagini nella ISO.

### Altri strumenti

- **GEOINT**: dato un IP o un dominio, HORUS lo geolocalizza sulla mappa
  (ipwho.is) e ne raccoglie porte aperte, CVE e hostname da Shodan InternetDB
  (keyless). La query parte dal tuo IP o da Tor.
- **Ricerca per area**: disegni un riquadro e ottieni voli (OpenSky) e terremoti
  (USGS) di quell'area.
- **Dossier e fascicoli d'indagine**: ogni ricognizione, GEOINT, SOCMINT,
  correlazione o ricerca per area confluisce in un **fascicolo** con metadati
  (titolo, analista, obiettivo), **statistiche** per tipo e provenienza dello
  scan (Tor/IP) per ogni voce. Si salva come **report HTML autonomo** — con
  intestazione, **mini-mappa** dei punti, **tabella coordinate**, **timeline**
  ordinata, sezioni per tipo e il **grafo relazioni** incorporato — più una copia
  **JSON** re-importabile, in `~/NexusSec-loot/horus/`. Il fascicolo è un oggetto
  **persistente e ri-editabile**: dall'elenco "Dossier salvati" (o dal pannello
  **Fascicoli** del Centro Correlazioni) lo **riapri dentro HORUS**, ne rivedi i
  punti sulla mappa, **aggiungi altre informazioni** e **aggiorni lo stesso
  fascicolo**; puoi anche **chiuderlo** (torni alla vista normale) o **eliminarlo**.
  Puoi allegare **schermate** di ciò che vedi (pulsante «+ Schermata») ed
  esportare gli indicatori in **CSV** e **STIX 2.1**, il fascicolo in **PDF** o un
  **bundle ZIP** completo (HTML + JSON + CSV + STIX + schermate).
- **Grafo relazioni** (Centro Correlazioni → *Grafo*): trasforma le voci del
  fascicolo in un **grafo** — nodi = entità (IP, domini, email, username, ASN,
  luoghi) e archi = **legami dedotti** (identificatore condiviso fra voci diverse,
  vicinanza geografica, finestra temporale). Layout *force-directed* e rendering
  SVG **senza dipendenze**; nodi trascinabili, esportabile in SVG.
- **Ticker news** in basso, con un **catalogo di fonti mondiali raggruppate per
  zona** (Italia, Europa, Nord America, America Latina, Russia, Cina, Medio
  Oriente, Asia/Pacifico, Oceania, Africa) selezionabili dal pannello
  Impostazioni, più feed RSS personalizzati, aggregati **in parallelo** e ordinati
  per data. La **ricerca a 360°** interroga anche **GDELT** (database mondiale di
  notizie, keyless) oltre a Google News, per una copertura multi-lingua che i soli
  RSS non raggiungono. Include una **modalità lettura** (estrae e mostra pulito
  l'articolo, anche se il sito vieta l'incorporamento) con **traduzione al volo in
  italiano** (Google keyless, instradata dal proxy/Tor), opzionale e ricordata.
- **Finestre trascinabili**: lettore news, video, Centro Correlazioni e Grafo si
  spostano dall'header e ricordano la posizione.
- **Ricognizione** (dal tuo IP / Tor): esegue **solo strumenti in whitelist** già
  presenti, con l'obiettivo **validato per tipo** e passato come lista di
  argomenti (mai a una shell): `whois`, `dig`, `nmap`, `maigret`, `h8mail`,
  `holehe`, `subfinder`, `theHarvester`. I mancanti si installano on-demand.
- **Telefono**: PhoneInfoga avviato on-demand e mostrato in iframe.

### Come è fatto

- **Python GTK3 + WebKit2** (stesso stack di `nxs-browser`, già nella base:
  nessuna dipendenza nuova). Frontend **Leaflet** vendorizzato nell'overlay —
  2D e non WebGL, perché lo stack grafico della live gira in software rendering.
- Un **backend locale** legato a **`127.0.0.1`** fa da proxy ai feed (aggira la
  CORS e, se Tor è su, instrada le richieste sul suo circuito) e tiene aperto il
  flusso AIS. Il traffico browser↔backend resta su loopback (non serve HTTPS lì);
  i feed esterni sono **sempre HTTPS**.
- Librerie vendorizzate nell'overlay (offline-ready): Leaflet, `satellite.js`,
  PySocks (Tor). Nessuna CDN a runtime.

## Comandi principali (`nxs-*`)

Riferimento rapido dei comandi da terminale (tutti richiamabili anche da menu /
Centro di Controllo). Dettaglio completo con i sotto-comandi: manuale online.

| Area | Comando | Cosa fa |
|---|---|---|
| Sistema | `nxs-profile` | selettore dei profili operativi (GTK) |
| | `nxs-control-center` | Centro di Controllo (impostazioni) |
| | `nxs-theme` / `nxs-prompt` | tema finestre / prompt del terminale |
| | `nxs-lang` | lingua dell'interfaccia (it/en/fr/es/de) |
| | `nxs-wallpaper` | sfondo (indipendente dal profilo) |
| | `nxs-shutdown` | spegni / riavvia / esci (con salvataggio) |
| | `nxs-session` | dialogo grafico di fine sessione (blocca/esci/riavvia/spegni) |
| | `nxs-greeter` | login grafico opzionale (abilita con `nxs-harden greeter on`) |
| | `nxs-keys` | editor scorciatoie Openbox (list/add/set/remove) |
| Arsenale | `nxs-tool` | installa/avvia i tool on-demand (`kali`/`list`/`launch`/…) |
| | `nxs-wizard` | procedure guidate (catene di tool) |
| | `nxs-horus` | dashboard OSINT/GEOINT |
| | `nxs-browser` | browser stealth (WebKit) |
| IA | `nxs-ai` | assistente (backend locale `ollama` o cloud OpenAI-compat); *propone* i comandi. Conosce il catalogo reale e la pratica aperta |
| | `nxs-ai finestra` | conversazione con **semaforo** per ogni comando ed esecuzione **col tuo clic** (modalità spenta / con perimetro / libera); uscita e lanci nella pratica |
| | `nxs-ai-spotlight` | finestra rapida (hotkey **Super+A**); `nxs-ai explain` spiega un output/errore (via pipe) |
| | `nxs-ai wizard "obiettivo"` | genera una **procedura guidata** (catena di tool dal catalogo), rifinibile nel costruttore |
| | `nxs-ai-sandbox` | sandbox bubblewrap dei comandi generici proposti dall'IA (sistema in sola lettura, home isolata, `--dir` = sola cartella dei risultati scrivibile, rete solo con `--net`) |
| Sicurezza | `nxs-firewall` | firewall nftables (`on`/`off`/`allow`/…) |
| | `nxs-perimetro` | perimetro autorizzato: nessun limite / solo nel perimetro, per strumenti e IA |
| | `nxs-relazione` | relazione di pentest e mappa dell'incarico dai risultati degli strumenti |
| e privacy | `nxs-tor` | Tor come proxy SOCKS 9050 (`on`/`off`/`status`) |
| | `nxs-anon` | Modalità Anonima globale + kill-switch |
| | `nxs-macspoof` | MAC casuale (`now`/`on`/`off`) |
| | `nxs-metadata` | rimozione metadati MAT2 (`show`/`clean`/`gui`) |
| | `nxs-panic` | panico/wipe + watcher chiavetta (`wipe`/`arm`/…) |
| | `nxs-harden` | hardening del sistema installato |
| | `nxs-users` | gestione utenti (password via stdin) |
| | `nxs-persist` / `nxs-unlock-data` | persistenza dati (anche LUKS) |
| | `nxs-installer` | installatore **grafico** su disco (sistema in sola lettura + dati cifrati) |
| | `nxs-install-disco` | lo stesso da terminale (`--dischi`, `--disco /dev/sdX`, `--controlla`) |
| | `nxs-update` | aggiornamenti A/B del sistema installato (`stato`, `controlla`, `online`, `da /dev/sdX\|file.iso`, `torna-indietro`); in grafica: Centro di Controllo → Aggiornamenti |
| Desktop | `nxs-recorder` | registratore vocale (spettro/onda) |
| e media | `nxs-clipboard` | gestore appunti con cronologia (Super+V) |
| | `nxs-nightlight` | filtro luce blu (Super+N) |
| | `nxs-audio` / `nxs-brightness` | volume-microfono / luminosità |
| | `nxs-screenshot` / `nxs-screensaver` | schermata / blocco schermo |
| | `nxs-screens` / `nxs-wifi` / `nxs-bluetooth` | schermi / Wi-Fi / Bluetooth (i dispositivi che non trasmettono un nome sono nascosti di default, come su Android/iOS) |
| Sistema/dati | `nxs-sysinfo` / `nxs-monitor` / `nxs-netinfo` | info / monitor risorse / rete |
| | `nxs-disks` / `nxs-case` | dischi (ro, no automount) / casi forensi |
| | `nxs-disks cancella` / `cancellabili` / `attestato ESITO.json OPERATORE [RIF]` | cancellazione certificata: finestra / elenco dei dischi cancellabili / attestato da un esito salvato |
| | `nxs-cancella-disco DISCO SERIE [--metodo sovrascrittura\|ata\|ata-enhanced\|nvme] [--verifica PERC]` | aiuto da root (con doas) che cancella davvero, IRREVERSIBILE; rifiuta disco di avvio, persistenza, montati e numero di serie diverso |

## Build (richiede Alpine)

La build dell'ISO va fatta **su Alpine** (`abuild` + `mkimage.sh`). Passi
completi in [`build-alpine/README.md`](build-alpine/README.md):

1. `make wallpaper` — genera gli sfondi per profilo (PIL, emblema + monogramma NXS).
2. `make check` — sintassi Python + validazione JSON (CI, ovunque).
3. `abuild -r` nei `aports/*` — compila `nexussec-base` + `sec-profile-*`.
4. `mkimage.sh --profile nexussec` — costruisce `out/nexussec-*.iso` (~150-200 MB),
   iniettando l'apkovl generato da `build-alpine/genapkovl-nexussec.sh`.
5. Test: `qemu-system-x86_64 -m 2048 -cdrom out/nexussec-*.iso -boot d`.

### Aggiornare le immagini senza scaricare nulla (remaster)

Tra una versione e l'altra cambia quasi solo l'**overlay** (pannello, HORUS,
script `nxs-*`): kernel, initramfs, modloop e i ~630 pacchetti in `apks/`
restano validi. `build-alpine/remaster-apkovl.py` aggiorna una ISO esistente
sostituendo **solo** il suo `nexussec.apkovl.tar.gz` dentro l'immagine e la
data nell'etichetta: settori di avvio (MBR/GPT ibridi), El Torito, kernel e
pacchetti restano identici byte per byte. Nessun download, nessun container.

```sh
# apkovl = overlay attuale + repository dei pacchetti NexusSec della ISO di partenza
7z e -o/tmp/vecchio OLD.iso nexussec.apkovl.tar.gz
mkdir -p /tmp/ovl && cp -a overlay/. /tmp/ovl/
tar xzf /tmp/vecchio/nexussec.apkovl.tar.gz -C /tmp/ovl var
# NXS_EXTRA_APKS: pacchetti Alpine firmati da includere (lyrebird per i bridge Tor)
(cd /tmp/out && NXS_OVERLAY=/tmp/ovl NXS_REPO_ROOT=$PWD/.. \
   NXS_EXTRA_APKS=$PWD/../out/extra-apks/ARCH sh build-alpine/genapkovl-nexussec.sh nexussec)
python3 build-alpine/remaster-apkovl.py OLD.iso alpine-nexussec-AAMMGG-ARCH.iso \
        /tmp/out/nexussec.apkovl.tar.gz VECCHIADATA NUOVADATA
```

Il nuovo apkovl deve stare nello spazio del vecchio (lo script lo controlla).
Per l'immagine Raspberry l'apkovl si sostituisce nella partizione FAT con
`mcopy -o -i immagine.img@@1M nexussec.apkovl.tar.gz ::/` (mtools, senza root),
usando il repository dei pacchetti dell'immagine Raspberry stessa.

### Cambiare solo il kernel

```sh
# pacchetto linux-lts (o linux-rpi) di Alpine, scaricato e verificato con apk verify
build-alpine/kernel-swap.sh out/base/VECCHIA-base.iso linux-lts-X.apk out/base/alpine-nexussec-AAMMGG-x86_64-base.iso
build-alpine/kernel-swap.sh out/alpine-nexussec-AAMMGG-aarch64.iso linux-lts-X-aarch64.apk out/alpine-nexussec-AAMMGG-k-aarch64.iso
build-alpine/kernel-swap.sh nexussec-rpi.img linux-rpi-X.apk nexussec-rpi-k.img   # .img NON compressa
```

Sostituisce kernel, moduli (decompressi, con il firmware di prima) e i moduli
dell'initramfs (stessi di prima, dal kernel nuovo, con le dipendenze), senza
toccare il resto: avvio ibrido identico. Per x86_64 la ISO di base nuova va in
`out/base/` e la release locale ricostruisce fast-boot e firme. Il suffisso
`-k` tiene la data dell'etichetta interna (la usa il GRUB di aarch64): la
release successiva si fa con `release-locale.sh AAMMGG-k NUOVA vVERSIONE`.
`build-alpine/rpi-avvio.sh` mette nella FAT del Raspberry firmware,
`config.txt` e `cmdline.txt` (pacchetti `raspberrypi-bootloader` e
`-common`).

### ISO «fast-boot» (sistema pre-installato) senza scaricare nulla

```sh
build-alpine/fastboot-locale.sh BASE.iso APKOVL alpine-nexussec-AAMMGG-x86_64.iso x86_64
```

Dalla ISO di base (quella con `apks/`) installa i pacchetti in un container
**senza rete**, applica l'overlay, comprime tutto in `nxs-rootfs.squashfs`,
accoda all'initramfs l'init modificato (`fastboot-init-patch.py`) e rigenera la
ISO con `xorriso -boot_image any replay` (avvio BIOS/UEFI identico). Spazio
temporaneo ~2,5 GB, cancellato alla fine. La ISO di base resta in
`out/base/` per le ricostruzioni.

### Collaudo automatico prima di ogni release

```sh
build-alpine/collaudo-iso.py out/alpine-nexussec-AAMMGG-x86_64.iso \
      [--arm out/alpine-nexussec-AAMMGG-aarch64.iso] [--solo bios,uefi,persist,disco,usabilita]
```

Avvia la ISO in QEMU (nessun download: qemu, OVMF/AAVMF del PC) e verifica da
sola: avvio **BIOS** e **UEFI** fino al desktop, **doas** funzionante,
**persistenza** su una chiavetta USB virtuale (creata dopo la distro, file
scritto, riavvio, ritrovata montata col file), **chiavetta estranea** con
`NXSDATA` ignorata, **usabilità** (`usabilita`: programmi principali, nmap dal
catalogo, profilo, lingua, finestre web non vuote, errori nei log),
**installazione su disco** (`disco`: installa senza rete,
riavvia dal disco in BIOS e UEFI, sblocca la parte dati, controlla desktop,
dati montati e sistema in sola lettura) e, con `--arm`, avvio **aarch64**
(lento, ~15 min). Per ogni avvio riporta anche i secondi fino al desktop e la
RAM disponibile. La live
scrive gli esiti su un piccolo disco virtuale che lo script rilegge: niente
interpretazione di schermate (che restano comunque salvate). Esce con 0 se
tutte le prove sono OK.

### Scrivere la ISO su chiavetta (con verifica)

```sh
sudo ./build-alpine/write-usb.sh            # chiede ISO e chiavetta da elenchi
sudo ./build-alpine/write-usb.sh out/alpine-nexussec-261121-x86_64.iso /dev/sdX
```

Propone per prima la ISO dell'architettura del PC, mostra solo i dischi
rimovibili/USB, rifiuta partizioni e il disco del sistema in uso, chiede di
scrivere `SI` in maiuscolo, scrive con `dd` e alla fine **rilegge la chiavetta e
confronta lo SHA-256** con la ISO: «OK: la chiavetta e' identica alla ISO».

### Immagini, architetture e release

- **ISO x86_64** (PC/laptop Intel/AMD, BIOS + UEFI): l'immagine di riferimento,
  in formato **fast-boot** (sistema pre-installato) e con l'**installazione su
  disco** grafica.
- **ISO ARM64 (aarch64)** — **solo-UEFI**. Fa boot dove c'è un firmware **UEFI
  ARM standard**: VM ARM con QEMU/EDK2, **UTM/Parallels su Mac Apple Silicon**,
  e hardware ARM con UEFI conforme (SBSA). **Non** fa boot sugli SBC (Raspberry
  Pi & co.), che usano un boot proprietario e vogliono un'immagine per SD.
  Su Mac Apple Silicon oggi gira **in VM**, non sul bare-metal (un boot nativo
  richiederebbe l'approccio Asahi — voce di roadmap).
- **Immagine microSD per Raspberry Pi 4/5** (`nexussec-rpi-*.img.gz`) — nuovo
  formato per gli SBC ARM: usa il boot Raspberry Pi (kernel `linux-rpi` +
  firmware GPU) con i pacchetti e l'apkovl NexusSec. Si scrive su microSD con
  `dd` / Raspberry Pi Imager / balenaEtcher. Build: `build-alpine/build-sd-rpi.sh`
  (profilo `mkimg.nexussec-rpi.sh`). **Disponibile al download** nella release
  più recente, insieme alle due ISO. ⚠️ Costruita col metodo diskless ufficiale
  Alpine ma **da validare su hardware reale** (nessun RPi in sviluppo): trattala
  come una *beta* finché non arriva conferma sul campo.
- **Policy release**: sulle GitHub Releases si tiene allegata **solo l'immagine
  più recente per ciascun formato** (ISO x86_64, ISO aarch64 e immagine microSD
  RPi), per contenere lo spazio; le **note di ogni versione** restano
  consultabili nello storico delle release anche senza gli allegati.

## Layout repository

```
NexusSec-OS/
├── overlay/                         # payload della live (apkovl)
│   ├── usr/local/bin/nxs-*          # launcher: panel, profile, tool, browser...
│   ├── usr/local/lib/nxs_cc/        # pannello + Centro di Controllo (GTK3)
│   ├── usr/local/lib/nxs_profiles/  # model + isolation(apk/podman/pip) + selector + cli
│   ├── usr/local/share/nexussec/    # profiles.json + repo.json
│   ├── home/nexus/                  # .xinitrc, .config/openbox, .themes, sfondi
│   └── etc/local.d/nexussec.start   # init runtime (OpenRC 'local')
├── aports/                          # APKBUILD: nexussec-base + sec-profile-*
├── build-alpine/                    # genapkovl + profilo mkimage + README build
├── build/make-wallpaper.sh          # sfondi per profilo
├── Makefile                         # wallpaper / check / apkovl / iso / clean
└── docs/ROADMAP.md
```

## Stato

- Base **Alpine** (musl/apk/OpenRC); barra/CC/selettore **Python GTK3**.
- **6 profili** operativi (Pen Testing, Forensics, OSINT, Web, Red Team, Blue Team) con sfondo + accent + menu dinamici.
- Tool **on-demand** con tre metodi: **apk**, **container Podman** (per
  Metasploit & co.), **pip/pipx**; **sandbox attiva di default** (bubblewrap per
  apk/pip, namespace Podman per i container; eccezione per i tool privilegiati).
- Catalogo allineato per categoria a **Kali/Parrot**.
- Build via `abuild` + `mkimage` (scaffold completo; richiede Alpine).
- **TinyCore rimosso** (deb2tcz, apt-shim, pipeline `.tcz`/isolinux): superato.
- **Agente AI Python**: Fase 1 (consulente) fatta.
- **Installazione su disco immutabile**: fatti aggiornamenti A/B con ritorno
  automatico (`nxs-update`, anche online con firma verificata), pannello
  «Aggiornamenti», dm-verity del sistema e Secure Boot (shim + GRUB e kernel
  firmati). Prossimi passi: `nxs-pkg` (pacchetti in più persistenti e
  firmati), Secure Boot anche per la chiavetta live, versione aarch64.

## Ecosistema NexusSec

NexusSec OS è il cuore di una piccola **costellazione** di strumenti che
condividono brand e filosofia:

- **[Vesper](https://github.com/RedRider21/vesper)** — l'ambiente desktop
  Python/GTK estratto da NexusSec.
- **[Termux-NexusSEC-OS](https://github.com/RedRider21/Termux-NexusSEC-OS)** —
  l'ambiente di pentesting su Android (senza root).
- **[NexusSec ESP32](https://github.com/RedRider21/nexussec-esp32)** — il gadget
  hardware di ricognizione wireless (WiFi/BLE/sub-GHz/IR) basato su ESP32-DIV: la
  distro lo **flesha** con un profilo e ne **importa i risultati** (wardriving in
  HORUS, handshake nel loot). Sito: <https://redrider21.github.io/nexussec-esp32/>.

## Licenza e marchi

Il codice sorgente originale di NexusSec OS è distribuito sotto **GNU AGPL v3.0
o successiva** (`AGPL-3.0-or-later`): vedi [`LICENSE`](LICENSE) e
[`COPYRIGHT`](COPYRIGHT). L'AGPLv3 estende il copyleft anche all'**uso come
servizio di rete**. In alternativa è disponibile una **licenza commerciale**
(doppia licenza) per usi proprietari/chiusi: vedi [`COMMERCIAL.md`](COMMERCIAL.md).
I contributi sono soggetti al [`CLA`](CLA.md). I pacchetti di terze parti inclusi
restano soggetti alle rispettive licenze: vedi [`THIRD-PARTY.md`](THIRD-PARTY.md).
Gli strumenti dell'arsenale **non sono inclusi** nelle immagini: si scaricano su
richiesta dalle fonti dei loro autori (al primo download `nxs-tool` ne indica
fonte e licenza). Le licenze sono installate in `/usr/share/doc/nexussec/` e
mostrate nella finestra di benvenuto; i pacchetti compilati da NexusSec portano
le licenze originali in `/usr/share/licenses/<pacchetto>/` e i loro sorgenti sono
pubblicati su Pages in `sources/` (`build/collect-sources.sh`).
*(Le versioni fino al 15/09/2026 erano rilasciate sotto GPL-3.0-or-later.)*

I nomi «NexusSec»/«NexusSec OS», il logo e l'identità visiva sono **marchi** di
Daniele Deplano (RedRider21) e non sono concessi dalla licenza del software: le
condizioni d'uso e le versioni derivate sono descritte in
[`TRADEMARKS.md`](TRADEMARKS.md).

Copyright (C) 2026 Daniele Deplano (RedRider21).
