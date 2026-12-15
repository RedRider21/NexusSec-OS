# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Guida offline del Purple team (5 lingue, ancore uguali). Pulsante «?».

TITOLO = {"it": "Guida del Purple team", "en": "Purple team guide",
          "fr": "Guide du Purple team", "es": "Guía del Purple team",
          "de": "Leitfaden zum Purple Team"}
NAV = "PURPLE"

SUB = {
"it": "Attacco e difesa nello stesso esercizio: provi una tecnica, verifichi se le difese l'hanno vista e alla fine hai la copertura dei rilevamenti con le regole mancanti pronte da consegnare al SOC.",
"en": "Attack and defence in one exercise: you run a technique, check whether the defences saw it and end with the detection coverage plus the missing rules ready to hand to the SOC.",
"fr": "Attaque et défense dans le même exercice : vous lancez une technique, vérifiez si les défenses l'ont vue et obtenez la couverture des détections avec les règles manquantes à remettre au SOC.",
"es": "Ataque y defensa en el mismo ejercicio: lanzas una técnica, compruebas si las defensas la vieron y terminas con la cobertura de detección y las reglas que faltan para entregar al SOC.",
"de": "Angriff und Verteidigung in einer Übung: Du führst eine Technik aus, prüfst, ob die Verteidigung sie gesehen hat, und erhältst die Erkennungsabdeckung mit den fehlenden Regeln für das SOC.",
}

SEZIONI = {
"it": [
("inizio", "A cosa serve", """
<p>Il Purple team risponde a una domanda che il pentest normale lascia aperta: non solo «sono entrato?», ma «mi avrebbero visto?». Lo stesso operatore fa un attacco controllato e subito dopo controlla se le difese lo hanno rilevato.</p>
<ol class="passi">
  <li>Apri una <b>pratica</b> e imposta il <b>perimetro autorizzato</b> con i bersagli del cliente: l'attacco parte solo verso di essi e tutto finisce nel registro.</li>
  <li>Attiva il profilo <b>Red Team</b> o <b>Blue Team</b> (nel menu delle fasi trovi «Purple team») oppure Centro di Controllo → <b>Purple team</b>, o il comando <code>nxs-purple</code>.</li>
</ol>
<p>Le quattro fasi sono in cima alla finestra: <a href="#scegli">Scegli</a>, <a href="#attacca">Attacca</a>, <a href="#verifica">Verifica</a>, <a href="#esito">Esito</a>.</p>"""),
("scegli", "1. Scegli le tecniche", """
<p>A sinistra l'elenco delle tecniche per tattica (ATT&amp;CK): ricognizione, accesso, esecuzione, credenziali, movimento, esfiltrazione. Spunta quelle da provare.</p>
<ul>
  <li>Per ogni tecnica, a destra, vedi il <b>comando d'attacco</b> (lato Red) e le <b>regole che dovrebbero vederla</b> (lato Blue: Suricata per la rete, Sigma per i registri).</li>
  <li>Apri <b>«Bersagli dell'esercizio»</b> e scrivi rete, host, dominio e, dove serve, utenti e password di prova. Se a una tecnica manca un dato, te lo dice.</li>
</ul>
<p>Le regole citate vengono dai pacchetti liberi (SigmaHQ, Emerging Threats Open) e sono copiate nella pratica: l'esito resta verificabile anche dopo.</p>"""),
("attacca", "2. Attacca", """
<p>La tabella elenca le tecniche scelte con bersaglio, inizio, fine e stato. Puoi lanciarle <b>una alla volta</b> o <b>tutte di fila</b> con una pausa fra una e l'altra.</p>
<ul>
  <li>La pausa separa le prove nel tempo, così ogni allarme del SOC si attribuisce alla tecnica giusta.</li>
  <li>Verso un bersaglio <b>fuori perimetro</b> la prova non parte (stato «bloccata»). Ogni lancio è annotato nel registro degli incarichi.</li>
  <li>Le tecniche generano telemetria rilevabile, <b>senza nulla di distruttivo</b>. «Interrompi» ferma tutto.</li>
</ul>"""),
("verifica", "3. Verifica il rilevamento", """
<p>Tre modi, a scelta, anche combinati:</p>
<ul>
  <li><b>a · Rete</b>: metti Suricata in ascolto durante l'attacco, poi «Verifica dalla rete»: controlla gli allarmi nella fascia oraria di ogni prova e misura dopo quanto è scattato.</li>
  <li><b>b · Registri del bersaglio</b>: importi i registri eventi (.evtx) o i log del computer colpito; Hayabusa li confronta con le regole Sigma dell'esercizio.</li>
  <li><b>c · SOC del cliente</b>: segni a mano «rilevato / parziale / non rilevato», con nota. Il collegamento automatico a CyberSec Control Room è previsto come passo a parte.</li>
</ul>
<p>La tabella mostra l'esito tecnica per tecnica, con il tempo di rilevamento e la regola che ha fatto scattare l'allarme.</p>"""),
("esito", "4. Esito e consegna", """
<p>La fase finale raccoglie tutto:</p>
<ul>
  <li><b>Copertura dei rilevamenti</b>: quante tecniche rilevate, parziali, non rilevate, e il tempo medio di rilevamento.</li>
  <li><b>Regole mancanti</b>: per le tecniche non viste, i riferimenti Sigma e Suricata da abilitare. «Esporta le regole» crea un file da consegnare al SOC.</li>
  <li><b>Genera il capitolo</b>: aggiunge «Copertura dei rilevamenti» alla relazione di pentest; l'esito resta nella pratica, in sola lettura alla chiusura, e nel registro.</li>
</ul>
<p>Il cliente riceve così non solo le vulnerabilità, ma anche le regole che gli mancano, provate sul suo ambiente.</p>"""),
],
}

