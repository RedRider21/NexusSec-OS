# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Testi della guida offline del Perimetro autorizzato (5 lingue, ancore uguali).

TITOLO = {"it": "Guida del Perimetro autorizzato", "en": "Authorised scope guide",
          "fr": "Guide du périmètre autorisé", "es": "Guía del perímetro autorizado",
          "de": "Leitfaden zum autorisierten Rahmen"}
NAV = "PERIMETRO"

SUB = {
"it": "Il perimetro autorizzato tiene gli strumenti e l'IA dentro l'incarico: reti, domini, periodo e orario concordati con il committente. È un'impostazione: si può lavorare senza limiti oppure solo nel perimetro.",
"en": "The authorised scope keeps tools and AI inside the engagement: networks, domains, period and hours agreed with the client. It is a setting: you can work without limits or only inside the scope.",
"fr": "Le périmètre autorisé garde les outils et l'IA dans la mission : réseaux, domaines, période et horaires convenus avec le client. C'est un réglage : on peut travailler sans limite ou seulement dans le périmètre.",
"es": "El perímetro autorizado mantiene las herramientas y la IA dentro del encargo: redes, dominios, periodo y horario acordados con el cliente. Es un ajuste: se puede trabajar sin límites o solo dentro del perímetro.",
"de": "Der autorisierte Rahmen hält Werkzeuge und KI im Auftrag: Netze, Domains, Zeitraum und Uhrzeiten, wie mit dem Auftraggeber vereinbart. Es ist eine Einstellung: ohne Grenzen arbeiten oder nur im Rahmen.",
}

