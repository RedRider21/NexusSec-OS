# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Testi della guida offline della Relazione di pentest (5 lingue, ancore uguali).

TITOLO = {"it": "Guida della Relazione di pentest", "en": "Pentest report guide",
          "fr": "Guide du rapport de pentest", "es": "Guía del informe de pentest",
          "de": "Leitfaden zum Pentest-Bericht"}
NAV = "RELAZIONE"

SUB = {
"it": "La relazione si scrive da sola dai risultati degli strumenti: reperti con gravità, prove e rimedio, piano con le scadenze, inventario degli host e attività dal registro. Tu rivedi i reperti e scegli la lingua.",
"en": "The report writes itself from the tools' results: findings with severity, evidence and remediation, a plan with deadlines, the host inventory and the activities from the journal. You review the findings and choose the language.",
"fr": "Le rapport s'écrit tout seul à partir des résultats des outils : constats avec gravité, preuves et remédiation, plan avec échéances, inventaire des hôtes et activités du registre. Vous revoyez les constats et choisissez la langue.",
"es": "El informe se escribe solo a partir de los resultados de las herramientas: hallazgos con gravedad, evidencias y corrección, plan con plazos, inventario de hosts y actividades del registro. Tú revisas los hallazgos y eliges el idioma.",
"de": "Der Bericht schreibt sich aus den Ergebnissen der Werkzeuge selbst: Befunde mit Schwere, Nachweisen und Behebung, Plan mit Fristen, Host-Inventar und Tätigkeiten aus dem Protokoll. Du prüfst die Befunde und wählst die Sprache.",
}

_SALVA = """<table><tr><th>{s}</th><th>{c}</th></tr>
<tr><td>nmap / masscan</td><td><code>nmap -sV --script vulners -oX ~/NexusSec-loot/rete.xml …</code></td></tr>
<tr><td>nuclei</td><td><code>nuclei -u … -jsonl -o ~/NexusSec-loot/nuclei.jsonl</code></td></tr>
<tr><td>naabu / httpx</td><td><code>naabu -host … -json -o …</code> · <code>httpx -l … -json -o …</code></td></tr>
<tr><td>nikto</td><td><code>nikto -h … -Format xml -o ~/NexusSec-loot/nikto.xml</code></td></tr>
<tr><td>sslscan</td><td><code>sslscan --xml=~/NexusSec-loot/tls.xml …</code></td></tr>
<tr><td>wpscan</td><td><code>wpscan --url … -f json -o /loot/wpscan.json</code></td></tr>
<tr><td>hydra</td><td><code>hydra … -o ~/NexusSec-loot/hydra.txt</code></td></tr></table>"""

