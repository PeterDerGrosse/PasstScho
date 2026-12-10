# Optionen

Das Zahnrad oben rechts öffnet den Dialog „Optionen“. Links steht die Navigation mit „Allgemein“, „Ablage“, „Sicherung“, „Bibliotheken“, „Drucker“ und „Einsatz“; die Pfeiltasten wechseln den Bereich. Rechts steht die Seite des gewählten Bereichs. Unten stehen die Version, „Abbrechen“ (<kbd>Esc</kbd>) und blau „Übernehmen“ (<kbd>Enter</kbd>). Erst „Übernehmen“ macht Änderungen wirksam.

Beim nächsten Öffnen kommt der zuletzt gewählte Bereich, bis PasstScho beendet wird. Auf einem kleinen Bildschirm scrollt die Seite, der Fuß mit den Knöpfen bleibt sichtbar.

![Dialog „Optionen“](bild:optionen)

## Allgemein {#optionen_allgemein}

„Farbmodus“ wählt zwischen „Dunkel“, „Hell“ und „Wie Windows“. Der Wechsel gilt mit „Übernehmen“ sofort. „Wie Windows“ folgt auch einem späteren Wechsel in Windows.

„Sprache“ stellt die Oberfläche auf Deutsch, English, Français, Español oder 中文. Die Wahl gilt nach einem Neustart von PasstScho. „Wie Windows“ nimmt die Anzeigesprache von Windows; gibt es dafür keine Übersetzung, Englisch. Fehlt eine Seite dieser Hilfe in der gewählten Sprache, zeigt die Hilfe die deutsche Fassung mit Hinweis.

### Expertenmodus {#optionen_experte}

„Expertenmodus: alle Einstellungen zeigen“ unter „Oberfläche“ blendet die Feineinstellungen ein. Denselben Schalter gibt es als „Experte“ oben rechts neben dem Zahnrad; er wirkt sofort und wird gleich gespeichert. Ab Werk ist der Modus aus.

Ohne Expertenmodus fehlen unter anderem Helligkeitsbereich und Innenkonturen, die Darstellung Polygon/Geometrie, das Anlegen von Spiegelungen, im Einsatz Stapellippe, Fuß, Überstand, Steg, Boden, Farbschicht und Spiel, Langloch, Sechskant, Schnittlinie und Code sowie bei der Grundplatte Spiel, Lochmaße und Raster. Ausgeblendete Werte gelten weiter. Vorhandene Langlöcher, Codes oder Schnittlinien bleiben auswählbar, verschiebbar und löschbar; neu anlegen geht nur im Expertenmodus, auch die Tastenkürzel dafür.

Weicht ein ausgeblendeter Wert vom Standard ab, zeigt die Gruppe „● angepasst“. Unten im Reiter Einsatz nennt dann „Expertenwerte aktiv: …“ die Gruppen, dazu Werkzeugtaschen, Öffnungen, Griffmulden oder Formen mit eigenen Werten; ein Klick darauf schaltet den Expertenmodus ein. Ist ein solches Element gewählt, steht auf seiner Seite „● angepasst – im Expertenmodus bearbeiten“. Ein gespiegeltes Werkzeug zeigt in der Erfassung „Gespiegelt · Bearbeiten im Expertenmodus“.

Der Dialog „Raster …“ bietet im einfachen Modus nur Kreis und Rechteck, ohne „Farbiger Boden“.

### Internet und Hinweise {#optionen_internet}

PasstScho fragt beim Start höchstens einmal am Tag bei GitHub nach, ob es eine neue Version gibt. Das ist die einzige Internetverbindung des Programms. Gesendet wird nur diese Anfrage an die öffentliche Seite der Releases, ohne Konto und ohne Daten über dich oder deine Dateien. Gibt es eine neuere Version, erscheint unten rechts der Hinweis „PasstScho x.y ist da“ mit „Zur Download-Seite“. Installiert wird nichts von selbst. Ohne Internet bleibt alles still.

„Einmal am Tag nach neuer Version suchen“ schaltet die Suche ab. Von Hand suchst du unter „Über PasstScho“ im Hilfefenster mit „Jetzt nach neuer Version suchen“; dort steht auch, wenn PasstScho aktuell oder GitHub nicht erreichbar ist.

Nach dem zehnten Export erscheint einmal ein Hinweis auf Ko-fi, danach höchstens einmal je neuer Version. „Nicht mehr anzeigen“ im Hinweis oder „Spendenhinweis nicht mehr anzeigen“ hier schaltet ihn ab. Unter „PasstScho unterstützen“ stehen Version, Lizenz (GPL-3.0-or-later) und Copyright; „Über PasstScho und Lizenzen …“ öffnet denselben Dialog wie im Hilfefenster.

## Ablage {#optionen_ablage}

Der „Hauptordner“ enthält die Ordner `Bibliothek`, `Einsätze` und `Schubladen`. Standard ist `Dokumente\Werkzeugkontur`. „Ordner wählen …“ wechselt ihn; das Programm lädt dann den neuen Ordner und verschiebt nichts. Liegt der Hauptordner in einem synchronisierten Ordner, etwa OneDrive oder auf einem Netzlaufwerk, teilen sich mehrere Rechner dieselbe Bibliothek.

„Unbenutzte Fotos aufräumen …“ sucht Fotos in `Bibliothek\Fotos`, auf die kein Werkzeug, kein Einsatz und kein Schritt im Verlauf mehr verweist. Es nennt Anzahl und Größe und verschiebt sie nach Rückfrage in den Papierkorb von Windows. Endgültig gelöscht wird nichts. Lässt sich eine Datei der Bibliothek nicht lesen, räumt das Programm gar nichts auf.

