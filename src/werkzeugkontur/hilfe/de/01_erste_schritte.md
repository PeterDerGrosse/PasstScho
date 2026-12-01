# Erste Schritte

Dieses Kapitel geht einmal durch die ganze Kette: vom Handyfoto bis zum gedruckten Einsatz in der Schublade. Als Beispiel dient die Abisolierzange aus dem Ordner `Beispielbild` (`Abisolierzange.JPG`). Klickst du die Schritte mit diesem Bild nach, siehst du dieselben Ergebnisse wie auf den Bildern hier.

PasstScho hat vier Bereiche. Sie stehen oben in der Kopfleiste als Reiter:

| Reiter | Taste | Wofür |
|---|---|---|
| „Erfassung“ | <kbd>Strg</kbd>+<kbd>1</kbd> | Aus dem Foto wird ein Umriss. |
| „Bibliotheken“ | <kbd>Strg</kbd>+<kbd>2</kbd> | Hier liegen Werkzeuge, Einsätze und Schubladen. |
| „Einsatz“ | <kbd>Strg</kbd>+<kbd>3</kbd> | Taschen werden in einem Einsatz angeordnet. |
| „Schublade“ | <kbd>Strg</kbd>+<kbd>4</kbd> | Einsätze werden auf dem Raster verteilt. |

Jede Seite ist gleich aufgebaut: oben die Aktionsleiste, links die Liste oder Zeichenfläche, rechts der Inspektor mit den Einstellungen, unten die Statuszeile. Die Statuszeile sagt fast immer, was als Nächstes zu tun ist.

## 1. Fotografieren {#start_foto}

Leg das Werkzeug flach auf ein weißes Blatt Papier, daneben ein Kalibrierquadrat (50 mm, dunkel) oder achte darauf, dass das ganze DIN-A4-Blatt im Bild ist. Fotografiere senkrecht von oben, aus etwas Abstand und mit Zoom. Worauf es dabei ankommt, steht in [Fotografieren](03_fotografieren.md).

Beim Beispielbild liegt die Zange auf einem Blatt, rechts oben das Kalibrierquadrat. Das Blatt ist nicht ganz im Bild, links fehlt ein Streifen. Das ist ein typischer Fall für den Bezug „Kalibrierquadrat“.

## 2. Foto öffnen {#start_oeffnen}

Wechsle in die „Erfassung“ und klick auf „Bild öffnen“ (<kbd>Strg</kbd>+<kbd>O</kbd>) oder zieh das Foto aus dem Explorer auf die Fläche.

![Leere Erfassung mit der Fläche „Foto eines Werkzeugs öffnen“](bild:erfassung_start)

Nach dem Öffnen stellt PasstScho die Empfindlichkeit für dieses Bild selbst ein, das dauert gut eine Sekunde. Danach sind die erkannten Werkzeuge orange hinterlegt.

## 3. Bezug wählen {#start_bezug}

Rechts im Inspektor führen drei Schritte durch die Erfassung: „Maßstab“, „Erkennung“ und „Kontur“. Offen ist immer nur einer, ein Klick auf den Kopf eines anderen öffnet diesen.

Im Schritt „Maßstab“ wählst du unter „Bezug“, woher der Maßstab kommt. Für die Zange nimmst du „Kalibrierquadrat, ohne Entzerrung“. Das Sollmaß des Quadrats steht unter „Quadrat Sollmaß“.

Mit „DIN-A4-Blatt (weiß)“ klappt es beim Beispielbild nicht: Links fehlt ein Streifen vom Blatt, PasstScho nimmt dann falsche Blattecken und warnt, dass das Kalibrierquadrat fast 60 mm statt 50 mm misst.

![Schritt „Maßstab“ mit dem Bezug Kalibrierquadrat](bild:erfassung_bezug)

