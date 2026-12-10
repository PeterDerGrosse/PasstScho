# Bibliotheken

Der Bereich „Bibliotheken“ (<kbd>Strg</kbd>+<kbd>2</kbd>) hält alles, was du gespeichert hast: Werkzeuge, Einsätze und Schubladen. Hier suchst, filterst, benennst und löschst du. Bearbeitet wird in den anderen Bereichen: ein Werkzeug in der Erfassung, ein Einsatz im Einsatz, eine Schublade im Planer.

Alle drei Unterreiter sind gleich aufgebaut. Die Reiter „Werkzeuge“, „Einsätze“ und „Schubladen“ tragen die Zahl der Einträge. Darunter liegt die Filterzeile mit Suchfeld und dem Knopf „Filter“, links die Liste, rechts der Inspektor mit den Daten des gewählten Eintrags. Die Aktionen für die Auswahl stehen unten im Inspektor, die blaue Hauptaktion zuerst, daneben das rot umrandete „Löschen …“. Anzahl und Ordner stehen rechts in der Statuszeile.

Jede Änderung in den Bibliotheken ist ein Schritt für <kbd>Strg</kbd>+<kbd>Z</kbd>, auch das Löschen, solange das Programm läuft. <kbd>Entf</kbd> in der Liste wirkt wie „Löschen …“.

Die Ansichten lesen von selbst neu, sobald sich im Hauptordner etwas ändert, auch von außen, etwa im Explorer oder durch eine Synchronisierung.

## Suche und Filter {#bibliothek_filter}

Die Suche findet bei Werkzeugen Name, Kategorie, Hersteller, Artikelnummer, Bezeichnung, Größe und Tags. Bei Einsätzen und Schubladen findet sie auch die enthaltenen Werkzeuge und nennt den Grund unter dem Treffer, etwa „enthält: Abisolierzange“. Mehrere Wörter müssen alle passen, Groß- und Kleinschreibung ist egal.

„Filter“ klappt ein Feld auf, dessen Einstellungen sofort wirken und zusätzlich zur Suche gelten. Mit aktiven Filtern heißt der Knopf etwa „Filter (2)“. „Zurücksetzen“ hebt alle auf, unten steht das Ergebnis, etwa „3 von 12 Werkzeuge“. Grenzen von–bis gelten einschließlich, „–“ heißt offen.

- Werkzeuge: Kategorie, Hersteller, Tags, Länge und Breite in mm, „Nur unbenutzte (in keinem Einsatz)“, „Höhe fehlt“ und „Ohne „nicht mehr verwenden““.
- Einsätze: Bauart (Alle, Gridfinity, Flach), Größe und Höhe in Einheiten, Tags, „Nur unbenutzte (in keiner Schublade)“ und Fächer. Größe und Höhe gelten nur für Gridfinity-Bins; bei Bauart „Flach“ sind sie gesperrt.
- Schubladen: Tags und Schrank.

Jede Liste behält ihren Filter bis zum Programmende. Springst du zu einem Eintrag, den Suche oder Filter ausblenden, werden beide zurückgesetzt.

Bleibt die Maus eine Sekunde auf einem Eintrag, erscheint neben der Liste eine Vorschau-Karte mit großem Bild und den Eckdaten.

## Werkzeuge {#werkzeuge}

![Bibliotheken › Werkzeuge](bild:bibliothek_werkzeuge)

Die Liste zeigt alle Werkzeuge als „Kacheln“ oder „Liste“, nach Kategorie gruppiert. Werkzeuge aus der laufenden Sitzung stehen oben unter „Diese Sitzung“. Ein Werkzeug trägt 24 Stunden lang den Chip „neu“; am Chip lässt er sich vorher ausblenden.

Der Inspektor zeigt Foto und Kontur, darunter „Name“, „Kategorie“, „Höhe“ und „Tags“. Eingeklappt liegen die Gruppen „Katalog“ (Hersteller, Artikelnummer, Bezeichnung, Größe) und „Herkunft und Standard“, offen ist „Verwendet in“.

Name, Höhe und Größe trägst du frei ein. Kategorie, Hersteller, Artikelnummer, Bezeichnung und Tags kommen aus Listen; Tippen springt zum Treffer. Einen unbekannten Wert legt das Programm nach Rückfrage an. Sobald ein Feld geändert ist, erscheinen „Speichern“ (<kbd>Strg</kbd>+<kbd>S</kbd>) und „Verwerfen“. Wählst du mit ungespeicherten Änderungen ein anderes Werkzeug, fragt PasstScho nach.

Die „Höhe“ ist wichtig für die Einsätze: Aus ihr folgt die Taschentiefe. Fehlt sie, fragt der Einsatz beim ersten Ablegen danach.

„Verwendet in“ nennt jeden Einsatz und jede Schublade mit diesem Werkzeug. Ein Klick darauf zeigt den Eintrag im eigenen Reiter.

### Aktionen {#werkzeuge_aktionen}

„Kontur exportieren …“ schreibt die Kontur als DXF und SVG mit zwei Ebenen: „Kontur“ wie gespeichert und „Tasche“ mit dem Standard-Offset der Einsätze.

„Listen …“ oben rechts pflegt die fünf Listen Kategorien, Hersteller, Artikelnummern, Bezeichnungen und Tags mit „Neu …“, „Umbenennen …“ und „Löschen …“. Umbenennen zieht in allen Werkzeugen nach. Löschen leert das Feld in den Werkzeugen; eine gelöschte Kategorie wird zu „Ohne Kategorie“. Vorher nennt eine Rückfrage die Zahl der betroffenen Werkzeuge.

