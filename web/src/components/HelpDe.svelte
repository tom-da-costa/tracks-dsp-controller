<script lang="ts">
  // German user guide, shown by Help.svelte (which holds the styles). Buttons and tabs are named
  // as the German UI shows them (lib/i18n/de.ts): keep both in step.
</script>

<section id="help-start">
  <h2>Erste Schritte</h2>
  <p>
    Diese App steuert einen t.racks DSP (408, 206 oder 204) über das Netzwerk. Alle Handys,
    Tablets und Computer im selben Netzwerk können sie gleichzeitig öffnen, mit dem
    Zugangscode. Alle sehen dieselben Einstellungen und die Pegelanzeigen live.
  </p>
  <ul>
    <li>
      <strong>Änderungen wirken sofort:</strong> Ein Regler ändert den Klang unmittelbar. Es
      muss nichts „gesendet“ werden.
    </li>
    <li>
      <strong>Die Einstellungen liegen im DSP.</strong> Um ein Setup zu behalten, wenn der DSP
      ausgeschaltet oder ein anderes Preset geladen wird, speichern Sie es in einem Preset (siehe
      <em>Presets</em>).
    </li>
    <li>Es wird keine Internetverbindung benötigt.</li>
    <li>
      <strong>Server:</strong> Der Anmeldebildschirm verbindet sich mit dem Server, der diese Seite geliefert hat. Um einen anderen zu steuern (eine App oder ein anderer Computer mit dem Server), dort seine Adresse eingeben, z. B. <code>192.168.1.20:8080</code>; bereits benutzte Server werden vorgeschlagen.
    </li>
    <li>
      <strong>DSP mit Code gesperrt:</strong> Wurde am DSP ein Code eingestellt (im t.racks-Editor), fragt ein <em>DSP</em>-Banner danach. Seine 4 Zeichen (Ziffern oder Buchstaben) eingeben und <em>Entsperren</em> tippen. Der Server behält ihn bis zum Neustart; er kann ihm auch beim Start mitgegeben werden (<code>--dsp HOST#CODE</code>). Ein Nur-Lese-Zugang kann ihn nicht eingeben.
    </li>
  </ul>
</section>

<section id="help-rail">
  <h2>Die Seitenleiste</h2>
  <p>Die Leiste links ist in jeder Ansicht gleich. Von oben nach unten:</p>
  <dl>
    <dt>»</dt>
    <dd>Klappt die Leiste auf, um die Namen der Tabs zu zeigen; nochmals tippen zum Einklappen.</dd>
    <dt>DSP (Punkt, Name und Modell)</dt>
    <dd>
      Der DSP, den dieser Tab steuert. Der Punkt ist grün, wenn er online ist, und rot, wenn der DSP oder der Server nicht erreichbar ist: Ein Banner oben zeigt dann, welcher (<em>SERVER</em> oder <em>DSP</em>). Die angezeigten Werte sind die zuletzt bekannten, und die Bedienelemente sind gesperrt, bis die Verbindung von selbst zurückkommt (<em>Jetzt erneut versuchen</em> versucht es sofort). <em>DEMO</em> bedeutet, dass der DSP vom Server simuliert wird (kein Gerät). Antippen öffnet die Liste der DSPs des Servers (etwa ein Hauptsystem und eine Delay-Line): Status, Preset und ungespeicherte Änderungen; einen antippen wechselt zu ihm. Jeder Browser-Tab kann einen anderen DSP zeigen. <em>DSP hinzufügen</em> unten in der Liste verbindet den Server mit einem weiteren, echt oder simuliert (<em>Demo</em>); ✕ entfernt ihn. So hinzugefügte DSPs vergisst der Server beim Neustart; die beim Start angegebenen (<code>--dsp</code>) bleiben und lassen sich hier nicht entfernen. Solange der Server keinen DSP hat (ohne <code>--dsp</code> gestartet oder der letzte wurde entfernt), zeigt die App das Formular zum Hinzufügen.
    </dd>
    <dt>Preset</dt>
    <dd>
      Das aktuell im DSP geladene Preset (U01…U20 oder F00). Ein kleiner orangefarbener Punkt
      bedeutet <em>ungespeicherte Änderungen</em>: Die Einstellungen weichen vom gespeicherten
      Preset ab.
      Antippen öffnet <em>Presets</em>.
    </dd>
    <dt>Die Tabs</dt>
    <dd>Ein Symbol pro Ansicht (siehe <em>Die Tabs</em>).</dd>
    <dt>👤 Ihr Name</dt>
    <dd>
      Der beim Anmelden angegebene Name, so wie die anderen ihn sehen. Antippen öffnet
      <em>Einstellungen</em>.
    </dd>
    <dt>🔒 Bildschirm sperren</dt>
    <dd>Schaltet dieses Gerät auf „nur lesen“, bis der Zugangscode eingegeben wird.</dd>
    <dt>🔇 Alles stumm</dt>
    <dd>
      Eine halbe Sekunde gedrückt halten (ein Balken füllt die Taste), um alle Eingänge aller
      DSPs auf einmal stummzuschalten, vor allen noch wartenden Änderungen. Das kann jeder mit
      vollem Zugang, aber nicht von einem gesperrten
      Bildschirm. Ein DSP, der offline ist, wird bei der Rückkehr stummgeschaltet. Ein Banner
      zeigt dann allen, wer es war; <em>Wieder einschalten</em>
      betrifft nur die Eingänge, die vorher an waren. Die Eingangspegel zeigen weiter,
      was ankommt. Gesperrt wird dabei nichts: Wird ein Eingang von Hand wieder eingeschaltet
      oder ein Preset geladen, ist der Ton wieder da.
    </dd>
    <dt>⛶ Vollbild</dt>
    <dd>Blendet die Leisten des Browsers aus (Handys und Computer, die es erlauben). Das iPhone erlaubt es nicht: die App zum Home-Bildschirm hinzufügen (Safari › Teilen › Zum Home-Bildschirm) und über ihr Symbol öffnen.</dd>
  </dl>
</section>

<section id="help-tabs">
  <h2>Die Tabs</h2>
  <dl>
    <dt>🎛 Live</dt>
    <dd>
      Für den Betrieb während einer Show: ein Kanalzug pro Kanal. Unter dem Namen klein der Pegel der letzten Minute, darüber farbige Marken, wenn CLIP, LIM oder CMP geleuchtet haben, dann ein kleiner Frequenzgang (EQ und Filter), die Trennfrequenzen (<em>XO</em>, z. B. 80→200: von 80 bis
      200 Hz), das Delay und die Schwellen von Kompressor / Limiter in dBu (<em>CMP/LIM</em>; „—“:
      Kompressor inaktiv). Auf einem quer gehaltenen Telefon erscheinen nur die beiden Kurven. Darunter
      große CLIP / CMP / LIM Anzeigen, eine Pegelanzeige (mit Markierungen an den Schwellen von Kompressor <em>C</em>
      und Limiter <em>L</em>, einer weißen Spitzenwertlinie, 3 s gehalten, und einer rosa Linie beim höchsten Pegel seit dem letzten Zurücksetzen; keine Markierung bei einem Kompressor auf 1:1 oder einer Schwelle von +20 dBu, die als aus gelten), der Gain-Fader und MUTE. Den
      Kanalnamen antippen öffnet die Seite des Kanals. Der Prozentwert unter CLIP, CMP und LIM gibt an,
      welchen Anteil der Zeit mit Ton die Anzeige zuletzt an war (standardmäßig in der letzten Minute, siehe
      <em>Mehr › Spitzen</em>); CMP und LIM sind umrandet, wenn sie länger als zwei Sekunden am
      Stück an waren: Ohne Umrandung haben sie nur geblinkt, egal bei welchem Prozentwert. CLIP bleibt rot umrandet, sobald der Kanal übersteuert hat, bis zum nächsten Zurücksetzen.
    </dd>
    <dt>🎚 Parameter</dt>
    <dd>
      Eine Einstellung nach der anderen. <em>Parameter</em> antippen klappt die Unter-Tabs in der
      Tab-Leiste auf oder wieder zu; dann einen auswählen (<em>Mehr</em> funktioniert genauso).
      <em>Link</em> gruppiert Kanäle, damit sie sich gemeinsam bewegen, und benennt sie um;
      <em>Routing</em> verbindet die Eingänge links über Kabel mit den Ausgängen rechts (beides
      siehe unten). Die übrigen zeigen die gewählten Kanäle: Gain, Delay, EQ, Filter, Comp, Limiter, Gate und GEQ. Die meisten erscheinen als ein Kanalzug pro Kanal nebeneinander,
      um sie zu vergleichen und gemeinsam einzustellen. Delay zeigt alle Kanäle auf einer
      gemeinsamen Zeitachse (siehe <em>Delay</em>). EQ zeigt pro Kanal einen Frequenzgang mit
      seinen Bändern nebeneinander: ein Band oder seinen Punkt im Frequenzgang antippen, die
      Schieber darunter stellen es ein.
    </dd>
    <dt>🔈 Kanäle</dt>
    <dd>
      Alles zu einem Kanal auf einer Seite: Pegelanzeige mit CLIP / CMP / LIM,  der Signalweg (bei
      einem Ausgang ab seinen Eingängen, bei einem Eingang bis zu seinen Ausgängen; ein leuchtender
      Block verändert das Signal, Antippen öffnet seine Einstellung unter
      <em>Parameter</em>, „Zurück“ führt wieder zum Kanal), Pegelverlauf
      (10 s, 1 min oder 5 min, seit dem Öffnen dieser Seite; die farbigen Marken oben zeigen,
      wann CLIP, LIM oder CMP geleuchtet haben, die Linien <em>C</em> und <em>L</em> sind die Schwellen von Kompressor und Limiter),
      Frequenzgang (mit
      den Kurven anderer Kanäle darüber, wenn Sie sie unter <em>Vergleichen mit</em> wählen), alle Einstellungen und ganz unten Spitzenpegel und Clips (siehe <em>Mehr › Spitzen</em>). Den Kanal in der oberen Reihe wählen.
      Auf einem Computer oder einem großen Tablet sind alle Einstellungen gleichzeitig zu sehen,
      ohne Scrollen: Die Seite wird passend verkleinert, ein größeres Fenster zeigt sie also
      größer. Den Namen des Kanals (✎) antippen, um ihn zu ändern.
    </dd>
    <dt>▥ Gesamtansicht</dt>
    <dd>
      Eine Spalte pro Kanal mit den Einstellungen, die mit der Taste oben rechts gewählt sind, in der Reihenfolge, in
      der man ein System einstellt: Name, Link, Routing, Filter, Comp, Limiter, Gain, EQ, Delay,
      dann Gate und GEQ (nur Eingänge, anfangs ausgeblendet). Der Pegel der letzten Minute, mit denselben
      Marken wie in Live, und ein kleiner Frequenzgang (EQ und Filter) stehen oben in jeder Spalte, <strong>Mute</strong> unter jeder
      Pegelanzeige. Praktisch am Computer, um ein ganzes System zu überblicken.
    </dd>
    <dt>☰ Presets</dt>
    <dd>Presets des DSP laden und speichern (siehe <em>Presets</em>).</dd>
    <dt>⚙ Einstellungen</dt>
    <dd>
      Aktualisierungsrate der Anzeigen, Anzeigeoptionen, wer verbunden ist, das Gerät (siehe
      <em>Einstellungen</em>).
    </dd>
    <dt>❓ Hilfe</dt>
    <dd>Diese Seite.</dd>
    <dt>⋯ Mehr › DJ-Licht</dt>
    <dd>
      Eine große Anzeige, <em>ZU LAUT</em>, für die Person, die die Lautstärke regelt. Sie leuchtet, sobald
      mindestens ein Kompressor oder Limiter eines Ausgangs arbeitet oder ein Kanal übersteuert, und nennt welche; sonst zeigt sie <em>PEGEL OK</em>.
      Gelegentliches Aufblinken ist in Ordnung; bleibt sie an, die Lautstärke senken. Die
      Helligkeit wird unten eingestellt.
    </dd>
    <dt>⋯ Mehr › Spitzen</dt>
    <dd>
      Was während der Show passiert ist, für jeden Kanal: der höchste Pegel, dann für CLIP, CMP (Kompressor) und LIM
      (Limiter), welchen Anteil der Zeit die Anzeige an war (nur die Zeit mit Ton zählt), wie oft sie anging und wie lange höchstens am Stück (<em>max</em>). Ein
      Kompressor, der blinkt, ist ideal, knapp unter der Grenze: Er geht oft an, und <em>max</em> bleibt unter 2 Sekunden, auch bei
      einem hohen Prozentwert. Ist <em>max</em> länger, blieb er an: Das System wurde zu stark belastet, und das Feld wird kräftiger;
      <em>&gt; 2 s</em> in den Details sagt, für welchen Anteil der Zeit. Limiter und CLIP sollten bei 0 bleiben. Gezählt
      wird über zwei Zeiträume: einen gleitenden (standardmäßig die letzte Minute), dessen Länge oben auf der
      Seite oder in den Einstellungen gewählt wird, und seit dem letzten Zurücksetzen; der Umschalter oben wählt den angezeigten. Der Server zählt: Nichts geht
      verloren, während ein Telefon schläft, und alle sehen dieselben Zahlen. Einen Kanal antippen zeigt
      beide Zeiträume im Detail und setzt ihn auf Wunsch zurück; <em>↺ Alle</em> setzt jeden Kanal zurück, für alle. Die Seite zeigt, wer es war. Der gleitende Zeitraum bleibt davon
      unberührt. Die Zahlen gehen verloren, wenn der Server beendet wird.
    </dd>
    <dt>⋯ Mehr › Limiter-Rechner</dt>
    <dd>
      Berechnet Kompressor- und Limiter-Schwellen, die Ihre Lautsprecher schützen, aus der
      Verstärkung der Endstufe, Leistung und Impedanz des Lautsprechers und der Gehäuseart, und
      überträgt sie auf die gewählten Ausgänge (siehe <em>Limiter</em> unten). Die Schwelle wird
      auf den 0,5-dB-Schritt des DSP abgerundet oder, wenn gewählt, aufgerundet (bis zu 0,5 dB
      über dem berechneten Wert). Er schlägt auch eine Attack für den Kompressor jedes Weges vor
      (Sub, Kick, Mitten, Höhen), die Sie ändern können.
    </dd>
  </dl>
</section>

<section id="help-channels">
  <h2>Angezeigte Kanäle wählen</h2>
  <p>
    In Live, Parameter und Gesamtansicht zeigt eine kleine Taste oben rechts, wie viele Kanäle
    angezeigt werden (z. B. 12/12). Antippen, um sie zu wählen, neben das Feld tippen, um es zu
    schließen:
    <strong>Alle</strong>, <strong>In</strong> (nur Eingänge), <strong>Out</strong> (nur
    Ausgänge), dann eine Taste pro Kanal (A–D für die Eingänge, 1–8 für die Ausgänge, mit ihren
    Namen). Eine leuchtende Taste bedeutet, dass der Kanal angezeigt wird; einen Kanal antippen
    blendet ihn ein oder aus.
  </p>
  <ul>
    <li>
      In der Gesamtansicht wählt dasselbe Feld auch die Einstellungen, die in den Spalten
      angezeigt werden.
    </li>
    <li>
      In Live und in den Streifen-Ansichten von Parameter stellt <strong>Breite</strong> die
      Breite der Kanäle ein (in Prozent ihrer üblichen Breite), um mehr davon
      gleichzeitig zu sehen; <strong>An Bildschirm anpassen</strong> teilt die Bildschirmbreite auf die
      angezeigten Kanäle auf (und folgt einer Drehung oder einer anderen Auswahl), ↺ stellt
      die Standardbreite wieder her. Wird auf diesem Gerät gespeichert.
    </li>
    <li>
      In Live blenden <strong>Pegelverlauf</strong> und <strong>Frequenzgang</strong> die beiden
      kleinen Kurven unter den Kanalnamen ein oder aus. Wird auf diesem Gerät gespeichert.
    </li>
    <li>
      Live und Parameter teilen eine Auswahl (und eine Breite), die Gesamtansicht hat seine eigene; auf
      diesem Gerät gespeichert.
    </li>
    <li>
      Jeder Kanal hat seine eigene Farbe, überall dieselbe. Verlinkte Kanäle teilen die Farbe
      ihrer Gruppe.
    </li>
    <li>
      Mit <em>Verlinkte Kanäle zusammenfassen</em> (Einstellungen) erscheint eine Gruppe verlinkter Kanäle als
      ein Kanal, z. B. „Out 1+5“.
    </li>
    <li>Das Band mit <em>IN | OUT</em> trennt die Eingänge von den Ausgängen.</li>
  </ul>
</section>

<section id="help-controls">
  <h2>Fader, Felder und Tasten</h2>
  <dl>
    <dt>Fader</dt>
    <dd>
      Ein Fader bewegt sich nur, wenn das Ziehen <strong>auf seinem Knopf beginnt</strong>;
      Scrollen verstellt ihn also nie versehentlich. − und + gehen einen Schritt; gedrückt
      halten wiederholt. Den Wert über einem Fader antippen, um eine Zahl einzugeben. Die
      Striche neben Fadern und Schiebern zeigen die Skala; bei wenig Platz sind es weniger
      Striche und Zahlen.
    </dd>
    <dt>Zahlenfelder</dt>
    <dd>
      − / + ändern den Wert um einen Schritt des DSP (gedrückt halten wiederholt); der Schieber
      darunter verstellt ihn schnell; die Zahl antippen, um sie einzugeben. Werte werden immer
      auf das gerundet, was der DSP speichern kann.
    </dd>
    <dt>Ein / Aus Tasten</dt>
    <dd>Leuchtend (grün) heißt an. MUTE und Bypass leuchten rot, wenn sie aktiv sind.</dd>
    <dt>Abschnitte</dt>
    <dd>Den Titel eines Abschnitts (mit dem Pfeil ›) antippen, um ihn ein- oder auszuklappen.</dd>
    <dt>EQ-Grafik</dt>
    <dd>
      Jedes EQ-Band hat einen nummerierten Punkt im Frequenzgang: seitlich ziehen für die
      Frequenz, nach oben / unten für die Verstärkung; mit einer Maus das Mausrad darüber drehen,
      um den Q-Wert zu ändern. Graue Punkte sind Bänder ohne Wirkung (aus oder bei 0 dB).
      Die Kurve wird aus den Einstellungen berechnet, ohne Kanal-Gain, Dynamik und Delay; die
      genaue Kurve des DSP kann leicht abweichen.
    </dd>
    <dt>Kennzeichen</dt>
    <dd>
      Eine als „ungeprüft“ markierte Einstellung wurde noch nicht an einem echten DSP 408
      getestet; an einem echten DSP lässt sie sich nur ändern, wenn der Server mit
      <code>--experimental</code> gestartet wurde.
    </dd>
  </dl>
</section>

<section id="help-together">
  <h2>Zu mehreren gleichzeitig</h2>
  <p>
    Jeder kann alles ändern; die letzte Änderung gilt, und alle sehen sie sofort.
  </p>
  <dl>
    <dt>🔒 Bildschirm sperren</dt>
    <dd>
      Schaltet <strong>dieses</strong> Gerät auf „nur lesen“, für ein unbeaufsichtigtes Handy
      oder einen Computer: Alles bleibt sichtbar (auch die Anzeigen) und die Ansicht bleibt, wo
      sie ist, aber nichts kann geändert oder gewechselt werden. <em>Bildschirm entsperren</em> fragt
      nach dem Zugangscode. Die Sperre bleibt auch nach einem Neuladen bestehen.
    </dd>
    <dt>👁 Nur-Lese-Zugang</dt>
    <dd>
      Die Anmeldung mit dem Ansichtscode öffnet einen Nur-Lese-Zugang: alles wird angezeigt (Pegel, Einstellungen,
      Presets), nichts lässt sich ändern, und der Server lehnt es ab, was auch immer der
      Bildschirm zeigt. Für einen Gast oder ein am FOH liegendes Telefon. Die Seitenleiste
      zeigt <em>Nur-Lese-Zugang</em>, und die Client-Liste
      kennzeichnet diese Clients. Um etwas zu ändern, abmelden und mit dem Zugangscode
      anmelden. Der Ansichtscode steht unter Einstellungen › Verbundene Clients (für Sitzungen mit
      dem Zugangscode); legt ihn der Server nicht fest (<code>--view-pin</code>), ist er bei
      jedem Start ein neuer Zufallscode, und <code>--view-pin off</code> schaltet den
      Nur-Lese-Zugang ab.
    </dd>
  </dl>
</section>

<section id="help-presets">
  <h2>Presets</h2>
  <p>
    Ein Preset ist ein komplettes Setup (alle Einstellungen aller Kanäle), gespeichert im DSP
    selbst. Der DSP speichert 20 davon (U01–U20) plus die Werkseinstellung (F00).
  </p>
  <dl>
    <dt>Laden</dt>
    <dd>
      Lädt ein Preset: <strong>alle aktuellen Einstellungen werden ersetzt</strong>. Hat das
      aktuelle Setup ungespeicherte Änderungen, gehen sie verloren (die App fragt vorher). Das
      dauert einige Sekunden.
    </dd>
    <dt>Speichern</dt>
    <dd>
      Speichert das aktuelle Setup in einen Preset-Platz, mit einem Namen (höchstens 14 einfache
      Zeichen). Der bisherige Inhalt dieses Platzes wird überschrieben. F00 kann nicht
      überschrieben werden.
    </dd>
    <dt>Ungespeicherte Änderungen</dt>
    <dd>
      Angezeigt durch einen orangefarbenen Punkt in der Seitenleiste und „● ungespeicherte Änderungen“
      auf dieser Seite, mit einer Taste <em>In Uxx speichern</em>, um sie ins aktuelle Preset zu
      speichern. Die Liste darunter zeigt, was sich geändert hat, eine Zeile pro Einstellung
      (gespeicherter Wert → aktueller Wert), mit <em>Rückgängig</em>, um eine Einstellung
      zurückzusetzen, oder <em>Alle rückgängig</em>; beim Abrufen eines Presets wird aufgelistet, was
      verloren geht. Der Server kennt das gespeicherte Preset, sobald er es abgerufen oder
      gespeichert gesehen hat: vorher lassen sich die Änderungen nicht auflisten.
    </dd>
    <dt>.prs exportieren / importieren</dt>
    <dd>
      Preset-Dateien des offiziellen t.racks-Editors. <em>Aktuelles Setup exportieren</em> speichert das
      aktuelle Setup in eine Datei. <em>.prs importieren…</em> lädt eine Datei in den DSP (<strong>alle
      aktuellen Einstellungen werden ersetzt</strong>; die Ausgänge sind während des Ladens stumm)
      und kann sie gleichzeitig in einen Preset-Platz speichern. Matrix-Pegel und der PEQ-Bypass
      sind in diesen Dateien nicht enthalten. Geht der DSP während des Ladens verloren, bleiben die
      Ausgänge stumm: ein Banner bietet dann an, die vorherigen Einstellungen wiederherzustellen
      (bis zum Neustart des Servers).
    </dd>
    <dt>Alle Presets sichern / Sicherung wiederherstellen</dt>
    <dd>
      <em>Alle Presets sichern</em> speichert alle Presets des DSP (U01–U20) in einer Datei, ohne sie
      abzurufen: der Ton ändert sich nicht. Nie benutzte Plätze fehlen darin, noch nicht gespeicherte
      Änderungen ebenfalls: vorher speichern. <em>Sicherung wiederherstellen…</em> zeigt die Presets
      einer solchen Datei; die markierten überschreiben die des DSP, jedes auf seinem Platz. Das
      aktuelle Setup ändert sich nicht: ein wiederhergestelltes Preset abrufen, um es zu hören. Die
      Datei ist ein ZIP aus <em>.prs</em>-Dateien, jedes Preset lässt sich also auch im offiziellen
      Editor öffnen. Wie in jeder <em>.prs</em>-Datei fehlt der PEQ-Bypass; die Matrix-Pegel sind
      enthalten. An einem echten DSP brauchen beide vorerst die Serveroption
      <code>--experimental</code>.
    </dd>
  </dl>
</section>

<section id="help-settings">
  <h2>Einstellungen</h2>
  <dl>
    <dt>Pegelanzeigen · Aktualisierungsrate</dt>
    <dd>
      Wie oft die Pegelanzeigen aktualisiert werden (1 bis 10 Mal pro Sekunde). Gilt für alle
      verbundenen Geräte.
    </dd>
    <dt>Pegelanzeigen · Gleitender Zeitraum</dt>
    <dd>
      Wie weit die gleitenden Zähler des Tabs <em>Spitzen</em> zurückreichen, von 10 Sekunden bis 1 Stunde (standardmäßig 1 Minute). Die letzte Stunde bleibt immer gespeichert: Ein längerer Zeitraum zeigt sofort, was vorher war. Gilt für alle verbundenen Geräte.
    </dd>
    <dt>Pegelanzeigen · Skala unten / oben</dt>
    <dd>
      Der Bereich aller Pegelanzeigen, standardmäßig −40 bis +20 dBu (+20 dBu ist das Maximum des
      DSP). Pegel, CLIP und Farben ändern sich nicht. Nur dieses Gerät.
    </dd>
    <dt>Pegelanzeigen · Segmente</dt>
    <dd>
      Zeigt die Pegelanzeigen als durchgehenden Balken (Standard) oder in Segmenten von 1, 2, 5
      oder 10 dB wie eine LED-Anzeige: Ein Segment leuchtet, sobald der Pegel es erreicht, in der
      Farbe seiner Oberkante. Nur dieses Gerät.
    </dd>
    <dt>Anzeige · Sprache</dt>
    <dd>
      Die Sprache der App (auch auf dem Anmeldebildschirm und oben in dieser Hilfe). Sie folgt
      der des Browsers, bis eine gewählt wird. Einheiten und DSP-Begriffe (PEQ, HPF, dBu…)
      bleiben unverändert. Nur dieses Gerät.
    </dd>
    <dt>Anzeige · Verlinkte Kanäle zusammenfassen</dt>
    <dd>
      Zeigt jede Gruppe verlinkter Kanäle als einen Kanal in allen Ansichten (außer Link und
      Routing). Eine Änderung gilt für die ganze Gruppe; Namen und Routing bleiben pro
      Kanal. Nur dieses Gerät.
    </dd>
    <dt>Anzeige · Signalanzeige (SIG)</dt>
    <dd>
      Der Pegel, ab dem SIG leuchtet (Standard −60 dBu). Ein nicht angeschlossener Eingang zeigt
      etwa −86 dBu. Nur dieses Gerät.
    </dd>
    <dt>Verbundene Clients</dt>
    <dd>Alle, die die App gerade benutzen.</dd>
    <dt>Gerät</dt>
    <dd>
      Status, Modell und Firmware des DSP und die Version der App. <em>Vom Gerät neu lesen</em>
      liest alle Einstellungen neu aus dem DSP: nötig, wenn eine am Gerät selbst geändert wurde, was
      die App nicht sieht (ein dort geladenes Preset bemerkt sie von selbst). <em>Vom DSP trennen und beenden</em> beendet
      den Server sauber: Er gibt den DSP frei (der nur ein Programm gleichzeitig annimmt, z. B.
      für den t.racks-Editor) und beendet dann die App für alle. Der DSP behält seine
      Einstellungen.
    </dd>
    <dt>Dieser Browser</dt>
    <dd><em>Abmelden</em> meldet nur dieses Gerät ab; der Server läuft weiter.</dd>
  </dl>
</section>

<section id="help-audio">
  <h2>Die Audio-Einstellungen erklärt</h2>
  <p>
    Jeder <strong>Eingang</strong> (A–D) ist ein ankommendes Signal; jeder
    <strong>Ausgang</strong> (1–8) speist eine Endstufe. Der DSP bearbeitet die Eingänge,
    verteilt sie auf die Ausgänge (Routing) und bearbeitet dann jeden Ausgang noch einmal.
  </p>
  <dl>
    <dt>Pegel und Anzeigen (dBu)</dt>
    <dd>
      Pegel werden in dBu angegeben. Die Anzeigen reichen bis +20 dBu, dem Maximum des DSP:
      <strong>CLIP</strong> leuchtet, wenn ein Signal es erreicht und verzerrt. Farben: grün
      bis 0 dBu, gelb bis +6, orange bis +12, rot darüber. Der Pegel wird orange, wenn ein
      Kompressor arbeitet, dunkelorange, wenn ein Limiter arbeitet, rot bei Clipping.
      <strong>SIG</strong> leuchtet, solange ein Kanal Signal führt (über −60 dBu, einstellbar
      unter Einstellungen).
    </dd>
    <dt>Gain</dt>
    <dd>Die Lautstärke des Kanals in dB (−60 bis +12). 0 dB lässt den Pegel unverändert.</dd>
    <dt>Mute</dt>
    <dd>Schaltet den Kanal stumm (seine Einstellungen bleiben erhalten).</dd>
    <dt>Phase (Ø)</dt>
    <dd>
      Kehrt die Polarität des Signals um. Nützlich, wenn sich zwei Lautsprecher (z. B. Subwoofer
      und Topteil) im Bereich der Trennfrequenz auslöschen: ausprobieren und das behalten, was
      voller klingt.
    </dd>
    <dt>Delay (Verzögerung)</dt>
    <dd>
      Verzögert das Signal, einstellbar in Millisekunden oder in Metern (die Strecke, die der
      Schall in dieser Zeit zurücklegt). Dient dazu, unterschiedlich weit vom Publikum entfernte
      Lautsprecher so abzustimmen, dass ihr Schall gleichzeitig ankommt. Die − / +
      neben <em>Auto</em> zoomen den Regler: Sie legen fest, wo er endet, von 2 ms (feine
      Einstellung) bis zum Maximum des DSP; <em>Auto</em> folgt den eingestellten Delays (mindestens 10 ms). Ein
      Delay jenseits des Reglerendes (») wird mit seinen eigenen − / + oder durch Eintippen
      geändert.
    </dd>
    <dt>Filter (Hochpass / Tiefpass)</dt>
    <dd>
      Ein <strong>Hochpass</strong> (high-pass) entfernt alles unterhalb seiner Frequenz (z. B.
      Bässe, die zu einem kleinen Topteil gehen); ein <strong>Tiefpass</strong> (low-pass)
      entfernt alles darüber (z. B. Höhen, die zu einem Subwoofer gehen). Zusammen verteilen sie
      den Klang auf die Lautsprecher (Frequenzweiche). Die Flankensteilheit (slope) sagt, wie
      steil abgeschnitten wird (6 bis 48 dB pro Oktave), und die Charakteristik: BW
      (Butterworth), BL (Bessel) oder LR (Linkwitz-Riley, die übliche Wahl, um zwei
      Lautsprecher zu verbinden). <em>Aus</em> schaltet den Filter ab;
      seine Flankensteilheit bleibt für das Wiedereinschalten erhalten.
    </dd>
    <dt>EQ (parametrischer Equalizer)</dt>
    <dd>
      Bis zu 8 Bänder auf den Eingängen, 9 auf den Ausgängen, die jeweils einen
      Frequenzbereich anheben oder absenken. Ein Band hat einen <strong>Typ</strong> (Peak:
      eine Glocke um seine Frequenz; Low / High Shelf: alles darunter / darüber; LP / HP:
      Tiefpass / Hochpass; Allpass: ändert nur die Phase), eine <strong>Frequenz</strong>,
      eine <strong>Verstärkung</strong> (+ hebt an, − senkt ab) und einen <strong>Q</strong>
      (die Breite: hoher Q ist schmal, niedriger Q ist breit). Jedes Band kann abgeschaltet
      werden, und <em>Bypass</em> schaltet den ganzen EQ ab.
    </dd>
    <dt>GEQ (grafischer Equalizer)</dt>
    <dd>Auf den Eingängen: 31 feste Bänder, eines pro Terz, jedes mit eigener Verstärkung.</dd>
    <dt>Kompressor</dt>
    <dd>
      Auf den Ausgängen. Oberhalb seiner <strong>Schwelle</strong> (threshold) senkt er den
      Pegel um sein <strong>Verhältnis</strong> (ratio) ab (z. B. 1:4: 4 dB mehr am Eingang
      ergeben 1 dB mehr am Ausgang; <em>Limit</em> ist das stärkste). <strong>Attack</strong>
      ist, wie schnell er reagiert, <strong>Release</strong>, wie schnell er wieder loslässt,
      <strong>Knee</strong>, wie sanft er einsetzt. CMP leuchtet, solange er arbeitet.
      Die Grafik zeigt den Ausgangspegel zu jedem Eingangspegel (theoretische Kurve; das Knee des
      DSP kann leicht abweichen), mit dem Limiter gestrichelt.
      Auf der Kanalseite eines großen Bildschirms zeigt eine Grafik beide, vergrößert um die
      Schwellen: <em>C</em> markiert die des Kompressors, <em>L</em> die des Limiters. Im helleren Teil
      bleibt der Pegel unverändert und die Skala ist enger. Der weiße Punkt ist das Signal, mit einem
      Hof, solange Kompressor oder Limiter arbeiten. Der DSP misst den Pegel nur danach: Der Pegel davor
      wird aus der Kurve berechnet. Wo die Kurve flach ist, lässt er sich nicht bestimmen: Der Punkt
      bleibt am Knick stehen. Während der Attack-Zeit kann
      der Pegel über der Kurve liegen: Der Punkt verlässt sie dann entlang der gestrichelten Linie (Pegel
      unverändert) und kehrt zurück, sobald der Pegel abgesenkt wird.
    </dd>
    <dt>Limiter</dt>
    <dd>
      Auf den Ausgängen: eine Obergrenze, die der Ausgangspegel nicht überschreitet, zum Schutz
      von Endstufen und Lautsprechern. LIM leuchtet, solange er arbeitet; bleibt es an, wird
      die Anlage zu stark gefahren. Der Tab <em>Limiter-Rechner</em> berechnet eine sichere
      Schwelle für Ihre Lautsprecher.
    </dd>
    <dt>Noise Gate</dt>
    <dd>
      Auf den Eingängen: schließt (stummt) den Kanal, solange sein Pegel unter der Schwelle
      liegt, z. B. um das Grundrauschen eines Mikrofons zwischen zwei Sätzen zu entfernen.
      Attack, Hold und Release bestimmen, wie schnell es öffnet, wie lange es mindestens offen
      bleibt und wie schnell es schließt. Die Grafik zeigt den Ausgangspegel zu jedem
      Eingangspegel: unter der Schwelle nichts, darüber unverändert (theoretische Kurve).
    </dd>
    <dt>Routing</dt>
    <dd>
      Welche Eingänge jeden Ausgang speisen. Einen Eingang (links) auf einen Ausgang (rechts)
      ziehen oder umgekehrt, um sie zu verbinden; erst den einen, dann den anderen antippen geht
      auch. Zum Trennen das Kabel antippen, dann ✕; mit der Maus genügt ein Rechts- oder
      Mittelklick auf das Kabel. Die kleinen Kästchen in einem Ausgang sind die Eingänge, die er
      erhält. Die Matrix über den Kabeln stellt dasselbe Routing ein, mit Eingängen in Zeilen und
      Ausgängen in Spalten: Ein Feld antippen verbindet, erneutes Antippen trennt. Eine Änderung
      in der einen Ansicht erscheint auch in der anderen. Der Schalter oben zeigt die Kabel,
      beide oder die Matrix (in diesem Browser gemerkt).
    </dd>
    <dt>Link (Verlinkung)</dt>
    <dd>
      Verlinkte Kanäle bewegen sich gemeinsam: Eine Änderung an einem gilt für alle (Gain, Mute,
      EQ, Filter, Dynamik, Delay…), außer Namen und Routing. Beim Verlinken ist der erste Kanal
      (die kleinste Nummer) der Master: Seine Einstellungen werden auf die anderen kopiert. Für
      Stereopaare (z. B. linker und rechter Subwoofer). Unter den Kanälen lässt sich mit
      <em>Kanalnamen</em> jeder Kanal gleich umbenennen.
    </dd>
  </dl>
</section>

<section id="help-safety">
  <h2>Gute Gewohnheiten</h2>
  <ul>
    <li>
      Speichern Sie Ihr Setup in einem Preset, sobald es gut klingt; halten Sie ein freies
      Preset für Experimente bereit.
    </li>
    <li>Senken Sie die Lautstärke vor größeren Änderungen an Filtern, EQ oder Routing.</li>
    <li>
      Achten Sie auf den Tab DJ-Licht oder die LIM-Anzeigen: Ein Limiter, der dauerhaft
      leuchtet, heißt leiser machen.
    </li>
    <li>Sperren Sie den Bildschirm eines unbeaufsichtigten Geräts.</li>
  </ul>
</section>
