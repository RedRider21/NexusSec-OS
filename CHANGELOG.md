# NexusSec OS — storico delle release

Note di ogni versione pubblicata, dalla più recente. (Riunite qui il 2026-11-22
dai vecchi `out/RELEASE_NOTES_AAMMGG.md`.)

---

## Prossima versione (in preparazione)

#### Casi forensi certificabili
- Il tipo di caso (certificabile o di lavoro) si sceglie all'apertura, in «Nuovo caso» e nella «Nuova pratica» forense (proposto certificabile), e non si cambia più.
- Caso certificabile: catena di custodia firmata Ed25519 e concatenata dall'apertura, marche temporali RFC 3161 (anche aggiunte dopo, se si lavora senza rete), sigilli con foto, consegne con ricevuta, allegati, verbale di acquisizione e pacchetto per il perito verificabile senza NexusSec (sha256sum, openssl, script autonomo).
- Caso di lavoro che diventa importante: «Apri un caso certificabile collegato», dove entra come attività preliminare documentata.
- `openssl` aggiunto alle dipendenze di `nexussec-base`.

#### Purple team
- Nuova finestra «Purple team» (Centro di Controllo, menu dei profili Red/Blue Team, comando `nxs-purple`): attacco controllato + verifica dei rilevamenti nello stesso esercizio, in 5 lingue con guida «?».
- 12 tecniche ATT&CK con comando d'attacco (strumenti Red) e regole attese (Suricata + Sigma); attacchi solo verso il perimetro, nel registro, una alla volta o in sequenza con pausa.
- Verifica in tre modi: Suricata di rete (con tempo di rilevamento), registri del bersaglio via Hayabusa, o a mano dal SOC. Esito con copertura, regole mancanti da esportare e capitolo «Copertura dei rilevamenti» nella relazione di pentest.

#### Percorsi di lavoro
- Sei lavori tipici dall'inizio alla fine, passo per passo, in 5 lingue: pentest di rete, pentest di un'applicazione web, incidente su un PC Windows, analisi forense di un disco, indagine OSINT con HORUS, Presidio NIS2 di un ente. Per ognuno: profilo, finestre, comandi con i formati che la relazione sa leggere e documento finale; pulsanti citati con le etichette vere.
- Offline dal menu → «Percorsi di lavoro» o con `nxs-percorsi [rete|web|incidente|disco|osint|nis2]`; nel manuale un capitolo nuovo, sul sito un pulsante dedicato che li apre nel browser.
- Guide offline: i collegamenti nel testo ora sono celeste chiaro (prima blu scuro, poco leggibili sullo sfondo scuro).

---

## v2026.12.15

#### HORUS Minacce: analisi di un'email o di un file sospetto
- Due pulsanti nuovi nella scheda Minacce, **«Analizza un'email sospetta»** e **«Analizza un file sospetto»**, aprono una finestra a parte a passi numerati. Nulla viene aperto, eseguito o visitato: i byte si leggono come dati.
- **Email**: mittente vero e «rispondi a», SPF/DKIM/DMARC, percorso dei server, link ingannevoli (testo diverso, accorciati, IP, caratteri internazionali, imitazioni del mittente), urgenza, allegati; esito con punteggio e spiegazione.
- **File**: tipo reale ed estensioni ingannevoli, **macro VBA lette e spiegate** (Office vecchio e nuovo formato), modelli remoti, PDF attivi, LNK, PowerShell codificato decodificato, archivi, indicatori, regole e YARA.
- Controlli online facoltativi (solo nomi di dominio, IP e impronte: RDAP, posizione dei server, VirusTotal con chiave). «Nel fascicolo» conserva il campione in sola lettura nella pratica e lo annota nel registro; poi grafo, mappa e Scambio CTI. In 5 lingue, con la guida «?».
- Corretto: il contatore delle voci del fascicolo impediva la traduzione delle etichette.