## Sicherung {#optionen_sicherung}

Die Sicherung schreibt den ganzen Hauptordner als ZIP in bis zu zwei Ziele, etwa eine zweite Platte und ein Netzlaufwerk.

- „Ziel 1“ und „Ziel 2 (optional)“: die Ordner für die Sicherungen.
- „Automatisch beim Schließen sichern“: höchstens einmal am Tag und nur nach Änderungen.
- „Aufbewahren“: wie viele Sicherungen je Ziel bleiben. Ältere darüber werden gelöscht, andere Dateien nie.
- „Jetzt sichern“: sofort sichern.

Ist ein Ziel nicht erreichbar, wird das andere trotzdem beschrieben, und ein Hinweis erscheint.

„Wiederherstellen …“ entpackt eine Sicherung in einen neuen, leeren Ordner und überschreibt nichts. Danach nennt ein Dialog den Ordner; mit „Übernehmen“ wird er der Hauptordner.

## Bibliotheken {#optionen_bibliotheken}

Je Zeile für Werkzeuge, Einsätze und Schubladen stehen „Exportieren …“ und „Importieren …“. Das ist der Weg, einen Bereich auf einen anderen Rechner zu bringen oder mit jemandem zu teilen.

Der Export schreibt den ganzen Bereich als ZIP, etwa `PasstScho_Werkzeuge_2026-11-23.zip`. Bei den Werkzeugen sind die Listen dabei, bei den Schubladen die Schränke.

Der Import führt zusammen und löscht nichts. Erkannt wird an der Kennung in der Datei, nicht am Namen. Neues kommt dazu. Gibt es einen Eintrag schon, fragt das Programm einmal für alle: „Ersetzen“, „Überspringen“ oder „Abbrechen“. Listen und Schränke werden vereinigt. Danach nennt ein Bericht, was importiert, ersetzt und übersprungen wurde und welche Werkzeuge oder Einsätze im Hauptordner fehlen.

Eine ZIP für einen anderen Bereich lehnt der Import ab, bevor er etwas schreibt. Eine Sicherung des ganzen Hauptordners gehört unter „Sicherung“, „Wiederherstellen …“.

Einzelne Einsätze gibst du mit „Kopie exportieren …“ im Rechtsklickmenü weiter.

## Drucker {#optionen_drucker}

Die Liste zeigt je Drucker Name, Druckbett, Slicer und ob er zweifarbig ist. Der Standarddrucker trägt das Abzeichen „Standard“. Daneben stehen „Hinzufügen …“, „Bearbeiten …“, „Als Standard“ und „Löschen“.

Vorgegeben sind:

- Bambu Lab H2D mit einer Düse (325 × 320 mm) und mit zwei Düsen (300 × 320 mm), beide zweifarbig mit Bambu Studio,
- Prusa MK3S (250 × 210 mm), einfarbig mit PrusaSlicer,
- Bambu Lab H3C (330 × 320 mm), mehrfarbig mit Bambu Studio.

Der Standarddrucker gibt Druckbett und Mindestmodul der Data-Matrix-Codes für Einsatz, Schublade und Beschriftung vor und ist beim Drucken vorbelegt. Ist er einfarbig, gibt es keine Farbschicht im Taschenboden und keine gefüllte Schrift.

Im Dialog eines Druckers stehen:

- „Name“ und „Druckbett“ (Breite × Tiefe in mm),
- „Slicer“: PrusaSlicer oder Bambu Studio,
- „zweifarbig (zwei Düsen, AMS oder MMU)“,
- „Programmdatei“ des Slicers. Solange keine gewählt ist, sucht PasstScho selbst unter Programme und in der Registry. „Automatisch“ leert eine Wahl wieder.
- „Mindestmodul“: das kleinste Kästchen eines Data-Matrix-Codes, das der Drucker sauber druckt. Ist ein Code kleiner, wird er im Einsatz rot.
- „Reinigungsturm“ mit „frei halten“, nur für Bambu Studio: ein Rechteck, das die 3MF für den Turm frei lässt. x und y sind die vordere linke Ecke ab Plattenmitte, dann Breite × Tiefe. Die Vorgaben für H2D und H3C sind großzügig für Türme bis 60 mm; wer schmalere Türme druckt, kann es verkleinern.

## Einsatz {#optionen_einsatz}

„Farbiger Boden“ mit „aus“, „mitgedruckt“ und „als Einlage“, dazu „Farbschicht“ und „Spiel“. Das ist dieselbe Einstellung wie in der Gruppe „Taschen“ im Einsatz und gilt für alle Einsätze. Erklärt ist sie unter [Farbiger Boden](12_einsatz.md#zweifarbig) und [Spiel](12_einsatz.md#spiel). „mitgedruckt“ folgt dem Standarddrucker, der gerade im Dialog gewählt ist.

„Standard für neue Einsätze“ zeigt, ob ein eigener Standard gesetzt ist. „Bauart“ legt fest, ob neue Einsätze als Gridfinity-Bin oder flach beginnen, „Magnete“, ob Magnete offen von unten oder eingedruckt gebaut werden (siehe [Bauart](12_einsatz.md#einsatz_bauart) und [Magnete eingedruckt](12_einsatz.md#magnete_eingedrueckt)). Eingeschaltet werden die Magnete im Einsatz. „Standard zurücksetzen …“ stellt den eingebauten wieder her; gesperrt ist der Knopf, solange kein eigener gesetzt ist. Einen eigenen Standard setzt du im Einsatz, siehe [Als Standard setzen](12_einsatz.md#einsatz_standard).
