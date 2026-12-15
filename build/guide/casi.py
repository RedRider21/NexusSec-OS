# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Testi della guida offline dei Casi forensi (5 lingue). Ancore uguali in tutte
# le lingue: il pulsante «?» apre la sezione della scheda in uso.

TITOLO = {"it": "Guida dei Casi forensi", "en": "Forensic cases guide", "fr": "Guide des affaires forensiques",
          "es": "Guía de los casos forenses", "de": "Leitfaden zu den forensischen Fällen"}
NAV = "CASI"

SUB = {
"it": "Casi forensi tiene insieme tutto un accertamento: raccolta dal computer acceso, acquisizione del disco, cronologia, verbale e relazione. Ogni operazione si scrive da sola nella catena di custodia con orario UTC, strumento e impronta.",
"en": "Forensic cases keeps a whole examination together: collection from the running computer, disk acquisition, timeline, record and report. Every operation writes itself into the chain of custody with UTC time, tool and fingerprint.",
"fr": "Affaires forensiques réunit toute une expertise : collecte sur l'ordinateur allumé, acquisition du disque, chronologie, procès-verbal et rapport. Chaque opération s'inscrit d'elle-même dans la chaîne de traçabilité avec l'heure UTC, l'outil et l'empreinte.",
"es": "Casos forenses reúne toda una pericia: recogida en el ordenador encendido, adquisición del disco, cronología, acta e informe. Cada operación se anota sola en la cadena de custodia con hora UTC, herramienta y huella.",
"de": "Forensische Fälle hält eine ganze Untersuchung zusammen: Sicherung vom laufenden Computer, Erfassung der Festplatte, Zeitleiste, Protokoll und Bericht. Jeder Vorgang trägt sich selbst mit UTC-Zeit, Werkzeug und Fingerabdruck in die Beweismittelkette ein.",
}

FLOW = {"it": ["Primo intervento", "Acquisizione", "Linea temporale", "Verbale", "Relazione"],
        "en": ["First response", "Acquisition", "Timeline", "Record", "Report"],
        "fr": ["Première intervention", "Acquisition", "Chronologie", "Procès-verbal", "Rapport"],
        "es": ["Primera intervención", "Adquisición", "Línea temporal", "Acta", "Informe"],
        "de": ["Erstmaßnahmen", "Erfassung", "Zeitleiste", "Protokoll", "Bericht"]}

