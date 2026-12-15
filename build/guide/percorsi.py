# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Testi dei «Percorsi di lavoro»: 6 lavori tipici dall'inizio alla fine
# (5 lingue, ancore uguali). Pulsanti citati con le etichette vere di nxs_i18n.

TITOLO = {"it": "Percorsi di lavoro"}
NAV = "PERCORSI"

SUB = {
"it": "Sei lavori tipici dall'inizio alla fine, passo per passo: quale profilo scegliere, quali finestre aprire, quali strumenti lanciare e dove finiscono i risultati. Ogni percorso si chiude con un documento da consegnare.",
}

SEZIONI = {
"it": [
("inizio", "Prima di ogni percorso", """
<p>Tutti i percorsi cominciano allo stesso modo: così ogni comando, file e risultato finisce nella cartella giusta e nel registro.</p>
<ol class="passi">
  <li>Centro di Controllo → <b>Pratiche</b> → <b>Nuovo cliente</b> (una volta sola per cliente), poi <b>Nuova pratica</b> e <b>Apri la pratica</b>. In alto nella barra compare la sigla della pratica; i terminali nuovi si aprono nella sua cartella.</li>
  <li>Per i lavori su sistemi altrui: Centro di Controllo → <b>Perimetro autorizzato</b>. Scrivi committente, periodo e bersagli consentiti e premi <b>Salva</b>. Un lancio verso un bersaglio fuori perimetro viene segnalato (o bloccato, se lo scegli).</li>
  <li>Scegli il profilo indicato dal percorso (menu della barra → <b>Profilo: …  (cambia)</b>). Attivare un profilo non installa nulla: ogni strumento si installa la prima volta che lo lanci.</li>
  <li>A lavoro finito: Pratiche → <b>Chiudi la pratica…</b>. I file diventano di sola lettura e vengono sigillati con le loro impronte SHA-256.</li>
</ol>
<table><tr><th>Percorso</th><th>Profilo</th><th>Documento finale</th></tr>
<tr><td><a href="#rete">1. Pentest di rete</a></td><td>Red Team</td><td>Relazione di pentest + mappa dell'incarico</td></tr>
<tr><td><a href="#web">2. Pentest di un'applicazione web</a></td><td>Web Pentest</td><td>Relazione di pentest</td></tr>
<tr><td><a href="#incidente">3. Incidente su un PC Windows</a></td><td>Blue Team</td><td>Relazione del caso + notifiche</td></tr>
<tr><td><a href="#disco">4. Analisi forense di un disco</a></td><td>Digital Forensics</td><td>Verbale e relazione del caso</td></tr>
<tr><td><a href="#osint">5. Indagine OSINT con HORUS</a></td><td>OSINT</td><td>Fascicolo e report di HORUS</td></tr>
<tr><td><a href="#nis2">6. Presidio NIS2 di un ente</a></td><td>qualsiasi</td><td>Rapporto del Presidio</td></tr></table>"""),

("rete", "1. Pentest di rete", """
<p><b>Quando:</b> un cliente ti chiede di verificare la sua rete interna o i suoi server esposti. <b>Profilo:</b> Red Team (il menu mostra le fasi numerate).</p>
<ol class="passi">
  <li><b>Fase 0, prima di cominciare</b>: pratica aperta e perimetro con le reti del cliente (vedi «Prima di ogni percorso»).</li>
  <li><b>Fase 1, scopri</b>: elenca host e servizi e salva in formato leggibile dalla relazione:<br>
    <code>nmap -sV --script vulners -oX ~/NexusSec-loot/rete.xml 192.168.10.0/24</code><br>
    Per reti grandi prima <code>naabu</code> o <code>masscan</code>, poi nmap solo sugli host vivi.</li>
  <li><b>Fase 2, entra</b>: prova le credenziali deboli sui servizi trovati (<code>hydra … -o ~/NexusSec-loot/hydra.txt</code>) e gli exploit noti con <code>metasploit</code>. Solo sui bersagli del perimetro.</li>
  <li><b>Fase 3, Active Directory</b> (se c'è un dominio): <code>netexec</code>, <code>bloodhound-python</code> e <code>certipy</code> per utenti, gruppi, percorsi di attacco e certificati.</li>
  <li><b>Fase 4 e 5</b>: movimento laterale e password solo se il contratto lo prevede (<code>hashcat</code>/<code>john</code> sugli hash raccolti).</li>
  <li><b>Fase 6, chiudi</b>: Centro di Controllo → <b>Relazione di pentest</b>. Segna ogni reperto «Confermato» o «Falso positivo», guarda la <b>Mappa dell'incarico</b> e premi <b>Genera la relazione</b>.</li>
  <li>Chiudi la pratica: relazione, mappa, file degli strumenti e registro restano sigillati.</li>
</ol>
<p class="tip">Ogni lancio (menu, terminale o Assistente IA) finisce nel <b>Registro degli incarichi</b> con data, comando e bersaglio: è la prova di cosa hai fatto e quando.</p>"""),

("web", "2. Pentest di un'applicazione web", """
<p><b>Quando:</b> un sito o un portale del cliente va verificato prima della messa in linea o una volta l'anno. <b>Profilo:</b> Web Pentest.</p>
<ol class="passi">
  <li>Pratica aperta; nel perimetro metti il <b>dominio</b> (es. <code>portale.cliente.it</code>) e i sottodomini consentiti.</li>
  <li><b>Ricognizione</b>: <code>subfinder -d cliente.it</code> per i sottodomini, poi <code>httpx -l sottodomini.txt -json -o ~/NexusSec-loot/httpx.json</code> per capire quali rispondono e con quale tecnologia.</li>
  <li><b>Vulnerabilità note</b>: <code>nuclei -u https://portale.cliente.it -jsonl -o ~/NexusSec-loot/nuclei.jsonl</code> e <code>nikto -h https://portale.cliente.it -Format xml -o ~/NexusSec-loot/nikto.xml</code>.</li>
  <li><b>Cifratura</b>: <code>sslscan --xml=~/NexusSec-loot/tls.xml portale.cliente.it</code> (protocolli vecchi, certificati, cifrari deboli).</li>
  <li><b>Contenuti nascosti</b>: <code>ffuf</code> o <code>feroxbuster</code> per pagine e cartelle non collegate; se è WordPress, <code>wpscan --url … -f json -o /loot/wpscan.json</code>.</li>
  <li><b>Prove a mano</b>: <code>burpsuite</code> o <code>caido</code> per login, sessioni, permessi fra utenti e moduli. Annota quello che trovi nelle note del reperto.</li>
  <li>Centro di Controllo → <b>Relazione di pentest</b> → rivedi i reperti → <b>Genera la relazione</b>. Poi chiudi la pratica.</li>
</ol>"""),

("incidente", "3. Incidente su un PC Windows", """
<p><b>Quando:</b> un PC dell'ufficio si comporta in modo strano (finestre di riscatto, traffico anomalo, segnalazione dell'antivirus) ed è <b>ancora acceso</b>. <b>Profilo:</b> Blue Team.</p>
<ol class="passi">
  <li><b>Non spegnere il PC</b> e scollegalo dalla rete solo dopo la raccolta, se puoi aspettare: processi e connessioni spariscono allo spegnimento.</li>
  <li>Centro di Controllo → <b>Casi forensi</b> → <b>Nuovo caso</b> (dentro la pratica aperta) → scheda <b>Primo intervento</b> → <b>Prepara la chiavetta</b>.</li>
  <li>Sul PC sospetto apri la chiavetta e lancia <code>raccogli.cmd</code> come amministratore (su Linux <code>raccogli.sh</code>). Gli script fanno solo letture e scrivono i risultati sulla chiavetta.</li>
  <li>Torna su NexusSec → <b>Importa la raccolta</b>. Ogni file viene confrontato con la sua impronta ed entra nella catena di custodia; nel riquadro <b>Da guardare</b> trovi processi da cartelle sospette, avvii automatici nuovi e accessi strani.</li>
  <li>Scheda <b>Linea temporale</b> → <b>Costruisci la linea temporale</b>: eventi, processi e cronologia dei browser in un solo elenco ordinato.</li>
  <li>Registri eventi <code>.evtx</code>: fase 2 del Blue Team, <code>hayabusa</code> o <code>chainsaw</code> con le regole Sigma.</li>
  <li>Indicatori trovati (IP, domini, hash) → <b>Esporta per HORUS (STIX)</b>, per vedere se compaiono nei feed e nei bollettini.</li>
  <li>Se serve la copia del disco, prosegui con il <a href="#disco">percorso 4</a>. Se l'ente è soggetto NIS2, apri subito <b>Presidio NIS2</b> → <b>Notifiche</b> (<a href="#nis2">percorso 6</a>): il preallarme va mandato entro 24 ore.</li>
  <li>Scheda <b>Relazione</b> del caso → <b>Genera relazione</b>.</li>
</ol>"""),

("disco", "4. Analisi forense di un disco", """
<p><b>Quando:</b> hai un disco o una chiavetta da esaminare (PC spento, sequestro, dipendente uscito). <b>Profilo:</b> Digital Forensics.</p>
<ol class="passi">
  <li>Collega il disco. NexusSec lo <b>vede ma non lo monta</b> e non ci scrive mai da solo; se lo apri, lo apre in sola lettura.</li>
  <li>Centro di Controllo → <b>Casi forensi</b> → <b>Nuovo caso</b>: numero, esaminatore e descrizione finiscono nel verbale. Scegli subito <b>Caso certificabile (consigliato)</b>: la catena firmata vale dall'apertura e non si attiva dopo.</li>
  <li>Scheda <b>Acquisizione</b>: scegli il disco e conferma. Viene fatta la copia bit a bit con le impronte; poi <b>Verifica</b> ricontrolla gli hash della copia.</li>
  <li><b>Analisi</b>: partizioni, file (anche cancellati) e cronologia, sempre sulla copia e mai sull'originale. Le immagini E01 vengono aperte in sola lettura.</li>
  <li><b>Linea temporale</b> per ricostruire cosa è successo e quando; per approfondire, <code>autopsy</code>, <code>bulk-extractor</code> o <code>foremost</code> dal menu del profilo.</li>
  <li>Scheda <b>Verbale</b>: ogni operazione è già annotata; aggiungi le tue osservazioni con <b>Aggiungi al verbale</b>.</li>
  <li>Scheda <b>Relazione</b> → <b>Genera relazione</b>. Chi ha fretta può usare <b>Esegui tutto (acquisisci, verifica, analizza, relazione)</b>.</li>
  <li>Caso certificabile: scheda <b>Certificazione</b> → sigilli, consegne e <b>Pacchetto per il perito</b>, verificabile anche senza NexusSec.</li>
</ol>"""),

("osint", "5. Indagine OSINT con HORUS", """
<p><b>Quando:</b> devi ricostruire la presenza in rete di un'azienda (superficie d'attacco, persone esposte, fughe di dati) o verificare una fonte. <b>Profilo:</b> OSINT.</p>
<ol class="passi">
  <li>Pratica aperta; per una persona scrivi sempre il <b>motivo</b>: cercare dati su una persona è un trattamento di dati personali e il motivo resta nel registro.</li>
  <li>Apri <b>HORUS</b> (icona sul desktop o <code>nxs-horus</code>). Scheda <b>Recon</b>: scrivi il dominio o l'IP dell'azienda nell'<b>Obiettivo</b> e premi <b>Avvia la ricognizione</b>: DNS, certificati, sottodomini, servizi esposti, da tutte le fonti attive. <b>Tutto nel grafo</b> mostra le relazioni.</li>
  <li>Scheda <b>Social</b>: «Una persona» o «Un gruppo o un'azienda». I risultati sono collegamenti e profili da controllare, non giudizi.</li>
  <li><b>Pivot</b>: da ogni risultato salti ai dati collegati (stesso indirizzo, stesso certificato, stessa email).</li>
  <li>Scheda <b>GEOINT</b> per luoghi, foto e mappe; <b>Minacce</b> per sapere quali gruppi colpiscono il settore del cliente.</li>
  <li><b>Tutto nel fascicolo</b>: risultati, prove (le risposte delle fonti con la loro impronta) e note finiscono nel fascicolo d'indagine, che puoi riaprire e modificare.</li>
  <li>Scheda <b>Report</b>: titolo, analista e obiettivo, poi salva il dossier come report HTML autonomo in <code>~/NexusSec-loot/horus/</code>. Poi chiudi la pratica.</li>
</ol>
<p class="tip">Le fonti con chiave (Shodan, VirusTotal, WiGLE…) si attivano da Centro di Controllo → <b>Canali dati di HORUS</b>. Senza chiave HORUS usa solo le fonti libere.</p>"""),

("nis2", "6. Presidio NIS2 di un ente", """
<p><b>Quando:</b> segui un ente o un'azienda soggetta alla NIS2 (D.Lgs. 138/2024) e vuoi un controllo continuo, più le bozze pronte se succede un incidente. <b>Profilo:</b> qualsiasi.</p>
<ol class="passi">
  <li>Centro di Controllo → <b>Presidio NIS2</b> → <b>Nuovo ente</b>: nome, tipo di soggetto (essenziale o importante), referente.</li>
  <li>Scheda <b>Controlli di base</b>: segui le misure una per una; <b>Controlla la rete</b> cerca i dispositivi della rete locale con sole letture (niente password provate, reti pubbliche rifiutate).</li>
  <li>Scheda <b>Perimetro</b>: aggiungi domini e indirizzi pubblici dell'ente e premi <b>Controlla adesso</b>. Con il controllo automatico acceso, NexusSec lo ripete ogni giorno e ti avvisa solo delle novità (servizi nuovi, certificati in scadenza, vulnerabilità sfruttate).</li>
  <li>Ogni giorno: HORUS → <b>Bollettini CERT</b> per gli avvisi che riguardano i prodotti dell'ente.</li>
  <li>Se succede un incidente: scheda <b>Notifiche</b> → <b>Nuovo incidente</b>. Trovi le bozze già compilate per ACN (preallarme entro 24 ore, notifica entro 72 ore, relazione finale entro un mese) e, se ci sono dati personali, per il Garante (72 ore). Poi <b>Annota nel registro delle violazioni</b>.</li>
  <li>Scheda <b>Rapporto</b> → <b>Genera il rapporto</b>: lo stato delle misure, le novità del perimetro e gli incidenti, da presentare alla direzione.</li>
</ol>"""),
],
}