„Katalog …“ lädt Herstellerkataloge als CSV mit der Kopfzeile `Hersteller;Artikelnummer;Bezeichnung;Größe`, aus Excel als CSV gespeichert. Eine Zeile wählen und „Mit gewähltem Werkzeug verknüpfen“ übernimmt Hersteller, Artikelnummer, Bezeichnung und Größe. Hieß das Werkzeug noch wie vorgeschlagen, bekommt es die Bezeichnung als Namen. Zeilen ohne Artikelnummer meldet das Programm mit Zeilennummer.

Ein Doppelklick auf ein Werkzeug öffnet es in der Erfassung zum Weiterbearbeiten, siehe [Weiterbearbeiten](10_erfassung.md#erfassung_neu_erfassen). Nur das Herkunftsfoto öffnet „Foto in der Erfassung öffnen“ im Rechtsklickmenü.

Hat ein Werkzeug einen Standard (Formen, Schnittlinien und Zonen, die beim Platzieren mitkommen), zeigt „Herkunft und Standard“ ihn an. „Standard entfernen“ im Rechtsklickmenü löscht ihn; vorhandene Einsätze bleiben, wie sie sind.

Der Tag „nicht mehr verwenden“ ist reserviert. Ein so markiertes Werkzeug lässt sich noch in Einsätze legen, kommt dort aber mit Hinweis.

## Einsätze {#einsaetze}

![Bibliotheken › Einsätze](bild:bibliothek_einsaetze)

Die Liste zeigt jeden gespeicherten Einsatz mit Vorschaubild, Bauart („GF“ oder „Flach“), Größe und Zahl der Werkzeuge. Gridfinity-Bins stehen in Einheiten, flache Einsätze in mm. Einsätze mit Überstand tragen das Abzeichen „Überstand“.

Im Inspektor stehen „Name“, „Bemerkung“ und „Tags“, darunter „Werkzeuge“ (die enthaltenen Werkzeuge) und „Liegt in“ (die Schubladen). Ein Klick auf ein Werkzeug oder eine Schublade zeigt sie im eigenen Reiter. Ein neuer Name ändert den Dateinamen nicht.

Aktionen:

- „Öffnen“ (auch <kbd>Enter</kbd> oder Doppelklick) öffnet den Einsatz im Bereich Einsatz.
- „Duplizieren“ legt eine Kopie mit neuer Kennung im Ordner Einsätze an.
- „Drucken …“ schreibt die markierten Einsätze als 3MF und öffnet sie im Slicer. Mit <kbd>Strg</kbd>- oder <kbd>Umschalt</kbd>-Klick lassen sich mehrere markieren; sie landen als getrennte Objekte in einer Datei.
- „Kopie exportieren …“ im Rechtsklickmenü schreibt den Einsatz als JSON an einen anderen Ort, etwa zum Weitergeben. Geöffnet wird so eine Datei im Einsatz mit „Importieren …“.

Einen neuen Einsatz legst du im Bereich [Einsatz](12_einsatz.md) an.

## Schubladen {#schubladen}

![Bibliotheken › Schubladen](bild:bibliothek_schubladen)

Schubladen sind in einem Baum geordnet: Ort, darin Schränke, darin Schubladen mit Nummer. „+ Neue Schublade“ oben rechts legt eine unter der nächsten freien Nummer an. Nummeriert wird von oben nach unten, die oberste Schublade ist 1.

Der Inspektor zeigt je nach Auswahl:

- beim Ort den Namen; ein neuer Name gilt für alle Schubladen dort,
- beim Schrank Ort, Nummer und Bemerkung; Umnummerieren ändert alle Schubladen des Schranks in einem Schritt,
- bei der Schublade Platz, Bemerkung, Tags, das „Innenmaß in mm (0 = leer)“ mit Breite, Tiefe und nutzbarer Höhe, eine Vorschau des Plans und den „Inhalt (aus dem Planer)“.

Ohne Breite und Tiefe gibt es keinen Plan und keine Grundplatte. Die nutzbare Höhe ist freiwillig; ist sie gesetzt, warnt das Programm bei höheren Einsätzen.

Den Inhalt legt nur der Planer fest. Der Inspektor listet die platzierten Einsätze mit Anzahl, noch nicht platzierte stehen als „nicht platziert“ dabei.

Aktionen:

- „Planen“ (auch Doppelklick) öffnet die Schublade im Bereich [Schublade](13_schublade.md).
- „Duplizieren“ legt eine Schublade mit gleichem Inhalt unter der nächsten freien Nummer an.
- „Stückliste …“ zeigt die Stückliste der Schublade, des Schranks oder des ganzen Orts.
- „Drucken …“ öffnet die Grundplatte der Schublade als 3MF im Slicer, je Kachel ein Objekt. Ohne Innenmaß ist der Knopf grau.

## Leere Bibliothek {#bibliothek_leer}

Ist eine Liste leer, steht dort, wie Einträge hineinkommen. Werkzeuge kommen aus der [Erfassung](10_erfassung.md#erfassung_uebernehmen), Einsätze aus dem [Einsatz](12_einsatz.md), Schubladen über „+ Neue Schublade“. Wer ganz neu anfängt, liest am besten [Erste Schritte](01_erste_schritte.md).

Bibliotheken von einem anderen Rechner holst du über die [Optionen](16_optionen.md#optionen_bibliotheken) als ZIP herein.
