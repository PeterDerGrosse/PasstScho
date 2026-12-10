# Häufige Probleme

Die meisten Probleme sagt PasstScho selbst an, in der Statuszeile, als gelber Hinweis oder rot in der Draufsicht. Hier stehen die häufigsten Fälle mit Ursache und Abhilfe.

## Erkennung findet das Werkzeug nicht {#problem_erkennung}

Meldung: „Kein Werkzeug erkannt …“, oder ein Teil fehlt, etwa die Spitze einer Zange. Die Mindestfläche, ab der etwas als Werkzeug zählt, ist fest eingestellt; ändern lassen sich die Regler unten.

Mögliche Ursachen und was hilft:

- Das Werkzeug ist hell, glänzend oder hat die Farbe des Papiers. Erhöhe die „Empfindlichkeit“. Für Chrom öffne „Erweiterte Einstellungen“ und nimm die „Pipette“: einmal über die glänzende Stelle streichen.
- Die Kante hat Lücken, etwa an dünnen Stellen. „Lücken schließen“ unter „Erweiterte Einstellungen“ überbrückt sie.
- Ein Teil liegt außerhalb des Blatts. Erkannt wird nur auf der weißen Fläche, das Werkzeug muss ganz auf dem Blatt liegen.
- Hilft nichts davon, mal das fehlende Stück mit dem „Pinsel“ (<kbd>B</kbd>) nach.

Gilt das Problem nur für ein Werkzeug von mehreren, klick es zuerst an. Dann gelten die Regler nur für dieses.

## Schatten oder Papier gehören zur Kontur {#problem_schatten}

Die Kontur ist auf einer Seite zu groß, oft dort, wo ein Schatten liegt.