TITOLO.update({"en": "Work paths", "fr": "Parcours de travail", "es": "Recorridos de trabajo",
               "de": "Arbeitswege"})

SUB.update({
"en": "Six typical jobs from start to finish, step by step: which profile to choose, which windows to open, which tools to run and where the results end up. Each path ends with a document to hand over.",
"fr": "Six travaux typiques du début à la fin, pas à pas : quel profil choisir, quelles fenêtres ouvrir, quels outils lancer et où finissent les résultats. Chaque parcours se termine par un document à remettre.",
"es": "Seis trabajos típicos de principio a fin, paso a paso: qué perfil elegir, qué ventanas abrir, qué herramientas lanzar y dónde acaban los resultados. Cada recorrido termina con un documento para entregar.",
"de": "Sechs typische Aufgaben von Anfang bis Ende, Schritt für Schritt: welches Profil, welche Fenster, welche Werkzeuge und wo die Ergebnisse landen. Jeder Weg endet mit einem Dokument zur Übergabe.",
})

SEZIONI["en"] = [
("inizio", "Before every path", """
<p>Every path starts the same way, so that each command, file and result ends up in the right folder and in the journal.</p>
<ol class="passi">
  <li>Control Center → <b>Engagements</b> → <b>New client</b> (once per client), then <b>New engagement</b> and <b>Open the engagement</b>. The engagement code appears in the bar; new terminals open in its folder.</li>
  <li>For work on other people's systems: Control Center → <b>Authorised scope</b>. Enter client, period and allowed targets and press <b>Save</b>. A launch against a target outside the scope is flagged (or blocked, if you choose so).</li>
  <li>Choose the profile named by the path (bar menu → <b>Profile: …  (change)</b>). Activating a profile installs nothing: each tool is installed the first time you launch it.</li>
  <li>When the job is done: Engagements → <b>Close the engagement…</b>. The files become read-only and are sealed with their SHA-256 fingerprints.</li>
</ol>
<table><tr><th>Path</th><th>Profile</th><th>Final document</th></tr>
<tr><td><a href="#rete">1. Network pentest</a></td><td>Red Team</td><td>Pentest report + engagement map</td></tr>
<tr><td><a href="#web">2. Web application pentest</a></td><td>Web Pentest</td><td>Pentest report</td></tr>
<tr><td><a href="#incidente">3. Incident on a Windows PC</a></td><td>Blue Team</td><td>Case report + notifications</td></tr>
<tr><td><a href="#disco">4. Forensic analysis of a disk</a></td><td>Digital Forensics</td><td>Case record and report</td></tr>
<tr><td><a href="#osint">5. OSINT investigation with HORUS</a></td><td>OSINT</td><td>HORUS case file and report</td></tr>
<tr><td><a href="#nis2">6. NIS2 Presidio for an organisation</a></td><td>any</td><td>Presidio report</td></tr></table>"""),

("rete", "1. Network pentest", """
<p><b>When:</b> a client asks you to test their internal network or exposed servers. <b>Profile:</b> Red Team (the menu shows the numbered phases).</p>
<ol class="passi">
  <li><b>Phase 0, before starting</b>: engagement open and scope with the client's networks (see «Before every path»).</li>
  <li><b>Phase 1, discover</b>: list hosts and services and save them in a format the report can read:<br>
    <code>nmap -sV --script vulners -oX ~/NexusSec-loot/rete.xml 192.168.10.0/24</code><br>
    For large networks use <code>naabu</code> or <code>masscan</code> first, then nmap only on live hosts.</li>
  <li><b>Phase 2, get in</b>: try weak credentials on the services found (<code>hydra … -o ~/NexusSec-loot/hydra.txt</code>) and known exploits with <code>metasploit</code>. Only on in-scope targets.</li>
  <li><b>Phase 3, Active Directory</b> (if there is a domain): <code>netexec</code>, <code>bloodhound-python</code> and <code>certipy</code> for users, groups, attack paths and certificates.</li>
  <li><b>Phases 4 and 5</b>: lateral movement and passwords only if the contract allows it (<code>hashcat</code>/<code>john</code> on the collected hashes).</li>
  <li><b>Phase 6, close</b>: Control Center → <b>Pentest report</b>. Mark each finding «Confirmed» or «False positive», look at the <b>Engagement map</b> and press <b>Generate the report</b>.</li>
  <li>Close the engagement: report, map, tool files and journal stay sealed.</li>
</ol>
<p class="tip">Every launch (menu, terminal or AI Assistant) goes into the <b>Engagement journal</b> with date, command and target: it is the proof of what you did and when.</p>"""),

("web", "2. Web application pentest", """
<p><b>When:</b> a client's site or portal must be tested before going live or once a year. <b>Profile:</b> Web Pentest.</p>
<ol class="passi">
  <li>Engagement open; in the scope put the <b>domain</b> (e.g. <code>portal.client.com</code>) and the allowed subdomains.</li>
  <li><b>Reconnaissance</b>: <code>subfinder -d client.com</code> for subdomains, then <code>httpx -l subdomains.txt -json -o ~/NexusSec-loot/httpx.json</code> to see which ones answer and with which technology.</li>
  <li><b>Known vulnerabilities</b>: <code>nuclei -u https://portal.client.com -jsonl -o ~/NexusSec-loot/nuclei.jsonl</code> and <code>nikto -h https://portal.client.com -Format xml -o ~/NexusSec-loot/nikto.xml</code>.</li>
  <li><b>Encryption</b>: <code>sslscan --xml=~/NexusSec-loot/tls.xml portal.client.com</code> (old protocols, certificates, weak ciphers).</li>
  <li><b>Hidden content</b>: <code>ffuf</code> or <code>feroxbuster</code> for unlinked pages and folders; for WordPress, <code>wpscan --url … -f json -o /loot/wpscan.json</code>.</li>
  <li><b>Manual tests</b>: <code>burpsuite</code> or <code>caido</code> for login, sessions, permissions between users and forms. Write what you find in the finding's notes.</li>
  <li>Control Center → <b>Pentest report</b> → review the findings → <b>Generate the report</b>. Then close the engagement.</li>
</ol>"""),

("incidente", "3. Incident on a Windows PC", """
<p><b>When:</b> an office PC behaves strangely (ransom windows, unusual traffic, antivirus alert) and is <b>still switched on</b>. <b>Profile:</b> Blue Team.</p>
<ol class="passi">
  <li><b>Do not switch the PC off</b>, and disconnect it from the network only after the collection, if you can wait: processes and connections vanish at shutdown.</li>
  <li>Control Center → <b>Forensic cases</b> → <b>New case</b> (inside the open engagement) → <b>First response</b> tab → <b>Prepare the USB stick</b>.</li>
  <li>On the suspicious PC open the stick and run <code>raccogli.cmd</code> as administrator (on Linux <code>raccogli.sh</code>). The scripts only read and write their results to the stick.</li>
  <li>Back on NexusSec → <b>Import the collection</b>. Each file is checked against its fingerprint and enters the chain of custody; the <b>To look at</b> box shows processes from suspicious folders, new autoruns and strange logons.</li>
  <li><b>Timeline</b> tab → <b>Build the timeline</b>: events, processes and browser history in one ordered list.</li>
  <li><code>.evtx</code> event logs: Blue Team phase 2, <code>hayabusa</code> or <code>chainsaw</code> with the Sigma rules.</li>
  <li>Indicators found (IPs, domains, hashes) → <b>Export for HORUS (STIX)</b>, to see whether they appear in feeds and bulletins.</li>
  <li>If you need a copy of the disk, continue with <a href="#disco">path 4</a>. If the organisation falls under NIS2, open <b>NIS2 Presidio</b> → <b>Notifications</b> right away (<a href="#nis2">path 6</a>): the early warning is due within 24 hours.</li>
  <li>Case <b>Report</b> tab → <b>Generate report</b>.</li>
</ol>"""),

("disco", "4. Forensic analysis of a disk", """
<p><b>When:</b> you have a disk or USB stick to examine (PC switched off, seizure, employee who left). <b>Profile:</b> Digital Forensics.</p>
<ol class="passi">
  <li>Connect the disk. NexusSec <b>sees it but does not mount it</b> and never writes to it on its own; if you open it, it opens read-only.</li>
  <li>Control Center → <b>Forensic cases</b> → <b>New case</b>: number, examiner and description go into the record. Choose <b>Certifiable case (recommended)</b> right away: the signed chain is valid from the opening and cannot be switched on later.</li>
  <li><b>Acquisition</b> tab: choose the disk and confirm. A bit-for-bit copy is made with its fingerprints; then <b>Verify</b> rechecks the hashes of the copy.</li>
  <li><b>Analysis</b>: partitions, files (deleted ones too) and history, always on the copy and never on the original. E01 images are opened read-only.</li>
  <li><b>Timeline</b> to reconstruct what happened and when; to go deeper, <code>autopsy</code>, <code>bulk-extractor</code> or <code>foremost</code> from the profile menu.</li>
  <li><b>Record</b> tab: every operation is already noted; add your observations with <b>Add to record</b>.</li>
  <li><b>Report</b> tab → <b>Generate report</b>. In a hurry, use <b>Run all (acquire, verify, analyze, report)</b>.</li>
  <li>Certifiable case: <b>Certification</b> tab → seals, handovers and <b>Package for the expert</b>, verifiable even without NexusSec.</li>
</ol>"""),

("osint", "5. OSINT investigation with HORUS", """
<p><b>When:</b> you must map a company's online presence (attack surface, exposed people, data leaks) or check a source. <b>Profile:</b> OSINT.</p>
<ol class="passi">
  <li>Engagement open; for a person always write the <b>reason</b>: searching for data about a person is processing of personal data and the reason stays in the journal.</li>
  <li>Open <b>HORUS</b> (desktop icon or <code>nxs-horus</code>). <b>Recon</b> tab: type the company's domain or IP in <b>Target</b> and press <b>Start reconnaissance</b>: DNS, certificates, subdomains, exposed services, from all active sources. <b>All to the graph</b> shows the relations.</li>
  <li><b>Social</b> tab: «A person» or «A group or a company». The results are links and profiles to check, not judgements.</li>
  <li><b>Pivot</b>: from each result you jump to the linked data (same address, same certificate, same email).</li>
  <li><b>GEOINT</b> tab for places, photos and maps; <b>Threats</b> to learn which groups target the client's sector.</li>
  <li><b>All to the case file</b>: results, evidence (the sources' answers with their fingerprint) and notes go into the investigation file, which you can reopen and edit.</li>
  <li><b>Report</b> tab: title, analyst and objective, then save the dossier as a self-contained HTML report in <code>~/NexusSec-loot/horus/</code>. Then close the engagement.</li>
</ol>
<p class="tip">Sources with a key (Shodan, VirusTotal, WiGLE…) are enabled from Control Center → <b>HORUS data channels</b>. Without keys HORUS uses only the free sources.</p>"""),

("nis2", "6. NIS2 Presidio for an organisation", """
<p><b>When:</b> you look after an organisation subject to NIS2 (Italian Legislative Decree 138/2024) and want continuous checks, plus ready drafts if an incident happens. <b>Profile:</b> any.</p>
<ol class="passi">
  <li>Control Center → <b>NIS2 Presidio</b> → <b>New organisation</b>: name, type of entity (essential or important), contact person.</li>
  <li><b>Baseline checks</b> tab: go through the measures one by one; <b>Check the network</b> looks for the devices of the local network with read-only checks (no passwords tried, public networks refused).</li>
  <li><b>Perimeter</b> tab: add the organisation's domains and public addresses and press <b>Check now</b>. With the automatic check on, NexusSec repeats it every day and only tells you about changes (new services, expiring certificates, exploited vulnerabilities).</li>
  <li>Every day: HORUS → <b>CERT bulletins</b> for the advisories about the organisation's products.</li>
  <li>If an incident happens: <b>Notifications</b> tab → <b>New incident</b>. You get drafts already filled in for ACN (early warning within 24 hours, notification within 72 hours, final report within one month) and, if personal data is involved, for the Data Protection Authority (72 hours). Then <b>Record in the breach register</b>.</li>
  <li><b>Report</b> tab → <b>Generate the report</b>: state of the measures, perimeter changes and incidents, to present to management.</li>
</ol>"""),
]