SEZIONI["en"] = [
("inizio", "What it is for", """
<p>Purple team answers a question a normal pentest leaves open: not only «did I get in?», but «would they have seen me?». The same operator runs a controlled attack and immediately checks whether the defences detected it.</p>
<ol class="passi">
  <li>Open an <b>engagement</b> and set the <b>authorised scope</b> with the client's targets: the attack runs only against them and everything goes into the journal.</li>
  <li>Activate the <b>Red Team</b> or <b>Blue Team</b> profile («Purple team» is in the phase menu), or Control Center → <b>Purple team</b>, or the command <code>nxs-purple</code>.</li>
</ol>
<p>The four phases are at the top of the window: <a href="#scegli">Choose</a>, <a href="#attacca">Attack</a>, <a href="#verifica">Verify</a>, <a href="#esito">Result</a>.</p>"""),
("scegli", "1. Choose the techniques", """
<p>On the left, the techniques by tactic (ATT&amp;CK): reconnaissance, access, execution, credentials, lateral movement, exfiltration. Tick the ones to try.</p>
<ul>
  <li>For each technique, on the right, you see the <b>attack command</b> (Red side) and the <b>rules that should catch it</b> (Blue side: Suricata for the network, Sigma for the logs).</li>
  <li>Open <b>«Exercise targets»</b> and enter network, host, domain and, where needed, test users and passwords. If a technique is missing a value, it tells you.</li>
</ul>
<p>The cited rules come from the free packages (SigmaHQ, Emerging Threats Open) and are copied into the engagement: the result stays verifiable later.</p>"""),
("attacca", "2. Attack", """
<p>The table lists the chosen techniques with target, start, end and state. You can run them <b>one at a time</b> or <b>all in sequence</b> with a pause between them.</p>
<ul>
  <li>The pause spaces the tests out in time, so each SOC alert maps to the right technique.</li>
  <li>Against an <b>out-of-scope</b> target the test does not run (state «blocked»). Every launch is recorded in the engagement journal.</li>
  <li>The techniques generate detectable telemetry, <b>nothing destructive</b>. «Stop» halts everything.</li>
</ul>"""),
("verifica", "3. Verify the detection", """
<p>Three ways, your choice, also combined:</p>
<ul>
  <li><b>a · Network</b>: start Suricata listening during the attack, then «Verify from the network»: it checks the alerts in each test's time window and measures how long it took.</li>
  <li><b>b · Target's logs</b>: import the event logs (.evtx) or logs of the hit computer; Hayabusa matches them against the exercise's Sigma rules.</li>
  <li><b>c · Client's SOC</b>: mark by hand «detected / partial / not detected», with a note. The automatic link to CyberSec Control Room is planned as a separate step.</li>
</ul>
<p>The table shows the result technique by technique, with the detection time and the rule that raised the alert.</p>"""),
("esito", "4. Result and handover", """
<p>The final phase gathers everything:</p>
<ul>
  <li><b>Detection coverage</b>: how many techniques detected, partial, not detected, and the average detection time.</li>
  <li><b>Missing rules</b>: for the techniques not seen, the Sigma and Suricata references to enable. «Export the rules» creates a file to hand to the SOC.</li>
  <li><b>Generate the chapter</b>: adds «Detection coverage» to the pentest report; the result stays in the engagement, read-only on closing, and in the journal.</li>
</ul>
<p>The client thus gets not only the vulnerabilities, but also the rules they're missing, tested on their own environment.</p>"""),
]