#### HORUS: linea del fronte, avvisi di viaggio, zone di guerra e crisi
- Tre livelli nuovi nel gruppo «Geopolitica e conflitti» (spenti di serie, legenda con la scala dei colori), in 5 lingue con la guida «?».
- **Linea del fronte**: Ucraina da DeepStateMap (occupato, zona grigia, liberato di recente, direzioni d'attacco). Fonte di una parte, lo dice il fumetto; non si mostrano posizioni delle unità né «territori» con etichette politiche.
- **Avvisi di viaggio**: livelli ufficiali di USA, Canada e Germania su una scala comune; dal fumetto la **scheda della Farnesina** (frase sullo sconsiglio dei viaggi e notizie «Ultima ora» di Viaggiare Sicuri).
- **Zone di guerra e crisi**: indice calcolato da HORUS con regole fisse e spiegate (governi che sconsigliano ogni viaggio, notizie di scontri delle ultime 24 ore, ACLED se attivo, zone contese, fronte). Non è una classificazione ufficiale.

#### HORUS: telecamere di DriveBC (Canada)
- Il livello Telecamere aggiunge le ~1050 webcam stradali ufficiali della Columbia Britannica (DriveBC, senza chiave, immagine diretta): ~11 800 telecamere in tutto. Valutate e scartate: Transport for NSW (le immagini non vengono servite ai programmi) e le piattaforme 511 di Ontario, Alberta, Idaho e Georgia (serve una chiave).

#### HORUS Bollettini CERT: CSIRT Italia e ACSC attivi
- **CSIRT Italia** ora arriva dal feed ufficiale pubblicato dal portale ACN, e **ACSC** (Australia) dai suoi feed di avvisi e advisory. CISA e CCN-CERT restano «da verificare»: rifiutano ancora le richieste dei programmi e HORUS non aggira il blocco.

#### Gestione dischi: cancellazione certificata
- Nuovo pulsante **«Cancellazione certificata»** (anche `nxs-disks cancella`): cancella un disco in modo che i dati non siano recuperabili, secondo **NIST SP 800-88 rev. 1**. Metodi proposti in base al disco: **sovrascrittura completa con verifica** (Clear), **ATA Secure Erase** normale o avanzato per i SATA, **formattazione sicura NVMe** (Purge). Su SSD e chiavette la sola sovrascrittura è dichiarata «Clear».
- Il disco di avvio della live, la persistenza e i dischi con partizioni montate o in swap **non compaiono**; l'aiuto da root `nxs-cancella-disco` ripete tutti i controlli al momento del clic. Per procedere si **riscrive il numero di serie** del disco e si indica l'operatore.
- Verifica a campione (1, 10 o 100%) con confronto prima/dopo; **attestato** HTML stampabile con spazi per le firme + JSON firmato con la chiave Ed25519 della postazione, salvato in `attestati-cancellazione/` della pratica aperta e annotato nel registro con l'impronta SHA-256. `hdparm` e `nvme-cli` si installano con un clic solo se servono.

#### Assistente IA: propone ed esegue col tuo sì
- Nuova finestra di **conversazione** (menu → Assistente IA, «Apri la conversazione» da Super+A, `nxs-ai finestra`): ogni comando proposto ha un **semaforo** (verde si può eseguire, arancio usa la rete, rosso bloccato con il motivo) e i pulsanti **Esegui**, **Modifica**, **Scarta**; nulla parte senza il tuo clic.
- **Modalità di esecuzione** (pulsante «Esecuzione» o Impostazioni): **Spenta** (predefinita, solo consigli), **Con perimetro** (solo comandi locali o verso il perimetro della pratica aperta o quello generale), **Libera** (anche senza pratica, per esempio nel tuo laboratorio). I comandi distruttivi restano sempre bloccati. Sostituisce la vecchia scelta «IA» nel Perimetro autorizzato.
- Con una pratica aperta l'IA ne conosce tipologia, perimetro, host e reperti già trovati. L'uscita si salva in `risultati/ia/`, i file prodotti restano nella pratica e ogni lancio entra nel suo registro (origine «ia»): arrivano a relazione e mappa.
- Gli strumenti del catalogo partono come dal menu (container, Kali, sandbox); se uno manca compare **«Installa»**. I comandi generici girano nella sandbox dell'IA, con la sola cartella dei risultati scrivibile e la rete solo se serve.
- **Interrompi** per i comandi lunghi; a fine comando l'IA riassume e propone il passo successivo; **Fine** chiude il giro.
- Perimetro: i file `.jsonl` (per esempio `nuclei -o x.jsonl`) non vengono più scambiati per domini.

#### Mappa dell'incarico
- Nuovo pulsante **«Mappa dell'incarico»** nella Relazione di pentest e nella scheda della pratica (anche `nxs-relazione mappa`): host, servizi, reperti e credenziali dell'incarico disegnati come grafo, con l'incarico al centro.
- Colore dell'host = reperto più grave; host fuori dal perimetro con il bordo rosso tratteggiato; clic per i dettagli, doppio clic su un host per l'elenco dei suoi reperti; filtri per gravità, servizi e credenziali; zoom e trascinamento.
- Pagina HTML che funziona senza rete, salvata nella cartella della relazione della pratica e annotata nel registro con l'impronta SHA-256. Falsi positivi esclusi, password mascherate. Testi in 5 lingue.

#### Pratiche: clienti e commesse
- Nuovo archivio **Pratiche** (menu, Centro di Controllo, indicatore nella barra, `nxs-pratiche`): il cliente si inserisce una volta, ogni cliente può avere più pratiche di tipologie diverse (Pentest, Red Team, Blue Team / incidente, Forense, Verifica NIS2).
- **Nuova pratica** con tipologie a scelta multipla: una pratica per tipologia, dati comuni scritti una volta sola, perimetro chiesto una volta; le pratiche nate insieme restano collegate.
- **Pratica aperta**: strumenti, container, Kali, procedure guidate, relazione e perimetro lavorano sulla pratica. I terminali nuovi partono nella sua cartella con il numero nel prompt, e gli strumenti di rete digitati a mano finiscono nel suo registro con i file prodotti.
- **Sospendi** (la riprendi dopo) e **Chiudi la pratica** (impronte SHA-256 di tutti i file, sola lettura), **Esporta pacchetto**.
- Il caso forense nasce dentro la pratica Forense. Perimetro autorizzato e Relazione di pentest non sono più tessere a sé nel Centro di Controllo: stanno nella scheda della pratica (le viste e i comandi restano e dicono a quale pratica si riferiscono).

#### Strumenti nuovi collaudati davvero (uno per uno, installati e avviati)
- Corretti dal collaudo: **ntopng** (immagine inesistente; ora cattura via `doas podman` e la pagina web risponde solo su 127.0.0.1:3000), **fail2ban** (comando `fail2ban-client`), **hayabusa** e **capa** (al primo uso scaricano da soli le regole in una cartella fissa: prima non analizzavano nulla), **sigma-cli** (non si installava: dipendenze di compilazione giuste), **cyberchef** (era esposto a tutta la rete locale: ora solo 127.0.0.1:8000), **plaso** (non scriveva in ~/NexusSec-loot), **zeek** (i log restavano nel container).
- **loki** tolto (su Alpine non parte): al suo posto **yara** potenziato, `yara --firme CARTELLA` analizza con le regole pubbliche signature-base (scaricate al primo uso), come faceva loki. Nuova voce **sliver-server** accanto al client nella fase 4 del Red Team.
- Le regole scaricate da hayabusa, capa e yara ora si salvano anche dentro la sandbox degli strumenti (prima la sandbox le avrebbe bloccate).
- **Strumenti di cattura Kali** (darkstat, netsniff-ng, dsniff, driftnet, p0f, tcpflow, mdk4, reaver, wifiphisher, mitm6 e gli altri 20 segnati come privilegiati): ora girano in un ambiente Kali **di root** (`doas podman`), creato solo al primo uso; prima, da podman senza privilegi, non potevano catturare dalle interfacce vere. Gli altri strumenti Kali restano come prima. **unhide** vede i processi veri del sistema. I programmi grafici nei container ricevono il cookie del display (copia in `~/.cache/nxs`, sola lettura).
- Nuova voce **psort** (legge ed esporta le timeline di plaso, stessa immagine) nella fase 4 del Blue Team.
- Binari scaricati dalle release: ora la distro li **prova davvero** prima di dirli installati (gcompat non copre tutta la glibc). **loki** non parte su Alpine (solo glibc): ora lo dice chiaramente.
- Funzionano senza modifiche: suricata, snort, aide, audit, chainsaw, velociraptor, sliver (client).

#### Procedure guidate: di nuovo modificabili
- Pulsante **«Modifica»** su ogni procedura guidata, comprese quelle già pronte della distro (prima non c'era nessun modo di aprirle nel costruttore).
- Modificando una procedura della distro se ne salva una copia personale che la sostituisce; l'originale resta e si torna indietro con **«Ripristina originale»**. Il costruttore si apre con i testi nella lingua in uso.

#### Profili Red Team e Blue Team
- Due nuovi profili nel selettore: **Red Team** (attacco autorizzato) e **Blue Team** (difesa e risposta), con colore, sfondo, icone, temi e logo propri.
- Il menu dei due profili è diviso in **fasi numerate** nell'ordine di lavoro (Red: perimetro, scopri, entra, Active Directory, controllo e movimento, password, relazione; Blue: guarda la rete, cerca negli eventi con Sigma, rispondi, analizza, verifica l'integrità, rapporto e avvisi), con Perimetro, Relazione, Casi forensi, Presidio NIS2 e HORUS dentro la fase giusta.
- 16 strumenti nuovi nel catalogo: suricata, snort, zeek, ntopng, chainsaw, hayabusa, sigma-cli, loki, velociraptor, capa, cyberchef, plaso, aide, audit, fail2ban, sliver.
- Attivare Red Team o Blue Team **non installa nulla**: ogni strumento si scarica solo quando lo apri (pacchetto Alpine, container o binario ufficiale).

#### Perimetro autorizzato
- Nuova impostazione nel Centro di Controllo (**Perimetro autorizzato**, anche dal menu Strumenti): incarico, committente, autorizzazione, periodo, orario, reti, domini ed esclusioni.
- Due scelte indipendenti, per gli **strumenti** e per l'**assistente IA**: **nessun limite** (come prima) oppure **solo nel perimetro**. Con il limite acceso un comando verso un bersaglio fuori perimetro, escluso o fuori periodo/orario viene bloccato e il motivo finisce nel registro degli incarichi.
- Vale per il menu, `nxs-tool`, l'arsenale Kali, gli strumenti di rete digitati in terminale e i comandi proposti dall'IA. Le esclusioni si rispettano anche con `--exclude` nel comando.
- Comando `nxs-perimetro` (stato, limite, prova, importa/esporta), guida offline con «?».

#### Relazione di pentest automatica
- Nuova finestra **Relazione di pentest** (Centro di Controllo, `nxs-relazione`): legge i risultati salvati in NexusSec-loot (nmap/masscan con vulners, nuclei, naabu, httpx, nikto, sslscan, wpscan, hydra), unisce lo stesso problema visto da più strumenti e ordina i reperti per gravità (CVSS).
- Revisione dei reperti: confermato, falso positivo, da verificare, con nota.
- Relazione HTML in 5 lingue: copertina con l'incarico del perimetro, sintesi, piano di rimedio con scadenze, reperti con prova, rimedio, riferimenti e fonti con impronta SHA-256, inventario di host e servizi, credenziali deboli (mascherate), attività dal registro. Ogni relazione finisce nel registro con la sua impronta.

#### HORUS: Bollettini CERT
- **Avvisi dei CERT nazionali** in una finestra a parte (scheda Feed e scheda Minacce): CERT-AgID, CERT-EU, CERT-FR, CERT-Bund, NCSC, INCIBE-CERT, CCCS, JPCERT/CC, con filtri per Paese, gravità, periodo e ricerca.
- Per ogni bollettino: testo traducibile, CVE citate con «sfruttata in attacchi reali» (CISA KEV) e probabilità EPSS, indicatori nello Scambio CTI.
- **Livello «Bollettini CERT»** sulla mappa, a scelta (spento di serie): un anello per Paese, colore = gravità, grandezza = quanti bollettini in 7 giorni.
- CSIRT Italia, avvisi CISA, CCN-CERT e ACSC «da verificare»: rifiutano le richieste automatiche e non vengono aggirati.

#### HORUS: reti Wi-Fi e celle telefoniche
- Nella scheda GEOINT, **«Reti Wi-Fi e celle telefoniche»** apre una finestra a parte: profili Wi-Fi da un disco o un'immagine (Windows, Linux, Android, macOS, senza leggere le password), scansioni del gadget ESP32, di WiGLE o di Kismet, ricerca su WiGLE con la tua chiave.
- **Celle telefoniche** da OpenCelliD: un Paese alla volta, con la dimensione mostrata prima di scaricare; poi tutto senza rete. Ricerca di una cella con MCC, MNC, LAC e ID.
- Motivo obbligatorio nel registro, prove con impronta, fascicolo, grafo e **sorveglianza** della rete nella sala operativa.
- Livelli **«Reti Wi-Fi»** e **«Celle telefoniche»** sulla mappa, a scelta (spenti di serie). Chiavi WiGLE e OpenCelliD nel Centro di Controllo → Canali dati di HORUS.

#### Presidio NIS2 (nuovo)
- Nuovo strumento **Presidio NIS2** (menu Strumenti, barra, Centro di Controllo): aiuto per la conformità alla direttiva NIS2, solo letture, in 5 lingue.
- **Controlli di base** sulla rete locale con inventario dei dispositivi e **autovalutazione** delle misure (codici delle specifiche di base ACN, determinazione n. 379907/2025), con «come rimediare» per ogni esito.
- **Perimetro** su Internet: SPF/DMARC, certificati, sottodomini, porte e vulnerabilità esposte, domini simili; novità segnalate e controllo automatico giornaliero facoltativo.
- **Notifiche**: termini NIS2 (24 ore, 72 ore, un mese) e GDPR, criteri di incidente significativo, valutazione GDPR, bozze in italiano da inviare a mano, registro delle violazioni a righe concatenate.
- **Rapporto** HTML per direzione e audit.

#### Casi forensi: Primo intervento e Linea temporale
- Nuova scheda **Primo intervento**: chiavetta con gli script di raccolta (Windows e Linux, solo letture) per un computer acceso e sospetto; importazione nel caso con verifica delle impronte, **elementi da guardare** spiegati, indicatori (anche STIX/MISP da HORUS), esportazione STIX e incidente aperto nel Presidio NIS2.
- Nuova scheda **Linea temporale**: un'unica cronologia UTC di file delle immagini, browser e primo intervento, con filtri ed eventi segnati che finiscono nella relazione.
- L'analisi legge ora **ogni partizione** dell'immagine (prima un disco intero con tabella delle partizioni non dava nessun file).
- **Correzione importante**: lo sleuthkit di Alpine non legge le immagini E01, quindi l'analisi delle acquisizioni non trovava nulla. Ora la E01 viene aperta in sola lettura con ewfmount (o, se non si può, copiata in raw quando c'è spazio), e tutto resta nella catena di custodia.
- `nxs-case <cartella>` apre direttamente un caso.
- Se nella live mancano sleuthkit o libewf (non preinstallati; il profilo Forensics non portava libewf), Casi forensi lo dice e **«Installa i motori»** li prende dal supporto di avvio, anche senza rete.
- Colori degli esiti (Presidio, Casi forensi) a toni medi, leggibili anche con le skin chiare.