SEZIONI["fr"] = [
("inizio", "Avant chaque parcours", """
<p>Tous les parcours commencent de la même façon : ainsi chaque commande, fichier et résultat finit dans le bon dossier et dans le registre.</p>
<ol class="passi">
  <li>Centre de contrôle → <b>Dossiers</b> → <b>Nouveau client</b> (une seule fois par client), puis <b>Nouveau dossier</b> et <b>Ouvrir le dossier</b>. Le code du dossier apparaît dans la barre ; les nouveaux terminaux s'ouvrent dans son dossier.</li>
  <li>Pour un travail sur les systèmes d'autrui : Centre de contrôle → <b>Périmètre autorisé</b>. Indiquez le client, la période et les cibles permises, puis <b>Enregistrer</b>. Un lancement vers une cible hors périmètre est signalé (ou bloqué, si vous le choisissez).</li>
  <li>Choisissez le profil indiqué par le parcours (menu de la barre → <b>Profil : …  (changer)</b>). Activer un profil n'installe rien : chaque outil s'installe au premier lancement.</li>
  <li>Travail terminé : Dossiers → <b>Clore le dossier…</b>. Les fichiers passent en lecture seule et sont scellés avec leurs empreintes SHA-256.</li>
</ol>
<table><tr><th>Parcours</th><th>Profil</th><th>Document final</th></tr>
<tr><td><a href="#rete">1. Pentest réseau</a></td><td>Red Team</td><td>Rapport de pentest + carte de la mission</td></tr>
<tr><td><a href="#web">2. Pentest d'une application web</a></td><td>Web Pentest</td><td>Rapport de pentest</td></tr>
<tr><td><a href="#incidente">3. Incident sur un PC Windows</a></td><td>Blue Team</td><td>Rapport de l'affaire + notifications</td></tr>
<tr><td><a href="#disco">4. Analyse forensique d'un disque</a></td><td>Digital Forensics</td><td>Procès-verbal et rapport</td></tr>
<tr><td><a href="#osint">5. Enquête OSINT avec HORUS</a></td><td>OSINT</td><td>Dossier et rapport HORUS</td></tr>
<tr><td><a href="#nis2">6. Presidio NIS2 d'une organisation</a></td><td>tous</td><td>Rapport du Presidio</td></tr></table>"""),

("rete", "1. Pentest réseau", """
<p><b>Quand :</b> un client vous demande de tester son réseau interne ou ses serveurs exposés. <b>Profil :</b> Red Team (le menu montre les phases numérotées).</p>
<ol class="passi">
  <li><b>Phase 0, avant de commencer</b> : dossier ouvert et périmètre avec les réseaux du client (voir « Avant chaque parcours »).</li>
  <li><b>Phase 1, découvrir</b> : listez hôtes et services et enregistrez-les dans un format lisible par le rapport :<br>
    <code>nmap -sV --script vulners -oX ~/NexusSec-loot/rete.xml 192.168.10.0/24</code><br>
    Pour les grands réseaux, d'abord <code>naabu</code> ou <code>masscan</code>, puis nmap seulement sur les hôtes actifs.</li>
  <li><b>Phase 2, entrer</b> : essayez les identifiants faibles sur les services trouvés (<code>hydra … -o ~/NexusSec-loot/hydra.txt</code>) et les exploits connus avec <code>metasploit</code>. Uniquement sur les cibles du périmètre.</li>
  <li><b>Phase 3, Active Directory</b> (s'il y a un domaine) : <code>netexec</code>, <code>bloodhound-python</code> et <code>certipy</code> pour utilisateurs, groupes, chemins d'attaque et certificats.</li>
  <li><b>Phases 4 et 5</b> : mouvement latéral et mots de passe seulement si le contrat le prévoit (<code>hashcat</code>/<code>john</code> sur les hachages récoltés).</li>
  <li><b>Phase 6, clore</b> : Centre de contrôle → <b>Rapport de pentest</b>. Marquez chaque constat « Confirmé » ou « Faux positif », regardez la <b>Carte de la mission</b> et appuyez sur <b>Générer le rapport</b>.</li>
  <li>Clôturez le dossier : rapport, carte, fichiers des outils et registre restent scellés.</li>
</ol>
<p class="tip">Chaque lancement (menu, terminal ou Assistant IA) entre dans le <b>Registre des missions</b> avec date, commande et cible : c'est la preuve de ce que vous avez fait et quand.</p>"""),

("web", "2. Pentest d'une application web", """
<p><b>Quand :</b> un site ou un portail du client doit être testé avant sa mise en ligne ou une fois par an. <b>Profil :</b> Web Pentest.</p>
<ol class="passi">
  <li>Dossier ouvert ; dans le périmètre, mettez le <b>domaine</b> (ex. <code>portail.client.fr</code>) et les sous-domaines permis.</li>
  <li><b>Reconnaissance</b> : <code>subfinder -d client.fr</code> pour les sous-domaines, puis <code>httpx -l sousdomaines.txt -json -o ~/NexusSec-loot/httpx.json</code> pour voir lesquels répondent et avec quelle technologie.</li>
  <li><b>Vulnérabilités connues</b> : <code>nuclei -u https://portail.client.fr -jsonl -o ~/NexusSec-loot/nuclei.jsonl</code> et <code>nikto -h https://portail.client.fr -Format xml -o ~/NexusSec-loot/nikto.xml</code>.</li>
  <li><b>Chiffrement</b> : <code>sslscan --xml=~/NexusSec-loot/tls.xml portail.client.fr</code> (anciens protocoles, certificats, chiffrements faibles).</li>
  <li><b>Contenus cachés</b> : <code>ffuf</code> ou <code>feroxbuster</code> pour les pages et dossiers non liés ; pour WordPress, <code>wpscan --url … -f json -o /loot/wpscan.json</code>.</li>
  <li><b>Tests manuels</b> : <code>burpsuite</code> ou <code>caido</code> pour connexion, sessions, droits entre utilisateurs et formulaires. Notez ce que vous trouvez dans les notes du constat.</li>
  <li>Centre de contrôle → <b>Rapport de pentest</b> → revoyez les constats → <b>Générer le rapport</b>. Puis clôturez le dossier.</li>
</ol>"""),

("incidente", "3. Incident sur un PC Windows", """
<p><b>Quand :</b> un PC du bureau se comporte bizarrement (fenêtres de rançon, trafic anormal, alerte antivirus) et il est <b>encore allumé</b>. <b>Profil :</b> Blue Team.</p>
<ol class="passi">
  <li><b>N'éteignez pas le PC</b> et ne le débranchez du réseau qu'après la collecte, si vous pouvez attendre : processus et connexions disparaissent à l'extinction.</li>
  <li>Centre de contrôle → <b>Dossiers forensiques</b> → <b>Nouvelle affaire</b> (dans le dossier ouvert) → onglet <b>Première intervention</b> → <b>Préparer la clé</b>.</li>
  <li>Sur le PC suspect, ouvrez la clé et lancez <code>raccogli.cmd</code> en administrateur (sous Linux <code>raccogli.sh</code>). Les scripts ne font que lire et écrivent leurs résultats sur la clé.</li>
  <li>De retour sur NexusSec → <b>Importer la collecte</b>. Chaque fichier est comparé à son empreinte et entre dans la chaîne de possession ; le cadre <b>À examiner</b> montre les processus lancés depuis des dossiers suspects, les nouveaux démarrages automatiques et les connexions étranges.</li>
  <li>Onglet <b>Chronologie</b> → <b>Construire la chronologie</b> : événements, processus et historique des navigateurs dans une seule liste ordonnée.</li>
  <li>Journaux d'événements <code>.evtx</code> : phase 2 du Blue Team, <code>hayabusa</code> ou <code>chainsaw</code> avec les règles Sigma.</li>
  <li>Indicateurs trouvés (IP, domaines, hachages) → <b>Exporter pour HORUS (STIX)</b>, pour voir s'ils apparaissent dans les flux et les bulletins.</li>
  <li>S'il faut la copie du disque, continuez avec le <a href="#disco">parcours 4</a>. Si l'organisation relève de NIS2, ouvrez tout de suite <b>Presidio NIS2</b> → <b>Notifications</b> (<a href="#nis2">parcours 6</a>) : l'alerte précoce doit partir dans les 24 heures.</li>
  <li>Onglet <b>Rapport</b> de l'affaire → <b>Générer le rapport</b>.</li>
</ol>"""),

("disco", "4. Analyse forensique d'un disque", """
<p><b>Quand :</b> vous avez un disque ou une clé à examiner (PC éteint, saisie, salarié parti). <b>Profil :</b> Digital Forensics.</p>
<ol class="passi">
  <li>Branchez le disque. NexusSec <b>le voit mais ne le monte pas</b> et n'y écrit jamais tout seul ; si vous l'ouvrez, il s'ouvre en lecture seule.</li>
  <li>Centre de contrôle → <b>Dossiers forensiques</b> → <b>Nouvelle affaire</b> : numéro, examinateur et description vont dans le procès-verbal. Choisissez tout de suite <b>Affaire certifiable (recommandé)</b> : la chaîne signée vaut dès l'ouverture et ne s'active pas après.</li>
  <li>Onglet <b>Acquisition</b> : choisissez le disque et confirmez. Une copie bit à bit est faite avec ses empreintes ; puis <b>Vérification</b> recontrôle les hachages de la copie.</li>
  <li><b>Analyse</b> : partitions, fichiers (même effacés) et historique, toujours sur la copie et jamais sur l'original. Les images E01 sont ouvertes en lecture seule.</li>
  <li><b>Chronologie</b> pour reconstruire ce qui s'est passé et quand ; pour approfondir, <code>autopsy</code>, <code>bulk-extractor</code> ou <code>foremost</code> depuis le menu du profil.</li>
  <li>Onglet <b>Procès-verbal</b> : chaque opération est déjà notée ; ajoutez vos observations avec <b>Ajouter au procès-verbal</b>.</li>
  <li>Onglet <b>Rapport</b> → <b>Générer le rapport</b>. Si vous êtes pressé : <b>Tout exécuter (acquérir, vérifier, analyser, rapport)</b>.</li>
  <li>Affaire certifiable : onglet <b>Certification</b> → scellés, remises et <b>Paquet pour l'expert</b>, vérifiable même sans NexusSec.</li>
</ol>"""),

("osint", "5. Enquête OSINT avec HORUS", """
<p><b>Quand :</b> vous devez reconstituer la présence en ligne d'une entreprise (surface d'attaque, personnes exposées, fuites de données) ou vérifier une source. <b>Profil :</b> OSINT.</p>
<ol class="passi">
  <li>Dossier ouvert ; pour une personne, écrivez toujours le <b>motif</b> : rechercher des données sur une personne est un traitement de données personnelles et le motif reste dans le registre.</li>
  <li>Ouvrez <b>HORUS</b> (icône du bureau ou <code>nxs-horus</code>). Onglet <b>Recon</b> : saisissez le domaine ou l'IP de l'entreprise dans <b>Cible</b> et appuyez sur <b>Lancer la reconnaissance</b> : DNS, certificats, sous-domaines, services exposés, depuis toutes les sources actives. <b>Tout dans le graphe</b> montre les relations.</li>
  <li>Onglet <b>Social</b> : « Une personne » ou « Un groupe ou une entreprise ». Les résultats sont des liens et des profils à vérifier, pas des jugements.</li>
  <li><b>Pivot</b> : depuis chaque résultat vous passez aux données liées (même adresse, même certificat, même e-mail).</li>
  <li>Onglet <b>GEOINT</b> pour les lieux, photos et cartes ; <b>Menaces</b> pour savoir quels groupes visent le secteur du client.</li>
  <li><b>Tout dans le dossier</b> : résultats, preuves (les réponses des sources avec leur empreinte) et notes vont dans le dossier d'enquête, que vous pouvez rouvrir et modifier.</li>
  <li>Onglet <b>Rapport</b> : titre, analyste et objectif, puis enregistrez le dossier en rapport HTML autonome dans <code>~/NexusSec-loot/horus/</code>. Puis clôturez le dossier.</li>
</ol>
<p class="tip">Les sources à clé (Shodan, VirusTotal, WiGLE…) s'activent depuis Centre de contrôle → <b>Canaux de données HORUS</b>. Sans clé, HORUS n'utilise que les sources libres.</p>"""),

("nis2", "6. Presidio NIS2 d'une organisation", """
<p><b>Quand :</b> vous suivez une organisation soumise à NIS2 (décret législatif italien 138/2024) et voulez un contrôle continu, plus des brouillons prêts en cas d'incident. <b>Profil :</b> tous.</p>
<ol class="passi">
  <li>Centre de contrôle → <b>Presidio NIS2</b> → <b>Nouvelle organisation</b> : nom, type d'entité (essentielle ou importante), référent.</li>
  <li>Onglet <b>Contrôles de base</b> : suivez les mesures une à une ; <b>Contrôler le réseau</b> cherche les appareils du réseau local en lecture seule (aucun mot de passe essayé, réseaux publics refusés).</li>
  <li>Onglet <b>Périmètre</b> : ajoutez les domaines et adresses publiques de l'organisation et appuyez sur <b>Contrôler maintenant</b>. Avec le contrôle automatique activé, NexusSec le répète chaque jour et ne vous signale que les nouveautés (nouveaux services, certificats qui expirent, vulnérabilités exploitées).</li>
  <li>Chaque jour : HORUS → <b>Bulletins des CERT</b> pour les avis qui concernent les produits de l'organisation.</li>
  <li>En cas d'incident : onglet <b>Notifications</b> → <b>Nouvel incident</b>. Vous trouvez les brouillons déjà remplis pour l'ACN (alerte précoce sous 24 heures, notification sous 72 heures, rapport final sous un mois) et, s'il y a des données personnelles, pour l'autorité de protection des données (72 heures). Puis <b>Inscrire au registre des violations</b>.</li>
  <li>Onglet <b>Rapport</b> → <b>Générer le rapport</b> : état des mesures, nouveautés du périmètre et incidents, à présenter à la direction.</li>
</ol>"""),
]