SEZIONI["fr"] = [
("inizio", "À quoi ça sert", """
<p>Le Purple team répond à une question qu'un pentest classique laisse ouverte : pas seulement « suis-je entré ? », mais « m'auraient-ils vu ? ». Le même opérateur mène une attaque contrôlée et vérifie aussitôt si les défenses l'ont détectée.</p>
<ol class="passi">
  <li>Ouvrez un <b>dossier</b> et définissez le <b>périmètre autorisé</b> avec les cibles du client : l'attaque ne vise qu'elles et tout va dans le registre.</li>
  <li>Activez le profil <b>Red Team</b> ou <b>Blue Team</b> (« Purple team » est dans le menu des phases), ou Centre de contrôle → <b>Purple team</b>, ou la commande <code>nxs-purple</code>.</li>
</ol>
<p>Les quatre phases sont en haut de la fenêtre : <a href="#scegli">Choisir</a>, <a href="#attacca">Attaquer</a>, <a href="#verifica">Vérifier</a>, <a href="#esito">Résultat</a>.</p>"""),
("scegli", "1. Choisir les techniques", """
<p>À gauche, les techniques par tactique (ATT&amp;CK) : reconnaissance, accès, exécution, identifiants, mouvement latéral, exfiltration. Cochez celles à tester.</p>
<ul>
  <li>Pour chaque technique, à droite, la <b>commande d'attaque</b> (côté Red) et les <b>règles qui devraient la repérer</b> (côté Blue : Suricata pour le réseau, Sigma pour les journaux).</li>
  <li>Ouvrez <b>« Cibles de l'exercice »</b> et saisissez réseau, hôte, domaine et, au besoin, utilisateurs et mots de passe de test. S'il manque une valeur à une technique, il vous le dit.</li>
</ul>
<p>Les règles citées proviennent des paquets libres (SigmaHQ, Emerging Threats Open) et sont copiées dans le dossier : le résultat reste vérifiable ensuite.</p>"""),
("attacca", "2. Attaquer", """
<p>Le tableau liste les techniques choisies avec cible, début, fin et état. Vous pouvez les lancer <b>une à la fois</b> ou <b>toutes à la suite</b> avec une pause entre elles.</p>
<ul>
  <li>La pause espace les tests dans le temps, pour que chaque alerte du SOC corresponde à la bonne technique.</li>
  <li>Vers une cible <b>hors périmètre</b>, le test ne part pas (état « bloquée »). Chaque lancement est inscrit au registre des missions.</li>
  <li>Les techniques génèrent une télémétrie détectable, <b>rien de destructif</b>. « Arrêter » stoppe tout.</li>
</ul>"""),
("verifica", "3. Vérifier la détection", """
<p>Trois façons, au choix, aussi combinées :</p>
<ul>
  <li><b>a · Réseau</b> : mettez Suricata à l'écoute pendant l'attaque, puis « Vérifier depuis le réseau » : il contrôle les alertes dans la fenêtre horaire de chaque test et mesure le délai.</li>
  <li><b>b · Journaux de la cible</b> : importez les journaux d'événements (.evtx) ou logs de l'ordinateur touché ; Hayabusa les compare aux règles Sigma de l'exercice.</li>
  <li><b>c · SOC du client</b> : notez à la main « détecté / partiel / non détecté », avec une note. La liaison automatique à CyberSec Control Room est prévue comme étape séparée.</li>
</ul>
<p>Le tableau montre le résultat technique par technique, avec le délai de détection et la règle qui a déclenché l'alerte.</p>"""),
("esito", "4. Résultat et remise", """
<p>La phase finale rassemble tout :</p>
<ul>
  <li><b>Couverture des détections</b> : combien de techniques détectées, partielles, non détectées, et le délai moyen de détection.</li>
  <li><b>Règles manquantes</b> : pour les techniques non vues, les références Sigma et Suricata à activer. « Exporter les règles » crée un fichier à remettre au SOC.</li>
  <li><b>Générer le chapitre</b> : ajoute « Couverture des détections » au rapport de pentest ; le résultat reste dans le dossier, en lecture seule à la clôture, et au registre.</li>
</ul>
<p>Le client reçoit ainsi non seulement les vulnérabilités, mais aussi les règles qui lui manquent, testées sur son environnement.</p>"""),
]