SEZIONI = {
"it": [
("inizio", "Da dove comincio", """
<ol class="passi">
  <li>Durante l'incarico salva l'uscita degli strumenti in <code>~/NexusSec-loot</code> (vedi «Formati letti»).</li>
  <li>Centro di Controllo → <b>Relazione di pentest</b>: i reperti compaiono già uniti e ordinati per gravità.</li>
  <li>Seleziona un reperto e segnalo <b>«Confermato»</b>, <b>«Falso positivo»</b> o <b>«Da verificare»</b>; puoi aggiungere una nota.</li>
  <li>Scegli la <b>lingua della relazione</b> e premi <b>«Genera la relazione»</b>: si apre nel browser, pronta da stampare in PDF.</li>
</ol>
<p>Se hai compilato il <b>Perimetro autorizzato</b>, incarico, committente, periodo e bersagli finiscono in copertina.</p>"""),
("formati", "Formati letti", _SALVA.format(s="Strumento", c="Come salvare") + """
<p>I file si riconoscono dal contenuto, non dal nome. Le cartelle <code>registro</code>, <code>casi</code>, <code>presidio</code> e <code>relazione</code> non vengono lette.</p>"""),
("reperti", "Reperti e gravità", """
<ul>
  <li>Lo stesso problema visto da due strumenti diventa <b>un solo reperto</b> con entrambe le fonti.</li>
  <li>La gravità segue il <b>CVSS</b> quando c'è (critica ≥ 9, alta ≥ 7, media ≥ 4); dallo script vulners di nmap si prendono le CVE da 4 in su.</li>
  <li>Alcune regole si applicano da sole alle porte aperte (Telnet, FTP, RDP, SMB, VNC, database, SNMP, pannelli web), con un rimedio già scritto.</li>
  <li>Le password trovate da hydra compaiono <b>mascherate</b>: quelle complete restano solo nel file dello strumento.</li>
</ul>"""),
("revisione", "Revisione", """
<p>I <b>falsi positivi</b> escono dalla relazione e restano elencati in appendice. Le scelte e le note stanno in <code>~/NexusSec-loot/relazione/revisione.json</code> e valgono anche per le relazioni successive.</p>
<p>«Solo il periodo dell'incarico» considera solo i file modificati fra le date del perimetro.</p>"""),
("relazione", "Cosa c'è nella relazione", """
<ol>
  <li>Copertina con incarico, impronta del perimetro e sistema usato.</li>
  <li>Sintesi con i conteggi per gravità.</li>
  <li>Piano di rimedio con scadenze proposte (critica 7 giorni, alta 30, media 90, bassa 180).</li>
  <li>Reperti con prova, rimedio, riferimenti (CVE collegate a NVD) e <b>fonti con impronta SHA-256</b>.</li>
  <li>Inventario di host e servizi; credenziali deboli.</li>
  <li>Attività dal registro degli incarichi, con la verifica della catena e i lanci bloccati dal perimetro.</li>
</ol>
<p>Ogni relazione generata finisce nel registro con la sua impronta: si può dimostrare quale versione è stata consegnata.</p>"""),
("mappa", "Mappa dell'incarico", """
<p>Il pulsante <b>«Mappa dell'incarico»</b> (nella finestra della relazione e nella scheda della pratica) disegna gli stessi dati come un grafo: l'incarico al centro, poi gli host, i loro servizi (quadratini), i reperti e le credenziali.</p>
<ul>
  <li>Il colore dell'host è quello del reperto più grave che lo riguarda; un host <b>fuori dal perimetro</b> ha il bordo rosso tratteggiato.</li>
  <li>Clic su un nodo: i dettagli a destra. Doppio clic su un host: l'elenco dei suoi reperti.</li>
  <li>Le caselle in alto nascondono gravità, servizi o credenziali; la rotella ingrandisce, si trascinano i nodi e lo sfondo; «Rimetti in ordine» ridispone tutto.</li>
  <li>I falsi positivi non compaiono; le password restano mascherate.</li>
</ul>
<p>La mappa è una pagina HTML che funziona senza rete: si salva nella cartella della relazione e finisce nel registro con la sua impronta, come la relazione.</p>"""),
("comandi", "Da terminale", """
<div class="sigla"><b>nxs-relazione</b>: apre la finestra.</div>
<div class="sigla"><b>nxs-relazione reperti</b> <code>[CARTELLA]</code>: elenca i reperti.</div>
<div class="sigla"><b>nxs-relazione genera</b> <code>[--lingua it|en|fr|es|de] [--dir CARTELLA] [--senza-info] [-o FILE]</code>.</div>
<div class="sigla"><b>nxs-relazione mappa</b> <code>[--lingua it|en|fr|es|de] [--dir CARTELLA] [--senza-info] [-o FILE]</code>.</div>"""),
],
"en": [
("inizio", "Where to start", """
<ol class="passi">
  <li>During the engagement save the tools' output in <code>~/NexusSec-loot</code> (see “Formats read”).</li>
  <li>Control Centre → <b>Pentest report</b>: findings appear already merged and sorted by severity.</li>
  <li>Select a finding and mark it <b>“Confirmed”</b>, <b>“False positive”</b> or <b>“To verify”</b>; you can add a note.</li>
  <li>Choose the <b>report language</b> and press <b>“Generate the report”</b>: it opens in the browser, ready to print to PDF.</li>
</ol>
<p>If you filled in the <b>Authorised scope</b>, engagement, client, period and targets go on the cover.</p>"""),
("formati", "Formats read", _SALVA.format(s="Tool", c="How to save") + """
<p>Files are recognised by their content, not their name. The <code>registro</code>, <code>casi</code>, <code>presidio</code> and <code>relazione</code> folders are not read.</p>"""),
("reperti", "Findings and severity", """
<ul>
  <li>The same problem seen by two tools becomes <b>a single finding</b> with both sources.</li>
  <li>Severity follows <b>CVSS</b> when present (critical ≥ 9, high ≥ 7, medium ≥ 4); from nmap's vulners script CVEs from 4 upwards are taken.</li>
  <li>Some rules apply automatically to open ports (Telnet, FTP, RDP, SMB, VNC, databases, SNMP, web panels), with remediation already written.</li>
  <li>Passwords found by hydra appear <b>masked</b>: the full ones stay only in the tool's file.</li>
</ul>"""),
("revisione", "Review", """
<p><b>False positives</b> leave the report and stay listed in the appendix. Choices and notes are kept in <code>~/NexusSec-loot/relazione/revisione.json</code> and apply to later reports too.</p>
<p>“Only the engagement period” considers only files modified between the scope dates.</p>"""),
("relazione", "What the report contains", """
<ol>
  <li>Cover with engagement, scope fingerprint and system used.</li>
  <li>Summary with counts by severity.</li>
  <li>Remediation plan with proposed deadlines (critical 7 days, high 30, medium 90, low 180).</li>
  <li>Findings with evidence, remediation, references (CVEs linked to NVD) and <b>sources with SHA-256 fingerprint</b>.</li>
  <li>Host and service inventory; weak credentials.</li>
  <li>Activities from the engagement journal, with the chain check and launches blocked by the scope.</li>
</ol>
<p>Every generated report goes into the journal with its fingerprint: you can prove which version was delivered.</p>"""),
("mappa", "Engagement map", """
<p>The <b>«Engagement map»</b> button (in the report window and in the engagement record) draws the same data as a graph: the engagement in the middle, then the hosts, their services (small squares), the findings and the credentials.</p>
<ul>
  <li>A host takes the colour of its most severe finding; a host <b>outside the scope</b> has a dashed red border.</li>
  <li>Click a node: details on the right. Double-click a host: the list of its findings.</li>
  <li>The boxes at the top hide severities, services or credentials; the wheel zooms, nodes and background can be dragged; «Tidy up» lays everything out again.</li>
  <li>False positives are left out; passwords stay masked.</li>
</ul>
<p>The map is an HTML page that works offline: it is saved in the report folder and goes into the journal with its fingerprint, like the report.</p>"""),
("comandi", "From the terminal", """
<div class="sigla"><b>nxs-relazione</b>: opens the window.</div>
<div class="sigla"><b>nxs-relazione reperti</b> <code>[FOLDER]</code>: lists the findings.</div>
<div class="sigla"><b>nxs-relazione genera</b> <code>[--lingua it|en|fr|es|de] [--dir FOLDER] [--senza-info] [-o FILE]</code>.</div>
<div class="sigla"><b>nxs-relazione mappa</b> <code>[--lingua it|en|fr|es|de] [--dir FOLDER] [--senza-info] [-o FILE]</code>.</div>"""),
],
"fr": [
("inizio", "Par où commencer", """
<ol class="passi">
  <li>Pendant la mission, enregistrez la sortie des outils dans <code>~/NexusSec-loot</code> (voir « Formats lus »).</li>
  <li>Centre de contrôle → <b>Rapport de pentest</b> : les constats apparaissent déjà regroupés et triés par gravité.</li>
  <li>Sélectionnez un constat et marquez-le <b>« Confirmé »</b>, <b>« Faux positif »</b> ou <b>« À vérifier »</b> ; vous pouvez ajouter une note.</li>
  <li>Choisissez la <b>langue du rapport</b> et appuyez sur <b>« Générer le rapport »</b> : il s'ouvre dans le navigateur, prêt à imprimer en PDF.</li>
</ol>
<p>Si vous avez rempli le <b>Périmètre autorisé</b>, mission, client, période et cibles figurent en couverture.</p>"""),
("formati", "Formats lus", _SALVA.format(s="Outil", c="Comment enregistrer") + """
<p>Les fichiers sont reconnus par leur contenu, pas par leur nom. Les dossiers <code>registro</code>, <code>casi</code>, <code>presidio</code> et <code>relazione</code> ne sont pas lus.</p>"""),
("reperti", "Constats et gravité", """
<ul>
  <li>Le même problème vu par deux outils devient <b>un seul constat</b> avec les deux sources.</li>
  <li>La gravité suit le <b>CVSS</b> s'il existe (critique ≥ 9, élevée ≥ 7, moyenne ≥ 4) ; du script vulners de nmap, on prend les CVE à partir de 4.</li>
  <li>Certaines règles s'appliquent d'elles-mêmes aux ports ouverts (Telnet, FTP, RDP, SMB, VNC, bases de données, SNMP, panneaux web), avec une remédiation déjà rédigée.</li>
  <li>Les mots de passe trouvés par hydra apparaissent <b>masqués</b> : les complets restent uniquement dans le fichier de l'outil.</li>
</ul>"""),
("revisione", "Revue", """
<p>Les <b>faux positifs</b> sortent du rapport et restent listés en annexe. Les choix et les notes sont dans <code>~/NexusSec-loot/relazione/revisione.json</code> et valent aussi pour les rapports suivants.</p>
<p>« Seulement la période de la mission » ne prend que les fichiers modifiés entre les dates du périmètre.</p>"""),
("relazione", "Contenu du rapport", """
<ol>
  <li>Couverture avec mission, empreinte du périmètre et système utilisé.</li>
  <li>Synthèse avec les comptes par gravité.</li>
  <li>Plan de remédiation avec échéances proposées (critique 7 jours, élevée 30, moyenne 90, faible 180).</li>
  <li>Constats avec preuve, remédiation, références (CVE liées à la NVD) et <b>sources avec empreinte SHA-256</b>.</li>
  <li>Inventaire des hôtes et services ; identifiants faibles.</li>
  <li>Activités du registre des missions, avec la vérification de la chaîne et les lancements bloqués par le périmètre.</li>
</ol>
<p>Chaque rapport généré entre dans le registre avec son empreinte : on peut prouver quelle version a été remise.</p>"""),
("mappa", "Carte de la mission", """
<p>Le bouton <b>«Carte de la mission»</b> (dans la fenêtre du rapport et dans la fiche du dossier) dessine les mêmes données sous forme de graphe : la mission au centre, puis les hôtes, leurs services (petits carrés), les constats et les identifiants.</p>
<ul>
  <li>Un hôte prend la couleur de son constat le plus grave ; un hôte <b>hors du périmètre</b> a une bordure rouge en pointillés.</li>
  <li>Clic sur un nœud : les détails à droite. Double-clic sur un hôte : la liste de ses constats.</li>
  <li>Les cases en haut masquent gravités, services ou identifiants ; la molette zoome, on fait glisser nœuds et fond ; «Réorganiser» redispose tout.</li>
  <li>Les faux positifs n'apparaissent pas ; les mots de passe restent masqués.</li>
</ul>
<p>La carte est une page HTML qui fonctionne hors ligne : elle est enregistrée dans le dossier du rapport et inscrite au registre avec son empreinte, comme le rapport.</p>"""),
("comandi", "Depuis le terminal", """
<div class="sigla"><b>nxs-relazione</b> : ouvre la fenêtre.</div>
<div class="sigla"><b>nxs-relazione reperti</b> <code>[DOSSIER]</code> : liste les constats.</div>
<div class="sigla"><b>nxs-relazione genera</b> <code>[--lingua it|en|fr|es|de] [--dir DOSSIER] [--senza-info] [-o FICHIER]</code>.</div>
<div class="sigla"><b>nxs-relazione mappa</b> <code>[--lingua it|en|fr|es|de] [--dir DOSSIER] [--senza-info] [-o FICHIER]</code>.</div>"""),
],
"es": [
("inizio", "Por dónde empiezo", """
<ol class="passi">
  <li>Durante el encargo guarda la salida de las herramientas en <code>~/NexusSec-loot</code> (ver «Formatos leídos»).</li>
  <li>Centro de control → <b>Informe de pentest</b>: los hallazgos aparecen ya unidos y ordenados por gravedad.</li>
  <li>Selecciona un hallazgo y márcalo <b>«Confirmado»</b>, <b>«Falso positivo»</b> o <b>«Por verificar»</b>; puedes añadir una nota.</li>
  <li>Elige el <b>idioma del informe</b> y pulsa <b>«Generar el informe»</b>: se abre en el navegador, listo para imprimir en PDF.</li>
</ol>
<p>Si rellenaste el <b>Perímetro autorizado</b>, encargo, cliente, periodo y objetivos aparecen en la portada.</p>"""),
("formati", "Formatos leídos", _SALVA.format(s="Herramienta", c="Cómo guardar") + """
<p>Los archivos se reconocen por su contenido, no por el nombre. Las carpetas <code>registro</code>, <code>casi</code>, <code>presidio</code> y <code>relazione</code> no se leen.</p>"""),
("reperti", "Hallazgos y gravedad", """
<ul>
  <li>El mismo problema visto por dos herramientas se convierte en <b>un solo hallazgo</b> con ambas fuentes.</li>
  <li>La gravedad sigue el <b>CVSS</b> cuando existe (crítica ≥ 9, alta ≥ 7, media ≥ 4); del script vulners de nmap se toman las CVE desde 4.</li>
  <li>Algunas reglas se aplican solas a los puertos abiertos (Telnet, FTP, RDP, SMB, VNC, bases de datos, SNMP, paneles web), con una corrección ya escrita.</li>
  <li>Las contraseñas encontradas por hydra aparecen <b>enmascaradas</b>: las completas solo quedan en el archivo de la herramienta.</li>
</ul>"""),
("revisione", "Revisión", """
<p>Los <b>falsos positivos</b> salen del informe y quedan listados en el anexo. Las elecciones y notas están en <code>~/NexusSec-loot/relazione/revisione.json</code> y valen también para los informes siguientes.</p>
<p>«Solo el periodo del encargo» considera solo los archivos modificados entre las fechas del perímetro.</p>"""),
("relazione", "Qué contiene el informe", """
<ol>
  <li>Portada con encargo, huella del perímetro y sistema utilizado.</li>
  <li>Resumen con los recuentos por gravedad.</li>
  <li>Plan de corrección con plazos propuestos (crítica 7 días, alta 30, media 90, baja 180).</li>
  <li>Hallazgos con evidencia, corrección, referencias (CVE enlazadas a NVD) y <b>fuentes con huella SHA-256</b>.</li>
  <li>Inventario de hosts y servicios; credenciales débiles.</li>
  <li>Actividades del registro de encargos, con la verificación de la cadena y los lanzamientos bloqueados por el perímetro.</li>
</ol>
<p>Cada informe generado entra en el registro con su huella: se puede demostrar qué versión se entregó.</p>"""),
("mappa", "Mapa del encargo", """
<p>El botón <b>«Mapa del encargo»</b> (en la ventana del informe y en la ficha del expediente) dibuja los mismos datos como un grafo: el encargo en el centro, luego los hosts, sus servicios (cuadraditos), los hallazgos y las credenciales.</p>
<ul>
  <li>Un host toma el color de su hallazgo más grave; un host <b>fuera del perímetro</b> tiene el borde rojo discontinuo.</li>
  <li>Clic en un nodo: los detalles a la derecha. Doble clic en un host: la lista de sus hallazgos.</li>
  <li>Las casillas de arriba ocultan gravedades, servicios o credenciales; la rueda amplía, se arrastran nodos y fondo; «Reordenar» vuelve a colocar todo.</li>
  <li>Los falsos positivos no aparecen; las contraseñas siguen enmascaradas.</li>
</ul>
<p>El mapa es una página HTML que funciona sin red: se guarda en la carpeta del informe y se anota en el registro con su huella, como el informe.</p>"""),
("comandi", "Desde el terminal", """
<div class="sigla"><b>nxs-relazione</b>: abre la ventana.</div>
<div class="sigla"><b>nxs-relazione reperti</b> <code>[CARPETA]</code>: lista los hallazgos.</div>
<div class="sigla"><b>nxs-relazione genera</b> <code>[--lingua it|en|fr|es|de] [--dir CARPETA] [--senza-info] [-o ARCHIVO]</code>.</div>
<div class="sigla"><b>nxs-relazione mappa</b> <code>[--lingua it|en|fr|es|de] [--dir CARPETA] [--senza-info] [-o ARCHIVO]</code>.</div>"""),
],
"de": [
("inizio", "Wo fange ich an", """
<ol class="passi">
  <li>Während des Auftrags die Ausgabe der Werkzeuge in <code>~/NexusSec-loot</code> speichern (siehe „Gelesene Formate“).</li>
  <li>Kontrollzentrum → <b>Pentest-Bericht</b>: die Befunde erscheinen bereits zusammengeführt und nach Schwere sortiert.</li>
  <li>Einen Befund auswählen und als <b>„Bestätigt“</b>, <b>„Fehlalarm“</b> oder <b>„Zu prüfen“</b> markieren; eine Anmerkung ist möglich.</li>
  <li>Die <b>Sprache des Berichts</b> wählen und <b>„Bericht erstellen“</b> drücken: er öffnet sich im Browser, bereit zum Drucken als PDF.</li>
</ol>
<p>Wenn der <b>autorisierte Rahmen</b> ausgefüllt ist, stehen Auftrag, Auftraggeber, Zeitraum und Ziele auf dem Deckblatt.</p>"""),
("formati", "Gelesene Formate", _SALVA.format(s="Werkzeug", c="So speichern") + """
<p>Dateien werden am Inhalt erkannt, nicht am Namen. Die Ordner <code>registro</code>, <code>casi</code>, <code>presidio</code> und <code>relazione</code> werden nicht gelesen.</p>"""),
("reperti", "Befunde und Schwere", """
<ul>
  <li>Dasselbe Problem, von zwei Werkzeugen gesehen, wird <b>ein einziger Befund</b> mit beiden Quellen.</li>
  <li>Die Schwere folgt <b>CVSS</b>, wenn vorhanden (kritisch ≥ 9, hoch ≥ 7, mittel ≥ 4); aus dem vulners-Skript von nmap werden CVEs ab 4 übernommen.</li>
  <li>Einige Regeln gelten automatisch für offene Ports (Telnet, FTP, RDP, SMB, VNC, Datenbanken, SNMP, Web-Oberflächen), mit bereits formulierter Behebung.</li>
  <li>Von hydra gefundene Passwörter erscheinen <b>maskiert</b>: die vollständigen bleiben nur in der Datei des Werkzeugs.</li>
</ul>"""),
("revisione", "Prüfung", """
<p><b>Fehlalarme</b> fallen aus dem Bericht und bleiben im Anhang aufgeführt. Entscheidungen und Anmerkungen liegen in <code>~/NexusSec-loot/relazione/revisione.json</code> und gelten auch für spätere Berichte.</p>
<p>„Nur der Auftragszeitraum“ berücksichtigt nur Dateien, die zwischen den Daten des Rahmens geändert wurden.</p>"""),
("relazione", "Was der Bericht enthält", """
<ol>
  <li>Deckblatt mit Auftrag, Fingerabdruck des Rahmens und verwendetem System.</li>
  <li>Zusammenfassung mit Zählungen nach Schwere.</li>
  <li>Maßnahmenplan mit vorgeschlagenen Fristen (kritisch 7 Tage, hoch 30, mittel 90, niedrig 180).</li>
  <li>Befunde mit Nachweis, Behebung, Referenzen (CVEs mit NVD verlinkt) und <b>Quellen mit SHA-256-Fingerabdruck</b>.</li>
  <li>Inventar der Hosts und Dienste; schwache Zugangsdaten.</li>
  <li>Tätigkeiten aus dem Auftragsprotokoll, mit Prüfung der Kette und den vom Rahmen blockierten Starts.</li>
</ol>
<p>Jeder erstellte Bericht kommt mit seinem Fingerabdruck ins Protokoll: man kann belegen, welche Version übergeben wurde.</p>"""),
("mappa", "Auftragskarte", """
<p>Die Schaltfläche <b>«Auftragskarte»</b> (im Berichtsfenster und in der Akte) zeichnet dieselben Daten als Graph: der Auftrag in der Mitte, dann die Hosts, ihre Dienste (kleine Quadrate), die Befunde und die Zugangsdaten.</p>
<ul>
  <li>Ein Host bekommt die Farbe seines schwersten Befunds; ein Host <b>außerhalb des Rahmens</b> hat einen rot gestrichelten Rand.</li>
  <li>Klick auf einen Knoten: Details rechts. Doppelklick auf einen Host: die Liste seiner Befunde.</li>
  <li>Die Kästchen oben blenden Schweregrade, Dienste oder Zugangsdaten aus; das Mausrad zoomt, Knoten und Hintergrund lassen sich ziehen; «Neu anordnen» ordnet alles neu an.</li>
  <li>Fehlalarme erscheinen nicht; Passwörter bleiben maskiert.</li>
</ul>
<p>Die Karte ist eine HTML-Seite, die ohne Netz funktioniert: sie wird im Berichtsordner gespeichert und mit ihrem Fingerabdruck ins Protokoll eingetragen, wie der Bericht.</p>"""),
("comandi", "Im Terminal", """
<div class="sigla"><b>nxs-relazione</b>: öffnet das Fenster.</div>
<div class="sigla"><b>nxs-relazione reperti</b> <code>[ORDNER]</code>: listet die Befunde.</div>
<div class="sigla"><b>nxs-relazione genera</b> <code>[--lingua it|en|fr|es|de] [--dir ORDNER] [--senza-info] [-o DATEI]</code>.</div>
<div class="sigla"><b>nxs-relazione mappa</b> <code>[--lingua it|en|fr|es|de] [--dir ORDNER] [--senza-info] [-o DATEI]</code>.</div>"""),
],
}
