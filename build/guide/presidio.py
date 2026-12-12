# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Testi della guida offline del Presidio NIS2 (5 lingue). Le ancore (primo
# elemento di ogni sezione) sono le stesse in tutte le lingue: il pulsante «?»
# della finestra apre la sezione della scheda in uso.

TITOLO = {"it": "Guida del Presidio NIS2", "en": "NIS2 Presidio guide", "fr": "Guide du Presidio NIS2",
          "es": "Guía del Presidio NIS2", "de": "Leitfaden zum NIS2-Presidio"}
NAV = "PRESIDIO"

SUB = {
"it": "Il Presidio aiuta un ente o un'azienda con la direttiva NIS2 (D.Lgs. 138/2024): controlli di base, sorveglianza del perimetro, notifiche degli incidenti, rapporto. Fa solo letture e non sostituisce un consulente né gli obblighi verso ACN.",
"en": "The Presidio helps an organisation with the NIS2 directive (Italian Legislative Decree 138/2024): baseline checks, perimeter watch, incident notifications, report. It only reads and does not replace a consultant or the obligations towards ACN.",
"fr": "Le Presidio aide une organisation avec la directive NIS2 (décret législatif italien 138/2024) : contrôles de base, surveillance du périmètre, notifications d'incidents, rapport. Il ne fait que des lectures et ne remplace ni un consultant ni les obligations envers l'ACN.",
"es": "El Presidio ayuda a una organización con la directiva NIS2 (Decreto Legislativo italiano 138/2024): controles básicos, vigilancia del perímetro, notificaciones de incidentes, informe. Solo realiza lecturas y no sustituye a un consultor ni las obligaciones ante la ACN.",
"de": "Das Presidio unterstützt eine Organisation bei der NIS2-Richtlinie (italienisches Gesetzesdekret 138/2024): Basiskontrollen, Überwachung des Perimeters, Meldung von Vorfällen, Bericht. Es liest nur und ersetzt weder eine Beratung noch die Pflichten gegenüber der ACN.",
}