SEZIONI["es"] = [
("inizio", "Para qué sirve", """
<p>El Purple team responde a una pregunta que un pentest normal deja abierta: no solo «¿he entrado?», sino «¿me habrían visto?». El mismo operador realiza un ataque controlado y comprueba enseguida si las defensas lo detectaron.</p>
<ol class="passi">
  <li>Abre un <b>expediente</b> y define el <b>perímetro autorizado</b> con los objetivos del cliente: el ataque solo se lanza contra ellos y todo va al registro.</li>
  <li>Activa el perfil <b>Red Team</b> o <b>Blue Team</b> («Purple team» está en el menú de fases), o Centro de Control → <b>Purple team</b>, o el comando <code>nxs-purple</code>.</li>
</ol>
<p>Las cuatro fases están arriba en la ventana: <a href="#scegli">Elegir</a>, <a href="#attacca">Atacar</a>, <a href="#verifica">Verificar</a>, <a href="#esito">Resultado</a>.</p>"""),
("scegli", "1. Elige las técnicas", """
<p>A la izquierda, las técnicas por táctica (ATT&amp;CK): reconocimiento, acceso, ejecución, credenciales, movimiento lateral, exfiltración. Marca las que vas a probar.</p>
<ul>
  <li>Para cada técnica, a la derecha, ves el <b>comando de ataque</b> (lado Red) y las <b>reglas que deberían detectarlo</b> (lado Blue: Suricata para la red, Sigma para los registros).</li>
  <li>Abre <b>«Objetivos del ejercicio»</b> y escribe red, host, dominio y, donde haga falta, usuarios y contraseñas de prueba. Si a una técnica le falta un dato, te lo indica.</li>
</ul>
<p>Las reglas citadas provienen de los paquetes libres (SigmaHQ, Emerging Threats Open) y se copian en el expediente: el resultado sigue siendo verificable después.</p>"""),
("attacca", "2. Ataca", """
<p>La tabla enumera las técnicas elegidas con objetivo, inicio, fin y estado. Puedes lanzarlas <b>una a una</b> o <b>todas seguidas</b> con una pausa entre ellas.</p>
<ul>
  <li>La pausa separa las pruebas en el tiempo, para que cada alerta del SOC corresponda a la técnica correcta.</li>
  <li>Contra un objetivo <b>fuera del perímetro</b> la prueba no se lanza (estado «bloqueada»). Cada lanzamiento se anota en el registro de encargos.</li>
  <li>Las técnicas generan telemetría detectable, <b>nada destructivo</b>. «Detener» para todo.</li>
</ul>"""),
("verifica", "3. Verifica la detección", """
<p>Tres formas, a elegir, también combinadas:</p>
<ul>
  <li><b>a · Red</b>: pon Suricata a la escucha durante el ataque, luego «Verificar desde la red»: comprueba las alertas en la franja horaria de cada prueba y mide tras cuánto saltó.</li>
  <li><b>b · Registros del objetivo</b>: importa los registros de eventos (.evtx) o logs del equipo afectado; Hayabusa los compara con las reglas Sigma del ejercicio.</li>
  <li><b>c · SOC del cliente</b>: anota a mano «detectado / parcial / no detectado», con nota. La conexión automática con CyberSec Control Room está prevista como paso aparte.</li>
</ul>
<p>La tabla muestra el resultado técnica por técnica, con el tiempo de detección y la regla que disparó la alerta.</p>"""),
("esito", "4. Resultado y entrega", """
<p>La fase final reúne todo:</p>
<ul>
  <li><b>Cobertura de detección</b>: cuántas técnicas detectadas, parciales, no detectadas, y el tiempo medio de detección.</li>
  <li><b>Reglas que faltan</b>: para las técnicas no vistas, las referencias Sigma y Suricata que activar. «Exportar las reglas» crea un archivo para entregar al SOC.</li>
  <li><b>Generar el capítulo</b>: añade «Cobertura de detección» al informe de pentest; el resultado queda en el expediente, de solo lectura al cerrar, y en el registro.</li>
</ul>
<p>El cliente recibe así no solo las vulnerabilidades, sino también las reglas que le faltan, probadas en su entorno.</p>"""),
]