Mehr dazu: [Bezug und Maßstab](10_erfassung.md#erfassung_massstab).

## 4. Erkennung prüfen {#start_erkennung}

Im Schritt „Erkennung“ steht, wie viele Objekte gefunden wurden. Bei der Zange ist es eines. Die Liste „WERKZEUGE IM BILD“ darunter zeigt es als Karte mit Haken, Maßen und Gridfinity-Größe, bei der Zange etwa 195 × 105 mm, das sind 5 × 3 Einheiten.

![Erkannte Abisolierzange mit Karte in der Werkzeugliste](bild:erfassung_erkannt)

Fehlt ein Stück, etwa ein dunkler Griff am Rand, hilft meist die „Empfindlichkeit“. Was sonst noch geht, steht in [Erkennung](10_erfassung.md#erfassung_erkennung) und unter [Häufige Probleme](22_probleme.md#problem_erkennung).

## 5. Kontur einstellen {#start_kontur}

Im Schritt „Kontur“ legst du fest, wie glatt der Umriss wird. „Umriss vereinfachen“ (Standard 5 mm) schließt schmale Spalte, zum Beispiel zwischen den Griffen der Zange. Für eine Tasche im Einsatz ist das richtig so: Die Zange muss hineinpassen, ein Abbild jeder Kerbe braucht es nicht.

![Fertige Kontur der Zange](bild:erfassung_kontur)

Den „Offset“ brauchst du hier nicht. Er gilt für den Export als DXF oder SVG; in die Bibliothek geht die Kontur ohne ihn. Das Spiel der Tasche stellst du später im Einsatz ein.

## 6. In die Bibliothek übernehmen {#start_bibliothek}

Klick unten auf „1 Werkzeug in Bibliothek übernehmen“. Im Dialog „In Bibliothek übernehmen“ gibst du der Zange einen Namen, etwa „Abisolierzange“, und wählst eine Kategorie. Trag auch die „Höhe“ ein, also wie dick die Zange an der dicksten Stelle ist. Daraus rechnet der Einsatz die Taschentiefe. Lässt du das Feld leer, fragt das Programm beim ersten Einsatz danach.

![Dialog „In Bibliothek übernehmen“](bild:uebernahme_dialog)

Mit „Übernehmen“ landet die Zange in der Bibliothek. Im Reiter „Bibliotheken“ steht sie jetzt unter „Werkzeuge“, zuerst in der Gruppe „Diese Sitzung“.

![Bibliotheken › Werkzeuge mit der neuen Zange](bild:bibliothek_werkzeuge)

Schneller geht es mit „Neuer Einsatz aus Erfassung“ in der Fußleiste: Das übernimmt die Werkzeuge in die Bibliothek und legt sie gleich in einen neuen Einsatz.

## 7. Neuer Einsatz {#start_einsatz}

Wechsle in den Bereich „Einsatz“ und klick auf „Neu“. Links steht die „BIBLIOTHEK“ mit allen Werkzeugen, in der Mitte die Draufsicht, rechts daneben die 3D-Vorschau.

![Leerer Einsatz](bild:einsatz_leer)

Zieh die Abisolierzange aus der Liste auf die Draufsicht oder doppelklick sie. Mit „Größe automatisch“ (Standard) wählt PasstScho die kleinste Größe, in die die Tasche samt Mindeststeg passt. Die Höhe des Bins richtet sich nach der tiefsten Tasche.

![Einsatz mit der Zange in der Draufsicht](bild:einsatz_zange)

## 8. Anpassen {#start_anpassen}

Ein paar typische Handgriffe:

- Drehen: <kbd>R</kbd> dreht um 90° gegen den Uhrzeigersinn, <kbd>Umschalt</kbd>+<kbd>R</kbd> im Uhrzeigersinn.
- Griffmulde: <kbd>G</kbd> drücken und in der Draufsicht über den Rand der Tasche ziehen. Damit bekommst du die Zange mit zwei Fingern wieder heraus.
- Beschriftung: <kbd>T</kbd> drücken und neben die Tasche klicken. Der Text trägt dann den Namen des Werkzeugs.
- Im Inspektor unter „Taschen“ stehen „Offset“, „Fase“ und „Mindeststeg“ für alle Taschen.

Bleibt die Maus eine Sekunde auf einer Zeile des Inspektors oder einem Knopf der Zeichenleiste, erklärt eine Hilfe-Karte, was sie tut. <kbd>F1</kbd> springt von dort in den passenden Abschnitt dieser Hilfe.

Die 3D-Vorschau zeigt den fertigen Bin. Linke Maustaste dreht, das Mausrad zoomt, die rechte Maustaste verschiebt.

![3D-Vorschau des Einsatzes](bild:einsatz_3d)

Mit „Speichern“ (<kbd>Strg</kbd>+<kbd>S</kbd>) und einem Namen liegt der Einsatz in der Bibliothek unter „Einsätze“. Die Einzelheiten stehen in [Einsatz](12_einsatz.md).

## 9. Exportieren oder drucken {#start_drucken}

Zwei Wege führen zum Druck:

- „Drucken …“ (<kbd>Strg</kbd>+<kbd>P</kbd>) schreibt den aktuellen Stand als 3MF und öffnet ihn im Slicer des gewählten Druckers. Dort slicst und druckst du wie gewohnt.
- „Exportieren …“ öffnet den Export-Dialog. Dort hakst du die Formate an (STL, 3MF, STEP und weitere), wählst Ordner und Namen und siehst unten, welche Dateien entstehen.

![Export-Dialog des Einsatzes](bild:export_dialog)

Welcher Drucker und welcher Slicer verwendet werden, legst du einmal in den [Optionen](16_optionen.md#optionen_drucker) fest. Mehr in [Export und Drucken](15_export_drucken.md).

## 10. In die Schublade planen {#start_schublade}

Im Reiter „Bibliotheken“ unter „Schubladen“ legt „+ Neue Schublade“ eine Schublade an. Trag rechts das Innenmaß ein, also Breite und Tiefe in mm, und klick auf „Planen“.

Im Bereich „Schublade“ ziehst du den Zangen-Einsatz aus der Liste links in den Plan. Er rastet auf ganze Rasterzellen. Was am Rand nicht in ganzen Einheiten aufgeht, zeigt der Plan als blaue Teilzellen.

![Schubladenplaner mit dem Einsatz](bild:schublade_planer)

Die passende Grundplatte entsteht aus dem Plan, auf Kacheln verteilt, die aufs Druckbett passen. „Exportieren …“ schreibt sie, „Druckauftrag erstellen …“ schreibt alles für die Schublade in einen Ordner: Kacheln, Einsätze und Stückliste. Mehr in [Schublade](13_schublade.md) und [Grundplatte](14_grundplatte.md).

## Und die Hilfe? {#start_hilfe}

Diese Hilfe öffnet <kbd>F1</kbd> oder der Knopf „?“ in der Kopfleiste. <kbd>F1</kbd> springt zum Kapitel der offenen Seite und, wenn die Maus über einem Element mit Hilfe-Karte steht, gleich zu dessen Abschnitt. Links stehen Inhaltsverzeichnis und Suche.

![Hilfefenster](bild:hilfe_fenster)

## PasstScho unterstützen {#start_kofi}

PasstScho ist kostenlos und freie Software unter der GPLv3. Wenn es dir hilft, kannst du die Entwicklung auf [Ko-fi](https://ko-fi.com/U4Y02BCIKA) mit einem Kaffee unterstützen. Version, Lizenz und die Lizenzen der Bibliotheken stehen unter „Über PasstScho“ oben rechts im Hilfefenster.