SEZIONI["es"] = [
("inizio", "Antes de cada recorrido", """
<p>Todos los recorridos empiezan igual: así cada comando, archivo y resultado acaba en la carpeta correcta y en el registro.</p>
<ol class="passi">
  <li>Centro de Control → <b>Expedientes</b> → <b>Nuevo cliente</b> (una sola vez por cliente), luego <b>Nuevo expediente</b> y <b>Abrir el expediente</b>. El código del expediente aparece en la barra; los terminales nuevos se abren en su carpeta.</li>
  <li>Para trabajos en sistemas ajenos: Centro de Control → <b>Perímetro autorizado</b>. Escribe cliente, periodo y objetivos permitidos y pulsa <b>Guardar</b>. Un lanzamiento contra un objetivo fuera del perímetro se señala (o se bloquea, si lo eliges).</li>
  <li>Elige el perfil que indica el recorrido (menú de la barra → <b>Perfil: …  (cambiar)</b>). Activar un perfil no instala nada: cada herramienta se instala la primera vez que la lanzas.</li>
  <li>Al terminar: Expedientes → <b>Cerrar el expediente…</b>. Los archivos pasan a solo lectura y se sellan con sus huellas SHA-256.</li>
</ol>
<table><tr><th>Recorrido</th><th>Perfil</th><th>Documento final</th></tr>
<tr><td><a href="#rete">1. Pentest de red</a></td><td>Red Team</td><td>Informe de pentest + mapa del encargo</td></tr>
<tr><td><a href="#web">2. Pentest de una aplicación web</a></td><td>Web Pentest</td><td>Informe de pentest</td></tr>
<tr><td><a href="#incidente">3. Incidente en un PC Windows</a></td><td>Blue Team</td><td>Informe del caso + notificaciones</td></tr>
<tr><td><a href="#disco">4. Análisis forense de un disco</a></td><td>Digital Forensics</td><td>Acta e informe del caso</td></tr>
<tr><td><a href="#osint">5. Investigación OSINT con HORUS</a></td><td>OSINT</td><td>Expediente e informe de HORUS</td></tr>
<tr><td><a href="#nis2">6. Presidio NIS2 de una entidad</a></td><td>cualquiera</td><td>Informe del Presidio</td></tr></table>"""),

("rete", "1. Pentest de red", """
<p><b>Cuándo:</b> un cliente te pide verificar su red interna o sus servidores expuestos. <b>Perfil:</b> Red Team (el menú muestra las fases numeradas).</p>
<ol class="passi">
  <li><b>Fase 0, antes de empezar</b>: expediente abierto y perímetro con las redes del cliente (ver «Antes de cada recorrido»).</li>
  <li><b>Fase 1, descubre</b>: enumera hosts y servicios y guárdalos en un formato que el informe sepa leer:<br>
    <code>nmap -sV --script vulners -oX ~/NexusSec-loot/rete.xml 192.168.10.0/24</code><br>
    En redes grandes primero <code>naabu</code> o <code>masscan</code>, luego nmap solo sobre los hosts activos.</li>
  <li><b>Fase 2, entra</b>: prueba credenciales débiles en los servicios encontrados (<code>hydra … -o ~/NexusSec-loot/hydra.txt</code>) y exploits conocidos con <code>metasploit</code>. Solo sobre objetivos del perímetro.</li>
  <li><b>Fase 3, Active Directory</b> (si hay dominio): <code>netexec</code>, <code>bloodhound-python</code> y <code>certipy</code> para usuarios, grupos, rutas de ataque y certificados.</li>
  <li><b>Fases 4 y 5</b>: movimiento lateral y contraseñas solo si el contrato lo prevé (<code>hashcat</code>/<code>john</code> sobre los hashes obtenidos).</li>
  <li><b>Fase 6, cierra</b>: Centro de Control → <b>Informe de pentest</b>. Marca cada hallazgo «Confirmado» o «Falso positivo», mira el <b>Mapa del encargo</b> y pulsa <b>Generar el informe</b>.</li>
  <li>Cierra el expediente: informe, mapa, archivos de las herramientas y registro quedan sellados.</li>
</ol>
<p class="tip">Cada lanzamiento (menú, terminal o Asistente IA) entra en el <b>Registro de encargos</b> con fecha, comando y objetivo: es la prueba de lo que hiciste y cuándo.</p>"""),

("web", "2. Pentest de una aplicación web", """
<p><b>Cuándo:</b> un sitio o portal del cliente debe verificarse antes de publicarse o una vez al año. <b>Perfil:</b> Web Pentest.</p>
<ol class="passi">
  <li>Expediente abierto; en el perímetro pon el <b>dominio</b> (p. ej. <code>portal.cliente.es</code>) y los subdominios permitidos.</li>
  <li><b>Reconocimiento</b>: <code>subfinder -d cliente.es</code> para los subdominios, luego <code>httpx -l subdominios.txt -json -o ~/NexusSec-loot/httpx.json</code> para ver cuáles responden y con qué tecnología.</li>
  <li><b>Vulnerabilidades conocidas</b>: <code>nuclei -u https://portal.cliente.es -jsonl -o ~/NexusSec-loot/nuclei.jsonl</code> y <code>nikto -h https://portal.cliente.es -Format xml -o ~/NexusSec-loot/nikto.xml</code>.</li>
  <li><b>Cifrado</b>: <code>sslscan --xml=~/NexusSec-loot/tls.xml portal.cliente.es</code> (protocolos antiguos, certificados, cifrados débiles).</li>
  <li><b>Contenido oculto</b>: <code>ffuf</code> o <code>feroxbuster</code> para páginas y carpetas no enlazadas; si es WordPress, <code>wpscan --url … -f json -o /loot/wpscan.json</code>.</li>
  <li><b>Pruebas manuales</b>: <code>burpsuite</code> o <code>caido</code> para inicio de sesión, sesiones, permisos entre usuarios y formularios. Anota lo que encuentres en las notas del hallazgo.</li>
  <li>Centro de Control → <b>Informe de pentest</b> → revisa los hallazgos → <b>Generar el informe</b>. Luego cierra el expediente.</li>
</ol>"""),

("incidente", "3. Incidente en un PC Windows", """
<p><b>Cuándo:</b> un PC de la oficina se comporta de forma extraña (ventanas de rescate, tráfico anómalo, aviso del antivirus) y está <b>todavía encendido</b>. <b>Perfil:</b> Blue Team.</p>
<ol class="passi">
  <li><b>No apagues el PC</b> y desconéctalo de la red solo después de la recogida, si puedes esperar: procesos y conexiones desaparecen al apagarlo.</li>
  <li>Centro de Control → <b>Casos forenses</b> → <b>Nuevo caso</b> (dentro del expediente abierto) → pestaña <b>Primera intervención</b> → <b>Preparar la memoria USB</b>.</li>
  <li>En el PC sospechoso abre la memoria y ejecuta <code>raccogli.cmd</code> como administrador (en Linux <code>raccogli.sh</code>). Los scripts solo leen y escriben sus resultados en la memoria.</li>
  <li>De vuelta en NexusSec → <b>Importar la recogida</b>. Cada archivo se compara con su huella y entra en la cadena de custodia; el recuadro <b>Para revisar</b> muestra procesos de carpetas sospechosas, inicios automáticos nuevos y accesos extraños.</li>
  <li>Pestaña <b>Línea temporal</b> → <b>Construir la línea temporal</b>: eventos, procesos e historial de los navegadores en una sola lista ordenada.</li>
  <li>Registros de eventos <code>.evtx</code>: fase 2 del Blue Team, <code>hayabusa</code> o <code>chainsaw</code> con las reglas Sigma.</li>
  <li>Indicadores encontrados (IP, dominios, hashes) → <b>Exportar para HORUS (STIX)</b>, para ver si aparecen en los feeds y boletines.</li>
  <li>Si necesitas la copia del disco, sigue con el <a href="#disco">recorrido 4</a>. Si la entidad está sujeta a NIS2, abre enseguida <b>Presidio NIS2</b> → <b>Notificaciones</b> (<a href="#nis2">recorrido 6</a>): la alerta temprana debe enviarse en 24 horas.</li>
  <li>Pestaña <b>Informe</b> del caso → <b>Generar informe</b>.</li>
</ol>"""),

("disco", "4. Análisis forense de un disco", """
<p><b>Cuándo:</b> tienes un disco o una memoria USB que examinar (PC apagado, incautación, empleado que se fue). <b>Perfil:</b> Digital Forensics.</p>
<ol class="passi">
  <li>Conecta el disco. NexusSec <b>lo ve pero no lo monta</b> y nunca escribe en él por su cuenta; si lo abres, se abre en solo lectura.</li>
  <li>Centro de Control → <b>Casos forenses</b> → <b>Nuevo caso</b>: número, examinador y descripción van al acta. Elige enseguida <b>Caso certificable (recomendado)</b>: la cadena firmada vale desde la apertura y no se activa después.</li>
  <li>Pestaña <b>Adquisición</b>: elige el disco y confirma. Se hace la copia bit a bit con sus huellas; luego <b>Verificación</b> vuelve a comprobar los hashes de la copia.</li>
  <li><b>Análisis</b>: particiones, archivos (también borrados) e historial, siempre sobre la copia y nunca sobre el original. Las imágenes E01 se abren en solo lectura.</li>
  <li><b>Línea temporal</b> para reconstruir qué pasó y cuándo; para profundizar, <code>autopsy</code>, <code>bulk-extractor</code> o <code>foremost</code> desde el menú del perfil.</li>
  <li>Pestaña <b>Acta</b>: cada operación ya está anotada; añade tus observaciones con <b>Añadir al acta</b>.</li>
  <li>Pestaña <b>Informe</b> → <b>Generar informe</b>. Si tienes prisa: <b>Ejecutar todo (adquirir, verificar, analizar, informe)</b>.</li>
  <li>Caso certificable: pestaña <b>Certificación</b> → precintos, entregas y <b>Paquete para el perito</b>, verificable incluso sin NexusSec.</li>
</ol>"""),

("osint", "5. Investigación OSINT con HORUS", """
<p><b>Cuándo:</b> debes reconstruir la presencia en internet de una empresa (superficie de ataque, personas expuestas, filtraciones de datos) o verificar una fuente. <b>Perfil:</b> OSINT.</p>
<ol class="passi">
  <li>Expediente abierto; para una persona escribe siempre el <b>motivo</b>: buscar datos de una persona es un tratamiento de datos personales y el motivo queda en el registro.</li>
  <li>Abre <b>HORUS</b> (icono del escritorio o <code>nxs-horus</code>). Pestaña <b>Recon</b>: escribe el dominio o la IP de la empresa en <b>Objetivo</b> y pulsa <b>Iniciar el reconocimiento</b>: DNS, certificados, subdominios, servicios expuestos, de todas las fuentes activas. <b>Todo al grafo</b> muestra las relaciones.</li>
  <li>Pestaña <b>Social</b>: «Una persona» o «Un grupo o una empresa». Los resultados son enlaces y perfiles que comprobar, no juicios.</li>
  <li><b>Pivote</b>: desde cada resultado saltas a los datos relacionados (misma dirección, mismo certificado, mismo correo).</li>
  <li>Pestaña <b>GEOINT</b> para lugares, fotos y mapas; <b>Amenazas</b> para saber qué grupos atacan el sector del cliente.</li>
  <li><b>Todo al expediente</b>: resultados, pruebas (las respuestas de las fuentes con su huella) y notas van al expediente de la investigación, que puedes reabrir y modificar.</li>
  <li>Pestaña <b>Informe</b>: título, analista y objetivo, luego guarda el dosier como informe HTML autónomo en <code>~/NexusSec-loot/horus/</code>. Después cierra el expediente.</li>
</ol>
<p class="tip">Las fuentes con clave (Shodan, VirusTotal, WiGLE…) se activan desde Centro de Control → <b>Canales de datos de HORUS</b>. Sin clave HORUS usa solo las fuentes libres.</p>"""),

("nis2", "6. Presidio NIS2 de una entidad", """
<p><b>Cuándo:</b> sigues una entidad o empresa sujeta a NIS2 (Decreto Legislativo italiano 138/2024) y quieres un control continuo, más los borradores listos si ocurre un incidente. <b>Perfil:</b> cualquiera.</p>
<ol class="passi">
  <li>Centro de Control → <b>Presidio NIS2</b> → <b>Nueva entidad</b>: nombre, tipo de entidad (esencial o importante), responsable.</li>
  <li>Pestaña <b>Controles básicos</b>: sigue las medidas una por una; <b>Controlar la red</b> busca los dispositivos de la red local solo con lecturas (ninguna contraseña probada, redes públicas rechazadas).</li>
  <li>Pestaña <b>Perímetro</b>: añade dominios y direcciones públicas de la entidad y pulsa <b>Controlar ahora</b>. Con el control automático activado, NexusSec lo repite cada día y solo te avisa de las novedades (servicios nuevos, certificados que caducan, vulnerabilidades explotadas).</li>
  <li>Cada día: HORUS → <b>Boletines CERT</b> para los avisos sobre los productos de la entidad.</li>
  <li>Si ocurre un incidente: pestaña <b>Notificaciones</b> → <b>Nuevo incidente</b>. Encuentras los borradores ya rellenados para la ACN (alerta temprana en 24 horas, notificación en 72 horas, informe final en un mes) y, si hay datos personales, para la autoridad de protección de datos (72 horas). Luego <b>Anotar en el registro de violaciones</b>.</li>
  <li>Pestaña <b>Informe</b> → <b>Generar el informe</b>: estado de las medidas, novedades del perímetro e incidentes, para presentar a la dirección.</li>
</ol>"""),
]