SEZIONI["de"] = [
("inizio", "Wozu es dient", """
<p>Das Purple Team beantwortet eine Frage, die ein normaler Pentest offenlässt: nicht nur „bin ich reingekommen?“, sondern „hätten sie mich gesehen?“. Derselbe Bearbeiter führt einen kontrollierten Angriff durch und prüft sofort, ob die Verteidigung ihn erkannt hat.</p>
<ol class="passi">
  <li>Öffne einen <b>Auftrag</b> und lege den <b>autorisierten Rahmen</b> mit den Zielen des Kunden fest: Der Angriff läuft nur gegen sie und alles kommt ins Protokoll.</li>
  <li>Aktiviere das Profil <b>Red Team</b> oder <b>Blue Team</b> („Purple team“ steht im Phasenmenü), oder Kontrollzentrum → <b>Purple team</b>, oder den Befehl <code>nxs-purple</code>.</li>
</ol>
<p>Die vier Phasen stehen oben im Fenster: <a href="#scegli">Wählen</a>, <a href="#attacca">Angreifen</a>, <a href="#verifica">Prüfen</a>, <a href="#esito">Ergebnis</a>.</p>"""),
("scegli", "1. Techniken wählen", """
<p>Links die Techniken nach Taktik (ATT&amp;CK): Aufklärung, Zugang, Ausführung, Zugangsdaten, laterale Bewegung, Exfiltration. Hake die zu testenden an.</p>
<ul>
  <li>Zu jeder Technik siehst du rechts den <b>Angriffsbefehl</b> (Red-Seite) und die <b>Regeln, die sie erkennen sollten</b> (Blue-Seite: Suricata fürs Netz, Sigma für die Protokolle).</li>
  <li>Öffne <b>„Ziele der Übung“</b> und trage Netz, Host, Domäne und, wo nötig, Testbenutzer und -passwörter ein. Fehlt einer Technik ein Wert, wird es angezeigt.</li>
</ul>
<p>Die genannten Regeln stammen aus den freien Paketen (SigmaHQ, Emerging Threats Open) und werden in die Akte kopiert: Das Ergebnis bleibt überprüfbar.</p>"""),
("attacca", "2. Angreifen", """
<p>Die Tabelle listet die gewählten Techniken mit Ziel, Start, Ende und Status. Du kannst sie <b>einzeln</b> oder <b>alle nacheinander</b> mit einer Pause dazwischen ausführen.</p>
<ul>
  <li>Die Pause verteilt die Tests zeitlich, damit jede SOC-Warnung der richtigen Technik zugeordnet wird.</li>
  <li>Gegen ein Ziel <b>außerhalb des Rahmens</b> läuft der Test nicht (Status „blockiert“). Jeder Start wird im Auftragsprotokoll vermerkt.</li>
  <li>Die Techniken erzeugen erkennbare Telemetrie, <b>nichts Zerstörerisches</b>. „Stoppen“ hält alles an.</li>
</ul>"""),
("verifica", "3. Erkennung prüfen", """
<p>Drei Wege, zur Wahl, auch kombiniert:</p>
<ul>
  <li><b>a · Netz</b>: Suricata während des Angriffs lauschen lassen, dann „Vom Netz prüfen“: es prüft die Warnungen im Zeitfenster jedes Tests und misst, nach wie langer Zeit sie kam.</li>
  <li><b>b · Protokolle des Ziels</b>: Importiere die Ereignisprotokolle (.evtx) oder Logs des getroffenen Rechners; Hayabusa gleicht sie mit den Sigma-Regeln der Übung ab.</li>
  <li><b>c · SOC des Kunden</b>: Trage von Hand „erkannt / teilweise / nicht erkannt“ ein, mit Notiz. Die automatische Anbindung an CyberSec Control Room ist als separater Schritt geplant.</li>
</ul>
<p>Die Tabelle zeigt das Ergebnis Technik für Technik, mit der Erkennungszeit und der Regel, die die Warnung ausgelöst hat.</p>"""),
("esito", "4. Ergebnis und Übergabe", """
<p>Die letzte Phase fasst alles zusammen:</p>
<ul>
  <li><b>Erkennungsabdeckung</b>: wie viele Techniken erkannt, teilweise, nicht erkannt, und die durchschnittliche Erkennungszeit.</li>
  <li><b>Fehlende Regeln</b>: für die nicht gesehenen Techniken die Sigma- und Suricata-Referenzen zum Aktivieren. „Regeln exportieren“ erzeugt eine Datei für das SOC.</li>
  <li><b>Kapitel erstellen</b>: fügt „Erkennungsabdeckung“ zum Pentest-Bericht hinzu; das Ergebnis bleibt in der Akte, beim Abschluss schreibgeschützt, und im Protokoll.</li>
</ul>
<p>Der Kunde erhält so nicht nur die Schwachstellen, sondern auch die fehlenden Regeln, getestet in seiner Umgebung.</p>"""),
]
