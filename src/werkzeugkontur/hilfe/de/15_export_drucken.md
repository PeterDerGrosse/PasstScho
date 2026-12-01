# Export und Drucken

PasstScho slict nicht selbst. Es schreibt Dateien und öffnet sie auf Wunsch im Slicer des gewählten Druckers, also in Bambu Studio oder PrusaSlicer. Dort slicst und druckst du wie gewohnt.

Es gibt drei Wege:

- „Exportieren …“: Dateien in einen Ordner deiner Wahl schreiben.
- „Drucken …“ (Schnelldruck): den aktuellen Stand als 3MF schreiben und gleich im Slicer öffnen.
- „Druckauftrag erstellen …“: alles für eine Schublade in einen Ordner, siehe [Schublade](13_schublade.md#schublade_stueckliste).

## Der Export-Dialog {#export_dialog}

Exportiert wird auf jeder Seite über einen Knopf „Exportieren …“, in Bibliotheken › Werkzeuge heißt er „Kontur exportieren …“. Er öffnet immer denselben Dialog: oben die „Formate“ zum Anhaken, darunter „Ziel“ mit „Ordner“ und „Name“, unten „Es entstehen“ mit der Liste der Dateien. Gibt es eine davon schon, sagt das der Dialog, und der Knopf heißt „Überschreiben“. Die gewählten Formate merkt sich jede Seite.

![Export-Dialog des Einsatzes](bild:export_dialog)

## Formate des Einsatzes {#export_formate}

Vor dem Export prüft PasstScho den Einsatz. Gibt es Befunde, etwa rote Taschen oder zu schmale Stege, fragt es vorher nach.

STL: ein Druckteil, einfarbig. Gefüllte Schrift ist darin vertieft. Lädt in jedem Slicer.

3MF: Druckteil, bei farbigem Boden oder farbiger Schrift mit zwei Teilen „Grundkörper“ und „Farbe“. Die Option „Danach im Slicer öffnen“ gibt es nur mit 3MF; sie öffnet die Datei im Slicer des Standarddruckers.

STEP: das exakte Modell für CAD, etwa zum Weiterbearbeiten in Fusion 360. Es rechnet nach jeder Änderung unbemerkt im Hintergrund und liegt nach dem Speichern neben dem Einsatz. Ist es beim Export noch nicht fertig, zeigt ein Fenster den Fortschritt; „STEP überspringen“ schreibt die übrigen Dateien ohne STEP. Weicht das exakte Modell zu stark vom Netz ab, steht rechts in der Statuszeile „STEP gesperrt …“, und der Export schreibt keine STEP.

DXF und SVG: die Draufsicht mit Taschen als Zeichnung.

„Einsatz-Datei“: eine Kopie des Einsatzes als JSON mit Vorschaubild, zum Weitergeben. Sie darf nicht im Ordner `Einsätze` liegen, sonst hätte sie dieselbe Kennung wie das Original.

### PDF 1:1 {#export_pdf}

„PDF 1:1“ schreibt die Draufsicht im Maßstab 1:1 als `<Name>_1zu1.pdf`. Kräftig schwarz ist die Schnittkontur der Taschen samt Griffmulden, dünn dazu Werkzeugumriss, Formen, Beschriftung und der Rand des Bins.

Passt der Einsatz nicht auf eine A4-Seite, verteilt er sich auf mehrere, hochkant oder quer, je nachdem, was weniger Seiten braucht. Nachbarseiten überlappen um 10 mm; die gestrichelte Linie mit den Passkreuzen liegt auf beiden Seiten, dort klebst du sie zusammen. Jede Seite hat links und unten ein Lineal von 100 mm.

So prüfst du vor dem Druck, ob alles passt: mit 100 % drucken, die Lineale nachmessen, dann das echte Werkzeug auflegen. Der Eintrag „PDF 1:1 …“ im Rechtsklickmenü der Draufsicht öffnet den Dialog gleich mit diesem Format und prüft vorher nicht auf Befunde.

## Einlagen und Labels {#export_einlagen}

Bei „Farbiger Boden: als Einlage“ oder „Label separat“ schreiben Export und Drucken die Einlagen und Labels in eine zweite Datei `<name>_einlagen.<format>` neben dem Bin, für 3MF, STL und STEP. Der Export-Dialog zeigt sie in der Liste der Dateien.

„Im Slicer öffnen“ öffnet beide Dateien nacheinander, erst den Bin, dann die Einlagen. Bambu Studio und PrusaSlicer verteilen eine fremde 3MF nicht auf zwei Platten, deshalb sind es zwei Dateien.

Die Teile liegen in Reihen innerhalb des Bereichs, den die Düsen erreichen. Einlagen liegen umgedreht, mit der Sichtseite auf dem Bett, Labels liegend mit der Schrift nach oben.

Welches Filament wohin kommt:

- Zweifarbiger Drucker: Einlagen ganz in Filament 2, Labels mit der Platte in Filament 1 und der Schrift in Filament 2.
- Einfarbiger Drucker: alles in Filament 1. Labels bekommen einen Farbwechsel eine Schicht über der Platte. Die Einlagen drucken dann vor dem Wechsel in der Farbe der Label-Platten; ein Hinweis sagt das. Willst du Einlagen in der Schriftfarbe, druck Einlagen und Labels getrennt.
- PrusaSlicer mit zwei Extrudern verwirft das Filament je Teil einer fremden 3MF. Weise dort Einlagen und Schrift der Labels von Hand dem zweiten Extruder zu.

## Drucken {#drucken_schnell}

„Drucken …“ (<kbd>Strg</kbd>+<kbd>P</kbd> oder der Knopf in der Aktionsleiste des Einsatzes) schreibt den aktuellen Stand, auch ungespeichert, als 3MF nach `Druckauftraege\Schnelldruck` im Hauptordner, mit Datum und Uhrzeit im Namen. Danach öffnet es die Datei im Slicer.

Ein kleiner Dialog fragt vorher den Drucker, der Standarddrucker ist vorbelegt. Er zeigt Hinweise zum Druckbett und zu den Farben, etwa wenn ein einfarbiger Drucker gefüllte Schrift vertieft druckt.

Dasselbe gibt es an anderen Stellen:

- Bibliotheken › Einsätze: für einen oder mehrere markierte Einsätze. Sie landen als getrennte Objekte in einer 3MF; anordnen und auf Platten verteilen macht der Slicer.
- Bibliotheken › Schubladen: die ganze Grundplatte der Schublade, je Kachel ein Objekt.
- Planer: per Rechtsklick ein Einsatz oder die Kachel an der Stelle.

Für ein einzelnes Werkzeug gibt es kein „Drucken …“, nur „Kontur exportieren …“. Findet das Programm den Slicer nicht, sagt die Statuszeile das und verweist auf Optionen › Drucker.

## Farben und einfarbige Drucker {#drucken_farben}

Ist der Standarddrucker einfarbig, bietet der Designer keine gefüllte Schrift an, und „mitgedruckt“ ist beim farbigen Boden gesperrt; „als Einlage“ bleibt frei. Ein Einsatz mit gefüllter Schrift bleibt gespeichert, wie er ist. Gedruckt wird er auf dem einfarbigen Drucker ohne Farbschicht und mit vertiefter Schrift, mindestens 0,6 mm tief.

Erhabene Schrift in der zweiten Farbe geht auch einfarbig, mit einem Filamentwechsel:

- PrusaSlicer: Die 3MF enthält einen Farbwechsel M600 eine Schicht (0,2 mm) über der Oberkante. Der Drucker hält dort an.
- Bambu Studio liest diesen Wechsel nicht. Ein Hinweis nennt die Höhe, bei der du den Filamentwechsel von Hand setzt.

Mit Stapellippe druckt ab dem Wechsel auch die Lippe in der zweiten Farbe. Schrift in Taschen bleibt in der Grundfarbe.

## Bambu Studio {#drucken_bambu}

Für einen Drucker mit Bambu Studio schreibt PasstScho ein Objekt je Einsatz mit den Teilen „Grundkörper“ (Filament 1) und „Farbe“ (Filament 2). Beim Öffnen meldet Bambu Studio, die Datei stamme nicht von Bambu Lab; Teile und Filamente bleiben trotzdem erhalten.

Reinigungsturm: Bambu Studio legt den Turm an eine feste Stelle aus dem Maschinenprofil, beim H2D hinten rechts der Mitte, beim H3C vorne rechts. PasstScho legt zweifarbige Objekte so, dass dieser Platz frei bleibt; das Rechteck dafür steht je Drucker unter „Reinigungsturm“ in den Optionen. Geht das nicht, sagt ein Hinweis, ob du Bin oder Turm verschieben musst oder ob neben dem Bin kein Platz für den Turm ist.

## Passt nicht aufs Bett {#drucken_bett}

Ist ein Einsatz größer als das Druckbett, nennt die Warnung vor dem Export eine Rasterlinie ohne Tasche, an der er sich im Slicer teilen lässt. Die Datei wird trotzdem geschrieben. Kacheln der Grundplatte schneidet PasstScho selbst passend, siehe [Grundplatte](14_grundplatte.md#grundplatte_kacheln).

## Kontur als Datei {#export_kontur}

Aus der Erfassung exportiert „Exportieren …“ die Konturen der angehakten Werkzeuge als DXF oder SVG, siehe [Erfassung](10_erfassung.md#erfassung_export). In Bibliotheken › Werkzeuge schreibt „Kontur exportieren …“ ein gespeichertes Werkzeug mit den Ebenen „Kontur“ und „Tasche“.