SEZIONI["de"] = [
("inizio", "Vor jedem Arbeitsweg", """
<p>Alle Arbeitswege beginnen gleich: So landet jeder Befehl, jede Datei und jedes Ergebnis im richtigen Ordner und im Protokoll.</p>
<ol class="passi">
  <li>Kontrollzentrum → <b>Aufträge</b> → <b>Neuer Kunde</b> (einmal pro Kunde), dann <b>Neuer Auftrag</b> und <b>Auftrag öffnen</b>. Das Auftragskürzel erscheint in der Leiste; neue Terminals öffnen sich in seinem Ordner.</li>
  <li>Für Arbeiten an fremden Systemen: Kontrollzentrum → <b>Autorisierter Rahmen</b>. Auftraggeber, Zeitraum und erlaubte Ziele eintragen und <b>Speichern</b> drücken. Ein Start gegen ein Ziel außerhalb des Rahmens wird gemeldet (oder blockiert, wenn du das wählst).</li>
  <li>Wähle das Profil, das der Arbeitsweg nennt (Menü der Leiste → <b>Profil: …  (ändern)</b>). Ein Profil zu aktivieren installiert nichts: Jedes Werkzeug wird beim ersten Start installiert.</li>
  <li>Wenn die Arbeit fertig ist: Aufträge → <b>Auftrag abschließen…</b>. Die Dateien werden schreibgeschützt und mit ihren SHA-256-Prüfsummen versiegelt.</li>
</ol>
<table><tr><th>Arbeitsweg</th><th>Profil</th><th>Abschlussdokument</th></tr>
<tr><td><a href="#rete">1. Netzwerk-Pentest</a></td><td>Red Team</td><td>Pentest-Bericht + Auftragskarte</td></tr>
<tr><td><a href="#web">2. Pentest einer Webanwendung</a></td><td>Web Pentest</td><td>Pentest-Bericht</td></tr>
<tr><td><a href="#incidente">3. Vorfall auf einem Windows-PC</a></td><td>Blue Team</td><td>Fallbericht + Meldungen</td></tr>
<tr><td><a href="#disco">4. Forensische Analyse eines Datenträgers</a></td><td>Digital Forensics</td><td>Protokoll und Fallbericht</td></tr>
<tr><td><a href="#osint">5. OSINT-Ermittlung mit HORUS</a></td><td>OSINT</td><td>HORUS-Akte und Bericht</td></tr>
<tr><td><a href="#nis2">6. NIS2-Presidio für eine Organisation</a></td><td>beliebig</td><td>Presidio-Bericht</td></tr></table>"""),

("rete", "1. Netzwerk-Pentest", """
<p><b>Wann:</b> Ein Kunde bittet dich, sein internes Netz oder seine erreichbaren Server zu prüfen. <b>Profil:</b> Red Team (das Menü zeigt die nummerierten Phasen).</p>
<ol class="passi">
  <li><b>Phase 0, vor dem Start</b>: Auftrag geöffnet und Rahmen mit den Netzen des Kunden (siehe „Vor jedem Arbeitsweg“).</li>
  <li><b>Phase 1, entdecken</b>: Hosts und Dienste auflisten und in einem Format speichern, das der Bericht lesen kann:<br>
    <code>nmap -sV --script vulners -oX ~/NexusSec-loot/rete.xml 192.168.10.0/24</code><br>
    Bei großen Netzen zuerst <code>naabu</code> oder <code>masscan</code>, dann nmap nur auf den aktiven Hosts.</li>
  <li><b>Phase 2, eindringen</b>: schwache Zugangsdaten an den gefundenen Diensten testen (<code>hydra … -o ~/NexusSec-loot/hydra.txt</code>) und bekannte Exploits mit <code>metasploit</code>. Nur an Zielen innerhalb des Rahmens.</li>
  <li><b>Phase 3, Active Directory</b> (wenn es eine Domäne gibt): <code>netexec</code>, <code>bloodhound-python</code> und <code>certipy</code> für Benutzer, Gruppen, Angriffspfade und Zertifikate.</li>
  <li><b>Phasen 4 und 5</b>: laterale Bewegung und Passwörter nur, wenn der Vertrag es vorsieht (<code>hashcat</code>/<code>john</code> auf den gesammelten Hashes).</li>
  <li><b>Phase 6, abschließen</b>: Kontrollzentrum → <b>Pentest-Bericht</b>. Jeden Befund als „Bestätigt“ oder „Falsch positiv“ markieren, die <b>Auftragskarte</b> ansehen und <b>Bericht erstellen</b> drücken.</li>
  <li>Auftrag abschließen: Bericht, Karte, Werkzeugdateien und Protokoll bleiben versiegelt.</li>
</ol>
<p class="tip">Jeder Start (Menü, Terminal oder KI-Assistent) landet mit Datum, Befehl und Ziel im <b>Auftragsprotokoll</b>: Es belegt, was du wann getan hast.</p>"""),

("web", "2. Pentest einer Webanwendung", """
<p><b>Wann:</b> Eine Website oder ein Portal des Kunden muss vor dem Start oder einmal im Jahr geprüft werden. <b>Profil:</b> Web Pentest.</p>
<ol class="passi">
  <li>Auftrag geöffnet; im Rahmen die <b>Domain</b> (z. B. <code>portal.kunde.de</code>) und die erlaubten Subdomains eintragen.</li>
  <li><b>Aufklärung</b>: <code>subfinder -d kunde.de</code> für die Subdomains, dann <code>httpx -l subdomains.txt -json -o ~/NexusSec-loot/httpx.json</code>, um zu sehen, welche antworten und mit welcher Technik.</li>
  <li><b>Bekannte Schwachstellen</b>: <code>nuclei -u https://portal.kunde.de -jsonl -o ~/NexusSec-loot/nuclei.jsonl</code> und <code>nikto -h https://portal.kunde.de -Format xml -o ~/NexusSec-loot/nikto.xml</code>.</li>
  <li><b>Verschlüsselung</b>: <code>sslscan --xml=~/NexusSec-loot/tls.xml portal.kunde.de</code> (alte Protokolle, Zertifikate, schwache Chiffren).</li>
  <li><b>Versteckte Inhalte</b>: <code>ffuf</code> oder <code>feroxbuster</code> für nicht verlinkte Seiten und Ordner; bei WordPress <code>wpscan --url … -f json -o /loot/wpscan.json</code>.</li>
  <li><b>Manuelle Tests</b>: <code>burpsuite</code> oder <code>caido</code> für Anmeldung, Sitzungen, Rechte zwischen Benutzern und Formulare. Notiere deine Funde in den Notizen des Befunds.</li>
  <li>Kontrollzentrum → <b>Pentest-Bericht</b> → Befunde prüfen → <b>Bericht erstellen</b>. Dann den Auftrag abschließen.</li>
</ol>"""),

("incidente", "3. Vorfall auf einem Windows-PC", """
<p><b>Wann:</b> Ein Büro-PC verhält sich seltsam (Lösegeldfenster, ungewöhnlicher Verkehr, Virenschutzmeldung) und ist <b>noch eingeschaltet</b>. <b>Profil:</b> Blue Team.</p>
<ol class="passi">
  <li><b>Den PC nicht ausschalten</b> und erst nach der Sicherung vom Netz trennen, wenn du warten kannst: Prozesse und Verbindungen verschwinden beim Ausschalten.</li>
  <li>Kontrollzentrum → <b>Forensische Fälle</b> → <b>Neuer Fall</b> (im geöffneten Auftrag) → Reiter <b>Erstmaßnahmen</b> → <b>USB-Stick vorbereiten</b>.</li>
  <li>Auf dem verdächtigen PC den Stick öffnen und <code>raccogli.cmd</code> als Administrator ausführen (unter Linux <code>raccogli.sh</code>). Die Skripte lesen nur und schreiben ihre Ergebnisse auf den Stick.</li>
  <li>Zurück in NexusSec → <b>Sicherung importieren</b>. Jede Datei wird mit ihrer Prüfsumme verglichen und kommt in die Beweiskette; das Feld <b>Zu prüfen</b> zeigt Prozesse aus verdächtigen Ordnern, neue Autostarts und seltsame Anmeldungen.</li>
  <li>Reiter <b>Zeitleiste</b> → <b>Zeitleiste erstellen</b>: Ereignisse, Prozesse und Browserverlauf in einer geordneten Liste.</li>
  <li>Ereignisprotokolle <code>.evtx</code>: Blue-Team-Phase 2, <code>hayabusa</code> oder <code>chainsaw</code> mit den Sigma-Regeln.</li>
  <li>Gefundene Indikatoren (IPs, Domains, Hashes) → <b>Für HORUS exportieren (STIX)</b>, um zu sehen, ob sie in Feeds und Meldungen vorkommen.</li>
  <li>Wenn du eine Kopie des Datenträgers brauchst, weiter mit <a href="#disco">Arbeitsweg 4</a>. Fällt die Organisation unter NIS2, sofort <b>NIS2-Presidio</b> → <b>Meldungen</b> öffnen (<a href="#nis2">Arbeitsweg 6</a>): Die Frühwarnung ist binnen 24 Stunden fällig.</li>
  <li>Reiter <b>Bericht</b> des Falls → <b>Bericht erstellen</b>.</li>
</ol>"""),

("disco", "4. Forensische Analyse eines Datenträgers", """
<p><b>Wann:</b> Du hast eine Festplatte oder einen USB-Stick zu untersuchen (ausgeschalteter PC, Beschlagnahme, ausgeschiedener Mitarbeiter). <b>Profil:</b> Digital Forensics.</p>
<ol class="passi">
  <li>Den Datenträger anschließen. NexusSec <b>sieht ihn, hängt ihn aber nicht ein</b> und schreibt nie von selbst darauf; wenn du ihn öffnest, nur lesend.</li>
  <li>Kontrollzentrum → <b>Forensische Fälle</b> → <b>Neuer Fall</b>: Nummer, Prüfer und Beschreibung kommen ins Protokoll. Wähle gleich <b>Zertifizierbarer Fall (empfohlen)</b>: Die signierte Kette gilt ab der Eröffnung und lässt sich nicht nachträglich einschalten.</li>
  <li>Reiter <b>Erfassung</b>: Datenträger wählen und bestätigen. Es entsteht eine bitgenaue Kopie mit Prüfsummen; danach prüft <b>Verifizierung</b> die Hashes der Kopie erneut.</li>
  <li><b>Analyse</b>: Partitionen, Dateien (auch gelöschte) und Verlauf, immer an der Kopie und nie am Original. E01-Abbilder werden nur lesend geöffnet.</li>
  <li><b>Zeitleiste</b>, um zu rekonstruieren, was wann geschah; zur Vertiefung <code>autopsy</code>, <code>bulk-extractor</code> oder <code>foremost</code> aus dem Profilmenü.</li>
  <li>Reiter <b>Protokoll</b>: Jeder Schritt ist schon vermerkt; eigene Beobachtungen mit <b>Zum Protokoll hinzufügen</b>.</li>
  <li>Reiter <b>Bericht</b> → <b>Bericht erstellen</b>. Wer es eilig hat: <b>Alles ausführen (erfassen, verifizieren, analysieren, Bericht)</b>.</li>
  <li>Zertifizierbarer Fall: Reiter <b>Zertifizierung</b> → Siegel, Übergaben und <b>Paket für den Gutachter</b>, auch ohne NexusSec prüfbar.</li>
</ol>"""),

("osint", "5. OSINT-Ermittlung mit HORUS", """
<p><b>Wann:</b> Du musst die Online-Präsenz eines Unternehmens erfassen (Angriffsfläche, exponierte Personen, Datenlecks) oder eine Quelle prüfen. <b>Profil:</b> OSINT.</p>
<ol class="passi">
  <li>Auftrag geöffnet; bei einer Person immer den <b>Grund</b> angeben: Daten über eine Person zu suchen ist eine Verarbeitung personenbezogener Daten, und der Grund bleibt im Protokoll.</li>
  <li><b>HORUS</b> öffnen (Desktop-Symbol oder <code>nxs-horus</code>). Reiter <b>Recon</b>: Domain oder IP des Unternehmens unter <b>Ziel</b> eingeben und <b>Aufklärung starten</b> drücken: DNS, Zertifikate, Subdomains, erreichbare Dienste aus allen aktiven Quellen. <b>Alles in den Graphen</b> zeigt die Beziehungen.</li>
  <li>Reiter <b>Social</b>: „Eine Person“ oder „Eine Gruppe oder ein Unternehmen“. Die Ergebnisse sind Links und Profile zum Prüfen, keine Urteile.</li>
  <li><b>Pivot</b>: Von jedem Ergebnis springst du zu den verknüpften Daten (gleiche Adresse, gleiches Zertifikat, gleiche E-Mail).</li>
  <li>Reiter <b>GEOINT</b> für Orte, Fotos und Karten; <b>Bedrohungen</b>, um zu sehen, welche Gruppen die Branche des Kunden angreifen.</li>
  <li><b>Alles in die Akte</b>: Ergebnisse, Belege (die Antworten der Quellen mit Prüfsumme) und Notizen kommen in die Ermittlungsakte, die du wieder öffnen und bearbeiten kannst.</li>
  <li>Reiter <b>Bericht</b>: Titel, Analyst und Ziel, dann das Dossier als eigenständigen HTML-Bericht in <code>~/NexusSec-loot/horus/</code> speichern. Danach den Auftrag abschließen.</li>
</ol>
<p class="tip">Quellen mit Schlüssel (Shodan, VirusTotal, WiGLE…) werden im Kontrollzentrum → <b>HORUS-Datenkanäle</b> aktiviert. Ohne Schlüssel nutzt HORUS nur die freien Quellen.</p>"""),

("nis2", "6. NIS2-Presidio für eine Organisation", """
<p><b>Wann:</b> Du betreust eine Organisation, die unter NIS2 fällt (italienisches Gesetzesdekret 138/2024), und willst eine laufende Kontrolle sowie fertige Entwürfe für den Fall eines Vorfalls. <b>Profil:</b> beliebig.</p>
<ol class="passi">
  <li>Kontrollzentrum → <b>NIS2-Presidio</b> → <b>Neue Organisation</b>: Name, Art der Einrichtung (wesentlich oder wichtig), Ansprechperson.</li>
  <li>Reiter <b>Basiskontrollen</b>: die Maßnahmen eine nach der anderen durchgehen; <b>Netz prüfen</b> sucht die Geräte im lokalen Netz nur lesend (keine Passwörter probiert, öffentliche Netze abgelehnt).</li>
  <li>Reiter <b>Perimeter</b>: Domains und öffentliche Adressen der Organisation eintragen und <b>Jetzt prüfen</b> drücken. Mit eingeschalteter automatischer Prüfung wiederholt NexusSec sie täglich und meldet nur Neues (neue Dienste, ablaufende Zertifikate, ausgenutzte Schwachstellen).</li>
  <li>Jeden Tag: HORUS → <b>CERT-Meldungen</b> für die Warnungen zu den Produkten der Organisation.</li>
  <li>Bei einem Vorfall: Reiter <b>Meldungen</b> → <b>Neuer Vorfall</b>. Du findest fertig ausgefüllte Entwürfe für die ACN (Frühwarnung binnen 24 Stunden, Meldung binnen 72 Stunden, Abschlussbericht binnen eines Monats) und, wenn personenbezogene Daten betroffen sind, für die Datenschutzbehörde (72 Stunden). Dann <b>Im Verletzungsregister vermerken</b>.</li>
  <li>Reiter <b>Bericht</b> → <b>Bericht erstellen</b>: Stand der Maßnahmen, Neuigkeiten im Perimeter und Vorfälle, zur Vorlage bei der Leitung.</li>
</ol>"""),
]