#### Guide offline e manuale senza rete
- Pulsante **«?»** nelle finestre di Presidio NIS2 e Casi forensi: apre la guida offline, nella lingua attiva (5 lingue), alla sezione della scheda in uso.
- Il **manuale completo** si legge anche senza rete: menu → «Manuale di NexusSec».

---

## v2026.12.12

#### Avvio da chiavetta sui portatili
- **Corretto il blocco a «Mounting boot media»** su alcuni portatili (visto su un HP 15s con processore Intel di 12ª generazione): la batteria mandava al sistema un flusso continuo di segnalazioni e la fase di avvio che aspetta la chiavetta non finiva mai. Il driver della batteria ora si carica solo dopo l'avvio; livello e avvisi di batteria scarica funzionano come prima.

#### Portatile con monitor esterno
- **Coperchio chiuso con un monitor collegato**: il desktop passa tutto sul monitor esterno e il salvaschermo non parte più. Senza monitor esterno, chiudere il coperchio blocca lo schermo come prima.
- **La barra in basso non sparisce più**: se si chiude per un errore, riparte da sola entro un secondo (prima bisognava cambiare profilo e tornare indietro). Gli errori finiscono in `~/.cache/nxs/panel.log`.

#### Desktop e file manager nuovi
- **File manager e desktop nostri** (`nxs-files`, scritti in Python come il resto della distro) al posto di PCManFM, che è stato tolto dalla ISO x86_64 insieme alle sue librerie.
- **Icone del desktop dove le metti**: trascinandone una, le altre non si riordinano più da sole e l'icona compare subito nella nuova posizione, senza dover cliccare altrove.
- **Allineamento automatico a scelta**: tasto destro sul desktop → *Icone del desktop* → *Allinea automaticamente*.
- **Aggiungi al desktop**: nel menu della barra, tasto destro su un'applicazione, una voce o uno strumento del catalogo → *Aggiungi al desktop*. Se l'icona c'è già non viene duplicata.
- Sfondo e icone cambiano subito al cambio di profilo o di aspetto, senza riavviare il desktop.
- Nel file manager, tasto destro su un file → *Pulisci metadati (MAT2)*, come prima.
- Super+E e le cartelle aperte dagli altri programmi usano il nuovo file manager; tutto in cinque lingue.

---

## v2026.12.11