- Senke die „Empfindlichkeit“ etwas.
- Bleibt der Schatten, hilft nur ein neues Foto.
- Beim nächsten Foto anders beleuchten, siehe [Kein Schatten](03_fotografieren.md#foto_schatten).

Ein grauer Rand am Blatt oder eine Falte im Papier kann ebenso stören. Ein glattes Blatt und gleichmäßiges Licht beheben das am sichersten.

## Zwei Werkzeuge sind verschmolzen {#problem_verschmolzen}

Liegen zwei Werkzeuge näher als der Wert von „Umriss vereinfachen“, bekommen sie einen gemeinsamen Umriss. Wähl eines davon und stell für dieses „Umriss vereinfachen“ kleiner; ein Werkzeug mit eigenem Wert verschmilzt nicht mit Nachbarn. Oder leg die Werkzeuge beim nächsten Foto weiter auseinander.

## Maßstab falsch, Maße stimmen nicht {#problem_massstab}

Meldung: „Kalibrierquadrat misst … mm statt 50,00 mm“, oder die Tasche passt beim Probedruck nicht.

- Beim Bezug „DIN-A4-Blatt (weiß)“ müssen alle vier Blattecken im Bild sein. Fehlt eine, nimmt das Programm falsche Punkte. Beim Beispiel mit der Abisolierzange passiert genau das: Das Blatt ist angeschnitten, das Quadrat misst fast 60 mm. Abhilfe: Bezug „Kalibrierquadrat, ohne Entzerrung“.
- „Kein A4-Blatt gefunden“: Das Programm rechnet dann über das Kalibrierquadrat. Liegt keines im Bild, geht es nicht.
- Prüfe „Quadrat Sollmaß“. Ist dein Quadrat nicht genau 50 mm, miss es mit dem Messschieber nach und trag den Wert ein.
- Hat die Erkennung eine andere dunkle Fläche als Quadrat genommen, klick auf „Neu wählen“ und dann auf das richtige Quadrat.
- Beim eigenen Maßstab: Strecke länger ziehen und die Endpunkte mit der Lupe genau setzen. Der angezeigte Wert der Unsicherheit sagt, wie genau es höchstens geht.
- Schräg aufgenommene Fotos verzerren bei Kalibrierquadrat und eigenem Maßstab. Dort hilft nur ein neues Foto senkrecht von oben.

Zur Kontrolle: „Messen“ (<kbd>M</kbd>) und eine bekannte Strecke im Bild nachmessen, etwa die Kante des Quadrats.

## Tasche zu eng oder zu weit {#problem_tasche}

Ist der Maßstab richtig, liegt es am Offset. Standard ist 0,5 mm je Seite. Klemmt das Werkzeug, erhöhe den „Offset“ im Einsatz unter „Taschen“, für ein einzelnes Werkzeug im Reiter „Auswahl“. Wackelt es, verringere ihn.

Vor dem Druck lohnt das [PDF 1:1](15_export_drucken.md#export_pdf): ausdrucken, Lineale nachmessen, Werkzeug auflegen.

## Rote Taschen im Einsatz {#problem_rot}

Rot heißt: Eine Tasche unterschreitet den Mindeststeg, überlappt eine andere oder ragt aus dem Bin. Das Schild am Werkzeug und die Statuszeile nennen den Fall, etwa „Steg zu „Zange“ nur 1,2 mm (mindestens 2,0 mm)“.

Abhilfe: Werkzeug verschieben, „Anordnen“ probieren, „Größe automatisch“ einschalten oder den Bin größer machen. Gelb gestrichelt sind Formen, die auf die Oberkante oder eine Höchsttiefe begrenzt wurden.

## Taschentiefe stimmt nicht {#problem_tiefe}

Meldung: „Höhe fehlt: Taschentiefe … mm angenommen“. Das Werkzeug hat in der Bibliothek keine Höhe. Trag sie in Bibliotheken › Werkzeuge ein, gemessen an der dicksten Stelle. Der Einsatz fragt beim nächsten Ablegen auch selbst.

Meldung: „Tasche … ist … mm tief, die Höhe … lässt … mm“. Die feste Höhe des Bins reicht nicht. Stell „Höhe“ auf „automatisch“ oder höher.

## Der Slicer zeigt die Farbe nicht {#problem_farbe}

- Nur die 3MF hat zwei Teile. STL und STEP sind immer einfarbig.
- Ist der Standarddrucker einfarbig, druckt PasstScho ohne Farbschicht und mit vertiefter Schrift. Prüf in den [Optionen](16_optionen.md#optionen_drucker), ob beim Drucker „zweifarbig“ angehakt ist.
- Bambu Studio: Das Objekt hat die Teile „Grundkörper“ und „Farbe“. Prüf in der Objektliste, ob „Farbe“ auf Filament 2 steht. Die Meldung, die Datei stamme nicht von Bambu Lab, ist harmlos.
- PrusaSlicer mit zwei Extrudern verwirft die Zuordnung je Teil. Weise das Teil „Farbe“ von Hand dem zweiten Extruder zu.
- Erhabene Schrift auf einem einfarbigen Drucker: In PrusaSlicer hält der Drucker am Farbwechsel M600. Bambu Studio liest den Wechsel nicht; setze ihn auf der Höhe, die der Hinweis beim Drucken nennt.

## Die Einlagen fehlen im Slicer {#problem_einlagen}

Einlagen und Labels stehen in einer zweiten Datei `<name>_einlagen.<format>` neben dem Bin. „Im Slicer öffnen“ startet den Slicer deshalb zweimal, erst mit dem Bin, dann mit den Einlagen. Fehlen die Einlagen danach, öffne die Datei `<name>_einlagen.3mf` von Hand im Slicer.

Fehlt die zweite Datei ganz, steht in der Statuszeile „Einlagen und Labels nicht geschrieben: …“ mit dem Grund. Der Bin ist trotzdem geschrieben.

Weitere Fälle:

- Eine Einlage klemmt: „Spiel“ erhöhen. Als Erfahrungswert helfen oft 0,15 oder 0,2 mm.
- Ein farbiger Bereich bleibt in der Grundfarbe: Dort passt nach dem Spiel kein Kreis von 2 mm hinein, oder er liegt außerhalb der Öffnung der Stapellippe.
- Ein Zapfen ist rot gestrichelt: Er entfällt, ein Klick darauf nennt den Grund, etwa ein Magnetloch darunter. Siehe [Zapfen](12_einsatz.md#zapfen).

## STEP fehlt oder ist gesperrt {#problem_step}

Das exakte Modell für STEP rechnet im Hintergrund. Ist es beim Export noch nicht fertig, wartet ein Fenster mit Fortschritt; „STEP überspringen“ schreibt den Rest ohne STEP. Steht rechts in der Statuszeile „STEP gesperrt …“, weicht das exakte Modell zu stark vom Netz ab oder ließ sich nicht bauen. STL und 3MF sind davon nicht betroffen.

## Der Slicer startet nicht {#problem_slicer}

Meldung: „… für „…“ nicht gefunden“. Trag unter Optionen › Drucker beim Drucker die „Programmdatei“ des Slicers ein, oder klick auf „Automatisch“, damit PasstScho erneut sucht.

## Der Einsatz passt nicht aufs Druckbett {#problem_bett}

Die Warnung vor dem Export nennt eine Rasterlinie ohne Tasche, an der sich der Einsatz im Slicer teilen lässt. Prüf auch, ob der richtige Standarddrucker gewählt ist; der H2D mit zwei Düsen hat ein kleineres Bett als mit einer.

## Kacheln der Grundplatte sind zu viele oder zu klein {#problem_kacheln}

Die Kacheln richten sich nach dem Druckbett des Standarddruckers. Mit einem größeren Drucker als Standard werden es weniger. Der Druckauftrag fragt bei mehreren Druckern, für welchen er schneiden soll.

## Die Bibliothek ist leer oder nicht erreichbar {#problem_bibliothek}

„Die Bibliothek ist nicht erreichbar“ heißt, der Hauptordner fehlt, etwa weil ein Netzlaufwerk nicht verbunden ist. Die Ansicht liest ihn neu, sobald er wieder da ist. Den Hauptordner prüfst du in den [Optionen](16_optionen.md#optionen_ablage). Eine ältere Sicherung spielst du dort unter „Sicherung“ mit „Wiederherstellen …“ ein.

## Etwas ging schief {#problem_rueckgaengig}

<kbd>Strg</kbd>+<kbd>Z</kbd> nimmt fast alles zurück, auch Löschen in den Bibliotheken, solange das Programm läuft. In der Erfassung holt es nach „Alles zurücksetzen“ den alten Stand wieder.
