# Schublade

Im Bereich „Schublade“ (<kbd>Strg</kbd>+<kbd>4</kbd>) planst du, wo welcher Einsatz in einer Schublade liegt. Aus dem Plan entstehen die Grundplatte, die Stückliste und der Druckauftrag für die ganze Schublade.

Eine Schublade legst du in [Bibliotheken › Schubladen](11_bibliotheken.md#schubladen) an, mit Ort, Schrank und Nummer. Dort öffnet „Planen“ oder ein Doppelklick sie hier. Ohne Breite und Tiefe im Innenmaß geht es nicht; das Maß lässt sich auch im Inspektor dieser Seite eintragen.

Aufbau der Seite: Die Aktionsleiste hat links die Schubladenwahl und „Speichern“, rechts „Exportieren …“ für die Grundplatten und blau „Druckauftrag erstellen …“. Links steht die Liste „EINSÄTZE“, in der Mitte der Plan mit der schwebenden Leiste der Modi, rechts der Inspektor.

![Schubladenplaner](bild:schublade_planer)

## Typischer Ablauf {#schublade_ablauf}

1. Innenmaß prüfen: Breite und Tiefe in mm, innen gemessen. Die nutzbare Höhe ist freiwillig.
2. Bei Bedarf Wände einziehen und Felder umschalten, etwa für ein Fach ohne Raster.
3. Einsätze aus der Liste links in den Plan ziehen.
4. „Speichern“ (<kbd>Strg</kbd>+<kbd>S</kbd>).
5. „Druckauftrag erstellen …“ schreibt alles für den Druck in einen Ordner.

## Felder und Raster {#schublade_felder}

Eine neue Schublade ist ein einziges Gridfinity-Feld über die ganze Fläche. Der Plan zeigt das Raster als Linien. Was am Rand nicht in ganzen Einheiten aufgeht, wird zu Teilzellen, blau mit Maß. Jede Teilzelle bekommt die Tasche einer ganzen Zelle, am Plattenrand senkrecht geschnitten. Reste unter 0,1 mm bleiben Spiel zur Wand.

Ein Klick nah an einer Feldkante setzt das Raster dort bündig, ein zweiter wieder mittig. Im Inspektor lässt sich die Ausrichtung je Achse auch wählen: „bündig links“, „mittig“, „bündig rechts“ und ebenso vorne und hinten. Wohin die Teilzellen kommen, bestimmst du so selbst, etwa alle nach hinten, wo man selten hingreift.

Jedes Feld zeigt seine freie Fläche in Einheiten.

## Modi {#schublade_modi}

Die schwebende Leiste über dem Plan hat drei Modi:

„Auswählen“ (<kbd>V</kbd>): Feld, Wand oder Einsatz anklicken. Eine Wand verschiebst du am runden Griff in der Mitte, ein Doppelklick fragt das genaue Maß, <kbd>Entf</kbd> entfernt sie.

„Wand“ (<kbd>W</kbd>): Im Inspektor „Senkrecht“ (von vorne nach hinten) oder „Waagrecht“ (von links nach rechts) wählen und ins Feld klicken. Die Wand läuft durch das ganze Feld, danach ist wieder „Auswählen“ aktiv.

„Feld umschalten“ (<kbd>F</kbd>): Ein Klick schaltet ein Feld zwischen Gridfinity und frei. Freie Felder bekommen keine Grundplatte und nehmen keine Einsätze an, etwa für ein Fach mit losem Kleinkram.

<kbd>Esc</kbd> führt zurück zu „Auswählen“.

## Wände {#schublade_waende}

Eine Wand teilt ein Feld in zwei. Sie rastet dort, wo ein Feld daneben genau ganze Einheiten breit ist, also n × 42 mm plus 2 × 0,5 mm Spiel. Das Etikett darunter nennt beide Seiten, etwa „links 4 E + 0 mm | rechts 8 E + 4 mm“. Mit <kbd>Alt</kbd> rastet sie frei in ganzen mm.

Schneller geht es per Rechtsklick im Feld: „Wand senkrecht hier“ oder „Wand waagrecht hier“ setzt die Wand an die Klickstelle. Ist das Feld zu schmal, ist der Eintrag grau; eine Wand braucht auf beiden Seiten Platz.

Eine Wand lässt sich nur entfernen, wenn auf beiden Seiten je ein Feld liegt. Trägt sie weitere Wände, entfernst du zuerst diese.

## Einsätze platzieren {#schublade_einsaetze}

Die Liste „EINSÄTZE“ zeigt alle Einsätze mit Vorschaubild und Zählung, etwa „2 von 3 platziert“. Suche und Filter wirken wie in den Bibliotheken.

Zieh einen Einsatz in den Plan. Seine Ecke rastet auf eine ganze Rasterzelle. <kbd>R</kbd> dreht um 90°, ein Rechtsklick während des Ziehens auch. Platzierte Einsätze verschiebst du mit der Maus.

Rot markiert ein Einsatz, der einen anderen überlappt, über die ganzen Zellen des Felds ragt, an eine Wand stößt oder höher ist als die nutzbare Höhe. Erlaubt ist es trotzdem. Gelb heißt: Ein flacher Überstand liegt über einer Teilzelle oder ganzen Zelle; dort gehört „Fuß“ als Unterseite hin.

Im Inspektor eines Einsatzes stehen Größe, Höhe, Drehung, Lage und Überstand, dazu die Knöpfe:

- „Drehen um 90°“
- „Im Einsatz-Designer öffnen“
- „Überstand vorschlagen …“
- „Platz räumen“ (<kbd>Entf</kbd>): Der Einsatz bleibt in der Schublade, nur nicht platziert.
- „Aus der Schublade nehmen“: räumt den Platz und senkt die Anzahl um eins.

## Überstand vorschlagen {#schublade_ueberstand}

Schubladen gehen selten in ganzen Einheiten auf. Statt einer Teilzelle kann ein Einsatz über sein Raster hinausragen und den Platz bis zur Wand füllen. „Überstand vorschlagen …“ misst je Seite bis 0,5 mm vor das nächste Hindernis, also Wand, Rand oder Nachbar, und übernimmt den Wert nach Rückfrage in den Einsatz-Designer. Gespeichert wird erst dort.

Im Planer darf der Überstand über Teilzellen ragen. Rot wird er an einer Wand, am Rand oder an einem anderen Einsatz. Wie der Überstand im Einsatz aussieht, steht unter [Überstand](12_einsatz.md#ueberstand).

## Rechtsklickmenüs {#schublade_menues}

Ein Rechtsklick auf einen Einsatz, eine Wand oder ein Feld öffnet ein Menü mit allen Funktionen dafür. Auf einem Feld sind das unter anderem „Feld Gridfinity“ oder „Feld frei“, die Ausrichtung des Rasters je Achse, „Bündig an dieser Kante“, die beiden Wände und „Grundplatten exportieren …“. Auf einer Kachel der Grundplatte druckt „Drucken …“ genau diese Kachel. Außerhalb der Felder stehen „Grundplatten exportieren …“, „Druckauftrag erstellen …“ und „Stückliste anzeigen …“.

Rechts-Ziehen verschiebt die Ansicht, das Mausrad zoomt. Das Menü öffnet sich beim Loslassen ohne Bewegung.

## Stückliste und Druckauftrag {#schublade_stueckliste}

Die Gruppe „Stückliste“ im Inspektor zeigt sie kurz: Kacheln, Einsätze, Magnete, Schrauben. „Stückliste anzeigen …“ zeigt sie ganz.

„Druckauftrag erstellen …“ fragt Drucker, Format (3MF oder STL) und Ordner. Vorgeschlagen ist ein Ordner unter `Druckauftraege` im Hauptordner mit Schublade und Datum im Namen. Geschrieben werden:

- alle Kacheln der Grundplatte mit Druckliste,
- je Einsatz eine Datei mit der Anzahl im Namen, etwa `Ratsche 2x1x5_3x.3mf`,
- Einlagen und Labels in eigener Datei daneben,
- die Stückliste als CSV und Text, samt grober Filamentmenge.

Fehlende Einsätze oder Werkzeuge stehen als Problem in der Stückliste, die übrigen Dateien entstehen trotzdem. Danach zeigt ein Fenster die Dateien mit je einem Knopf „Im Slicer öffnen“ und „Ordner öffnen“.

Die Grundplatte allein exportiert „Exportieren …“, siehe [Grundplatte](14_grundplatte.md).

## Speichern {#schublade_speichern}

„Speichern“ (<kbd>Strg</kbd>+<kbd>S</kbd>) schreibt Innenmaß, Plan und Einsätze samt Plätzen in die Datei der Schublade. Wechselst du mit ungespeicherten Änderungen die Schublade oder den Bereich, fragt das Programm nach. <kbd>Strg</kbd>+<kbd>Z</kbd> nimmt jeden Schritt zurück.

Ort, Schrank und Nummer stehen im Inspektor nur zum Lesen. Geändert werden sie in Bibliotheken › Schubladen.