SEZIONI = {
"it": [
("inizio", "Da dove comincio", """
<ol class="passi">
  <li>Premi <b>«Dati dell'ente»</b>: nome, categoria (importante o essenziale), settore, punto di contatto, responsabile della protezione dei dati.</li>
  <li>Indica le <b>reti locali</b> da controllare (proposte da sole) e i <b>domini</b> su Internet (es. <code>comune.esempio.it</code>).</li>
  <li>Spunta <b>«Sono autorizzato dall'ente…»</b>: senza questa conferma i controlli non partono.</li>
  <li>Scheda <b>Controlli di base</b> → <b>«Controlla la rete»</b>, poi <b>«Autovalutazione»</b>.</li>
  <li>Scheda <b>Perimetro</b> → <b>«Controlla adesso»</b>.</li>
  <li>Scheda <b>Rapporto</b> → <b>«Genera il rapporto»</b> da portare alla direzione.</li>
</ol>
<p>Più enti? <b>«Cambia ente»</b>: ognuno ha la sua cartella in <code>~/NexusSec-loot/presidio/</code>.</p>"""),
("controlli", "Controlli di base", """
<p>Il controllo della rete fa un <b>inventario</b> dei dispositivi e cerca i problemi più comuni. Non prova password e non cambia nulla: si collega alle porte, legge il messaggio di benvenuto dei servizi e la scadenza dei certificati.</p>
<table><tr><th>Esito</th><th>Cosa significa</th></tr>
<tr><td><b>urgente</b></td><td>Da sistemare subito (nel rapporto: entro 7 giorni). Es. desktop remoto aperto, apparato con vulnerabilità sfruttate, nessun backup provato.</td></tr>
<tr><td><b>da migliorare</b></td><td>Da pianificare (nel rapporto: entro 90 giorni). Es. versioni vecchie, pannelli senza cifratura.</td></tr>
<tr><td><b>superato</b></td><td>Il controllo non ha trovato problemi.</td></tr></table>
<p>L'<b>autovalutazione</b> sono 17 domande su ciò che una scansione non vede (backup, autenticazione a più fattori, aggiornamenti, piano di risposta…). «Non so» conta come da verificare. Il codice accanto a ogni voce (es. <code>PR.DS-11</code>) è la sottocategoria del Framework nazionale richiamata dalle specifiche di base ACN (determinazione n. 379907/2025): serve a ritrovare il requisito nel testo ufficiale.</p>
<p>Selezionando una riga, sotto compare <b>come rimediare</b>. L'inventario si esporta in CSV.</p>"""),
("perimetro", "Perimetro", """
<p>Controlla ciò che l'ente espone su Internet, solo da fonti pubbliche: posta (<b>SPF</b>, <b>DMARC</b>), certificati, sottodomini apparsi nei certificati pubblici, porte e vulnerabilità degli indirizzi pubblici, <b>domini simili</b> registrati da altri (possibile phishing).</p>
<p>Il primo controllo memorizza la situazione; dal secondo ogni cambiamento è segnato <b>nuovo</b>. Con <b>«Controllo automatico»</b> il Presidio ripete il controllo una volta al giorno all'avvio e avvisa sul desktop se trova novità.</p>
<p class="nota"><b>Nota:</b> un dominio simile non è per forza un attacco: verifica chi lo ha registrato prima di segnalarlo.</p>"""),
("notifiche", "Notifiche degli incidenti", """
<p>Per ogni incidente il Presidio calcola i termini da quando l'ente ne è <b>venuto a conoscenza</b>:</p>
<table><tr><th>Cosa</th><th>A chi</th><th>Termine</th></tr>
<tr><td>Preallarme</td><td>CSIRT Italia</td><td>entro 24 ore</td></tr>
<tr><td>Notifica dell'incidente</td><td>CSIRT Italia</td><td>entro 72 ore</td></tr>
<tr><td>Relazione finale</td><td>CSIRT Italia</td><td>entro un mese dalla notifica</td></tr>
<tr><td>Violazione di dati personali</td><td>Garante privacy</td><td>entro 72 ore, se c'è un rischio per le persone</td></tr></table>
<ol class="passi">
  <li><b>«Nuovo incidente»</b>: cosa è successo e quando l'avete saputo (gg/mm/aaaa hh:mm).</li>
  <li>Spunta i criteri <b>IS-1…IS-4</b>: dicono se l'incidente è <b>significativo</b> (IS-4 vale solo per i soggetti essenziali).</li>
  <li>Rispondi alle domande sui <b>dati personali</b>: il Presidio dice se serve la notifica al Garante e l'avviso alle persone.</li>
  <li><b>«Bozza»</b> prepara il documento, in italiano, con i dati già inseriti; i campi mancanti restano «[da compilare]».</li>
  <li>Invia tu dai canali ufficiali, poi <b>«Segna come inviato»</b>: i termini successivi si aggiornano.</li>
</ol>
<p>Il <b>registro delle violazioni</b> (GDPR art. 33.5) tiene ogni violazione, anche quelle non notificate; le righe sono concatenate, quindi una modifica si vede.</p>
<p class="nota"><b>Il Presidio non invia nulla da solo.</b> Le valutazioni sono indicative: decide il titolare con il responsabile della protezione dei dati.</p>"""),
("rapporto", "Il rapporto", """
<p>Un file HTML autonomo, per la direzione e per l'audit: sintesi, <b>piano di rimedio</b> con le scadenze proposte, autovalutazione, controlli della rete, inventario, perimetro, storico dei controlli, incidenti e stato del registro delle violazioni. Si apre nel browser e si stampa in PDF. Da terminale: <code>nxs-presidio --rapporto</code>.</p>"""),
("glossario", "Glossario (sigle)", """
<div class="sigla" id="nis2"><b>NIS2</b>: direttiva europea sulla sicurezza delle reti e dei sistemi informativi, in Italia D.Lgs. 138/2024.</div>
<div class="sigla" id="acn"><b>ACN</b>: Agenzia per la Cybersicurezza Nazionale. <b>CSIRT Italia</b> è la sua squadra che riceve le notifiche.</div>
<div class="sigla" id="soggetti"><b>Soggetto essenziale / importante</b>: le due categorie NIS2; cambiano gli obblighi e i criteri di incidente significativo.</div>
<div class="sigla" id="is"><b>IS-1…IS-4</b>: i criteri ACN che rendono un incidente «significativo» e quindi da notificare.</div>
<div class="sigla" id="spf"><b>SPF / DMARC</b>: regole pubblicate nel DNS che dicono chi può spedire posta a nome del dominio e cosa fare con la posta falsa.<span class="es">Esempio: DMARC «p=reject» fa scartare le email false.</span></div>
<div class="sigla" id="kev"><b>KEV</b>: elenco della CISA delle vulnerabilità che vengono davvero sfruttate dagli attaccanti.</div>
<div class="sigla" id="gdpr"><b>GDPR art. 33 / 34</b>: notifica al Garante entro 72 ore e comunicazione alle persone coinvolte quando il rischio è elevato.</div>"""),
("regole", "Regole", """
<ul>
  <li>Controlla solo reti e domini per cui hai l'<b>autorizzazione</b> dell'ente. Mai la rete di altri.</li>
  <li>Solo letture: nessuna password provata, nessuna modifica ai dispositivi.</li>
  <li>I dati restano su questo computer (<code>~/NexusSec-loot/presidio/</code>); ogni controllo finisce nel registro degli incarichi.</li>
  <li>Il Presidio è un aiuto: non sostituisce la valutazione di un consulente né gli obblighi verso ACN.</li>
</ul>"""),
],
"en": [
("inizio", "Where to start", """
<ol class="passi">
  <li>Press <b>“Organisation details”</b>: name, category (important or essential), sector, point of contact, data protection officer.</li>
  <li>Enter the <b>local networks</b> to check (suggested automatically) and the Internet <b>domains</b> (e.g. <code>town.example.it</code>).</li>
  <li>Tick <b>“I am authorised by the organisation…”</b>: without this confirmation the checks do not start.</li>
  <li><b>Baseline checks</b> tab → <b>“Check the network”</b>, then <b>“Self-assessment”</b>.</li>
  <li><b>Perimeter</b> tab → <b>“Check now”</b>.</li>
  <li><b>Report</b> tab → <b>“Generate the report”</b> for management.</li>
</ol>
<p>Several organisations? <b>“Switch organisation”</b>: each has its own folder in <code>~/NexusSec-loot/presidio/</code>.</p>"""),
("controlli", "Baseline checks", """
<p>The network check makes an <b>inventory</b> of the devices and looks for the most common problems. It tries no passwords and changes nothing: it connects to ports, reads the services' greeting and the certificates' expiry.</p>
<table><tr><th>Result</th><th>Meaning</th></tr>
<tr><td><b>urgent</b></td><td>Fix now (in the report: within 7 days). E.g. open remote desktop, device with exploited vulnerabilities, no tested backup.</td></tr>
<tr><td><b>to improve</b></td><td>Plan it (in the report: within 90 days). E.g. old versions, panels without encryption.</td></tr>
<tr><td><b>passed</b></td><td>The check found no problems.</td></tr></table>
<p>The <b>self-assessment</b> is 17 questions about what a scan cannot see (backups, multi-factor authentication, updates, response plan…). “Don't know” counts as to be checked. The code next to each item (e.g. <code>PR.DS-11</code>) is the Italian national Framework subcategory referenced by the ACN baseline specifications (determination no. 379907/2025): use it to find the requirement in the official text.</p>
<p>Selecting a row shows <b>how to fix it</b> below. The inventory can be exported to CSV.</p>"""),
("perimetro", "Perimeter", """
<p>Checks what the organisation exposes on the Internet, from public sources only: mail (<b>SPF</b>, <b>DMARC</b>), certificates, subdomains seen in public certificates, ports and vulnerabilities of the public addresses, <b>lookalike domains</b> registered by others (possible phishing).</p>
<p>The first check stores the situation; from the second one every change is marked <b>new</b>. With <b>“Automatic check”</b> the Presidio repeats the check once a day at startup and shows a desktop notice when something changes.</p>
<p class="nota"><b>Note:</b> a lookalike domain is not necessarily an attack: check who registered it before reporting it.</p>"""),
("notifiche", "Incident notifications", """
<p>For each incident the Presidio computes the deadlines from when the organisation <b>became aware</b> of it:</p>
<table><tr><th>What</th><th>To whom</th><th>Deadline</th></tr>
<tr><td>Early warning</td><td>CSIRT Italia</td><td>within 24 hours</td></tr>
<tr><td>Incident notification</td><td>CSIRT Italia</td><td>within 72 hours</td></tr>
<tr><td>Final report</td><td>CSIRT Italia</td><td>within one month of the notification</td></tr>
<tr><td>Personal data breach</td><td>Data protection authority (Garante)</td><td>within 72 hours, if there is a risk to people</td></tr></table>
<ol class="passi">
  <li><b>“New incident”</b>: what happened and when you learnt about it (dd/mm/yyyy hh:mm).</li>
  <li>Tick the <b>IS-1…IS-4</b> criteria: they tell whether the incident is <b>significant</b> (IS-4 applies only to essential entities).</li>
  <li>Answer the <b>personal data</b> questions: the Presidio tells whether the authority must be notified and people informed.</li>
  <li><b>“Draft”</b> prepares the document, in Italian, with the data already filled in; missing fields stay “[da compilare]”.</li>
  <li>You send it through the official channels, then <b>“Mark as sent”</b>: the following deadlines update.</li>
</ol>
<p>The <b>breach register</b> (GDPR art. 33.5) keeps every breach, including those not notified; its lines are chained, so a change shows up.</p>
<p class="nota"><b>The Presidio never sends anything by itself.</b> The assessments are indicative: the controller decides with the data protection officer.</p>"""),
("rapporto", "The report", """
<p>A self-contained HTML file for management and audit: summary, <b>remediation plan</b> with proposed deadlines, self-assessment, network checks, inventory, perimeter, history of checks, incidents and state of the breach register. It opens in the browser and prints to PDF. From the terminal: <code>nxs-presidio --rapporto</code>.</p>"""),
("glossario", "Glossary (acronyms)", """
<div class="sigla" id="nis2"><b>NIS2</b>: European directive on the security of network and information systems; in Italy Legislative Decree 138/2024.</div>
<div class="sigla" id="acn"><b>ACN</b>: the Italian National Cybersecurity Agency. <b>CSIRT Italia</b> is its team that receives notifications.</div>
<div class="sigla" id="soggetti"><b>Essential / important entity</b>: the two NIS2 categories; obligations and significant-incident criteria differ.</div>
<div class="sigla" id="is"><b>IS-1…IS-4</b>: the ACN criteria that make an incident “significant”, and therefore to be notified.</div>
<div class="sigla" id="spf"><b>SPF / DMARC</b>: rules published in DNS saying who may send mail on behalf of the domain and what to do with fake mail.<span class="es">Example: DMARC “p=reject” makes fake emails be discarded.</span></div>
<div class="sigla" id="kev"><b>KEV</b>: CISA's list of vulnerabilities that attackers actually exploit.</div>
<div class="sigla" id="gdpr"><b>GDPR art. 33 / 34</b>: notification to the authority within 72 hours and communication to the people involved when the risk is high.</div>"""),
("regole", "Rules", """
<ul>
  <li>Only check networks and domains you are <b>authorised</b> to check by the organisation. Never other people's networks.</li>
  <li>Read-only: no passwords tried, no changes to devices.</li>
  <li>Data stays on this computer (<code>~/NexusSec-loot/presidio/</code>); every check goes into the engagement journal.</li>
  <li>The Presidio is an aid: it does not replace a consultant's assessment or the obligations towards ACN.</li>
</ul>"""),
],
"fr": [
("inizio", "Par où commencer", """
<ol class="passi">
  <li>Appuyez sur <b>« Données de l'organisation »</b> : nom, catégorie (importante ou essentielle), secteur, point de contact, délégué à la protection des données.</li>
  <li>Indiquez les <b>réseaux locaux</b> à contrôler (proposés automatiquement) et les <b>domaines</b> Internet (ex. <code>mairie.exemple.it</code>).</li>
  <li>Cochez <b>« Je suis autorisé par l'organisation… »</b> : sans cette confirmation, les contrôles ne démarrent pas.</li>
  <li>Onglet <b>Contrôles de base</b> → <b>« Contrôler le réseau »</b>, puis <b>« Auto-évaluation »</b>.</li>
  <li>Onglet <b>Périmètre</b> → <b>« Contrôler maintenant »</b>.</li>
  <li>Onglet <b>Rapport</b> → <b>« Générer le rapport »</b> pour la direction.</li>
</ol>
<p>Plusieurs organisations ? <b>« Changer d'organisation »</b> : chacune a son dossier dans <code>~/NexusSec-loot/presidio/</code>.</p>"""),
("controlli", "Contrôles de base", """
<p>Le contrôle du réseau dresse un <b>inventaire</b> des appareils et cherche les problèmes les plus courants. Il n'essaie aucun mot de passe et ne modifie rien : il se connecte aux ports, lit le message d'accueil des services et l'échéance des certificats.</p>
<table><tr><th>Résultat</th><th>Signification</th></tr>
<tr><td><b>urgent</b></td><td>À corriger tout de suite (dans le rapport : sous 7 jours). Ex. bureau à distance ouvert, appareil avec des vulnérabilités exploitées, aucune sauvegarde testée.</td></tr>
<tr><td><b>à améliorer</b></td><td>À planifier (dans le rapport : sous 90 jours). Ex. anciennes versions, panneaux sans chiffrement.</td></tr>
<tr><td><b>réussi</b></td><td>Le contrôle n'a trouvé aucun problème.</td></tr></table>
<p>L'<b>autoévaluation</b> comprend 17 questions sur ce qu'une analyse ne voit pas (sauvegardes, authentification multifacteur, mises à jour, plan de réponse…). « Je ne sais pas » compte comme à vérifier. Le code à côté de chaque élément (ex. <code>PR.DS-11</code>) est la sous-catégorie du Cadre national italien citée par les spécifications de base de l'ACN (détermination n° 379907/2025) : il sert à retrouver l'exigence dans le texte officiel.</p>
<p>En sélectionnant une ligne, <b>comment y remédier</b> s'affiche en dessous. L'inventaire s'exporte en CSV.</p>"""),
("perimetro", "Périmètre", """
<p>Contrôle ce que l'organisation expose sur Internet, uniquement à partir de sources publiques : messagerie (<b>SPF</b>, <b>DMARC</b>), certificats, sous-domaines apparus dans les certificats publics, ports et vulnérabilités des adresses publiques, <b>domaines similaires</b> enregistrés par d'autres (hameçonnage possible).</p>
<p>Le premier contrôle mémorise la situation ; à partir du deuxième, chaque changement est marqué <b>nouveau</b>. Avec le <b>« Contrôle automatique »</b>, le Presidio répète le contrôle une fois par jour au démarrage et prévient sur le bureau en cas de nouveauté.</p>
<p class="nota"><b>Note :</b> un domaine similaire n'est pas forcément une attaque : vérifiez qui l'a enregistré avant de le signaler.</p>"""),
("notifiche", "Notifications d'incidents", """
<p>Pour chaque incident, le Presidio calcule les délais à partir du moment où l'organisation <b>en a eu connaissance</b> :</p>
<table><tr><th>Quoi</th><th>À qui</th><th>Délai</th></tr>
<tr><td>Alerte précoce</td><td>CSIRT Italia</td><td>sous 24 heures</td></tr>
<tr><td>Notification de l'incident</td><td>CSIRT Italia</td><td>sous 72 heures</td></tr>
<tr><td>Rapport final</td><td>CSIRT Italia</td><td>sous un mois après la notification</td></tr>
<tr><td>Violation de données personnelles</td><td>Autorité de protection des données (Garante)</td><td>sous 72 heures, s'il y a un risque pour les personnes</td></tr></table>
<ol class="passi">
  <li><b>« Nouvel incident »</b> : ce qui s'est passé et quand vous l'avez appris (jj/mm/aaaa hh:mm).</li>
  <li>Cochez les critères <b>IS-1…IS-4</b> : ils indiquent si l'incident est <b>significatif</b> (IS-4 ne concerne que les entités essentielles).</li>
  <li>Répondez aux questions sur les <b>données personnelles</b> : le Presidio indique s'il faut notifier l'autorité et informer les personnes.</li>
  <li><b>« Brouillon »</b> prépare le document, en italien, avec les données déjà saisies ; les champs manquants restent « [da compilare] ».</li>
  <li>Vous l'envoyez par les canaux officiels, puis <b>« Marquer comme envoyé »</b> : les délais suivants se mettent à jour.</li>
</ol>
<p>Le <b>registre des violations</b> (RGPD art. 33.5) conserve chaque violation, même non notifiée ; les lignes sont chaînées, donc une modification se voit.</p>
<p class="nota"><b>Le Presidio n'envoie rien tout seul.</b> Les évaluations sont indicatives : le responsable du traitement décide avec le délégué à la protection des données.</p>"""),
("rapporto", "Le rapport", """
<p>Un fichier HTML autonome pour la direction et l'audit : synthèse, <b>plan de remédiation</b> avec les échéances proposées, autoévaluation, contrôles du réseau, inventaire, périmètre, historique des contrôles, incidents et état du registre des violations. Il s'ouvre dans le navigateur et s'imprime en PDF. Depuis le terminal : <code>nxs-presidio --rapporto</code>.</p>"""),
("glossario", "Glossaire (sigles)", """
<div class="sigla" id="nis2"><b>NIS2</b> : directive européenne sur la sécurité des réseaux et des systèmes d'information ; en Italie, décret législatif 138/2024.</div>
<div class="sigla" id="acn"><b>ACN</b> : l'Agence italienne pour la cybersécurité nationale. <b>CSIRT Italia</b> est son équipe qui reçoit les notifications.</div>
<div class="sigla" id="soggetti"><b>Entité essentielle / importante</b> : les deux catégories NIS2 ; les obligations et les critères d'incident significatif changent.</div>
<div class="sigla" id="is"><b>IS-1…IS-4</b> : les critères de l'ACN qui rendent un incident « significatif », donc à notifier.</div>
<div class="sigla" id="spf"><b>SPF / DMARC</b> : règles publiées dans le DNS qui disent qui peut envoyer du courrier au nom du domaine et que faire du faux courrier.<span class="es">Exemple : DMARC « p=reject » fait rejeter les faux e-mails.</span></div>
<div class="sigla" id="kev"><b>KEV</b> : liste de la CISA des vulnérabilités réellement exploitées par les attaquants.</div>
<div class="sigla" id="gdpr"><b>RGPD art. 33 / 34</b> : notification à l'autorité sous 72 heures et communication aux personnes concernées quand le risque est élevé.</div>"""),
("regole", "Règles", """
<ul>
  <li>Ne contrôlez que les réseaux et domaines pour lesquels l'organisation vous a <b>autorisé</b>. Jamais le réseau d'autrui.</li>
  <li>Lecture seule : aucun mot de passe essayé, aucune modification des appareils.</li>
  <li>Les données restent sur cet ordinateur (<code>~/NexusSec-loot/presidio/</code>) ; chaque contrôle figure dans le registre des missions.</li>
  <li>Le Presidio est une aide : il ne remplace ni l'évaluation d'un consultant ni les obligations envers l'ACN.</li>
</ul>"""),
],
"es": [
("inizio", "Por dónde empiezo", """
<ol class="passi">
  <li>Pulsa <b>«Datos de la entidad»</b>: nombre, categoría (importante o esencial), sector, punto de contacto, delegado de protección de datos.</li>
  <li>Indica las <b>redes locales</b> que controlar (se proponen solas) y los <b>dominios</b> en Internet (p. ej. <code>ayuntamiento.ejemplo.it</code>).</li>
  <li>Marca <b>«Estoy autorizado por la entidad…»</b>: sin esta confirmación los controles no empiezan.</li>
  <li>Pestaña <b>Controles básicos</b> → <b>«Controlar la red»</b>, luego <b>«Autoevaluación»</b>.</li>
  <li>Pestaña <b>Perímetro</b> → <b>«Controlar ahora»</b>.</li>
  <li>Pestaña <b>Informe</b> → <b>«Generar el informe»</b> para la dirección.</li>
</ol>
<p>¿Varias entidades? <b>«Cambiar de entidad»</b>: cada una tiene su carpeta en <code>~/NexusSec-loot/presidio/</code>.</p>"""),
("controlli", "Controles básicos", """
<p>El control de la red hace un <b>inventario</b> de los dispositivos y busca los problemas más comunes. No prueba contraseñas ni cambia nada: se conecta a los puertos, lee el mensaje de bienvenida de los servicios y la caducidad de los certificados.</p>
<table><tr><th>Resultado</th><th>Qué significa</th></tr>
<tr><td><b>urgente</b></td><td>Corregir ya (en el informe: en 7 días). P. ej. escritorio remoto abierto, equipo con vulnerabilidades explotadas, ninguna copia de seguridad probada.</td></tr>
<tr><td><b>a mejorar</b></td><td>Planificarlo (en el informe: en 90 días). P. ej. versiones antiguas, paneles sin cifrado.</td></tr>
<tr><td><b>superado</b></td><td>El control no encontró problemas.</td></tr></table>
<p>La <b>autoevaluación</b> son 17 preguntas sobre lo que un análisis no ve (copias de seguridad, autenticación multifactor, actualizaciones, plan de respuesta…). «No sé» cuenta como pendiente de verificar. El código junto a cada punto (p. ej. <code>PR.DS-11</code>) es la subcategoría del Marco nacional italiano citada por las especificaciones básicas de la ACN (determinación n.º 379907/2025): sirve para encontrar el requisito en el texto oficial.</p>
<p>Al seleccionar una fila aparece debajo <b>cómo corregirlo</b>. El inventario se exporta a CSV.</p>"""),
("perimetro", "Perímetro", """
<p>Controla lo que la organización expone en Internet, solo desde fuentes públicas: correo (<b>SPF</b>, <b>DMARC</b>), certificados, subdominios aparecidos en certificados públicos, puertos y vulnerabilidades de las direcciones públicas, <b>dominios parecidos</b> registrados por otros (posible phishing).</p>
<p>El primer control guarda la situación; desde el segundo cada cambio se marca como <b>nuevo</b>. Con el <b>«Control automático»</b> el Presidio repite el control una vez al día al arrancar y avisa en el escritorio si hay novedades.</p>
<p class="nota"><b>Nota:</b> un dominio parecido no es necesariamente un ataque: comprueba quién lo registró antes de denunciarlo.</p>"""),
("notifiche", "Notificaciones de incidentes", """
<p>Para cada incidente el Presidio calcula los plazos desde que la organización <b>tuvo conocimiento</b> de él:</p>
<table><tr><th>Qué</th><th>A quién</th><th>Plazo</th></tr>
<tr><td>Alerta temprana</td><td>CSIRT Italia</td><td>en 24 horas</td></tr>
<tr><td>Notificación del incidente</td><td>CSIRT Italia</td><td>en 72 horas</td></tr>
<tr><td>Informe final</td><td>CSIRT Italia</td><td>en un mes desde la notificación</td></tr>
<tr><td>Violación de datos personales</td><td>Autoridad de protección de datos (Garante)</td><td>en 72 horas, si hay riesgo para las personas</td></tr></table>
<ol class="passi">
  <li><b>«Nuevo incidente»</b>: qué pasó y cuándo os enterasteis (dd/mm/aaaa hh:mm).</li>
  <li>Marca los criterios <b>IS-1…IS-4</b>: indican si el incidente es <b>significativo</b> (IS-4 solo vale para las entidades esenciales).</li>
  <li>Responde a las preguntas sobre <b>datos personales</b>: el Presidio dice si hay que notificar a la autoridad y avisar a las personas.</li>
  <li><b>«Borrador»</b> prepara el documento, en italiano, con los datos ya introducidos; los campos que faltan quedan «[da compilare]».</li>
  <li>Lo envías tú por los canales oficiales y luego <b>«Marcar como enviado»</b>: los plazos siguientes se actualizan.</li>
</ol>
<p>El <b>registro de violaciones</b> (RGPD art. 33.5) guarda cada violación, también las no notificadas; las líneas están encadenadas, así que un cambio se nota.</p>
<p class="nota"><b>El Presidio no envía nada por sí solo.</b> Las valoraciones son orientativas: decide el responsable del tratamiento con el delegado de protección de datos.</p>"""),
("rapporto", "El informe", """
<p>Un archivo HTML autónomo para la dirección y la auditoría: resumen, <b>plan de corrección</b> con plazos propuestos, autoevaluación, controles de la red, inventario, perímetro, historial de controles, incidentes y estado del registro de violaciones. Se abre en el navegador y se imprime en PDF. Desde la terminal: <code>nxs-presidio --rapporto</code>.</p>"""),
("glossario", "Glosario (siglas)", """
<div class="sigla" id="nis2"><b>NIS2</b>: directiva europea sobre la seguridad de las redes y sistemas de información; en Italia, Decreto Legislativo 138/2024.</div>
<div class="sigla" id="acn"><b>ACN</b>: la Agencia italiana de Ciberseguridad Nacional. <b>CSIRT Italia</b> es su equipo que recibe las notificaciones.</div>
<div class="sigla" id="soggetti"><b>Entidad esencial / importante</b>: las dos categorías NIS2; cambian las obligaciones y los criterios de incidente significativo.</div>
<div class="sigla" id="is"><b>IS-1…IS-4</b>: los criterios de la ACN que hacen «significativo» un incidente y, por tanto, notificable.</div>
<div class="sigla" id="spf"><b>SPF / DMARC</b>: reglas publicadas en el DNS que dicen quién puede enviar correo en nombre del dominio y qué hacer con el correo falso.<span class="es">Ejemplo: DMARC «p=reject» hace descartar los correos falsos.</span></div>
<div class="sigla" id="kev"><b>KEV</b>: lista de la CISA de las vulnerabilidades que los atacantes explotan de verdad.</div>
<div class="sigla" id="gdpr"><b>RGPD art. 33 / 34</b>: notificación a la autoridad en 72 horas y comunicación a las personas afectadas cuando el riesgo es alto.</div>"""),
("regole", "Reglas", """
<ul>
  <li>Controla solo las redes y dominios para los que la organización te ha <b>autorizado</b>. Nunca la red de otros.</li>
  <li>Solo lectura: ninguna contraseña probada, ningún cambio en los dispositivos.</li>
  <li>Los datos se quedan en este ordenador (<code>~/NexusSec-loot/presidio/</code>); cada control queda en el registro de encargos.</li>
  <li>El Presidio es una ayuda: no sustituye la valoración de un consultor ni las obligaciones ante la ACN.</li>
</ul>"""),
],
"de": [
("inizio", "Wo fange ich an", """
<ol class="passi">
  <li><b>„Daten der Organisation“</b> drücken: Name, Kategorie (wichtig oder wesentlich), Sektor, Ansprechpartner, Datenschutzbeauftragter.</li>
  <li>Die zu prüfenden <b>lokalen Netze</b> (werden vorgeschlagen) und die <b>Domains</b> im Internet angeben (z. B. <code>gemeinde.beispiel.it</code>).</li>
  <li><b>„Ich bin von der Organisation berechtigt…“</b> ankreuzen: ohne diese Bestätigung starten die Prüfungen nicht.</li>
  <li>Reiter <b>Basiskontrollen</b> → <b>„Netz prüfen“</b>, dann <b>„Selbstbewertung“</b>.</li>
  <li>Reiter <b>Perimeter</b> → <b>„Jetzt prüfen“</b>.</li>
  <li>Reiter <b>Bericht</b> → <b>„Bericht erstellen“</b> für die Leitung.</li>
</ol>
<p>Mehrere Organisationen? <b>„Organisation wechseln“</b>: jede hat ihren Ordner in <code>~/NexusSec-loot/presidio/</code>.</p>"""),
("controlli", "Basiskontrollen", """
<p>Die Netzprüfung erstellt ein <b>Inventar</b> der Geräte und sucht die häufigsten Probleme. Sie probiert keine Passwörter und ändert nichts: sie verbindet sich mit den Ports, liest die Begrüßung der Dienste und das Ablaufdatum der Zertifikate.</p>
<table><tr><th>Ergebnis</th><th>Bedeutung</th></tr>
<tr><td><b>dringend</b></td><td>Sofort beheben (im Bericht: innerhalb von 7 Tagen). Z. B. offener Remote-Desktop, Gerät mit ausgenutzten Schwachstellen, keine getestete Sicherung.</td></tr>
<tr><td><b>zu verbessern</b></td><td>Einplanen (im Bericht: innerhalb von 90 Tagen). Z. B. alte Versionen, Verwaltungsoberflächen ohne Verschlüsselung.</td></tr>
<tr><td><b>bestanden</b></td><td>Die Prüfung hat keine Probleme gefunden.</td></tr></table>
<p>Die <b>Selbstbewertung</b> sind 17 Fragen zu dem, was ein Scan nicht sieht (Sicherungen, Mehr-Faktor-Authentifizierung, Updates, Reaktionsplan…). „Weiß nicht“ zählt als zu prüfen. Der Code neben jedem Punkt (z. B. <code>PR.DS-11</code>) ist die Unterkategorie des italienischen nationalen Rahmenwerks, auf die sich die ACN-Basisspezifikationen beziehen (Bestimmung Nr. 379907/2025): damit findet man die Anforderung im amtlichen Text.</p>
<p>Wählt man eine Zeile, erscheint darunter <b>wie man es behebt</b>. Das Inventar lässt sich als CSV exportieren.</p>"""),
("perimetro", "Perimeter", """
<p>Prüft, was die Organisation im Internet zeigt, nur aus öffentlichen Quellen: E-Mail (<b>SPF</b>, <b>DMARC</b>), Zertifikate, in öffentlichen Zertifikaten aufgetauchte Subdomains, Ports und Schwachstellen der öffentlichen Adressen, von anderen registrierte <b>ähnliche Domains</b> (mögliches Phishing).</p>
<p>Die erste Prüfung speichert den Zustand; ab der zweiten wird jede Änderung als <b>neu</b> markiert. Mit der <b>„Automatischen Prüfung einmal täglich“</b> wiederholt das Presidio die Prüfung einmal täglich beim Start und meldet Neuigkeiten auf dem Desktop.</p>
<p class="nota"><b>Hinweis:</b> eine ähnliche Domain ist nicht unbedingt ein Angriff: vor einer Meldung prüfen, wer sie registriert hat.</p>"""),
("notifiche", "Meldung von Vorfällen", """
<p>Für jeden Vorfall berechnet das Presidio die Fristen ab dem Zeitpunkt, an dem die Organisation <b>davon Kenntnis erlangt</b> hat:</p>
<table><tr><th>Was</th><th>An wen</th><th>Frist</th></tr>
<tr><td>Frühwarnung</td><td>CSIRT Italia</td><td>innerhalb von 24 Stunden</td></tr>
<tr><td>Meldung des Vorfalls</td><td>CSIRT Italia</td><td>innerhalb von 72 Stunden</td></tr>
<tr><td>Abschlussbericht</td><td>CSIRT Italia</td><td>innerhalb eines Monats nach der Meldung</td></tr>
<tr><td>Verletzung personenbezogener Daten</td><td>Datenschutzbehörde (Garante)</td><td>innerhalb von 72 Stunden, wenn ein Risiko für Personen besteht</td></tr></table>
<ol class="passi">
  <li><b>„Neuer Vorfall“</b>: was passiert ist und wann ihr davon erfahren habt (TT/MM/JJJJ hh:mm).</li>
  <li>Die Kriterien <b>IS-1…IS-4</b> ankreuzen: sie zeigen, ob der Vorfall <b>erheblich</b> ist (IS-4 gilt nur für wesentliche Einrichtungen).</li>
  <li>Die Fragen zu <b>personenbezogenen Daten</b> beantworten: das Presidio sagt, ob die Behörde zu benachrichtigen und die Personen zu informieren sind.</li>
  <li><b>„Entwurf“</b> bereitet das Dokument auf Italienisch mit den bereits erfassten Daten vor; fehlende Felder bleiben „[da compilare]“.</li>
  <li>Selbst über die offiziellen Kanäle senden, dann <b>„Als gesendet markieren“</b>: die folgenden Fristen werden aktualisiert.</li>
</ol>
<p>Das <b>Verletzungsregister</b> (DSGVO Art. 33.5) führt jede Verletzung, auch nicht gemeldete; die Zeilen sind verkettet, eine Änderung fällt also auf.</p>
<p class="nota"><b>Das Presidio sendet nie etwas selbst.</b> Die Bewertungen sind Hinweise: es entscheidet der Verantwortliche mit dem Datenschutzbeauftragten.</p>"""),
("rapporto", "Der Bericht", """
<p>Eine eigenständige HTML-Datei für Leitung und Audit: Zusammenfassung, <b>Maßnahmenplan</b> mit vorgeschlagenen Fristen, Selbstbewertung, Netzprüfungen, Inventar, Perimeter, Verlauf der Prüfungen, Vorfälle und Zustand des Verletzungsregisters. Sie öffnet sich im Browser und lässt sich als PDF drucken. Im Terminal: <code>nxs-presidio --rapporto</code>.</p>"""),
("glossario", "Glossar (Abkürzungen)", """
<div class="sigla" id="nis2"><b>NIS2</b>: EU-Richtlinie zur Sicherheit von Netz- und Informationssystemen; in Italien Gesetzesdekret 138/2024.</div>
<div class="sigla" id="acn"><b>ACN</b>: die italienische Agentur für nationale Cybersicherheit. <b>CSIRT Italia</b> ist ihr Team, das die Meldungen entgegennimmt.</div>
<div class="sigla" id="soggetti"><b>Wesentliche / wichtige Einrichtung</b>: die beiden NIS2-Kategorien; Pflichten und Kriterien für erhebliche Vorfälle unterscheiden sich.</div>
<div class="sigla" id="is"><b>IS-1…IS-4</b>: die ACN-Kriterien, die einen Vorfall „erheblich“ und damit meldepflichtig machen.</div>
<div class="sigla" id="spf"><b>SPF / DMARC</b>: im DNS veröffentlichte Regeln, wer im Namen der Domain E-Mails senden darf und was mit gefälschten Mails geschieht.<span class="es">Beispiel: DMARC „p=reject“ lässt gefälschte E-Mails verwerfen.</span></div>
<div class="sigla" id="kev"><b>KEV</b>: Liste der CISA mit Schwachstellen, die Angreifer tatsächlich ausnutzen.</div>
<div class="sigla" id="gdpr"><b>DSGVO Art. 33 / 34</b>: Meldung an die Behörde innerhalb von 72 Stunden und Benachrichtigung der Betroffenen bei hohem Risiko.</div>"""),
("regole", "Regeln", """
<ul>
  <li>Nur Netze und Domains prüfen, für die eine <b>Autorisierung</b> der Organisation vorliegt. Nie fremde Netze.</li>
  <li>Nur Lesezugriffe: keine Passwörter probiert, keine Änderungen an Geräten.</li>
  <li>Die Daten bleiben auf diesem Computer (<code>~/NexusSec-loot/presidio/</code>); jede Prüfung steht im Auftragsprotokoll.</li>
  <li>Das Presidio ist eine Hilfe: es ersetzt weder eine Beratung noch die Pflichten gegenüber der ACN.</li>
</ul>"""),
],
}