#### Kernel 7.3 e Raspberry Pi
- **Kernel Linux 7.3.8** (l'ultimo LTS di Alpine) sulle immagini x86_64 e aarch64, al posto del 6.18.55. Firmato per il Secure Boot come prima; collaudati avvio BIOS/UEFI, persistenza e installazione su disco.
- **Raspberry Pi: l'immagine ora si avvia.** Fino alla v2026.12.06 mancavano i file con cui il Raspberry parte (firmware `start*.elf`/`bootcode.bin`, `config.txt`, `cmdline.txt`) e gli overlay: la microSD non poteva avviarsi. Kernel Raspberry aggiornato al 6.18.66. Immagine compressa più piccola (470 MB invece di 541).
- Nuovo `build-alpine/kernel-swap.sh`: cambia solo il kernel di un'immagine, in un minuto, senza rifare la build da zero; `build-alpine/rpi-avvio.sh` aggiunge i file di avvio del Raspberry (anche nella build completa, se mancano).
- Il collaudo automatico registra la versione del kernel che ha girato.

#### HORUS: fonti più affidabili
- **Mappa**: con la finestra più larga del planisfero ai bordi comparivano riquadri grigi con la scritta «Map data not yet available». Ora fuori dal mondo resta lo sfondo scuro.
- **Una sola richiesta per fonte**: i dati dei layer sono condivisi fra tutte le finestre e le pareti della sala operativa. Prima ogni finestra riscaricava tutto, e alcune fonti rispondevano «troppe richieste» (429). Se una fonte non risponde, resta l'ultima copia buona e HORUS non la riprova a raffica.
- **Ransomware, server C2 e blackout di Internet** non dipendono più da un servizio esterno per le coordinate dei Paesi (spesso bloccato): usano i dati già inclusi nella distro.
- **ISS sempre sulla mappa**: se il servizio della posizione non risponde, HORUS la calcola dall'orbita (dati CelesTrak), come per gli altri satelliti.
- Traduzioni completate (nomi delle origini nella lista dei gruppi, nomi propri); icona di HORUS nella scheda del browser.

#### Assistente IA: modelli locali aggiornati
- Nuova famiglia **Qwen3.5** nella lista del Centro di Controllo: 0.8B e 2B (PC da 4 GB), 4B (8 GB), 9B (12 GB, legge anche le immagini). Restano i MoE gpt-oss 20B e Qwen3 30B-A3B per i PC da 16-32 GB.
- Gemma 4 e Qwen4 non sono in lista: richiedono un ollama più recente di quello disponibile in Alpine (0.17.7).

#### Tor
- Bridge integrati (obfs4, snowflake, meek) aggiornati all'elenco ufficiale di Tor.

---

## v2026.12.06

HORUS diventa una sala operativa: gruppi di attaccanti con le tecniche MITRE ATT&CK, una parete per ogni schermo, sorveglianze con allarmi, più postazioni in rete locale, interfaccia in cinque lingue. In più: prove difendibili, rapporto professionale, grafo d'indagine con pivot, canali dati (gratuiti, con chiave, a pagamento facoltativi), scambio CTI col SOC, lavoro di squadra con ruoli, nuovi livelli geopolitici, scheda persona/gruppo, e un'interfaccia molto più semplice con guida per principianti.

#### HORUS più semplice
- **«Da dove comincio?»** alla prima apertura: quattro strade (un sito o un IP · una persona, un gruppo o un'azienda · un luogo · lavorare in squadra) che aprono la scheda giusta. Si riapre dal pulsante **?**.
- **Passi numerati** in cima alle schede: il passo da fare è acceso, quelli fatti diventano verdi; un clic porta al punto giusto. Le opzioni per esperti restano, chiuse sotto «Opzioni avanzate».
- **Chiavi in un solo posto**: Centro di Controllo → *Canali dati di HORUS* (in HORUS: Impostazioni → *Gestisci*).
- **Guida per principianti** (pulsante **?**) in cinque lingue, nella lingua di HORUS: percorsi passo passo, glossario delle sigle con esempi (TLP, ASN, IOC, codice dell'Ammiragliato…), prove, rapporto, squadra, fonti, regole e privacy.

#### Icone e simboli sempre visibili
- La live non aveva un font emoji: in HORUS (lingua, report, riquadro d'avvio, mappe…) e in altre finestre molte icone dei pulsanti restavano **vuote**. Ora c'è un font emoji di sistema ridotto (Noto Color Emoji, OFL) con i simboli usati da NexusSec e tutte le bandiere: ~450 KB invece di ~10 MB.
- HORUS, **Assistente**: il riquadro del contesto, la domanda e la scelta del dossier hanno ora lo stesso aspetto degli altri campi (prima comparivano come campi bianchi di sistema).
- Il suono di prova del lettore musicale è ora in Ogg Vorbis (23 KB invece di 600 KB); immagini PNG ricompresse senza perdita.

#### HORUS: lingue, parete, mappa delle minacce
- **Cambio di lingua completo**: prima, dopo il primo cambio, molti testi (per esempio i pulsanti *Una persona* / *Un gruppo* nel tab Social) restavano nella lingua precedente. Ora tutto si ritraduce, anche passando più volte da una lingua all'altra; aggiunte ~190 frasi che mancavano (risultati della scheda persona/gruppo, nomi dei Paesi, livelli, sala).
- **Parete**: pulsante **✕ Esci** sempre visibile nella modalità parete (prima solo Esc/F) e **✕ Chiudi** che chiude solo la finestra della parete della sala operativa, lasciando HORUS aperto com'era (prima «Apri qui» trasformava la finestra principale in parete e chiuderla spegneva HORUS). *Apri in una finestra* apre la parete come finestra normale (ingrandita, con la X); *▶ Avvia* resta a tutto schermo, una per monitor. Ogni riquadro ha il suo **✕** in alto a destra (prima si poteva togliere solo da *✎ Sistema*) e il menu *Aggiungi un riquadro* non è più coperto dai comandi della mappa. Il lettore delle notizie ha la testata su due righe: ✕ e titolo sempre visibili, azioni sotto (prima il ✕ usciva dal riquadro).
- **Mappa delle minacce**: un clic su un cerchio apre un fumetto con i gruppi di quel Paese (un tocco apre la scheda) o, nella scheda di un gruppo, *Altri gruppi che colpiscono questo Paese* / *da questo Paese*. Prima il clic non mostrava nulla.
- **Tasto destro**: solo Copia/Incolla/Seleziona tutto; niente più *Ispeziona elemento* (strumenti di sviluppo solo con `NXS_HORUS_DEBUG=1`).

#### HORUS: prove difendibili (A1)
- Ogni risposta delle fonti è salvata così com'è, con **impronta SHA-256**, ora UTC e uscita (Tor o diretta), in una **catena di custodia** concatenata.
- *Verifica tutto*, **pacchetto prove** ZIP verificabile anche senza HORUS, **cattura pagina** (HTML, WARC, intestazioni, testo, risorse, schermata), marca temporale esterna RFC 3161 facoltativa (invia solo l'impronta).

#### HORUS: grafo d'indagine con pivot (A2)
- Da ogni nodo una nuova ricerca (DNS, certificati, RDAP, URLScan, GEOINT, PTR, RIPEstat, email, social), ognuna con le sue prove e nel fascicolo; nodi a mano, note, colori, unisci/separa.

#### HORUS: rapporto professionale (A3)
- Voto di ogni voce col **codice dell'Ammiragliato** (proposto da HORUS, confermato dall'analista), modelli completo/breve/tecnico, classificazione e TLP, PDF A4 in cinque lingue con metodo, limiti, conclusioni e prove.

#### HORUS: canali dati e ricognizione profonda (A4)
- Nuova tessera del Centro di Controllo **Canali dati di HORUS** con quattro gruppi: gratuite · con chiave personale (AbuseIPDB, OTX, VirusTotal, GreyNoise, SecurityTrails, OpenSanctions, OpenCorporates, aisstream…) · **a pagamento, spente di serie** e in un riquadro separato (Shodan, Censys, WhoisXML, AIS satellitare) · piattaforme dell'organizzazione (MISP, OpenCTI, TAXII). Per ognuna: a cosa serve, passi per avere la chiave, limiti, *Verifica*. Testi nella lingua della distro.
- **Ricognizione profonda**: un dominio, IP, email, nickname, URL o ASN interrogato su tutte le fonti attive insieme; *Tutto nel grafo*, *Tutto nel fascicolo*.

#### HORUS: scambio CTI (A5)
- Importa file STIX, eventi MISP o elenchi di indicatori (anche trascinandoli), raccolte **TAXII 2.1**, **MISP**, **OpenCTI**, con avviso per TLP:AMBER/RED; porta gli indicatori su mappa, grafo, sorveglianze o fascicolo. Esporta in STIX 2.1; invio a MISP solo dopo conferma esplicita.

#### HORUS: squadra con ruoli (A6)
- Chi si unisce alla sala aspetta l'approvazione della postazione principale, che assegna un ruolo: **osservatore**, **analista**, **responsabile**.
- **Fascicolo di squadra**: ogni voce col nome di chi l'ha scritta; le voci tolte restano barrate con chi e perché.

#### HORUS: nuovi livelli (A7)
- **Scontri dalle notizie** (GDELT, ultima ora), **conflitti verificati ACLED** (accesso gratuito: HORUS salva solo il permesso, mai la password), **zone contese**, **porti** del mondo, telecamere del Québec, **AIS satellitare** a pagamento facoltativo.

#### HORUS: scheda persona / gruppo (A8)
- Dalla scheda Social: si scrive quello che si sa (anche un solo dato: nome, nickname, email, telefono, sito, foto) e HORUS cerca tutto insieme: Wikidata, notizie, profili social, violazioni dell'email, prefisso del telefono, dominio; per gruppi e aziende il **registro mondiale GLEIF** con la capogruppo e i gruppi di minaccia conosciuti; con chiave gratuita **OpenSanctions** (sanzioni e PEP) e **OpenCorporates** (registri e cariche).
- Ricerche web pronte, nickname possibili da nome e cognome, **ricerca inversa della foto** (Google Lens, Yandex, Bing, TinEye).
- Il **motivo della ricerca è obbligatorio** (GDPR): finisce nel registro degli incarichi e nel fascicolo.

#### HORUS: attori delle minacce
- Nuova scheda e vista **Minacce**: 1650 gruppi (APT, criminalità, ransomware, hacktivisti) con ricerca per nome, alias, malware o Paese, filtri e quattro domande pronte (*Chi colpisce l'Italia?*, *Gruppi ransomware attivi*, *Chi colpisce la sanità?*, *Novità recenti*).
- Scheda del gruppo: origine e Paesi colpiti sulla mappa con gli archi, settori, tecniche **MITRE ATT&CK** per tattica con la descrizione ufficiale, malware e fonti; collegamenti a quello che HORUS vede ora (vittime ransomware recenti, server di comando attivi); *Aggiungi al fascicolo*, *Mostra nel grafo*, *Notizie*, *Avvisami se torna nelle notizie*.
- Dai fumetti di ransomware e server C2 un clic apre la scheda del gruppo.
- Dati MISP Galaxy (CC0) + MITRE ATT&CK® (© The MITRE Corporation) + Wikidata (CC0) dentro la distro (421 KB): **funziona offline**; *Aggiorna i dati* scarica le versioni nuove (~59 MB, con conferma).

#### HORUS: sala operativa
- **🖥 Sala operativa**: HORUS trova gli schermi e propone una **parete per schermo** (Minacce, GEOINT, Notizie e Social, Analisi); si avvia con un clic, si cambia trascinando, le disposizioni si salvano con un nome e possono riaprirsi all'avvio (`nxs-horus --nosala` per saltarla). Riconosce gli schermi duplicati.
- **Pareti a riquadri** a tutto schermo: mappa, allarmi, situazione cyber, gruppo in primo piano, notizie, orologi del mondo, coda dell'analista, fascicolo aperto, terremoti, vittime ransomware, sorveglianze; riquadri da aggiungere, spostare, ingrandire, togliere; pareti nuove.
- **Pareti collegate**: una selezione su una parete (gruppo, punto, notizia) fa reagire le altre; ogni parete si può scollegare.
- **Coda dell'analista** con **➜ Passa all'analista** su allarmi, schede dei gruppi e fumetti della mappa: *Prendo io*, nota, *Al fascicolo*, *Fatto*.
- **Sorveglianze con allarmi** composte con una frase (*Avvisami se…*): nuova vittima ransomware, parola nelle notizie, terremoto forte, aereo nell'area disegnata, IP o dominio nei feed delle minacce, porta tra le più attaccate. Controllo ogni 5 minuti, avvisa solo dei casi nuovi: notifica sul desktop, suono, parete che lampeggia, campanella con il numero.
- **Più postazioni in rete locale** (spento di serie): codice di 6 cifre che cambia ogni 10 minuti, connessione cifrata TLS con impronta del certificato fissata, le postazioni unite possono **solo guardare**, porte del firewall aperte solo mentre la condivisione è accesa.

#### HORUS: lingue
- Tutta l'interfaccia in **italiano, inglese, francese, spagnolo e tedesco**; segue la lingua di NexusSec anche al volo, il pulsante 🌐 la cambia solo per HORUS.

---

## v2026.12.05

Nuovo Centro di Controllo più sobrio e ordinato, lockdown del kernel con Secure Boot, stato della catena di avvio nel pannello, rifiniture grafiche.

- **Centro di Controllo rinnovato**: stile sobrio (sfondo scuro uniforme, tessere sottili, colore del profilo attenuato solo dove serve), **ricerca** in alto (Invio apre la prima voce trovata), ogni voce con una **riga di descrizione**, sezioni riordinate (Profilo e aspetto · Sistema · Rete e dispositivi · Sicurezza e privacy · Personale e strumenti) e nomi più chiari, uguali nella tessera e nel titolo della finestra (es. «Risorse del sistema», «Blocco schermo», «Protezione e privacy»). Le sette voci sull'aspetto (tema coordinato, tema GTK, stile e bordi delle finestre, sfondo, pannello, menu del tasto destro) sono riunite in **una pagina «Aspetto»**, dove si sceglie anche lo stile del Centro di Controllo: *Sobrio* (predefinito) o *NexusSec HUD* (quello di prima). Lo stile sobrio colora solo l'aspetto scuro predefinito: con un tema coordinato i colori sono quelli del tema, come prima.
- **Icone del desktop coordinate con ogni skin**: ogni tema coordinato ha le sue icone nel colore esatto della skin (prima si prendeva il colore di profilo più vicino: con Nord, Solarized, Grigio scuro, Alto contrasto, Nero e Bianco non erano in tono); sulle skin chiare il disegno interno è scuro per restare leggibile. Il cambio di colore delle icone ora avviene sempre al primo colpo, anche alternando profili e temi coordinati.
- **Menu del tasto destro e Alt+Tab nei colori della skin**: con un tema coordinato anche il menu del desktop (iconette comprese) e il selettore delle finestre prendono i colori della skin (prima restavano in quelli del profilo).
- **Tema coordinato «Chiaro» rifinito**: testi blu come la barra (prima quasi neri) e uno **sfondo chiaro** abbinato (prima era scuro e sembrava non cambiare). Cambiando skin lo sfondo si aggiorna **subito**: il desktop si riavvia solo se cambia davvero il colore delle icone.
- **Lockdown del kernel con Secure Boot**: se il PC si avvia con Secure Boot attivo, il kernel passa in modalità *lockdown integrity* (come Ubuntu e Fedora): niente moduli senza firma, niente scrittura diretta su memoria e porte hardware (`/dev/mem`, MSR), niente kexec non firmato né ibernazione. Tutti i moduli della distro sono firmati, quindi i driver funzionano come prima. Senza Secure Boot non cambia nulla; per strumenti che lavorano a basso livello sull'hardware (chipsec, flashrom…) si avvia con Secure Boot spento.
- `nxs-update stato` e il pannello «Aggiornamenti» mostrano anche **Secure Boot**, **lockdown** e **dm-verity**.
- I pulsanti **disattivati** si riconoscono con ogni skin e stile (prima sembravano cliccabili).
- Schermata di avvio: l'**edizione** si legge meglio ed è sempre quella della versione installata.

---

## v2026.11.29

Sistema installato più sicuro e aggiornabile (aggiornamenti A/B con ritorno automatico, dm-verity, Secure Boot, aggiornamento online firmato), bridge Tor che funzionano senza rete, HORUS con telecamere in Italia ed Europa e meteo.

#### HORUS: meteo e qualità dell'aria
- Nuovo gruppo **Meteo e aria**, senza chiavi: **Meteo** (Open-Meteo: temperatura, vento con direzione, raffiche, pioggia e cielo su una griglia mondiale, ogni ora); **Radar pioggia** (RainViewer, precipitazioni in corso ogni 10 minuti); **Qualità dell'aria** (Open-Meteo Air Quality / CAMS: indice europeo e USA, PM2.5, PM10, ozono, NO2). Anche nella vista "Disastri e clima".

#### HORUS: chiavi facoltative e telecamere in Europa
- Nuova sezione **🔑 Chiavi facoltative** nelle Impostazioni, con guida passo passo e pulsante **Verifica**: **NASA FIRMS** (incendi satellitari VIIRS quasi in tempo reale; senza chiave resta NASA EONET) e **YouTube** (video pubblicati vicino a un luogo, 100 ricerche al giorno con contatore). Le chiavi restano in `~/.config/nxs` e non vengono mai inviate alla pagina.
- Telecamere senza chiave da **~8 000 a ~10 000**: nuove reti **DGT Spagna** (~1 980), **Italia**: Open Data Hub Alto Adige/Trentino/Alpi (~1 300, licenza CC0) e **A22 Autobrennero**, **Vegagerðin Islanda** (~500), **TD Hong Kong** (~1 000).
- Tolta **Ontario 511**: ora richiede una chiave sviluppatore (come tutte le reti 511 nordamericane).

#### Sistema installato: aggiornamenti A/B, dm-verity e Secure Boot
- **Aggiornamenti A/B con ritorno automatico**: `nxs-update da /dev/sdX` (chiavetta con la nuova versione) o `nxs-update da file.iso` scrive il nuovo sistema nello slot libero e lo verifica; lo slot in uso non viene toccato. Al riavvio la nuova versione è «in prova»: se l'avvio riesce si conferma da sola, se non parte per 3 volte GRUB torna da solo alla versione precedente. Anche `nxs-update stato` e `nxs-update torna-indietro`, più la voce «altra versione» nel menu di avvio. I dati cifrati restano gli stessi.
- **Aggiornamento online firmato**: `nxs-update controlla` dice se c'è una versione nuova; `nxs-update online` la scarica nella parte dati cifrata (riprende se si interrompe), verifica che il file delle impronte sia **firmato dalla chiave di release NexusSec** (impronta fissata nella distro) e l'impronta della ISO, poi la installa nello slot libero come sopra.
- **Pannello «Aggiornamenti»** nel Centro di Controllo (sezione Sistema): stato degli slot e versioni, *Cerca aggiornamenti* / *Scarica e installa*, *Aggiorna da una chiavetta* (scelta da elenco), *Torna alla versione precedente*. Se c'è stato un ritorno automatico compare un avviso anche sul desktop.
- **dm-verity**: ogni blocco del sistema viene verificato dal kernel mentre lo legge; un sistema alterato o rovinato non si avvia. Verificati anche i moduli del kernel (modloop).
- **Secure Boot**: lo shim firmato Microsoft avvia il GRUB di NexusSec, firmato con la nostra chiave; GRUB verifica le firme di configurazione, kernel, initramfs e radice dm-verity. La chiave si registra **una volta** in MokManager al primo avvio (file `NexusSec-SecureBoot.cer` sulla partizione NXSEFI).
- Con una chiavetta inserita all'avvio, il sistema installato non ne usa più i moduli: resta montato solo lo slot verificato.

#### Bridge Tor integrati (funzionano senza scaricare nulla)
- Nuovi pulsanti **obfs4 / snowflake / meek** nella finestra *Bridge* (Centro di Controllo → Privacy) e comando `nxs-anon bridges builtin <tipo>`: sono i bridge **ufficiali di Tor Browser**.
- Il trasporto **lyrebird** (pacchetto Alpine originale, firmato) è ora **dentro la distro** (preinstallato nella ISO x86_64): i bridge funzionano anche dove Tor è bloccato fin dal primo collegamento, senza dover prima scaricare nulla in chiaro.
- Oltre a obfs4 e webtunnel ora sono accettati anche **snowflake** e **meek**.
- I bridge valgono anche per il Tor di **browser e HORUS** (`nxs-tor`), non solo per la modalità anonima.
- Corretto: `nxs-anon bridges set` usciva con errore quando la modalità anonima era spenta.

#### Logo nel terminale
- Il logo di `nxs-fetch` è ora l'**emblema vero** (esagono esterno, esagono interno e N) a colori pieni e con i bordi sfumati, nel colore del profilo attivo. Sulla console testuale resta il logo semplice.

#### Guida al primo avvio
- Nuova prima scheda **Guida** nella finestra di benvenuto: sei passi (profilo, strumenti e procedure guidate, HORUS, assistente IA, privacy e anonimato, conservare il lavoro), ognuno con un pulsante che apre subito la funzione. In 5 lingue.

#### Assistente IA
- Modelli per PC più potenti: Qwen3 8B e 14B e i modelli "MoE" **gpt-oss 20B** e **Qwen3 30B-A3B** (qualità da modello grande, veloci anche solo col processore). Il pannello indica la RAM consigliata e avvisa, chiedendo conferma, se il PC ne ha meno.

---

## v2026.11.28.1

Seconda uscita del 28 novembre: anonimato al livello di AnonSurf 6 (e oltre), password di amministratore da una finestrella, immagini firmate.

#### Immagini firmate (GPG)
Il file delle impronte `SHA256SUMS-261128-2.txt` è firmato con la chiave **NexusSec OS Release Signing Key** (`AFA3 88D5 E411 BE57 5422  1E12 C3C4 D5BF A5DD A9BE`), pubblicata sul sito e allegata alla release. Verifica: `gpg --import nexussec-release-key.asc`, `gpg --verify SHA256SUMS-261128-2.txt.asc SHA256SUMS-261128-2.txt`, poi `sha256sum -c SHA256SUMS-261128-2.txt`.

#### Password di amministratore da una finestrella
`doas` chiedeva la password solo da terminale: le azioni lanciate dalla grafica (Centro di Controllo, dischi, HORUS…) fallivano quando la password era attiva. Ora compare una finestrella "Autorizzazione richiesta" con il comando da autorizzare (tre tentativi; con *Annulla* niente altre finestrelle per 30 secondi). Sul sistema installato, dopo lo sblocco dei dati, `doas` chiede la password dell'utente; restano senza domande solo le azioni di tutti i giorni (spegnere, Wi-Fi, luminosità, elenco dischi, stato del firewall, panico). Collaudo: password giusta, sbagliata poi giusta, annulla e azione libera tutti OK.


#### Modalità anonima (confronto con AnonSurf 6 di Parrot)
- **Le connessioni aperte prima dell'attivazione non escono più in chiaro**: fuori da Tor non passa nulla (resta solo il rinnovo DHCP); le vecchie connessioni TCP ricevono un reset e le app si ricollegano via Tor. Collaudo: una connessione aperta prima mandava 8 byte al PC, dopo l'attivazione 0.
- **Nuova identità** (`nxs-anon newnym`, pulsante nel pannello): circuiti Tor nuovi.
- **Verifica anonimato** (`nxs-anon check`, pulsante nel pannello): uscita reale da Tor con l'IP visibile, DNS dentro Tor, kill-switch, connessioni precedenti chiuse, risoluzione nomi, IPv6 bloccato.
- **Anonimo a ogni avvio** (Centro di Controllo): parte appena i dati sono montati (anche dopo lo sblocco della parte cifrata).
- **Bridge obfs4/webtunnel** per le reti che bloccano Tor (Centro di Controllo → *Bridge Tor…*; il trasporto `lyrebird` si installa al primo uso).
- Se un altro Tor usa già la porta 9050 (browser, HORUS), la modalità anonima ora parte lo stesso.

#### Correzioni
- Il firewall (`nxs-firewall`, anche all'avvio) cancellava le regole della modalità anonima lasciando Tor acceso: il traffico sarebbe uscito in chiaro. Ora non le tocca finché l'anonimato è attivo.
- Spegnendo la modalità anonima lo script si interrompeva prima di togliere le proprie regole (mascherato dal firewall che veniva ricaricato).

---

## v2026.11.28

#### Sicurezza
- **Password dell'utente scelta durante l'installazione su disco** (nuova pagina dell'installatore; di serie è la stessa passphrase dei dati). Sul sistema installato non c'è più `nexus/nexus`: la password vale per l'accesso, la console e il blocco schermo, ne viene salvato solo l'hash dentro la parte cifrata e si applica dopo lo sblocco. Cambiandola da *Gestione utenti* resta anche dopo il riavvio.
- **Root bloccato**: prima aveva la password vuota e da Ctrl+Alt+F2 chiunque entrava come amministratore (live e installato). Si amministra con `doas`.

#### Correzioni
- Installazione su disco dopo la copia in RAM: l'installatore non trovava più il kernel ("manca …/vmlinuz-lts") e, corretto quello, il disco installato non si avviava ("Mounting boot media: failed": mancavano `.alpine-release` e l'apkovl). Ora la copia in RAM porta con sé tutto il necessario, l'installatore si rifiuta di partire se manca qualcosa, e si può installare anche dopo aver tolto la chiavetta. Collaudo dell'installazione: BIOS e UEFI OK, password applicata, root bloccato.
- Logo nel terminale (`nxs-fetch`): mostrava sempre «profilo base».
- `nxs-editor --help` mostrava il nome interno del testo invece della frase.

---

## v2026.11.23

Correzioni e rifiniture della v2026.11.22 dopo le prove su chiavetta e in VirtualBox.

#### Aspetto coordinato completo
La skin colora barra, menu e l'interno di tutte le finestre NexusSec (contrasti verificati per ogni skin); con la casella *Coordina* cambiano anche tema delle finestre (macOS chiaro/scuro), sfondo e icone del desktop. Vince l'ultima scelta: cambiando profilo l'aspetto torna al profilo; nella scelta del profilo la casella «Mantieni il mio aspetto» cambia solo menu e strumenti.

#### Avvio
- Avvio rapido dalla chiavetta; a desktop pronto il sistema si copia in RAM in sottofondo e si scambia a caldo, poi un fumetto dice che la chiavetta si può togliere.
- Testo di avvio e poi la splash animata (la splash grafica dall'accensione è stata tolta: in VirtualBox EFI dava schermo nero e poteva coprire la passphrase).

#### Correzioni
- Finestre bianche in VirtualBox e HORUS/browser neri nelle VM: il compositor parte solo con una scheda video vera.
- Pulsante verde del tema macOS a finestra massimizzata (era un cerchio nero).
- Barra: menu col tasto destro come in MATE e solo le finestre del desktop corrente.

---

## v2026.11.22

#### Installazione su disco sicura, con installatore grafico
Icona *Installa su disco* → procedura guidata (controllo della chiavetta, scelta del disco, passphrase, riepilogo con conferma, avanzamento). Funziona **senza Internet** e avvia PC con **BIOS** e **UEFI**. Il sistema sta in una partizione in **sola lettura** e torna pulito a ogni avvio; dati, strumenti scaricati, container, loot e reti salvate stanno in una parte **cifrata LUKS** sbloccata all'accensione. Le impronte dei file copiati vengono verificate. Da terminale: `nxs-install-disco --disco /dev/sdX`. Il vecchio installatore di Alpine senza rete si fermava subito.

#### ISO x86_64 fast-boot
Sistema già installato in un unico file compresso invece di ~600 pacchetti da installare a ogni avvio: ISO più piccola (~690 MB) e circa **700 MB di RAM in più** liberi a desktop pronto. Con almeno 4 GB di RAM il sistema compresso viene copiato in RAM all'avvio (`nxs_toram=yes|no` per forzare).

#### Finestre in stile macOS
Predefinito «macOS scuro» (c'è anche il chiaro) nel colore del profilo: semafori a sinistra, titolo centrato, icona del programma a destra (logo NexusSec sulle nostre finestre), bordi e angoli afferrabili per ridimensionare. Angoli arrotondati e ombre solo con una scheda video vera: nelle macchine virtuali il compositor resta spento (con l'OpenGL software rendeva bianche le finestre in VirtualBox e nere HORUS e il browser).

#### Terminale e barra
Logo del terminale più grande a due toni con versione, profilo, rete, stato dei dati e colori dei profili. Barra in basso come in MATE: tasto destro sul pulsante di una finestra (riduci/ripristina, massimizza, sempre in primo piano, sposta su un altro desktop, chiudi) e solo le finestre del desktop corrente.

#### Altro
- Registro degli incarichi con impronte SHA-256 (`nxs-registro`, *Registro e log*).
- Collaudo automatico esteso all'installazione su disco (BIOS e UEFI), con tempo di avvio e RAM libera, e all'usabilità (programmi principali, strumento dal catalogo, profilo, lingua, finestre web, errori nei log); verifica anche in una VirtualBox vera.
- Logo e materiali grafici in `branding/`.
- Repository ripulito (file di lavoro e prototipi superati).

---

## v2026.11.21

Immagini rigenerate dalla v2026.10.10 aggiornando l'overlay (stesso kernel 6.18.55 e stessi pacchetti).

#### Persistenza sulla stessa chiavetta: funziona
`nxs-persist` propone per prima una piccola partizione `NXSDATA` nello spazio **dopo** la distro: nome predefinito, dimensione a scelta, INVIO per confermare. La distro non viene toccata. Collaudata in VM: creazione, scrittura, riavvio, dati ritrovati e persistenza montata da sola.
Corretti cinque difetti delle versioni precedenti:
- lo spazio libero era calcolato **sopra** la distro (rischio di cancellarla);
- la persistenza risultava "già configurata" senza esserlo;
- le domande non leggevano la tastiera;
- la partizione EFI della chiavetta veniva proposta da formattare;
- le partizioni della chiavetta di avvio non si potevano formattare né montare (ora tramite un loop esatto).

La persistenza **cifrata** ora chiede davvero la passphrase al login.

#### Sistema
- `doas` funzionante: i file di configurazione hanno permessi corretti indipendentemente da dove viene creata l'immagine.
- Gestore dischi:
  - la chiavetta della live e la persistenza non si possono smontare, rimontare o proteggere in scrittura per errore;
  - filesystem ed etichette sono visibili anche da utente;
  - il montaggio non fallisce più su ext4/vfat;
  - l'installatore non propone di formattare partizioni montate o la persistenza.

#### HORUS
- 13 nuovi layer gratuiti e senza chiave: GDACS, eventi NASA, allerte NWS, aurora, radioattività, blackout Internet, ransomware, rete Tor, lanci spaziali, bolidi, aeroporti, attaccanti da honeypot, server di comando di botnet.
- Viste specializzate per più monitor (Cyber, Disastri, Trasporti, Geopolitica) con modalità parete.
- CISA KEV con scheda CVE.
- Il server locale è protetto dalle richieste di altri siti.

#### Altro
- Bluetooth: nome e MAC di ogni dispositivo; quelli senza nome sono nascosti di default.
- `write-usb.sh`: propone la ISO adatta al PC, riconosce schede SD/NVMe e protegge il disco di sistema anche con root cifrata.

Immagini: `alpine-nexussec-261121-x86_64.iso`, `alpine-nexussec-261121-aarch64.iso`, `nexussec-rpi-261121-aarch64.img.gz` (Raspberry: beta, da validare su hardware reale).

---

## v2026.10.10

Release di **correzioni critiche**, dopo le prove su VM VirtualBox.

#### Correzione principale: i tool ora partono (niente crash della sessione)

Sintomo: lanciando un tool del catalogo (es. `enum4linux`) comparivano messaggi
a raffica, la cosa "ciclava" e alla fine si veniva **riportati alla schermata di
login** (la sessione grafica crashava).

Causa a monte: gli **shim** dei tool (uno per ogni voce del catalogo, in coda al
PATH, per poterli lanciare per nome dal terminale) venivano scambiati per il tool
**già installato**. Risultato: il sistema saltava l'installazione ed eseguiva lo
shim, che si richiamava all'infinito (ricorsione) consumando le risorse finché la
sessione X veniva terminata.

Ora un tool non installato risulta correttamente **non installato** (anche il
pallino del menu), e lanciandolo parte la **vera installazione** e poi gira,
senza più crash.

#### Altre correzioni

- **Sandbox bubblewrap affidabile**: il collaudo della sandbox ora usa gli stessi
  identici parametri del lancio reale; se su un kernel la sandbox non è
  utilizzabile, il tool parte comunque **senza sandbox** invece di bloccarsi.
- **User namespace attivati presto all'avvio** (runlevel `boot`, prima del
  desktop): niente più finestra in cui i primi tool lanciati trovavano gli user
  namespace ancora spenti.
- **Installer su disco**: menu a ciclo (non chiude più il terminale) e scelta del
  disco/partizione da **elenco numerato** (niente `/dev/sdX` digitato a mano).
- **Nomi file nel gestore file**: il trattino basso (`_`) non viene più tagliato
  nelle viste a icone/elenco.
- **Diagnostica**: `nxs-diag` mostra ora lo stato di sandbox/user namespace/Podman.

#### Immagini
- **x86_64** — `alpine-nexussec-261010-x86_64.iso` (avvio BIOS + UEFI; PC e VM)
- **aarch64** — `alpine-nexussec-261010-aarch64.iso` (avvio UEFI; VM ARM)
- **Raspberry Pi 4/5** — `nexussec-rpi-261010-aarch64.img.gz` (microSD; scrivi con
  `dd`/Raspberry Pi Imager/balenaEtcher — build da validare su hardware reale)

Verifica: `sha256sum -c SHA256SUMS.txt`

---

## v2026.10.07

Release di **correzioni e robustezza**, costruita dopo le prove su VM VirtualBox.
Raccoglie anche i miglioramenti che erano su master ma non ancora in una ISO.

#### Correzioni importanti

##### I tool già installati ora partono davvero
In VM alcuni tool (es. `enum4linux`) stampavano «sandbox bwrap attiva» seguito da
`bwrap: unshare user ns: No space left on device` e non partivano mai; allo stesso
modo falliva ogni installazione di tool in **container**. Causa a monte: gli
**user namespace** non privilegiati erano disattivati nel kernel della live
(`user.max_user_namespaces=0`) — e sia la sandbox **bubblewrap** sia **Podman
rootless** ne hanno bisogno. Quel messaggio NON riguarda lo spazio su disco: è il
limite dei namespace.

- Ora all'avvio NexusSec abilita gli user namespace (sysctl, con file persistente
  anche per il sistema installato).
- In più, se un kernel non li supporta affatto, il tool viene eseguito **senza
  sandbox** (con avviso) invece di bloccarsi e ripetere all'infinito.

##### Installer su disco più chiaro e a prova di errore
- Il menu di `nxs-install` ora **gira in ciclo**: scegliere «mostra dischi» (o
  qualsiasi voce informativa) non chiude più il terminale di colpo — si torna al
  menu dopo una pausa.
- **Scelta del disco da elenco numerato** (come già faceva la persistenza): per
  «disco intero» e «a fianco» non si digita più `/dev/sdX` a mano (fonte di
  errori), si sceglie un numero. Il supporto di avvio della live è escluso
  automaticamente, con dimensione e modello del disco ben visibili.
- La partizione di **persistenza** (`nxs-persist` senza argomenti) continua a
  proporre i dispositivi a numero, marcando `(consigliato)` le chiavette USB.

#### Già pronti, ora nella ISO

- **Tool dal terminale come dal menu**: digitando il nome di un tool del catalogo
  (anche non ancora installato) parte l'installazione on-demand e poi l'esecuzione,
  esattamente come dalla voce di menu. I comandi non in catalogo restano «not found».
- **Procedure guidate**: al cambio lingua a caldo si aggiorna anche l'intestazione
  interna della finestra; costruttore di procedure personalizzate tradotto (5 lingue).
- **Editor nxs-editor**: grafica rifinita e colori/menu leggibili che seguono il profilo.

#### Immagini
- **x86_64** — `alpine-nexussec-261007-x86_64.iso` (avvio BIOS + UEFI)

Verifica: `sha256sum -c SHA256SUMS.txt`

---

## v2026.09.26

#### Novità principali

##### Browser con le funzioni di Firefox
NexusSec Browser resta anonimo di default (Tor, nessuna traccia locale) e ora ha
anche le funzioni di un browser completo:

- **Traduci pagina**, come in Chrome: il pulsante dopo *Stealth* si illumina
  quando la pagina è in un'altra lingua; la traduzione avviene sul posto,
  mantenendo l'impaginazione, e *Mostra originale* la ripristina. Servizio Google
  (predefinito) o LibreTranslate, anche su un server proprio. In modalità anonima
  anche la richiesta di traduzione passa via Tor.
- **Download** con pulsante e percentuale nella barra; pannello con avanzamento,
  velocità, tempo residuo, *Annulla*, *Apri*, *Mostra nella cartella*.
- **Lucchetto**: stato della connessione, certificato (intestatario, emittente,
  validità, problemi) e **permessi per sito** (microfono e fotocamera, notifiche,
  posizione: *Chiedi / Consenti / Blocca*, con «Ricorda la scelta»).
- **Solo HTTPS**: i link `http://` si provano in `https://`, con una pagina di
  avviso se il sito non lo supporta. Indirizzi IP e reti locali sono esclusi, per
  il lavoro in laboratorio.
- **Antitracciamento**: blocca i tracker di analisi, pubblicità e social caricati
  da altri siti (elenco curato da NexusSec). Popup automatici bloccati.
- **Cronologia** (solo navigazione normale) con suggerimenti nella barra
  indirizzi, insieme ai preferiti.
- Trova nella pagina, stampa / salva come PDF (preselezionata «Stampa su file»),
  salva pagina, sorgente, riapri scheda chiusa, silenzia scheda, riordino delle
  schede trascinandole, ripristino della sessione (opzionale).
- **Scorciatoie di Firefox**: Ctrl+T/W, Ctrl+Maiusc+T, Ctrl+Tab, Ctrl+L, Ctrl+F,
  Ctrl+H, Ctrl+J, Ctrl+P, Ctrl+S, Ctrl+U, Alt+frecce, zoom…
- **Impostazioni**: pagina iniziale, motore di ricerca, cartella download, tema,
  modalità anonima, solo HTTPS, antitracciamento, cronologia, servizio di
  traduzione, cancella dati.
- Tor viene ricontrollato in sottofondo: se all'apertura non è ancora pronto, il
  browser ricollega le schede anonime appena Tor risponde (prima restava
  «Stealth (no Tor)» fino alla riapertura).

##### Desktop
- **Menu del tasto destro**: spazio tra una voce e l'altra e icone della giusta
  misura; l'icona di *Benvenuto e licenze* non è più nera.
- **Traduzioni di sistema**: il menu contestuale delle pagine, i dialoghi GTK
  (file, stampa) e le app del desktop ora sono nella lingua scelta. Si tengono
  solo le 5 lingue di NexusSec, per non occupare memoria.

##### Editor di testo e codice nativo (nxs-editor)
Al posto di pluma ora c'è un **editor tutto nostro** (GtkSourceView 4), portato
da Vesper: evidenziazione della sintassi con scelta del linguaggio, schede,
numeri di riga, minimappa, cerca/sostituisci/sostituisci tutto, vai a riga,
duplica/sposta/commenta riga, stampa, rilevamento delle modifiche esterne, scelta
font e zoom, scorciatoie. Colori e sintassi seguono l'accent del profilo attivo.

##### Procedure guidate tradotte (5 lingue)
Titoli, descrizioni, campi, modalità, opzioni e passi delle procedure guidate
ora sono in it/en/fr/es/de; anche l'interfaccia del modulo è tradotta.

##### Browser — permessi per sito e traduzione a blocchi
- **Permessi per sito** dal lucchetto (microfono/fotocamera, notifiche, posizione:
  Chiedi/Consenti/Blocca, con "Ricorda la scelta"); in modalità anonima tutto negato.
- La **traduzione delle pagine** ora lavora a blocchi (una risposta per testo):
  niente più errori su pagine grandi come Wikipedia.
- Stampa preselezionata su **"Stampa su file"** (PDF nella cartella download).


#### Immagini
- **x86_64** — `alpine-nexussec-260926-x86_64.iso` (avvio BIOS + UEFI)
- **aarch64** — `alpine-nexussec-260926-aarch64.iso` (avvio UEFI; VM ARM)
- **Raspberry Pi 4/5** — `nexussec-rpi-260926-aarch64.img.gz` (microSD; build da
  validare su hardware reale)

Verifica: `sha256sum -c SHA256SUMS.txt`

---

## v2026.09.24

#### Novità principali

##### Login grafico in stile Linux Mint
Uscendo dalla sessione non si finisce più sulla console testuale (dove serviva
digitare `exit`): compare la **schermata di accesso grafica**, ridisegnata sul
modello di Linux Mint:
- barra sottile in alto con nome macchina, lingua della tastiera, rete,
  batteria, data/ora e menu **Riavvia / Spegni**;
- lo **sfondo del profilo attivo** e i suoi colori;
- un riquadro compatto con il nome utente, la password (mostra/nascondi, avviso
  **Bloc Maiusc**) e la freccia per entrare; cambio utente e *Altro utente…*.

Il login compare **prima** del desktop, come con un vero display manager: la
sessione si costruisce solo dopo la password. Al rientro non si ripetono splash,
benvenuto e selettore del profilo.
Credenziali della live: `nexus` / `nexus`.

##### Finestra di benvenuto e licenze
Al primo accesso si apre la **finestra di benvenuto** (stile Mint), sopra il
selettore di profilo: *Primi passi*, *Licenze*, *Uso responsabile*,
*Informazioni*. Chiarisce che NexusSec è AGPL-3.0 e che gli **strumenti
dell'arsenale non sono inclusi** nell'immagine: si scaricano al momento dalle
fonti dei loro autori, alle loro licenze (al primo download `nxs-tool` ne indica
fonte e licenza). Si disattiva con *Mostra all'avvio* e si richiama dal menu.

- I testi delle licenze sono ora **dentro la ISO** (`/usr/share/doc/nexussec/`).
- I pacchetti compilati da NexusSec (bulk-extractor, chkrootkit, dirb, dmitry,
  foremost, medusa, rkhunter, scalpel) contengono le **licenze dei loro autori**
  e i **sorgenti corrispondenti** sono pubblicati su Pages, in
  <https://redrider21.github.io/NexusSec-OS/sources/>.
- `THIRD-PARTY.md` riscritto: contenuto reale dell'immagine, sorgenti e offerta
  scritta, pacchetti compilati, fonti dell'arsenale.

##### Desktop
- **Rotazione dello schermo** (normale, sinistra, destra, capovolto) dal Centro
  di Controllo → Schermi → *Orientamento* o con `nxs-screens rotate`; touch e
  penna seguono la rotazione.
- **Visualizzatore di immagini** integrato (`nxs-viewer`): doppio clic su
  un'immagine; zoom, rotazione, scorrimento nella cartella, imposta come sfondo.
- **Menu del tasto destro** rinnovato: icone, intestazione, font del tema,
  margini e traduzione nella lingua attiva; colori e icone seguono il
  **profilo** anche col tema finestre di base.
- **Terminale**: il prompt compare subito; le cornici del prompt (anche in stile
  Kali/Parrot) e il nome utente prendono il **colore del profilo** attivo.
- I popup del pannello compaiono già al loro posto (niente lampeggio).
- Browser: avviso a fine download; il pulsante del manuale apre direttamente la
  pagina giusta.

##### Localizzazione
Completata in 5 lingue (it / en / fr / es / de) anche per: login, fine sessione,
benvenuto, menu del tasto destro, popup del pannello, lettori audio/video,
registratore, visualizzatore, salvaschermo, blocco schermo, appunti, pulizia
metadati, screenshot, spotlight IA. La data della barra segue la lingua attiva.

##### Correzioni
- **Bluetooth**: i dispositivi che non trasmettono un nome (molti dispositivi
  LE nei dintorni) non compaiono più come MAC nudo ma come "Produttore · senza
  nome (…ultime cifre)" e vanno in fondo all'elenco, dopo connessi, associati e
  dispositivi con nome.
- **Gestione Bluetooth**: testo dei pulsanti leggibile (prima "Connetti" era
  chiaro su fondo acceso), pulsanti e nomi centrati nella riga, stati tradotti.
- Su **hardware reale** (per esempio da chiavetta) non compare più l'avviso sui
  servizi di VirtualBox: partono solo dentro una VM VirtualBox.
- La finestra di benvenuto segue il cambio lingua anche quando è già aperta; il
  testo dei pulsanti premuti resta leggibile.

#### Immagini
- **x86_64** — `alpine-nexussec-260924-x86_64.iso` (avvio BIOS + UEFI)
- **aarch64** — `alpine-nexussec-260924-aarch64.iso` (avvio UEFI; VM ARM)
- **Raspberry Pi 4/5** — `nexussec-rpi-260924-aarch64.img.gz` (microSD; build da
  validare su hardware reale)

Verifica: `sha256sum -c SHA256SUMS.txt`

---

## v2026.09.17

#### Novità principali

##### Localizzazione completa dell'interfaccia (it / en / fr / es / de)
Tutto il sistema operativo è ora tradotto nelle 5 lingue, con cambio **al volo**
dal pannello (applet 🌐), dal menu (voce **Lingua**) o dal Centro di Controllo:
- **Centro di Controllo** e tutte le sue viste (sistema, rete, pacchetti,
  aspetto, temi, firewall, utenti, sicurezza, privacy, schermi, IA, ecc.)
- **Pannello**: menu, tooltip (rete, batteria, Bluetooth), stati, categorie tool
- **App**: Browser, Dischi, Casi forensi, Selettore del Profilo operativo
- **Icone del desktop** e scorciatoie

##### Correzione del cambio lingua a runtime
Risolto il caso in cui alcune finestre restavano nella lingua d'avvio: il
servizio di avvio "caldo" (launcher) viene ora riavviato al cambio lingua e
rilegge la lingua attiva ad ogni apertura; anche pcmanfm si riavvia così le
icone del desktop seguono subito la nuova lingua.

> Nota forensic: nell'app *Casi forensi* la catena di custodia e la relazione
> restano in italiano di proposito — sono l'artefatto con valore probatorio e
> vanno tenuti in una lingua stabile e riproducibile.

#### Immagini
- **x86_64** — `alpine-nexussec-260917-x86_64.iso` (avvio BIOS + UEFI)
- **aarch64** — `alpine-nexussec-260917-aarch64.iso` (avvio UEFI; VM ARM)
- **Raspberry Pi 4/5** — `nexussec-rpi-260917-aarch64.img.gz` (microSD; build da
  validare su hardware reale)

Verifica: `sha256sum -c SHA256SUMS.txt`

---

## v2026.09.10

Versione dedicata a **affidabilità degli strumenti on-demand**, **audio/microfono**
e rifiniture del desktop, oltre a un nuovo **registratore vocale**. Include tutto
il lavoro delle versioni precedenti (avvio rapido delle app, zram, temi/skin,
HORUS, sito bilingue).

Immagini **x86_64 + aarch64 + microSD Raspberry Pi** allineate, datate `…260910…`.

#### Novità principali
- **Installazioni on-demand più solide.** Nuovo meccanismo `apk_deps`: i tool
  `pip`/`git`/`apk` possono dichiarare le dipendenze runtime (binari host) che
  vengono installate in automatico. Risolto `enum4linux` (mancavano
  `smbclient`/`rpcclient`/`nmblookup`/`net` → `samba-client` + `samba-common-tools`);
  aggiunte le companion per `wifite` e `autorecon`.
- **Audit completo del catalogo (447 tool).** Ogni strumento verificato nel suo
  canale reale (apk edge, kali-rolling, immagini container, pip/git). Correzioni:
  `ghidra` e `mitm6` → metodo `kali` (non installabili altrimenti), `pupy` rimosso
  (abbandonato, incompatibile con Python 3.12+). C2 leggero coperto da `villain`.
- **Ricerca del menu.** Dal profilo **base** la ricerca copre l'**intero catalogo**
  (trovi e installi qualunque programma); durante la ricerca il menu mostra solo i
  risultati (lista piatta) e li ripristina a campo svuotato.
- **Microfono.** Applet **on-demand** nella barra (compare solo quando il mic è in
  uso; rotella = volume, clic = livello/muta/ingresso) e controllo source in
  `nxs-audio`. Nel **browser** in modalità normale è possibile consentire
  microfono/fotocamera (getUserMedia). *Nota: WebKitGTK non espone WebRTC
  peer-to-peer → per videochiamate (Meet/Jitsi) usare Chromium (`apk add chromium`).*
- **Registratore vocale** `nxs-recorder` (nuovo): visualizzazione a scelta
  **Spettro** (analizzatore di frequenze, FFT) o **Onda** (ampiezza), animata anche
  in **riascolto**; salvataggio WAV in `~/NexusSec-loot/registrazioni`.
- **HORUS.** Stato backend **auto-correttivo** (niente più "backend non
  raggiungibile" spurio) e **dossier DEMO** ora incluso nell'immagine.
- **Browser.** Tab più bassi/compatti (grafica invariata).
- **Sito/manuale** bilingue IT/EN con tema chiaro/scuro (GitHub Pages).

#### Immagini
- **x86_64** (`alpine-nexussec-260910-x86_64.iso`): PC Intel/AMD, boot **BIOS + UEFI**.
- **aarch64** (`alpine-nexussec-260910-aarch64.iso`): ARM64 **solo UEFI** (QEMU/EDK2,
  UTM/Parallels su Mac Apple Silicon, hardware ARM con UEFI conforme).
- **Raspberry Pi 4/5** (`nexussec-rpi-260910-aarch64.img.gz`): immagine per
  **microSD** — scrivere con `dd`, Raspberry Pi Imager o balenaEtcher. *Beta da
  validare su hardware reale.*

#### SHA256
```
3e1eecef35b9efb9e705e420b892bf68343be81c94c79ac0731520d94aa479e1  alpine-nexussec-260910-x86_64.iso
7cdd30dfc40a2a54a1982c29f28e004e27ce6ddc52e306ccb35349b1db2d1f05  alpine-nexussec-260910-aarch64.iso
75fad1c7008605450a32c9d9665cc5638e86fa7c9abfeeaa3e2c457d70b27167  nexussec-rpi-260910-aarch64.img.gz
```