SEZIONI = {
"it": [
("inizio", "Da dove comincio", """
<p>Premi <b>«Nuovo caso»</b>: nome, operatore, riferimento (es. numero del verbale). Il caso è una cartella in <code>~/NexusSec-loot/casi/</code>; <b>«Apri»</b> riprende un caso esistente (anche da terminale: <code>nxs-case CARTELLA</code>). Le schede seguono l'ordine del lavoro:</p>
{flow}
<p>Il computer è <b>acceso</b>? Comincia dal Primo intervento, prima di spegnerlo. È <b>spento</b> o hai solo il disco? Vai all'Acquisizione.</p>"""),
("primo", "Primo intervento (computer acceso)", """
<p>Allo spegnimento spariscono processi, connessioni e utenti collegati. Gli script di raccolta li salvano prima, con <b>sole letture</b>.</p>
<ol class="passi">
  <li>In NexusSec monta una chiavetta <b>in scrittura</b> (Gestione dischi: di serie i dischi si montano in sola lettura) e premi <b>«Prepara la chiavetta»</b>.</li>
  <li>Sul computer sospetto: Windows, tasto destro su <code>raccogli.cmd</code> → <b>Esegui come amministratore</b>; Linux, <code>sudo sh raccogli.sh</code>. Ci vogliono pochi minuti.</li>
  <li>Annota a parte ora, luogo e chi ha eseguito lo script.</li>
  <li>Di nuovo in NexusSec: monta la chiavetta, <b>«Cerca»</b>, scegli la raccolta e premi <b>«Importa la raccolta»</b>.</li>
</ol>
<p>All'importazione ogni file viene riconfrontato con il <b>manifesto delle impronte</b> scritto sul posto: se qualcosa è cambiato lo vedi subito. Poi le regole segnalano gli <b>elementi da guardare</b>, ciascuno col suo motivo: programmi che partono da cartelle temporanee, falsi processi di sistema, PowerShell codificato, connessioni su porte da controllo remoto, utenti creati o aggiunti agli amministratori, registri cancellati, download di eseguibili. Clicca una riga in alto per vedere solo quella categoria.</p>
<p><b>«Indicatori»</b>: incolla indirizzi IP, domini, URL e impronte, o carica un file STIX, MISP o un elenco (anche esportato da HORUS o ricevuto dal CERT); le raccolte vengono riesaminate. <b>«Esporta per HORUS (STIX)»</b> fa il contrario: indirizzi pubblici, domini e impronte degli eseguibili sospetti per HORUS o il SOC. <b>«Apri incidente nel Presidio»</b> crea l'incidente NIS2 con i termini delle notifiche.</p>
<p class="nota"><b>Attenzione:</b> le regole indicano dove guardare per primo, non sono un antivirus e non sono una conclusione. «Nessun elemento» non vuol dire computer pulito.</p>"""),
("acquisizione", "Acquisizione del disco", """
<p>Scegli il disco: viene <b>protetto in scrittura</b> per tutta l'operazione. <b>«Esegui tutto»</b> fa la sequenza completa; i pulsanti numerati rifanno un passo alla volta. Se in alto compare <b>«Installa i motori»</b>, premilo una volta: sleuthkit e libewf si installano dal supporto di avvio, anche senza rete.</p>
<ol class="passi">
  <li><b>Acquisisci</b>: immagine E01 (formato Expert Witness) con le impronte MD5 e SHA-256 calcolate durante la copia.</li>
  <li><b>Verifica</b>: rilegge l'immagine e ricalcola le impronte.</li>
  <li><b>Analizza</b>: tabella delle partizioni e elenco dei file, cancellati compresi, partizione per partizione. L'immagine E01 viene aperta in sola lettura (ewfmount) e richiusa alla fine.</li>
  <li><b>Relazione</b>: il verbale in HTML.</li>
</ol>"""),
("tempo", "Linea temporale", """
<p>Mette su <b>una sola cronologia, in orario UTC</b>, tutto quello che il caso contiene: file delle immagini (creati, modificati, letti), storici dei browser trovati nelle immagini, e dal primo intervento processi, accessi, utenti creati, servizi, attività pianificate, connessioni e navigazione.</p>
<ol class="passi">
  <li><b>«Costruisci la linea temporale»</b> (di nuovo quando arrivano dati nuovi: i segni restano).</li>
  <li>Filtra per periodo (es. <code>11/12/2026 22:00 → 12/12/2026 02:00</code>, in UTC), per tipo o per parola.</li>
  <li>Segna gli eventi importanti con la <b>stella</b> (clic sulla stella o doppio clic): finiscono nella relazione, e ogni segno resta nella catena di custodia.</li>
  <li><b>«Esporta CSV»</b> salva quello che stai vedendo, con la sua impronta.</li>
</ol>
<p class="nota"><b>Ora UTC:</b> il computer esaminato poteva avere un altro fuso o l'ora legale; in UTC tutti gli eventi sono confrontabili.</p>"""),
("verbale", "Verbale", """
<p>La <b>catena di custodia</b> elenca ogni operazione con orario UTC, dettagli, versione dello strumento e impronte. Si scrive da sola ed è <b>solo in aggiunta</b>: nessuna riga si cancella o si modifica. Qui puoi aggiungere le tue <b>note</b> (cosa hai visto, chi era presente, dove era il reperto): anche loro entrano nel registro con l'orario.</p>"""),
("relazione", "Relazione", """
<p><b>«Genera relazione»</b> scrive un file HTML autonomo nella cartella del caso: dati del caso, reperti con le impronte, catena di custodia completa, primo intervento (elementi da guardare e verifica delle impronte), eventi segnati della linea temporale, analisi e strumenti con le versioni. Si apre nel browser e si stampa in PDF.</p>
<p>I testi dei reperti (catena di custodia, elementi da guardare, eventi) sono in <b>italiano</b> in tutte le lingue: sono atti del caso.</p>"""),
('certificazione', 'Caso certificabile', """
<p>Il <b>tipo di caso</b> si sceglie <b>all'apertura</b> (dialogo «Nuovo caso», o «Nuova pratica» forense) e non si cambia più: una catena di custodia vale solo se non ha buchi.</p>
<ul>
  <li><b>Caso certificabile</b> (consigliato): dal primo istante ogni passo entra nella <b>catena certificata</b>, concatenato all'impronta del precedente e <b>firmato</b> con la chiave della postazione (Ed25519). Con Internet si aggiunge la <b>marca temporale</b> RFC 3161; senza rete le marche restano «in attesa» e si aggiungono dopo.</li>
  <li><b>Caso di lavoro</b>: registro e impronte, senza firme né marche (triage, esercitazioni).</li>
</ul>
<p>Nella scheda <b>«Certificazione»</b>: «Verifica integrità» (catena, firme, file, marche), «Aggiungi sigillo / foto», «Registra una consegna» (ricevuta da stampare e firmare a mano; la scansione firmata si aggiunge con «Allega»), «Verbale di acquisizione» e <b>«Pacchetto per il perito»</b>: uno zip verificabile da chiunque <b>senza NexusSec</b> (istruzioni in COME-VERIFICARE.txt, con sha256sum e openssl).</p>
<p>Un caso di lavoro che diventa importante <b>non si promuove</b>: «Apri un caso certificabile collegato» crea un nuovo caso in cui il vecchio entra come <b>attività preliminare documentata</b> (non certificata); il reperto originale si riacquisisce da lì.</p>
<p>NexusSec aiuta a rispettare ISO/IEC 27037 e L. 48/2008; la validità come prova la valuta sempre il giudice.</p>"""),
("glossario", "Glossario (sigle)", """
<div class="sigla" id="e01"><b>E01</b>: formato d'immagine forense (Expert Witness): copia esatta del disco con impronte e dati del caso dentro.</div>
<div class="sigla" id="impronta"><b>Impronta (SHA-256)</b>: un codice calcolato dal contenuto di un file; se cambia anche un solo byte, cambia tutta.<span class="es">Esempio: 9f2c…41ab</span></div>
<div class="sigla" id="custodia"><b>Catena di custodia</b>: chi ha fatto cosa, quando e con quale strumento su ogni reperto, dal ritrovamento alla relazione.</div>
<div class="sigla" id="volatile"><b>Dati volatili</b>: ciò che vive solo nella memoria del computer acceso (processi, connessioni) e sparisce allo spegnimento.</div>
<div class="sigla" id="macb"><b>MACB</b>: i quattro orari di un file: modificato, letto (accesso), metadati cambiati, creato.</div>
<div class="sigla" id="ioc"><b>Indicatore (IOC)</b>: un segno noto di attacco: indirizzo, dominio, impronta di un file malevolo.</div>
<div class="sigla" id="stix"><b>STIX / MISP</b>: formati per scambiare indicatori fra strumenti e organizzazioni.</div>"""),
("regole", "Regole", """
<ul>
  <li>Ordine di volatilità: prima ciò che sparisce (primo intervento), poi il disco.</li>
  <li>Mai lavorare sull'originale: si acquisisce con protezione in scrittura e si analizza la copia.</li>
  <li>Lo script di raccolta cambia comunque un poco il computer (un processo in più, file sulla chiavetta): annotalo nel verbale.</li>
  <li>Opera solo con un incarico o un'autorizzazione: il caso tiene traccia di tutto.</li>
</ul>"""),
],
"en": [
("inizio", "Where to start", """
<p>Press <b>“New case”</b>: name, operator, reference (e.g. record number). The case is a folder in <code>~/NexusSec-loot/casi/</code>; <b>“Open”</b> resumes an existing case (also from the terminal: <code>nxs-case FOLDER</code>). The tabs follow the order of the work:</p>
{flow}
<p>Is the computer <b>on</b>? Start with First response, before shutting it down. Is it <b>off</b>, or do you only have the disk? Go to Acquisition.</p>"""),
("primo", "First response (computer on)", """
<p>At shutdown processes, connections and logged-in users disappear. The collection scripts save them first, with <b>read-only</b> operations.</p>
<ol class="passi">
  <li>In NexusSec mount a USB stick <b>read-write</b> (Disk management: by default disks are mounted read-only) and press <b>“Prepare the USB stick”</b>.</li>
  <li>On the suspicious computer: Windows, right-click <code>raccogli.cmd</code> → <b>Run as administrator</b>; Linux, <code>sudo sh raccogli.sh</code>. It takes a few minutes.</li>
  <li>Write down separately time, place and who ran the script.</li>
  <li>Back in NexusSec: mount the stick, <b>“Search”</b>, choose the collection and press <b>“Import the collection”</b>.</li>
</ol>
<p>On import every file is checked again against the <b>fingerprint manifest</b> written on site: if something changed you see it at once. Then the rules flag the <b>items to look at</b>, each with its reason: programs started from temporary folders, fake system processes, encoded PowerShell, connections on remote-control ports, users created or added to administrators, cleared logs, downloads of executables. Click a row at the top to see only that category.</p>
<p><b>“Indicators”</b>: paste IP addresses, domains, URLs and hashes, or load a STIX, MISP or plain list file (also exported from HORUS or received from the CERT); the collections are re-examined. <b>“Export for HORUS (STIX)”</b> does the opposite: public addresses, domains and hashes of suspicious executables for HORUS or the SOC. <b>“Open incident in Presidio”</b> creates the NIS2 incident with the notification deadlines.</p>
<p class="nota"><b>Warning:</b> the rules show where to look first; they are not an antivirus and not a conclusion. “No items” does not mean the computer is clean.</p>"""),
("acquisizione", "Disk acquisition", """
<p>Choose the disk: it is <b>write-protected</b> for the whole operation. <b>“Run all”</b> does the complete sequence; the numbered buttons redo one step at a time. If <b>“Install the engines”</b> appears at the top, press it once: sleuthkit and libewf install from the boot media, even offline.</p>
<ol class="passi">
  <li><b>Acquire</b>: E01 image (Expert Witness format) with MD5 and SHA-256 fingerprints computed during the copy.</li>
  <li><b>Verify</b>: reads the image again and recomputes the fingerprints.</li>
  <li><b>Analyze</b>: partition table and list of files, deleted ones included, partition by partition. The E01 image is opened read-only (ewfmount) and closed at the end.</li>
  <li><b>Report</b>: the record in HTML.</li>
</ol>"""),
("tempo", "Timeline", """
<p>Puts on <b>a single timeline, in UTC</b>, everything the case contains: files of the images (created, modified, read), browser histories found in the images, and from first response processes, logons, created users, services, scheduled tasks, connections and browsing.</p>
<ol class="passi">
  <li><b>“Build the timeline”</b> (again when new data arrives: marks are kept).</li>
  <li>Filter by period (e.g. <code>11/12/2026 22:00 → 12/12/2026 02:00</code>, dd/mm/yyyy in UTC), by type or by word.</li>
  <li>Mark the important events with the <b>star</b> (click the star or double-click): they go into the report, and every mark stays in the chain of custody.</li>
  <li><b>“Export CSV”</b> saves what you are viewing, with its fingerprint.</li>
</ol>
<p class="nota"><b>UTC time:</b> the examined computer may have had another time zone or daylight saving time; in UTC all events are comparable.</p>"""),
("verbale", "Record", """
<p>The <b>chain of custody</b> lists every operation with UTC time, details, tool version and fingerprints. It writes itself and is <b>append-only</b>: no line can be deleted or changed. Here you can add your <b>notes</b> (what you saw, who was present, where the evidence was): they also go into the log with the time.</p>"""),
("relazione", "Report", """
<p><b>“Generate report”</b> writes a self-contained HTML file in the case folder: case data, evidence with fingerprints, full chain of custody, first response (items to look at and fingerprint check), marked timeline events, analysis and tools with their versions. It opens in the browser and prints to PDF.</p>
<p>The evidence texts (chain of custody, items to look at, events) are in <b>Italian</b> in every language: they are records of the case.</p>"""),
('certificazione', 'Certifiable case', """
<p>The <b>case type</b> is chosen <b>when the case is opened</b> («New case» dialog, or a forensic «New engagement») and never changes: a chain of custody is only worth something if it has no gaps.</p>
<ul>
  <li><b>Certifiable case</b> (recommended): from the first moment every step goes into the <b>certified chain</b>, chained to the previous one's hash and <b>signed</b> with the workstation key (Ed25519). With Internet an RFC 3161 <b>timestamp</b> is added; offline, timestamps stay «pending» and are added later.</li>
  <li><b>Working case</b>: record and hashes, no signatures or timestamps (triage, exercises).</li>
</ul>
<p>In the <b>«Certification»</b> tab: «Verify integrity» (chain, signatures, files, timestamps), «Add seal / photo», «Record a handover» (receipt to print and sign by hand; the signed scan is added with «Attach»), «Acquisition report» and <b>«Package for the expert»</b>: a zip anyone can verify <b>without NexusSec</b> (instructions in COME-VERIFICARE.txt, with sha256sum and openssl).</p>
<p>A working case that becomes important is <b>not promoted</b>: «Open a linked certifiable case» creates a new case where the old one enters as <b>documented preliminary activity</b> (not certified); the original exhibit is acquired again from there.</p>
<p>NexusSec helps you comply with ISO/IEC 27037 and Italian Law 48/2008; validity as evidence is always assessed by the court.</p>"""),
("glossario", "Glossary (acronyms)", """
<div class="sigla" id="e01"><b>E01</b>: forensic image format (Expert Witness): an exact copy of the disk with fingerprints and case data inside.</div>
<div class="sigla" id="impronta"><b>Fingerprint (SHA-256)</b>: a code computed from a file's content; if even one byte changes, the whole code changes.<span class="es">Example: 9f2c…41ab</span></div>
<div class="sigla" id="custodia"><b>Chain of custody</b>: who did what, when and with which tool on each piece of evidence, from discovery to report.</div>
<div class="sigla" id="volatile"><b>Volatile data</b>: what lives only in the memory of the running computer (processes, connections) and disappears at shutdown.</div>
<div class="sigla" id="macb"><b>MACB</b>: the four times of a file: modified, accessed, metadata changed, born (created).</div>
<div class="sigla" id="ioc"><b>Indicator (IOC)</b>: a known sign of attack: address, domain, fingerprint of a malicious file.</div>
<div class="sigla" id="stix"><b>STIX / MISP</b>: formats for exchanging indicators between tools and organisations.</div>"""),
("regole", "Rules", """
<ul>
  <li>Order of volatility: first what disappears (first response), then the disk.</li>
  <li>Never work on the original: acquire with write protection and analyse the copy.</li>
  <li>The collection script still changes the computer a little (one more process, files on the stick): note it in the record.</li>
  <li>Work only with an assignment or authorisation: the case keeps track of everything.</li>
</ul>"""),
],
"fr": [
("inizio", "Par où commencer", """
<p>Appuyez sur <b>« Nouvelle affaire »</b> : nom, opérateur, référence (ex. numéro du procès-verbal). L'affaire est un dossier dans <code>~/NexusSec-loot/casi/</code> ; <b>« Ouvrir »</b> reprend une affaire existante (aussi depuis le terminal : <code>nxs-case DOSSIER</code>). Les onglets suivent l'ordre du travail :</p>
{flow}
<p>L'ordinateur est <b>allumé</b> ? Commencez par la Première intervention, avant de l'éteindre. Il est <b>éteint</b> ou vous n'avez que le disque ? Allez à l'Acquisition.</p>"""),
("primo", "Première intervention (ordinateur allumé)", """
<p>À l'arrêt, les processus, les connexions et les utilisateurs connectés disparaissent. Les scripts de collecte les sauvegardent avant, en <b>lecture seule</b>.</p>
<ol class="passi">
  <li>Dans NexusSec, montez une clé <b>en écriture</b> (Gestion des disques : par défaut les disques sont montés en lecture seule) et appuyez sur <b>« Préparer la clé »</b>.</li>
  <li>Sur l'ordinateur suspect : Windows, clic droit sur <code>raccogli.cmd</code> → <b>Exécuter en tant qu'administrateur</b> ; Linux, <code>sudo sh raccogli.sh</code>. Cela prend quelques minutes.</li>
  <li>Notez à part l'heure, le lieu et qui a exécuté le script.</li>
  <li>De retour dans NexusSec : montez la clé, <b>« Rechercher »</b>, choisissez la collecte et appuyez sur <b>« Importer la collecte »</b>.</li>
</ol>
<p>À l'importation, chaque fichier est de nouveau comparé au <b>manifeste des empreintes</b> écrit sur place : si quelque chose a changé, vous le voyez tout de suite. Ensuite les règles signalent les <b>éléments à examiner</b>, chacun avec sa raison : programmes lancés depuis des dossiers temporaires, faux processus système, PowerShell encodé, connexions sur des ports de prise de contrôle à distance, utilisateurs créés ou ajoutés aux administrateurs, journaux effacés, téléchargements d'exécutables. Cliquez une ligne en haut pour ne voir que cette catégorie.</p>
<p><b>« Indicateurs »</b> : collez des adresses IP, domaines, URL et empreintes, ou chargez un fichier STIX, MISP ou une liste (y compris exportés de HORUS ou reçus du CERT) ; les collectes sont réexaminées. <b>« Exporter pour HORUS (STIX) »</b> fait l'inverse : adresses publiques, domaines et empreintes des exécutables suspects pour HORUS ou le SOC. <b>« Ouvrir un incident dans Presidio »</b> crée l'incident NIS2 avec les délais de notification.</p>
<p class="nota"><b>Attention :</b> les règles indiquent où regarder d'abord ; ce n'est ni un antivirus ni une conclusion. « Aucun élément » ne veut pas dire que l'ordinateur est sain.</p>"""),
("acquisizione", "Acquisition du disque", """
<p>Choisissez le disque : il est <b>protégé en écriture</b> pendant toute l'opération. <b>« Tout exécuter »</b> fait la séquence complète ; les boutons numérotés refont une étape à la fois. Si <b>« Installer les moteurs »</b> apparaît en haut, appuyez une fois : sleuthkit et libewf s'installent depuis le support de démarrage, même sans réseau.</p>
<ol class="passi">
  <li><b>Acquérir</b> : image E01 (format Expert Witness) avec les empreintes MD5 et SHA-256 calculées pendant la copie.</li>
  <li><b>Vérifier</b> : relit l'image et recalcule les empreintes.</li>
  <li><b>Analyser</b> : table des partitions et liste des fichiers, supprimés compris, partition par partition. L'image E01 est ouverte en lecture seule (ewfmount) et refermée à la fin.</li>
  <li><b>Rapport</b> : le procès-verbal en HTML.</li>
</ol>"""),
("tempo", "Chronologie", """
<p>Place sur <b>une seule chronologie, en heure UTC</b>, tout ce que contient l'affaire : fichiers des images (créés, modifiés, lus), historiques des navigateurs trouvés dans les images et, depuis la première intervention, processus, connexions, utilisateurs créés, services, tâches planifiées, connexions réseau et navigation.</p>
<ol class="passi">
  <li><b>« Construire la chronologie »</b> (à refaire quand de nouvelles données arrivent : les marques restent).</li>
  <li>Filtrez par période (ex. <code>11/12/2026 22:00 → 12/12/2026 02:00</code>, en UTC), par type ou par mot.</li>
  <li>Marquez les événements importants avec l'<b>étoile</b> (clic sur l'étoile ou double clic) : ils figurent dans le rapport, et chaque marque reste dans la chaîne de traçabilité.</li>
  <li><b>« Exporter en CSV »</b> enregistre ce que vous voyez, avec son empreinte.</li>
</ol>
<p class="nota"><b>Heure UTC :</b> l'ordinateur examiné pouvait avoir un autre fuseau ou l'heure d'été ; en UTC tous les événements sont comparables.</p>"""),
("verbale", "Procès-verbal", """
<p>La <b>chaîne de traçabilité</b> liste chaque opération avec l'heure UTC, les détails, la version de l'outil et les empreintes. Elle s'écrit seule et ne fait que <b>s'allonger</b> : aucune ligne ne peut être effacée ou modifiée. Ici vous pouvez ajouter vos <b>notes</b> (ce que vous avez vu, qui était présent, où se trouvait la pièce) : elles entrent aussi dans le registre avec l'heure.</p>"""),
("relazione", "Rapport", """
<p><b>« Générer le rapport »</b> écrit un fichier HTML autonome dans le dossier de l'affaire : données de l'affaire, pièces avec leurs empreintes, chaîne de traçabilité complète, première intervention (éléments à examiner et vérification des empreintes), événements marqués de la chronologie, analyse et outils avec leurs versions. Il s'ouvre dans le navigateur et s'imprime en PDF.</p>
<p>Les textes des pièces (chaîne de traçabilité, éléments à examiner, événements) sont en <b>italien</b> dans toutes les langues : ce sont des actes de l'affaire.</p>"""),
('certificazione', 'Affaire certifiable', """
<p>Le <b>type d'affaire</b> se choisit <b>à l'ouverture</b> (boîte « Nouvelle affaire », ou « Nouveau dossier » forensique) et ne change plus : une chaîne de possession ne vaut que si elle n'a pas de trous.</p>
<ul>
  <li><b>Affaire certifiable</b> (recommandé) : dès le premier instant chaque étape entre dans la <b>chaîne certifiée</b>, chaînée à l'empreinte de la précédente et <b>signée</b> avec la clé du poste (Ed25519). Avec Internet s'ajoute l'<b>horodatage</b> RFC 3161 ; hors ligne, les horodatages restent « en attente » et s'ajoutent après.</li>
  <li><b>Affaire de travail</b> : registre et empreintes, sans signatures ni horodatages (tri, exercices).</li>
</ul>
<p>Dans l'onglet <b>« Certification »</b> : « Vérifier l'intégrité » (chaîne, signatures, fichiers, horodatages), « Ajouter scellé / photo », « Enregistrer une remise » (reçu à imprimer et signer à la main ; le scan signé s'ajoute avec « Joindre »), « Procès-verbal d'acquisition » et <b>« Paquet pour l'expert »</b> : un zip vérifiable par tous <b>sans NexusSec</b> (instructions dans COME-VERIFICARE.txt, avec sha256sum et openssl).</p>
<p>Une affaire de travail qui devient importante <b>n'est pas promue</b> : « Ouvrir une affaire certifiable liée » crée une nouvelle affaire où l'ancienne entre comme <b>activité préliminaire documentée</b> (non certifiée) ; la pièce originale est acquise de nouveau depuis là.</p>
<p>NexusSec aide à respecter l'ISO/IEC 27037 et la loi italienne 48/2008 ; la validité comme preuve est toujours appréciée par le juge.</p>"""),
("glossario", "Glossaire (sigles)", """
<div class="sigla" id="e01"><b>E01</b> : format d'image forensique (Expert Witness) : copie exacte du disque contenant les empreintes et les données de l'affaire.</div>
<div class="sigla" id="impronta"><b>Empreinte (SHA-256)</b> : un code calculé à partir du contenu d'un fichier ; si un seul octet change, tout le code change.<span class="es">Exemple : 9f2c…41ab</span></div>
<div class="sigla" id="custodia"><b>Chaîne de traçabilité</b> : qui a fait quoi, quand et avec quel outil sur chaque pièce, de la découverte au rapport.</div>
<div class="sigla" id="volatile"><b>Données volatiles</b> : ce qui n'existe que dans la mémoire de l'ordinateur allumé (processus, connexions) et disparaît à l'arrêt.</div>
<div class="sigla" id="macb"><b>MACB</b> : les quatre horodatages d'un fichier : modifié, lu (accès), métadonnées modifiées, créé.</div>
<div class="sigla" id="ioc"><b>Indicateur (IOC)</b> : un signe connu d'attaque : adresse, domaine, empreinte d'un fichier malveillant.</div>
<div class="sigla" id="stix"><b>STIX / MISP</b> : formats pour échanger des indicateurs entre outils et organisations.</div>"""),
("regole", "Règles", """
<ul>
  <li>Ordre de volatilité : d'abord ce qui disparaît (première intervention), ensuite le disque.</li>
  <li>Ne jamais travailler sur l'original : on acquiert avec protection en écriture et on analyse la copie.</li>
  <li>Le script de collecte modifie quand même un peu l'ordinateur (un processus de plus, des fichiers sur la clé) : notez-le au procès-verbal.</li>
  <li>N'intervenez qu'avec une mission ou une autorisation : l'affaire garde la trace de tout.</li>
</ul>"""),
],
"es": [
("inizio", "Por dónde empiezo", """
<p>Pulsa <b>«Nuevo caso»</b>: nombre, operador, referencia (p. ej. número de acta). El caso es una carpeta en <code>~/NexusSec-loot/casi/</code>; <b>«Abrir»</b> retoma un caso existente (también desde la terminal: <code>nxs-case CARPETA</code>). Las pestañas siguen el orden del trabajo:</p>
{flow}
<p>¿El ordenador está <b>encendido</b>? Empieza por la Primera intervención, antes de apagarlo. ¿Está <b>apagado</b> o solo tienes el disco? Ve a la Adquisición.</p>"""),
("primo", "Primera intervención (ordenador encendido)", """
<p>Al apagar desaparecen procesos, conexiones y usuarios conectados. Los scripts de recogida los guardan antes, con <b>solo lecturas</b>.</p>
<ol class="passi">
  <li>En NexusSec monta una memoria USB <b>en escritura</b> (Gestión de discos: por defecto los discos se montan en solo lectura) y pulsa <b>«Preparar la memoria USB»</b>.</li>
  <li>En el ordenador sospechoso: Windows, clic derecho en <code>raccogli.cmd</code> → <b>Ejecutar como administrador</b>; Linux, <code>sudo sh raccogli.sh</code>. Tarda unos minutos.</li>
  <li>Anota aparte hora, lugar y quién ejecutó el script.</li>
  <li>De vuelta en NexusSec: monta la memoria, <b>«Buscar»</b>, elige la recogida y pulsa <b>«Importar la recogida»</b>.</li>
</ol>
<p>Al importar, cada archivo se compara de nuevo con el <b>manifiesto de huellas</b> escrito en el lugar: si algo cambió lo ves enseguida. Luego las reglas señalan los <b>elementos para revisar</b>, cada uno con su motivo: programas que arrancan desde carpetas temporales, falsos procesos del sistema, PowerShell codificado, conexiones en puertos de control remoto, usuarios creados o añadidos a los administradores, registros borrados, descargas de ejecutables. Haz clic en una fila de arriba para ver solo esa categoría.</p>
<p><b>«Indicadores»</b>: pega direcciones IP, dominios, URL y huellas, o carga un archivo STIX, MISP o una lista (también exportados desde HORUS o recibidos del CERT); las recogidas se reexaminan. <b>«Exportar para HORUS (STIX)»</b> hace lo contrario: direcciones públicas, dominios y huellas de los ejecutables sospechosos para HORUS o el SOC. <b>«Abrir incidente en Presidio»</b> crea el incidente NIS2 con los plazos de las notificaciones.</p>
<p class="nota"><b>Atención:</b> las reglas indican dónde mirar primero; no son un antivirus ni una conclusión. «Ningún elemento» no significa que el ordenador esté limpio.</p>"""),
("acquisizione", "Adquisición del disco", """
<p>Elige el disco: queda <b>protegido contra escritura</b> durante toda la operación. <b>«Ejecutar todo»</b> hace la secuencia completa; los botones numerados repiten un paso cada vez. Si arriba aparece <b>«Instalar los motores»</b>, púlsalo una vez: sleuthkit y libewf se instalan desde el soporte de arranque, incluso sin red.</p>
<ol class="passi">
  <li><b>Adquirir</b>: imagen E01 (formato Expert Witness) con las huellas MD5 y SHA-256 calculadas durante la copia.</li>
  <li><b>Verificar</b>: vuelve a leer la imagen y recalcula las huellas.</li>
  <li><b>Analizar</b>: tabla de particiones y lista de archivos, borrados incluidos, partición por partición. La imagen E01 se abre en solo lectura (ewfmount) y se cierra al final.</li>
  <li><b>Informe</b>: el acta en HTML.</li>
</ol>"""),
("tempo", "Línea temporal", """
<p>Pone en <b>una sola cronología, en hora UTC</b>, todo lo que contiene el caso: archivos de las imágenes (creados, modificados, leídos), historiales de navegadores encontrados en las imágenes y, de la primera intervención, procesos, accesos, usuarios creados, servicios, tareas programadas, conexiones y navegación.</p>
<ol class="passi">
  <li><b>«Construir la línea temporal»</b> (otra vez cuando llegan datos nuevos: las marcas se conservan).</li>
  <li>Filtra por periodo (p. ej. <code>11/12/2026 22:00 → 12/12/2026 02:00</code>, en UTC), por tipo o por palabra.</li>
  <li>Marca los eventos importantes con la <b>estrella</b> (clic en la estrella o doble clic): pasan al informe, y cada marca queda en la cadena de custodia.</li>
  <li><b>«Exportar CSV»</b> guarda lo que estás viendo, con su huella.</li>
</ol>
<p class="nota"><b>Hora UTC:</b> el ordenador examinado podía tener otra zona horaria o el horario de verano; en UTC todos los eventos son comparables.</p>"""),
("verbale", "Acta", """
<p>La <b>cadena de custodia</b> enumera cada operación con hora UTC, detalles, versión de la herramienta y huellas. Se escribe sola y <b>solo se amplía</b>: ninguna línea se borra ni se modifica. Aquí puedes añadir tus <b>notas</b> (qué viste, quién estaba presente, dónde estaba la evidencia): también entran en el registro con la hora.</p>"""),
("relazione", "Informe", """
<p><b>«Generar informe»</b> escribe un archivo HTML autónomo en la carpeta del caso: datos del caso, evidencias con sus huellas, cadena de custodia completa, primera intervención (elementos para revisar y verificación de huellas), eventos marcados de la línea temporal, análisis y herramientas con sus versiones. Se abre en el navegador y se imprime en PDF.</p>
<p>Los textos de las evidencias (cadena de custodia, elementos para revisar, eventos) están en <b>italiano</b> en todos los idiomas: son actas del caso.</p>"""),
('certificazione', 'Caso certificable', """
<p>El <b>tipo de caso</b> se elige <b>al abrirlo</b> (diálogo «Nuevo caso», o «Nuevo expediente» forense) y no se cambia: una cadena de custodia solo vale si no tiene huecos.</p>
<ul>
  <li><b>Caso certificable</b> (recomendado): desde el primer instante cada paso entra en la <b>cadena certificada</b>, encadenado a la huella del anterior y <b>firmado</b> con la clave del puesto (Ed25519). Con Internet se añade el <b>sello de tiempo</b> RFC 3161; sin red los sellos quedan «pendientes» y se añaden después.</li>
  <li><b>Caso de trabajo</b>: registro y huellas, sin firmas ni sellos (triaje, ejercicios).</li>
</ul>
<p>En la pestaña <b>«Certificación»</b>: «Verificar integridad» (cadena, firmas, archivos, sellos), «Añadir precinto / foto», «Registrar una entrega» (recibo para imprimir y firmar a mano; el escaneo firmado se añade con «Adjuntar»), «Acta de adquisición» y <b>«Paquete para el perito»</b>: un zip que cualquiera puede verificar <b>sin NexusSec</b> (instrucciones en COME-VERIFICARE.txt, con sha256sum y openssl).</p>
<p>Un caso de trabajo que se vuelve importante <b>no se promueve</b>: «Abrir un caso certificable vinculado» crea un caso nuevo donde el anterior entra como <b>actividad preliminar documentada</b> (no certificada); la evidencia original se vuelve a adquirir desde allí.</p>
<p>NexusSec ayuda a cumplir ISO/IEC 27037 y la Ley italiana 48/2008; la validez como prueba la valora siempre el juez.</p>"""),
("glossario", "Glosario (siglas)", """
<div class="sigla" id="e01"><b>E01</b>: formato de imagen forense (Expert Witness): copia exacta del disco con huellas y datos del caso dentro.</div>
<div class="sigla" id="impronta"><b>Huella (SHA-256)</b>: un código calculado a partir del contenido de un archivo; si cambia un solo byte, cambia todo el código.<span class="es">Ejemplo: 9f2c…41ab</span></div>
<div class="sigla" id="custodia"><b>Cadena de custodia</b>: quién hizo qué, cuándo y con qué herramienta sobre cada evidencia, desde el hallazgo hasta el informe.</div>
<div class="sigla" id="volatile"><b>Datos volátiles</b>: lo que solo existe en la memoria del ordenador encendido (procesos, conexiones) y desaparece al apagarlo.</div>
<div class="sigla" id="macb"><b>MACB</b>: las cuatro horas de un archivo: modificado, leído (acceso), metadatos cambiados, creado.</div>
<div class="sigla" id="ioc"><b>Indicador (IOC)</b>: una señal conocida de ataque: dirección, dominio, huella de un archivo malicioso.</div>
<div class="sigla" id="stix"><b>STIX / MISP</b>: formatos para intercambiar indicadores entre herramientas y organizaciones.</div>"""),
("regole", "Reglas", """
<ul>
  <li>Orden de volatilidad: primero lo que desaparece (primera intervención), luego el disco.</li>
  <li>Nunca trabajar sobre el original: se adquiere con protección contra escritura y se analiza la copia.</li>
  <li>El script de recogida cambia igualmente un poco el ordenador (un proceso más, archivos en la memoria USB): anótalo en el acta.</li>
  <li>Actúa solo con un encargo o una autorización: el caso deja constancia de todo.</li>
</ul>"""),
],
"de": [
("inizio", "Wo fange ich an", """
<p><b>„Neuer Fall“</b> drücken: Name, Bearbeiter, Bezug (z. B. Protokollnummer). Der Fall ist ein Ordner in <code>~/NexusSec-loot/casi/</code>; <b>„Öffnen“</b> nimmt einen bestehenden Fall wieder auf (auch im Terminal: <code>nxs-case ORDNER</code>). Die Reiter folgen der Reihenfolge der Arbeit:</p>
{flow}
<p>Ist der Computer <b>eingeschaltet</b>? Mit den Erstmaßnahmen beginnen, bevor er ausgeschaltet wird. Ist er <b>aus</b> oder gibt es nur die Festplatte? Zur Erfassung.</p>"""),
("primo", "Erstmaßnahmen (Computer eingeschaltet)", """
<p>Beim Ausschalten verschwinden Prozesse, Verbindungen und angemeldete Benutzer. Die Sicherungsskripte speichern sie vorher, <b>nur mit Lesezugriffen</b>.</p>
<ol class="passi">
  <li>In NexusSec einen USB-Stick <b>beschreibbar</b> einhängen (Datenträgerverwaltung: standardmäßig werden Datenträger schreibgeschützt eingehängt) und <b>„USB-Stick vorbereiten“</b> drücken.</li>
  <li>Auf dem verdächtigen Computer: Windows, Rechtsklick auf <code>raccogli.cmd</code> → <b>Als Administrator ausführen</b>; Linux, <code>sudo sh raccogli.sh</code>. Das dauert wenige Minuten.</li>
  <li>Uhrzeit, Ort und ausführende Person getrennt notieren.</li>
  <li>Zurück in NexusSec: den Stick einhängen, <b>„Suchen“</b>, die Sicherung wählen und <b>„Sicherung importieren“</b> drücken.</li>
</ol>
<p>Beim Import wird jede Datei erneut mit dem vor Ort geschriebenen <b>Manifest der Fingerabdrücke</b> verglichen: hat sich etwas geändert, sieht man es sofort. Dann melden die Regeln die <b>zu prüfenden Einträge</b>, jeweils mit Begründung: Programme aus temporären Ordnern, falsche Systemprozesse, kodiertes PowerShell, Verbindungen auf Fernsteuerungs-Ports, angelegte oder zu Administratoren hinzugefügte Benutzer, gelöschte Protokolle, heruntergeladene Programme. Eine Zeile oben anklicken, um nur diese Kategorie zu sehen.</p>
<p><b>„Indikatoren“</b>: IP-Adressen, Domains, URLs und Hashes einfügen oder eine STIX-, MISP- oder Listendatei laden (auch aus HORUS exportiert oder vom CERT erhalten); die Sicherungen werden erneut geprüft. <b>„Für HORUS exportieren (STIX)“</b> macht das Umgekehrte: öffentliche Adressen, Domains und Hashes verdächtiger Programme für HORUS oder das SOC. <b>„Vorfall im Presidio öffnen“</b> legt den NIS2-Vorfall mit den Meldefristen an.</p>
<p class="nota"><b>Achtung:</b> die Regeln zeigen, wo man zuerst hinschauen sollte; sie sind kein Virenscanner und kein Ergebnis. „Keine Einträge“ heißt nicht, dass der Computer sauber ist.</p>"""),
("acquisizione", "Erfassung der Festplatte", """
<p>Den Datenträger wählen: er bleibt während des ganzen Vorgangs <b>schreibgeschützt</b>. <b>„Alles ausführen“</b> erledigt die ganze Abfolge; die nummerierten Knöpfe wiederholen jeweils einen Schritt. Erscheint oben <b>„Werkzeuge installieren“</b>, einmal drücken: sleuthkit und libewf werden vom Startmedium installiert, auch ohne Netz.</p>
<ol class="passi">
  <li><b>Erfassen</b>: E01-Abbild (Expert-Witness-Format) mit MD5- und SHA-256-Fingerabdrücken, die beim Kopieren berechnet werden.</li>
  <li><b>Verifizieren</b>: liest das Abbild erneut und berechnet die Fingerabdrücke neu.</li>
  <li><b>Analysieren</b>: Partitionstabelle und Dateiliste, gelöschte Dateien eingeschlossen, Partition für Partition. Das E01-Abbild wird schreibgeschützt geöffnet (ewfmount) und am Ende wieder geschlossen.</li>
  <li><b>Bericht</b>: das Protokoll als HTML.</li>
</ol>"""),
("tempo", "Zeitleiste", """
<p>Bringt alles, was der Fall enthält, auf <b>eine einzige Zeitleiste in UTC</b>: Dateien der Abbilder (angelegt, geändert, gelesen), in den Abbildern gefundene Browserverläufe und aus den Erstmaßnahmen Prozesse, Anmeldungen, angelegte Benutzer, Dienste, geplante Aufgaben, Verbindungen und Surfverlauf.</p>
<ol class="passi">
  <li><b>„Zeitleiste erstellen“</b> (erneut, wenn neue Daten kommen: die Markierungen bleiben).</li>
  <li>Nach Zeitraum (z. B. <code>11/12/2026 22:00 → 12/12/2026 02:00</code>, TT/MM/JJJJ in UTC), Typ oder Wort filtern.</li>
  <li>Wichtige Ereignisse mit dem <b>Stern</b> markieren (Klick auf den Stern oder Doppelklick): sie kommen in den Bericht, und jede Markierung bleibt in der Beweismittelkette.</li>
  <li><b>„CSV exportieren“</b> speichert die aktuelle Ansicht mit ihrem Fingerabdruck.</li>
</ol>
<p class="nota"><b>UTC-Zeit:</b> der untersuchte Computer konnte eine andere Zeitzone oder Sommerzeit haben; in UTC sind alle Ereignisse vergleichbar.</p>"""),
("verbale", "Protokoll", """
<p>Die <b>Beweismittelkette</b> listet jeden Vorgang mit UTC-Zeit, Details, Werkzeugversion und Fingerabdrücken. Sie schreibt sich selbst und wird <b>nur ergänzt</b>: keine Zeile lässt sich löschen oder ändern. Hier können eigene <b>Notizen</b> ergänzt werden (was man gesehen hat, wer anwesend war, wo das Beweisstück lag): auch sie kommen mit Uhrzeit ins Register.</p>"""),
("relazione", "Bericht", """
<p><b>„Bericht erstellen“</b> schreibt eine eigenständige HTML-Datei in den Fallordner: Falldaten, Beweisstücke mit Fingerabdrücken, vollständige Beweismittelkette, Erstmaßnahmen (zu prüfende Einträge und Prüfung der Fingerabdrücke), markierte Ereignisse der Zeitleiste, Analyse und Werkzeuge mit Versionen. Sie öffnet sich im Browser und lässt sich als PDF drucken.</p>
<p>Die Texte der Beweisstücke (Beweismittelkette, zu prüfende Einträge, Ereignisse) sind in allen Sprachen <b>italienisch</b>: sie sind Akten des Falls.</p>"""),
('certificazione', 'Zertifizierbarer Fall', """
<p>Die <b>Fallart</b> wird <b>beim Eröffnen</b> gewählt (Dialog „Neuer Fall“ oder forensischer „Neuer Auftrag“) und nie mehr geändert: Eine Beweismittelkette zählt nur ohne Lücken.</p>
<ul>
  <li><b>Zertifizierbarer Fall</b> (empfohlen): ab dem ersten Moment kommt jeder Schritt in die <b>zertifizierte Kette</b>, mit der Prüfsumme des vorherigen verkettet und mit dem Arbeitsplatzschlüssel <b>signiert</b> (Ed25519). Mit Internet kommt ein RFC-3161-<b>Zeitstempel</b> dazu; offline bleiben die Zeitstempel „ausstehend“ und werden später ergänzt.</li>
  <li><b>Arbeitsfall</b>: Protokoll und Prüfsummen, ohne Signaturen und Zeitstempel (Triage, Übungen).</li>
</ul>
<p>Im Reiter <b>„Zertifizierung“</b>: „Integrität prüfen“ (Kette, Signaturen, Dateien, Zeitstempel), „Siegel / Foto hinzufügen“, „Übergabe erfassen“ (Quittung zum Ausdrucken und handschriftlich Unterschreiben; der unterschriebene Scan kommt mit „Anhängen“ dazu), „Sicherungsprotokoll“ und <b>„Paket für den Gutachter“</b>: ein Zip, das jeder <b>ohne NexusSec</b> prüfen kann (Anleitung in COME-VERIFICARE.txt, mit sha256sum und openssl).</p>
<p>Ein Arbeitsfall, der wichtig wird, wird <b>nicht hochgestuft</b>: „Verknüpften zertifizierbaren Fall eröffnen“ legt einen neuen Fall an, in den der alte als <b>dokumentierte Vorarbeit</b> (nicht zertifiziert) eingeht; das Original-Beweisstück wird von dort neu gesichert.</p>
<p>NexusSec hilft, ISO/IEC 27037 und das italienische Gesetz 48/2008 einzuhalten; über die Beweiskraft entscheidet stets das Gericht.</p>"""),
("glossario", "Glossar (Abkürzungen)", """
<div class="sigla" id="e01"><b>E01</b>: forensisches Abbildformat (Expert Witness): exakte Kopie der Festplatte mit Fingerabdrücken und Falldaten darin.</div>
<div class="sigla" id="impronta"><b>Fingerabdruck (SHA-256)</b>: ein aus dem Inhalt einer Datei berechneter Code; ändert sich ein einziges Byte, ändert sich der ganze Code.<span class="es">Beispiel: 9f2c…41ab</span></div>
<div class="sigla" id="custodia"><b>Beweismittelkette</b>: wer was wann mit welchem Werkzeug an jedem Beweisstück getan hat, vom Fund bis zum Bericht.</div>
<div class="sigla" id="volatile"><b>Flüchtige Daten</b>: was nur im Speicher des laufenden Computers existiert (Prozesse, Verbindungen) und beim Ausschalten verschwindet.</div>
<div class="sigla" id="macb"><b>MACB</b>: die vier Zeitstempel einer Datei: geändert, gelesen (Zugriff), Metadaten geändert, angelegt.</div>
<div class="sigla" id="ioc"><b>Indikator (IOC)</b>: ein bekanntes Angriffszeichen: Adresse, Domain, Fingerabdruck einer Schaddatei.</div>
<div class="sigla" id="stix"><b>STIX / MISP</b>: Formate zum Austausch von Indikatoren zwischen Werkzeugen und Organisationen.</div>"""),
("regole", "Regeln", """
<ul>
  <li>Reihenfolge der Flüchtigkeit: zuerst, was verschwindet (Erstmaßnahmen), dann die Festplatte.</li>
  <li>Nie am Original arbeiten: mit Schreibschutz erfassen und die Kopie analysieren.</li>
  <li>Das Sicherungsskript verändert den Computer trotzdem ein wenig (ein Prozess mehr, Dateien auf dem Stick): im Protokoll vermerken.</li>
  <li>Nur mit Auftrag oder Autorisierung arbeiten: der Fall hält alles fest.</li>
</ul>"""),
],
}