SEZIONI = {
"it": [
("inizio", "Da dove comincio", """
<ol class="passi">
  <li>Centro di Controllo → <b>Perimetro autorizzato</b>.</li>
  <li>Compila l'<b>incarico</b>: committente, chi autorizza, riferimento (contratto o lettera), periodo e, se serve, orario (es. <code>09:00-18:00</code>).</li>
  <li>Scrivi i <b>bersagli</b>, uno per riga: reti (<code>192.168.10.0/24</code>), domini (<code>esempio.it</code>, sottodomini compresi) ed <b>esclusi</b> (es. il server di produzione).</li>
  <li>Scegli <b>«Solo nel perimetro autorizzato»</b> per gli strumenti e, a parte, per l'IA.</li>
  <li>Premi <b>«Salva»</b>. Prova un comando nella casella in basso prima di cominciare.</li>
</ol>
<p>Un perimetro ricevuto dal committente in JSON si carica con <b>«Importa…»</b>.</p>"""),
("limite", "Nessun limite o solo nel perimetro", """
<table><tr><th>Scelta</th><th>Cosa succede</th></tr>
<tr><td><b>Nessun limite</b></td><td>Come sempre: nessun controllo sui bersagli. Il registro degli incarichi continua a scrivere ogni lancio.</td></tr>
<tr><td><b>Solo nel perimetro autorizzato</b></td><td>Prima di partire, il comando viene letto: se un bersaglio è fuori dalle reti o dai domini, è escluso, o si è fuori dal periodo o dall'orario, il lancio viene <b>bloccato</b> e il motivo finisce nel registro.</td></tr></table>
<p>Le due scelte (strumenti e IA) sono indipendenti.</p>"""),
("bersagli", "Come vengono letti i bersagli", """
<p>Dal comando si riconoscono indirizzi IP, reti CIDR, intervalli (<code>10.0.0.20-40</code>), domini, URL, <code>utente@host</code>, <code>host:porta</code> e gli elenchi passati con <code>-iL</code>, <code>-l</code>, <code>--list</code>.</p>
<ul>
  <li>Una rete deve stare <b>tutta</b> dentro una rete autorizzata.</li>
  <li>Se una rete contiene un indirizzo escluso, va tolto dal comando: <code>nmap --exclude 192.168.10.1 192.168.10.0/24</code>.</li>
  <li>Un dominio autorizzato comprende i suoi sottodomini; <code>esempio.it.altro.com</code> non è <code>esempio.it</code>.</li>
  <li>Questo computer (<code>127.0.0.1</code>, <code>localhost</code>) è sempre consentito.</li>
  <li>Un comando senza bersagli di rete (es. <code>hashcat hash.txt</code>) parte normalmente.</li>
</ul>"""),
("terminale", "Dove vale", """
<p>Vale per il menu, per <code>nxs-tool</code>, per gli strumenti dell'arsenale Kali e, con il limite acceso, anche per i comandi digitati in terminale per gli <b>strumenti di rete del catalogo</b> (una piccola «guardia» in testa al PATH; con il limite spento non c'è).</p>
<p class="nota"><b>Nota:</b> un programma lanciato con il percorso completo non passa dal controllo. Il perimetro protegge dagli errori di battitura e di bersaglio, non è una gabbia.</p>"""),
("ia", "L'assistente IA", """
<p>Con il limite per l'IA acceso, l'assistente riceve il perimetro e propone solo comandi dentro; un comando fuori viene comunque bloccato prima dell'esecuzione. In entrambi i casi ogni comando chiede la tua conferma.</p>"""),
("registro", "Registro e prove", """
<p>Ogni salvataggio scrive nel <b>registro degli incarichi</b> l'impronta SHA-256 del perimetro e i suoi dati; ogni blocco scrive strumento, comando e motivo. Il registro è concatenato: una riga cambiata si vede (<code>nxs-registro verifica</code>).</p>"""),
("comandi", "Da terminale", """
<div class="sigla"><b>nxs-perimetro stato</b>: impostazione e impronta.</div>
<div class="sigla"><b>nxs-perimetro limite nessuno|perimetro</b> e <b>nxs-perimetro ia nessuno|perimetro</b>.</div>
<div class="sigla"><b>nxs-perimetro prova</b> <code>BERSAGLIO…</code>: dice se è consentito.</div>
<div class="sigla"><b>nxs-perimetro importa / esporta</b> <code>FILE.json</code>.</div>"""),
],
"en": [
("inizio", "Where to start", """
<ol class="passi">
  <li>Control Centre → <b>Authorised scope</b>.</li>
  <li>Fill in the <b>engagement</b>: client, who authorises, reference (contract or letter), period and, if needed, hours (e.g. <code>09:00-18:00</code>).</li>
  <li>Write the <b>targets</b>, one per line: networks (<code>192.168.10.0/24</code>), domains (<code>example.com</code>, subdomains included) and <b>exclusions</b> (e.g. the production server).</li>
  <li>Choose <b>“Only inside the authorised scope”</b> for tools and, separately, for the AI.</li>
  <li>Press <b>“Save”</b>. Test a command in the box at the bottom before you start.</li>
</ol>
<p>A scope received from the client as JSON is loaded with <b>“Import…”</b>.</p>"""),
("limite", "No limits or only inside the scope", """
<table><tr><th>Choice</th><th>What happens</th></tr>
<tr><td><b>No limits</b></td><td>As always: no target checks. The engagement journal still records every launch.</td></tr>
<tr><td><b>Only inside the authorised scope</b></td><td>Before starting, the command is read: if a target is outside the networks or domains, excluded, or outside the period or hours, the launch is <b>blocked</b> and the reason goes into the journal.</td></tr></table>
<p>The two choices (tools and AI) are independent.</p>"""),
("bersagli", "How targets are read", """
<p>The command is scanned for IP addresses, CIDR networks, ranges (<code>10.0.0.20-40</code>), domains, URLs, <code>user@host</code>, <code>host:port</code> and lists passed with <code>-iL</code>, <code>-l</code>, <code>--list</code>.</p>
<ul>
  <li>A network must lie <b>entirely</b> inside an authorised network.</li>
  <li>If a network contains an excluded address, remove it in the command: <code>nmap --exclude 192.168.10.1 192.168.10.0/24</code>.</li>
  <li>An authorised domain includes its subdomains; <code>example.com.other.net</code> is not <code>example.com</code>.</li>
  <li>This computer (<code>127.0.0.1</code>, <code>localhost</code>) is always allowed.</li>
  <li>A command without network targets (e.g. <code>hashcat hash.txt</code>) runs normally.</li>
</ul>"""),
("terminale", "Where it applies", """
<p>It applies to the menu, <code>nxs-tool</code>, the Kali arsenal tools and, with the limit on, also to commands typed in the terminal for the <b>catalogue's network tools</b> (a small “guard” at the head of PATH; with the limit off it is not there).</p>
<p class="nota"><b>Note:</b> a program launched with its full path does not go through the check. The scope protects from typing and target mistakes; it is not a cage.</p>"""),
("ia", "The AI assistant", """
<p>With the AI limit on, the assistant receives the scope and proposes only commands inside it; a command outside is blocked anyway before running. In both cases every command asks for your confirmation.</p>"""),
("registro", "Journal and evidence", """
<p>Every save writes the scope's SHA-256 fingerprint and its data into the <b>engagement journal</b>; every block writes tool, command and reason. The journal is chained: a changed line shows up (<code>nxs-registro verifica</code>).</p>"""),
("comandi", "From the terminal", """
<div class="sigla"><b>nxs-perimetro stato</b>: setting and fingerprint.</div>
<div class="sigla"><b>nxs-perimetro limite nessuno|perimetro</b> and <b>nxs-perimetro ia nessuno|perimetro</b>.</div>
<div class="sigla"><b>nxs-perimetro prova</b> <code>TARGET…</code>: tells whether it is allowed.</div>
<div class="sigla"><b>nxs-perimetro importa / esporta</b> <code>FILE.json</code>.</div>"""),
],
"fr": [
("inizio", "Par où commencer", """
<ol class="passi">
  <li>Centre de contrôle → <b>Périmètre autorisé</b>.</li>
  <li>Remplissez la <b>mission</b> : client, qui autorise, référence (contrat ou lettre), période et, si besoin, horaires (ex. <code>09:00-18:00</code>).</li>
  <li>Écrivez les <b>cibles</b>, une par ligne : réseaux (<code>192.168.10.0/24</code>), domaines (<code>exemple.fr</code>, sous-domaines compris) et <b>exclusions</b> (ex. le serveur de production).</li>
  <li>Choisissez <b>« Seulement dans le périmètre autorisé »</b> pour les outils et, à part, pour l'IA.</li>
  <li>Appuyez sur <b>« Enregistrer »</b>. Testez une commande dans la case du bas avant de commencer.</li>
</ol>
<p>Un périmètre reçu du client en JSON se charge avec <b>« Importer… »</b>.</p>"""),
("limite", "Aucune limite ou seulement dans le périmètre", """
<table><tr><th>Choix</th><th>Ce qui se passe</th></tr>
<tr><td><b>Aucune limite</b></td><td>Comme toujours : aucun contrôle des cibles. Le registre des missions continue d'enregistrer chaque lancement.</td></tr>
<tr><td><b>Seulement dans le périmètre autorisé</b></td><td>Avant le départ, la commande est lue : si une cible est hors des réseaux ou domaines, exclue, ou hors période ou horaires, le lancement est <b>bloqué</b> et la raison va dans le registre.</td></tr></table>
<p>Les deux choix (outils et IA) sont indépendants.</p>"""),
("bersagli", "Comment les cibles sont lues", """
<p>La commande est analysée pour trouver adresses IP, réseaux CIDR, plages (<code>10.0.0.20-40</code>), domaines, URL, <code>utilisateur@hôte</code>, <code>hôte:port</code> et les listes passées avec <code>-iL</code>, <code>-l</code>, <code>--list</code>.</p>
<ul>
  <li>Un réseau doit être <b>entièrement</b> dans un réseau autorisé.</li>
  <li>Si un réseau contient une adresse exclue, retirez-la dans la commande : <code>nmap --exclude 192.168.10.1 192.168.10.0/24</code>.</li>
  <li>Un domaine autorisé comprend ses sous-domaines ; <code>exemple.fr.autre.com</code> n'est pas <code>exemple.fr</code>.</li>
  <li>Cet ordinateur (<code>127.0.0.1</code>, <code>localhost</code>) est toujours autorisé.</li>
  <li>Une commande sans cible réseau (ex. <code>hashcat hash.txt</code>) se lance normalement.</li>
</ul>"""),
("terminale", "Où cela s'applique", """
<p>Cela s'applique au menu, à <code>nxs-tool</code>, aux outils de l'arsenal Kali et, limite activée, aussi aux commandes tapées dans le terminal pour les <b>outils réseau du catalogue</b> (une petite « garde » en tête du PATH ; limite désactivée, elle n'existe pas).</p>
<p class="nota"><b>Note :</b> un programme lancé avec son chemin complet ne passe pas par le contrôle. Le périmètre protège des erreurs de frappe et de cible, ce n'est pas une cage.</p>"""),
("ia", "L'assistant IA", """
<p>Avec la limite pour l'IA activée, l'assistant reçoit le périmètre et ne propose que des commandes à l'intérieur ; une commande hors périmètre est de toute façon bloquée avant l'exécution. Dans les deux cas, chaque commande demande votre confirmation.</p>"""),
("registro", "Registre et preuves", """
<p>Chaque enregistrement écrit dans le <b>registre des missions</b> l'empreinte SHA-256 du périmètre et ses données ; chaque blocage écrit l'outil, la commande et la raison. Le registre est chaîné : une ligne modifiée se voit (<code>nxs-registro verifica</code>).</p>"""),
("comandi", "Depuis le terminal", """
<div class="sigla"><b>nxs-perimetro stato</b> : réglage et empreinte.</div>
<div class="sigla"><b>nxs-perimetro limite nessuno|perimetro</b> et <b>nxs-perimetro ia nessuno|perimetro</b>.</div>
<div class="sigla"><b>nxs-perimetro prova</b> <code>CIBLE…</code> : indique si c'est autorisé.</div>
<div class="sigla"><b>nxs-perimetro importa / esporta</b> <code>FICHIER.json</code>.</div>"""),
],
"es": [
("inizio", "Por dónde empiezo", """
<ol class="passi">
  <li>Centro de control → <b>Perímetro autorizado</b>.</li>
  <li>Rellena el <b>encargo</b>: cliente, quién autoriza, referencia (contrato o carta), periodo y, si hace falta, horario (p. ej. <code>09:00-18:00</code>).</li>
  <li>Escribe los <b>objetivos</b>, uno por línea: redes (<code>192.168.10.0/24</code>), dominios (<code>ejemplo.es</code>, subdominios incluidos) y <b>excluidos</b> (p. ej. el servidor de producción).</li>
  <li>Elige <b>«Solo dentro del perímetro autorizado»</b> para las herramientas y, aparte, para la IA.</li>
  <li>Pulsa <b>«Guardar»</b>. Prueba un comando en la casilla de abajo antes de empezar.</li>
</ol>
<p>Un perímetro recibido del cliente en JSON se carga con <b>«Importar…»</b>.</p>"""),
("limite", "Sin límites o solo dentro del perímetro", """
<table><tr><th>Opción</th><th>Qué pasa</th></tr>
<tr><td><b>Sin límites</b></td><td>Como siempre: ningún control de objetivos. El registro de encargos sigue anotando cada lanzamiento.</td></tr>
<tr><td><b>Solo dentro del perímetro autorizado</b></td><td>Antes de arrancar se lee el comando: si un objetivo está fuera de las redes o dominios, excluido, o fuera del periodo o del horario, el lanzamiento se <b>bloquea</b> y el motivo queda en el registro.</td></tr></table>
<p>Las dos opciones (herramientas e IA) son independientes.</p>"""),
("bersagli", "Cómo se leen los objetivos", """
<p>Del comando se reconocen direcciones IP, redes CIDR, rangos (<code>10.0.0.20-40</code>), dominios, URL, <code>usuario@host</code>, <code>host:puerto</code> y las listas pasadas con <code>-iL</code>, <code>-l</code>, <code>--list</code>.</p>
<ul>
  <li>Una red debe estar <b>entera</b> dentro de una red autorizada.</li>
  <li>Si una red contiene una dirección excluida, quítala en el comando: <code>nmap --exclude 192.168.10.1 192.168.10.0/24</code>.</li>
  <li>Un dominio autorizado incluye sus subdominios; <code>ejemplo.es.otro.com</code> no es <code>ejemplo.es</code>.</li>
  <li>Este ordenador (<code>127.0.0.1</code>, <code>localhost</code>) siempre está permitido.</li>
  <li>Un comando sin objetivos de red (p. ej. <code>hashcat hash.txt</code>) arranca con normalidad.</li>
</ul>"""),
("terminale", "Dónde se aplica", """
<p>Se aplica al menú, a <code>nxs-tool</code>, a las herramientas del arsenal Kali y, con el límite activado, también a los comandos escritos en la terminal para las <b>herramientas de red del catálogo</b> (una pequeña «guardia» al principio del PATH; con el límite desactivado no existe).</p>
<p class="nota"><b>Nota:</b> un programa lanzado con su ruta completa no pasa por el control. El perímetro protege de errores de escritura y de objetivo, no es una jaula.</p>"""),
("ia", "El asistente IA", """
<p>Con el límite para la IA activado, el asistente recibe el perímetro y solo propone comandos dentro; un comando fuera se bloquea de todos modos antes de ejecutarse. En ambos casos cada comando pide tu confirmación.</p>"""),
("registro", "Registro y pruebas", """
<p>Cada guardado escribe en el <b>registro de encargos</b> la huella SHA-256 del perímetro y sus datos; cada bloqueo escribe herramienta, comando y motivo. El registro está encadenado: una línea cambiada se nota (<code>nxs-registro verifica</code>).</p>"""),
("comandi", "Desde la terminal", """
<div class="sigla"><b>nxs-perimetro stato</b>: ajuste y huella.</div>
<div class="sigla"><b>nxs-perimetro limite nessuno|perimetro</b> y <b>nxs-perimetro ia nessuno|perimetro</b>.</div>
<div class="sigla"><b>nxs-perimetro prova</b> <code>OBJETIVO…</code>: dice si está permitido.</div>
<div class="sigla"><b>nxs-perimetro importa / esporta</b> <code>ARCHIVO.json</code>.</div>"""),
],
"de": [
("inizio", "Wo fange ich an", """
<ol class="passi">
  <li>Kontrollzentrum → <b>Autorisierter Rahmen</b>.</li>
  <li>Den <b>Auftrag</b> ausfüllen: Auftraggeber, wer autorisiert, Bezug (Vertrag oder Schreiben), Zeitraum und bei Bedarf Uhrzeit (z. B. <code>09:00-18:00</code>).</li>
  <li>Die <b>Ziele</b> eintragen, eins pro Zeile: Netze (<code>192.168.10.0/24</code>), Domains (<code>beispiel.de</code>, Subdomains inklusive) und <b>Ausschlüsse</b> (z. B. der Produktionsserver).</li>
  <li><b>„Nur im autorisierten Rahmen“</b> für die Werkzeuge und getrennt für die KI wählen.</li>
  <li><b>„Speichern“</b> drücken. Vor Beginn einen Befehl im Feld unten testen.</li>
</ol>
<p>Ein vom Auftraggeber als JSON erhaltener Rahmen wird mit <b>„Importieren…“</b> geladen.</p>"""),
("limite", "Keine Grenzen oder nur im Rahmen", """
<table><tr><th>Wahl</th><th>Was passiert</th></tr>
<tr><td><b>Keine Grenzen</b></td><td>Wie bisher: keine Prüfung der Ziele. Das Auftragsprotokoll zeichnet weiterhin jeden Start auf.</td></tr>
<tr><td><b>Nur im autorisierten Rahmen</b></td><td>Vor dem Start wird der Befehl gelesen: liegt ein Ziel außerhalb der Netze oder Domains, ist es ausgeschlossen oder ist man außerhalb von Zeitraum oder Uhrzeit, wird der Start <b>blockiert</b> und der Grund ins Protokoll geschrieben.</td></tr></table>
<p>Die beiden Einstellungen (Werkzeuge und KI) sind unabhängig.</p>"""),
("bersagli", "Wie Ziele gelesen werden", """
<p>Im Befehl werden IP-Adressen, CIDR-Netze, Bereiche (<code>10.0.0.20-40</code>), Domains, URLs, <code>benutzer@host</code>, <code>host:port</code> und mit <code>-iL</code>, <code>-l</code>, <code>--list</code> übergebene Listen erkannt.</p>
<ul>
  <li>Ein Netz muss <b>vollständig</b> in einem autorisierten Netz liegen.</li>
  <li>Enthält ein Netz eine ausgeschlossene Adresse, diese im Befehl ausnehmen: <code>nmap --exclude 192.168.10.1 192.168.10.0/24</code>.</li>
  <li>Eine autorisierte Domain umfasst ihre Subdomains; <code>beispiel.de.andere.com</code> ist nicht <code>beispiel.de</code>.</li>
  <li>Dieser Computer (<code>127.0.0.1</code>, <code>localhost</code>) ist immer erlaubt.</li>
  <li>Ein Befehl ohne Netzziele (z. B. <code>hashcat hash.txt</code>) startet normal.</li>
</ul>"""),
("terminale", "Wo es gilt", """
<p>Es gilt für das Menü, <code>nxs-tool</code>, die Werkzeuge des Kali-Arsenals und bei aktiver Grenze auch für im Terminal getippte Befehle der <b>Netzwerkwerkzeuge des Katalogs</b> (eine kleine „Wache“ am Anfang des PATH; bei ausgeschalteter Grenze gibt es sie nicht).</p>
<p class="nota"><b>Hinweis:</b> ein mit vollem Pfad gestartetes Programm läuft nicht durch die Prüfung. Der Rahmen schützt vor Tipp- und Zielfehlern, er ist kein Käfig.</p>"""),
("ia", "Der KI-Assistent", """
<p>Mit aktiver KI-Grenze erhält der Assistent den Rahmen und schlägt nur Befehle darin vor; ein Befehl außerhalb wird vor der Ausführung trotzdem blockiert. In beiden Fällen verlangt jeder Befehl deine Bestätigung.</p>"""),
("registro", "Protokoll und Beweise", """
<p>Jedes Speichern schreibt den SHA-256-Fingerabdruck des Rahmens und seine Daten ins <b>Auftragsprotokoll</b>; jede Blockierung schreibt Werkzeug, Befehl und Grund. Das Protokoll ist verkettet: eine geänderte Zeile fällt auf (<code>nxs-registro verifica</code>).</p>"""),
("comandi", "Im Terminal", """
<div class="sigla"><b>nxs-perimetro stato</b>: Einstellung und Fingerabdruck.</div>
<div class="sigla"><b>nxs-perimetro limite nessuno|perimetro</b> und <b>nxs-perimetro ia nessuno|perimetro</b>.</div>
<div class="sigla"><b>nxs-perimetro prova</b> <code>ZIEL…</code>: sagt, ob es erlaubt ist.</div>
<div class="sigla"><b>nxs-perimetro importa / esporta</b> <code>DATEI.json</code>.</div>"""),
],
}
