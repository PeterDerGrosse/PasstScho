# Einsatz

Im Bereich „Einsatz“ (<kbd>Strg</kbd>+<kbd>3</kbd>) ordnest du Werkzeuge aus der Bibliothek in einem Gridfinity-Bin an. Jedes Werkzeug bekommt eine Tasche in seiner Form. Dazu kommen Griffmulden, Formen ohne Foto, Beschriftungen und auf Wunsch ein farbiger Taschenboden. Heraus kommt ein Druckteil als STL, 3MF oder STEP.

Aufbau der Seite: Die Aktionsleiste hat links „Neu“, „Öffnen …“, „Speichern“, „Importieren …“ und „Standard-Bin …“, rechts den Schalter „3D-Vorschau anzeigen“, „Drucken …“ und die Hauptaktion „Exportieren …“. Links stehen wahlweise die Werkzeuge der Bibliothek oder deine gespeicherten Einsätze, in der Mitte die Draufsicht mit der Zeichenleiste, daneben die 3D-Vorschau. Der Inspektor rechts hat zwei Reiter: „Einsatz“ mit den Einstellungen des ganzen Bins und „Auswahl“ mit den Feldern des gewählten Elements. Wählst du etwas aus, springt er auf „Auswahl“, ein Klick ins Leere führt zurück.

![Leerer Einsatz](bild:einsatz_leer)

Bleibt die Maus eine Sekunde auf einer Zeile des Inspektors oder einem Knopf der Zeichenleiste, erscheint eine Hilfe-Karte mit Titel, einem Satz und einer kleinen Grafik. <kbd>F1</kbd> springt von dort zum passenden Abschnitt unten.

## Typischer Ablauf {#einsatz_ablauf}

1. „Neu“ beginnt einen leeren Einsatz.
2. Werkzeuge aus der Liste links auf die Draufsicht ziehen oder doppelklicken. Fehlt die Höhe eines Werkzeugs, fragt das Programm danach und speichert sie in der Bibliothek.
3. Mit „Größe automatisch“ wählt PasstScho die kleinste passende Größe. „Anordnen“ legt mehrere Werkzeuge platzsparend.
4. Griffmulden setzen (<kbd>G</kbd>), bei Bedarf Texte (<kbd>T</kbd>) oder Codes (<kbd>D</kbd>).
5. Unter „Taschen“ Offset, Fase und Mindeststeg prüfen.
6. „Speichern“ (<kbd>Strg</kbd>+<kbd>S</kbd>), dann „Drucken …“ oder „Exportieren …“.

![Einsatz mit der Abisolierzange](bild:einsatz_zange)

## Linke Leiste: Werkzeuge oder Einsätze {#einsatzbibliothek}

{{karte:einsatzbibliothek}}

Über der Liste links schaltest du zwischen „Werkzeuge“ und „Einsätze“ um. Die Wahl bleibt stehen, auch nach einem Neustart.

„Werkzeuge“ zeigt die Bibliothek zum Ablegen im Bin. „Einsätze“ zeigt alle gespeicherten Einsätze mit kleinem Bild, Name, Maßen und der Zahl der Werkzeuge. Gridfinity-Bins tragen „GF“ und ihre Größe in Einheiten, flache Einsätze „Flach“ und ihr Maß in mm. Der Einsatz, den du gerade bearbeitest, ist blau hinterlegt. Lange Namen sind gekürzt, den vollen Namen zeigt die Vorschau-Karte nach einer Sekunde.

Ein Doppelklick auf einen Einsatz öffnet ihn, ebenso <kbd>Enter</kbd> oder „Öffnen“ unten. Hat der offene Einsatz ungespeicherte Änderungen, fragt das Programm vorher nach. Suche und Filter gelten nur für diese Liste; der Filter kennt dieselben Punkte wie im Reiter Bibliotheken › Einsätze, dazu die Bauart.

## Werkzeuge in der Draufsicht {#einsatz_werkzeuge}

Die Draufsicht zeichnet die Werkzeugkontur orange und den Ausschnitt mit Offset grün; bei Offset 0 ist auch die Werkzeugkontur grün. Unter jeder Kontur liegt halbtransparent das Foto des Werkzeugs. <kbd>B</kbd> blendet die Fotos ein und aus, der Regler „Fotos“ in der Gruppe „Anzeige“ stellt die Deckkraft ein. Eine Legende unten links nennt die Farben.

Ein gewähltes Werkzeug verschiebst du mit der Maus oder den Pfeiltasten: 1 mm je Druck, mit <kbd>Umschalt</kbd> 0,1 mm. Oben hat es einen runden Drehgriff: Ziehen dreht es um seine Mitte in ganzen Grad und rastet an 5°-Vielfachen ein, mit <kbd>Umschalt</kbd> ohne Rasten. <kbd>Strg</kbd>+<kbd>D</kbd> dupliziert, <kbd>Entf</kbd> entfernt.

Taschen, die den Mindeststeg unterschreiten oder aus dem Bin ragen, werden rot, schon während des Ziehens und auch in der 3D-Vorschau. Ein Schild am Werkzeug und die Statuszeile nennen das Problem. Verboten ist es nicht; vor dem Export fragt das Programm nach.

Ändert sich ein Werkzeug in der Bibliothek, etwa durch ein neues Foto, fragt der Einsatz beim Öffnen, ob er den neuen Stand übernehmen soll. Werkzeuge mit altem Stand tragen „(alter Stand)“; Rechtsklick, „Stand der Bibliothek übernehmen“ holt den neuen.

## Mehrfachauswahl {#einsatz_mehrfachauswahl}

Mehrere Elemente wählst du mit einem Rahmen: auf der leeren Fläche mit der linken Maustaste ziehen. Wie in Fusion 360 zählt die Richtung. Von links nach rechts ist der Rahmen durchgezogen und wählt nur, was ganz darin liegt; ein Werkzeug zählt mit seiner Tasche samt Offset. Von rechts nach links ist er gestrichelt, dann reicht es, wenn er ein Element berührt. Im Bin mit Fächern wählt ein Klick weiter das Fach, erst Ziehen zieht den Rahmen auf. Mit <kbd>Umschalt</kbd> gibt es keinen Rahmen, dort zeichnet Ziehen an einer Wand weiter eine neue.

Gewählt werden Werkzeuge, freie Griffmulden, Formen, Texte, Codes und Zapfen. Wände, Fächer, Schnittlinien und Zonen gehören nicht dazu. Was an einem Werkzeug hängt, also Linien, Zonen, Codes und angehängte Formen, Mulden und Texte, geht mit dem Werkzeug mit.

Ein Rahmen ersetzt die bisherige Auswahl, mit <kbd>Strg</kbd> kommt er dazu. <kbd>Strg</kbd>+Klick nimmt ein einzelnes Element dazu oder wieder heraus, auch einen Code oder eine Form am Werkzeug. <kbd>Strg</kbd>+<kbd>A</kbd> wählt alles.

Ziehen an einem gewählten Element verschiebt die ganze Auswahl. Mit <kbd>Strg</kbd> an einem Werkzeug gezogen, kommt es dazu und zieht mit. Sie rastet mit ihrem gemeinsamen Hüllrechteck ein, <kbd>Alt</kbd> hält frei. Die Pfeiltasten verschieben um 1 mm, mit <kbd>Umschalt</kbd> um 0,1 mm. <kbd>Entf</kbd> entfernt alles Gewählte, <kbd>Strg</kbd>+<kbd>D</kbd> legt eine Kopie 10 mm nach rechts unten und wählt sie. Jede dieser Aktionen ist ein Schritt für Rückgängig. Ein Klick ohne Ziehen auf ein gewähltes Element wählt nur noch dieses.

Sind mehrere Elemente gewählt und nicht nur Werkzeuge, zeigt der Reiter „Auswahl · Mehrere“ die Zahl je Art mit „Duplizieren“ und „Entfernen“, und das Rechtsklickmenü bietet nur diese beiden. Drehen, Spiegeln und Ausrichten gibt es für eine solche Auswahl nicht, die Statuszeile sagt das. Zapfen werden nur mit ihrer Tasche oder Form kopiert. Sind nur Werkzeuge gewählt, bleibt alles wie gewohnt, mit Drehen, Spiegeln und „Ausrichten“.

## Gruppen {#einsatz_gruppen}

Elemente, die immer zusammen bleiben sollen, fasst du zu einer Gruppe zusammen: auswählen, dann <kbd>Strg</kbd>+<kbd>G</kbd> oder „Gruppieren“ im Rechtsklickmenü. In eine Gruppe kommen Werkzeuge, freie Griffmulden, Formen, Texte, Codes und Zapfen. Was an einem Werkzeug hängt, gehört über das Werkzeug dazu. Die Gruppe wird mit dem Einsatz gespeichert.

Um jede Gruppe steht ein gestrichelter violetter Rahmen mit 2 mm Abstand. Ein Klick auf ein Mitglied wählt die ganze Gruppe, der Rahmen wird dann durchgezogen und dicker. Ziehen und die Pfeiltasten verschieben die Gruppe als Ganzes, jeweils in einem Schritt. <kbd>Strg</kbd>+Klick nimmt die ganze Gruppe dazu oder heraus. Ein Auswahlrahmen fängt die ganze Gruppe, sobald er ein Mitglied fängt.

Mit einem Doppelklick auf ein Mitglied gehst du in die Gruppe: Dann ist nur dieses Element gewählt, mit seinen Griffen und seinem Rechtsklickmenü, und du kannst es allein verschieben. <kbd>Esc</kbd> oder ein Klick daneben wählt wieder die ganze Gruppe, ein weiterer Klick daneben hebt die Auswahl auf.

Gruppen sind flach. Gruppierst du eine Auswahl, in der schon Gruppen stecken, entsteht eine einzige neue Gruppe. Jedes Element gehört höchstens zu einer Gruppe. Bleibt nach dem Entfernen nur ein Mitglied übrig, löst sich die Gruppe auf. Zapfen bleiben Mitglied, auch wenn sie gerade nicht zu sehen sind, weil der farbige Boden nicht „als Einlage“ gedruckt wird; sie wandern mit der Gruppe. <kbd>Strg</kbd>+<kbd>Umschalt</kbd>+<kbd>G</kbd> oder „Gruppe auflösen“ löst sie von Hand, die Elemente bleiben gewählt.

<kbd>Entf</kbd> entfernt alle Mitglieder, <kbd>Strg</kbd>+<kbd>D</kbd> legt eine Kopie an, die wieder eine Gruppe ist. „Anordnen“ verschiebt eine Gruppe als festen Block und dreht sie nicht. Drehen, Spiegeln und Ausrichten gibt es für Gruppen nicht. Ein neues „Raster …“ ist gleich eine Gruppe. Die Rahmen siehst du nur in der Draufsicht, nicht in der 3D-Vorschau, im Export, im PDF oder im Vorschaubild.

## Querschnitt {#querschnitt}

{{karte:querschnitt}}

„Querschnitt“ im Kopf der 3D-Vorschau schneidet den Einsatz senkrecht auf. In der Leiste darüber wählst du „X“ oder „Y“ und schiebst die Ebene mit dem Schieber. Beim Ziehen rastet er an den Mitten der Magnetlöcher und der Taschen, mit gedrückter <kbd>Alt</kbd> läuft er frei; die Pfeiltasten gehen in Schritten von 0,1 mm. Im Feld daneben steht die Lage in mm ab dem linken bzw. vorderen Rand, dort lässt sie sich auch eintippen. Die Seite zu dir hin fällt weg, die Schnittfläche ist blau gefüllt. Geschlossene Hohlräume, etwa eingedruckte Magnete, bleiben darin als Löcher sichtbar.

Dazu öffnet sich ein kleines Fenster mit dem Schnitt maßstäblich auf einem Millimeterraster. Am Kopf ziehst du es an eine andere Stelle, an der Ecke unten rechts änderst du die Größe, das Mausrad zoomt, mit der rechten Maustaste verschiebst du den Ausschnitt, ein Doppelklick passt den Schnitt wieder ein. Unter der Maus steht die Stärke der Wand, des Bodens, des Bodens unter einem eingedruckten Magneten oder der Decke darüber. Liegt sie unter dem Mindeststeg (Wand), 1 mm (Boden) oder 0,6 mm (unter und über dem Magneten), ist sie rot. Über jeder geschnittenen Tasche zeigt eine gestrichelte Linie, wie hoch das Werkzeug darin steht: die höchste Stelle seiner Tasche, auf der es aufliegt (etwa ein Sockel; Mulden und Nuten überbrückt es), plus die Höhe aus der Bibliothek. Daneben steht das Maß bis zur Oberkante: „Überstand“, wenn es herausragt, „Senkmaß“, wenn es tiefer liegt, sonst „bündig“; ohne Höhe in der Bibliothek fehlt die Linie. „✕“ schließt das Fenster und schaltet den Querschnitt aus.

## Reiter „Einsatz“ {#einsatz_reiter}

Der Reiter „Einsatz“ hat die Gruppen „Größe und Höhe“, „Farben“, „Fuß“, „Taschen“, „Überstand und Unterseite“, „Fächer“, „Anzeige“, „Beschriftung“ und „Werkzeuge im Einsatz“. Jede Gruppe lässt sich einklappen und zeigt dann eine Kurzfassung im Kopf.

## Bauart {#einsatz_bauart}

Ganz oben im Reiter „Einsatz“ wählst du die Bauart: „Gridfinity“ ist der Bin mit Fuß, Raster und Maßen in Einheiten. „Flach“ ist ein Block mit glatter Unterseite für Schubladen ohne Grundplatte, ohne Fuß, ohne Stapellippe und ohne Überstand. Die Bauart lässt sich jederzeit umschalten, jeder Wechsel ist ein Schritt im Verlauf. Nach „Flach“ bleibt das Maß, wie es war. Zurück nach Gridfinity rundet das Programm auf ganze Einheiten und auf 7-mm-Stufen in der Höhe auf. Ein Bin mit Fächern bleibt Gridfinity. Womit neue Einsätze beginnen, stellst du in den [Optionen](16_optionen.md) unter „Standard für neue Einsätze“ ein.

Bei „Flach“ zeigt „Größe und Höhe“ das Außenmaß in mm. Mit „automatisch“ ergibt es sich aus dem Inhalt plus „Rand“ (Standard 6 mm) und wird auf ganze mm aufgerundet. Den Rand übernimmt „Als Standard setzen …“ für neue Einsätze. Ohne Haken ist das Maß ein Zielmaß, die Taschen bleiben, wo sie sind. Die Höhe ist ebenfalls in mm: ganz unten steht „automatisch“, dann gilt Boden plus tiefste Tasche, aufgerundet auf ganze mm. Darunter steht, ob der Einsatz aufs Druckbett des Standarddruckers passt, gerade oder um 90° gedreht. Ist er größer, kommt eine Warnung; exportieren geht trotzdem, teilen musst du ihn dann im Slicer.

Magnete und Schrauben gibt es auch bei „Flach“. Die Gruppe heißt dann „Magnete“, die Löcher sitzen nur in den vier Ecken, je 8 mm vom Rand, auch bei langen Seiten. Ist der Einsatz so schmal, dass zwei Löcher nebeneinander keinen Platz hätten, sitzt in dieser Richtung eines in der Mitte.

## Größe und Höhe {#einsatz_groesse}

„Größe“ ist Breite × Tiefe in Einheiten, je 1 bis 20. Mit „automatisch“ (Standard) wählt das Programm nach jeder Änderung an den Werkzeugen die kleinste Größe und rückt die Werkzeuge mittig. Beim Verschieben bleiben sie, wo du sie hingezogen hast, solange sie in den Bin passen. Ein Maß von Hand schaltet die Automatik aus.

„Höhe“ zählt in 7-mm-Einheiten. „automatisch“ nimmt die kleinste Höhe, in der die tiefste Tasche samt Boden Platz hat. Bei fester Höhe meldet die Prüfung zu tiefe Taschen.

Die Kopfzeile der 3D-Vorschau nennt Größe, Außenmaß und Druckhöhe.

### Anordnen {#anordnen}

{{karte:anordnen}}

Mit „automatisch“ bei der Größe sucht „Anordnen“ die kleinste Größe, sonst ordnet es in die eingestellte. Der Mindeststeg bleibt zwischen allen Taschen. Griffmulden, Formen und Texte an einem Werkzeug wandern mit.

Findet das Programm nichts Besseres, sagt die Statuszeile „Keine bessere Anordnung gefunden. Der Einsatz bleibt, wie er war.“ Passen die Werkzeuge bei fester Größe nicht hinein, rät sie, „Größe automatisch“ einzuschalten oder die Größe zu erhöhen.

### Stapellippe {#lippe}

{{karte:lippe}}

Die Lippe ist 4,4 mm hoch und läuft bei einem Überstand bis an dessen Außenrand. Ohne Lippe ist der Bin oben flach. Das spart etwas Höhe und Material, und erhabene Schrift auf der Oberfläche zählt dann zur Gesamthöhe. In einer Schublade mit wenig Höhe kann das den Ausschlag geben.

Einlagen werden auf die lichte Öffnung der Lippe gekürzt, damit sie sich von oben einlegen lassen, siehe [Farbiger Boden](#zweifarbig).

## Farben {#farben}

{{karte:farben}}

Gedruckt wird mit zwei Filamenten: Filament 1 ist der Grundkörper, in Filament 2 kommt alles, was farbig sein soll. Die Gruppe „Farben“ zeigt das an einer Stelle. Die Einstellungen sind dieselben wie in den Gruppen „Taschen“ und „Beschriftung“ und in den [Optionen](16_optionen.md#optionen_einsatz); was du hier änderst, steht auch dort, und umgekehrt.

- „Drucker“ nennt den Standarddrucker und ob er zweifarbig druckt. Gewählt wird er in den Optionen, der Link darunter führt dorthin. Bei einfarbigem Drucker ist „mitgedruckt“ gesperrt, „als Einlage“ geht immer.
- „Farbiger Boden“, „Farbschicht“ und „Spiel“ wie unter [Farbiger Boden](#zweifarbig) und [Spiel](#spiel). „Zapfen automatisch“ steht nur bei „Taschen“.
- „Schrift“ mit „in zweiter Farbe“ (nur bei erhaben) und „Label separat“ wie unter [Beschriftung](#einsatz_beschriftung).
- „Formen“ zählt die vertieften Formen mit farbigem Boden. „alle an“ und „alle aus“ schalten das Kästchen „Farbiger Boden“ aller vertieften Formen in einem Schritt, auch im Bin mit Fächern und in Rastern. Sockel bekommen keine Farbschicht und zählen nicht mit.

Die Kurzfassung im Kopf sagt etwa „Boden: als Einlage · Schrift: erhaben, Farbe 2 · 3 Formen farbig“, bei einfarbigem Drucker steht „einfarbig“ davor.

## Fuß {#einsatz_fuss}

Der Fuß ist das Profil unter dem Bin, das in die Grundplatte greift. Neue Einsätze haben keine Magnetlöcher; ältere Dateien ohne Angabe lesen sich weiter mit Magneten.

### Magnetlöcher {#magnete}

{{karte:magnete}}

Standard sind Ø 6,5 mm und 2,4 mm Tiefe, passend für Scheibenmagnete 6 × 2 mm. Erlaubt sind Ø 1 bis 20 mm und 0,2 bis 10 mm Tiefe. Die Grundplatte braucht dann die Variante „mit Magnetlöchern“, siehe [Grundplatte](14_grundplatte.md#grundplatte_variante).

> **Erfahrungswert:** Die Magnete hält meist ein Tropfen Kleber.

Magnet- und Schraublöcher vertragen sich nicht mit Zapfen an derselben Stelle. Was dabei wegfällt, steht unter [Zapfen](#zapfen).

### Magnete eingedruckt {#magnete_eingedrueckt}

{{karte:magnete_eingedrueckt}}

Unter „Einbau“ wählst du, wie die Magnete in den Bin kommen: „offen von unten“ wie bisher, eingeklebt in offene Löcher, oder „eingedruckt“. Dann liegt jeder Magnet in einem geschlossenen Hohlraum im Boden. Darunter bleibt „Boden darunter“ (Standard 0,6 mm), darüber eine Decke von mindestens 0,6 mm. Hohlraum und Decke liegen auf dem 0,2-mm-Schichtraster.

Der Drucker muss anhalten, bevor er die Decke druckt. Die Zeile unter „Boden darunter“ nennt die Höhe der Pause, der Export-Dialog nennt sie ebenfalls. PrusaSlicer bekommt die Pause in der 3MF mitgeliefert, sie wirkt, wenn du die Datei als Projekt öffnest. In Bambu Studio setzt du die Pause von Hand im Schichtregler der Vorschau, an der Schicht mit der genannten Höhe. Die Höhe gilt für Schichten von 0,2 mm.

**Polung:** Leg alle Magnete mit derselben Seite nach oben ein. Ein falsch herum liegender Magnet stößt den Nachbarn ab, und das merkst du erst, wenn die Decke zu ist. Am einfachsten nimmst du die Magnete als Stapel und schiebst jeweils den untersten ab.

Bei eingedruckten Magneten ist der Boden unten geschlossen. Schraublöcher gehen dann nicht, der Schalter „Schrauben“ ist gesperrt, seine Werte bleiben aber stehen und gelten wieder bei „offen von unten“.

### Schraublöcher {#schrauben}

{{karte:schrauben}}

Standard sind Ø 3 mm und 6 mm Tiefe. Erlaubt sind Ø 1 bis 10 mm und 0,5 bis 20 mm Tiefe. Zum Festschrauben braucht die Grundplatte die Variante „mit Schraubensenkungen“.

### Lochmuster {#lochmuster}

{{karte:lochmuster}}

„vier je Einheit“ ist die übliche Gridfinity-Art. „nur Ecken des Bins“ spart bei großen Bins Magnete: Ein 4 × 3-Bin braucht dann vier statt 48. Die Auswahl ist grau, solange weder Magnet- noch Schraublöcher an sind.

## Taschen {#einsatz_taschen}

Die Gruppe „Taschen“ gilt für alle Taschen des Einsatzes. „Taschentiefe“ ist Standard „Werkzeughöhe“, also die Höhe des Werkzeugs aus der Bibliothek; das Werkzeug liegt dann bündig mit der Oberkante. Unter dem Feld steht die Werkzeughöhe, mit der der Einsatz rechnet (der Stand des Werkzeugs im Einsatz), bei mehreren Werkzeugen mit verschiedenen Höhen die kleinste und die größte. Im Reiter „Auswahl“ steht unter der Tiefe des gewählten Werkzeugs dessen Höhe, so siehst du auch nach einer Änderung, was es eigentlich braucht. Hat die Bibliothek inzwischen eine andere Höhe, steht sie dahinter, etwa „Werkzeughöhe 10,0 mm · Bibliothek 14,0 mm“; ist das Werkzeug dort gelöscht, steht „nicht in der Bibliothek“. Tiefe und Offset lassen sich je Werkzeug im Reiter „Auswahl“ überschreiben; eigene Werte stehen in der Liste „Werkzeuge im Einsatz“ fett und blau, „Auf Standard“ setzt sie zurück.

### Boden {#boden}

{{karte:boden}}

Standard sind 2 mm, erlaubt 0,4 bis 20 mm. Mehr Boden macht den Bin steifer und schwerer.

### Offset {#offset}

{{karte:offset}}

Standard ist 0,5 mm je Seite, erlaubt 0 bis 5 mm.

![Offset rundum zwischen Werkzeug und Taschenwand, Draufsicht](bild:offset)

> **Erfahrungswert:** Bei glatten Werkzeugen aus Metall reichen meist 0,5 bis 1 mm. Weiche Griffe oder ein ungenaues Foto brauchen mehr. Probier im Zweifel einen kleinen Testdruck oder das [PDF 1:1](15_export_drucken.md#export_pdf) zum Auflegen.

Je Werkzeug änderst du den Offset im Reiter „Auswahl“ unter „Tasche dieses Werkzeugs“.

### Fase {#fase}

{{karte:fase}}

Standard sind 0,5 mm, erlaubt 0 bis 3 mm, im Winkel von 45°. 0 heißt keine Fase. Je Öffnung lässt sich ein eigener Wert setzen: Kante in der Draufsicht oder der 3D-Vorschau anklicken, <kbd>Strg</kbd> wählt mehrere. Der Reiter „Auswahl“ zeigt dann „Fase der Öffnung“, „Auf Standard“ verwirft den eigenen Wert. Im Rechtsklickmenü einer Kante stehen „Fase …“ und „Fase auf Standard“.

Ist die Wand flacher als die Fase, begrenzt das Programm die Fase und sagt es in der Prüfung.

### Mindeststeg {#steg}

{{karte:steg}}

Standard sind 2 mm, erlaubt 0 bis 10 mm.

> **Erfahrungswert:** Unter etwa 1,2 mm werden Stege beim Druck dünn und brechen leicht. Das hängt von Düse und Material ab.

Der Mindeststeg gilt auch beim Anordnen und beim Rasten: Zwei Taschen rasten im Abstand des Stegs aneinander, nicht auf Berührung.

### Farbiger Boden {#zweifarbig}

{{karte:zweifarbig}}

Die Auswahl hat drei Stufen:

- „aus“: kein farbiger Boden.
- „mitgedruckt“: Die zweite Düse druckt die Farbschicht im Bin. Das geht nur mit einem zweifarbigen Standarddrucker; bei einfarbigem ist die Stufe gesperrt, der Grund steht am Eintrag.
- „als Einlage“: Die Farbschicht wird ein eigenes Teil. Der Bin bekommt dort eine Vertiefung in Schichtdicke, die Einlage druckst du separat und legst sie ein. Das geht mit jedem Drucker.

„Farbschicht“ ist die Dicke, 0,2 bis 3 mm, Standard 0,6 mm. Die Schicht liegt in den Böden der Werkzeugtaschen samt ihren Zonen. Griffmulden bleiben in der Grundfarbe. Eine Form bekommt die Farbschicht nur, wenn in ihren Eigenschaften das Kästchen „Farbiger Boden“ angehakt ist, etwa der Kreis für eine Stecknuss.

Die Einstellung gilt für alle Einsätze, dieselbe steht in den [Optionen](16_optionen.md#optionen_einsatz) und im Dialog „Standard-Bin“.

Zu den Einlagen:

- Bereiche, die sich berühren, bilden ein Teil. Liegen farbige Bereiche auf verschiedenen Bodenhöhen, etwa durch Zonen oder tiefere Formen, bekommt jede Höhe eine eigene flache Einlage.
- Gedruckt wird die Einlage umgedreht, mit der Sichtseite auf dem Bett.
- Kleine Reste, in die kein Kreis von 2 mm passt, bleiben in der Grundfarbe.
- Texte und Codes im farbigen Boden kommen in die Einlage. Bei „zweifarbig gefüllt“ wird die Einlage zweifarbig: Die Schrift steht in der Grundfarbe bündig darin, das braucht einen Drucker mit zwei Farben. Bei „vertieft“ ist die Schrift von der Sichtseite in die Einlage vertieft, höchstens Farbschicht − 0,2 mm. Ist die Farbschicht dünner als 0,4 mm, wird die Schrift ausgespart. Erhabene Schrift wird wie bisher ausgespart.
- Als STL oder STEP ist eine zweifarbige Einlage einfarbig, die Schrift darin vertieft.
- Export und Drucken schreiben Einlagen in eine zweite Datei, siehe [Einlagen und Labels](15_export_drucken.md#export_einlagen).

### Werkzeuglinie {#werkzeuglinie}

Hat ein Werkzeug in der Bibliothek eine Linienebene, etwa die echte Kontur unter einer Gummiband-Tasche, druckt der Einsatz diese Kontur als Linie in den mitgedruckten Farbboden der Tasche. Die drei Zeilen stehen in der Gruppe „Taschen“ unter „Spiel“ und sind nur im Expertenmodus zu sehen:

- „Werkzeuglinie“ schaltet die Linie für alle Werkzeuge mit Linienebene ein oder aus, Standard an. Rechts daneben steht, wie viele Werkzeuge im Einsatz eine Linienebene haben.
- „Breite“ ist die Breite der Linie, Standard 1,0 mm.
- „Abstand“ ist der Einzug ab der Linienkontur nach innen, standardmäßig 1,0 mm, mindestens 0,1 mm. Ein Einzug, den die Linienebene schon in der Erfassung hat, kommt dazu: Ab der Werkzeugkante gemessen liegt die Linie um Einzug der Linienebene plus Abstand innen.

So wird gedruckt:

- „mitgedruckt“: Die Linie wird aus der Farbschicht ausgespart und bündig in der Grundfarbe gefüllt, wie Schrift im farbigen Boden.
- „als Einlage“ und „aus“: keine Linie. Die Einlage bleibt ein Stück, die Zeilen sind grau, die Werte bleiben stehen.

Zwischen den beiden Seiten der Linie bleibt immer mindestens eine Linienbreite Farbe. Wo das Werkzeug dafür zu schmal ist (unter zweimal Abstand plus dreimal Breite, mit den Standardwerten 5 mm), fehlt die Linie. An einer Spitze laufen die beiden Seiten in einem kleinen Bogen zusammen. Reststücke, die kürzer als 3 mm sind, fallen weg; ein Stück, das über eine Zonengrenze läuft, zählt dabei als Ganzes. Hat die Tasche Zonen oder Formen mit farbigem Boden auf anderer Höhe, liegt die Linie auch dort, jeweils auf ihrem Boden. Was über den farbigen Boden hinausragt, wird abgeschnitten, und Text oder Code im Boden unterbrechen die Linie.

In der Draufsicht zeigt ein dünner Strich in Lime ihre Mitte, in der 3D-Vorschau in der Grundfarbe, so wie sie gedruckt wird. Je Werkzeug lassen sich Schalter, Breite und Abstand unter „Tasche dieses Werkzeugs“ im Reiter „Auswahl“ ändern; eigene Werte stehen fett, „Auf Standard“ nimmt sie zurück. Ist die Breite kleiner als das Mindestmodul des Druckers, erscheint ein gelber Hinweis. Gedruckt wird trotzdem. Die Zeichnung (DXF, SVG, PDF) hat dafür den Layer „Linie“ mit den Kanten der Linie. Ohne mitgedruckten Farbboden zeigt er die Linienkontur des Werkzeugs zur Information.

### Spiel {#spiel}

{{karte:spiel}}

Das Spiel gilt je Seite: 0 bis 0,5 mm, Standard 0,1 mm. Die Bohrung für einen Zapfen ist Ø 2 mm plus zweimal das Spiel. Frei ist das Feld nur bei „als Einlage“ oder „Label separat“, sonst grau.

> **Erfahrungswert:** Klemmt die Einlage nach dem ersten Druck, probier 0,15 oder 0,2 mm. Fällt sie heraus, hilft weniger Spiel oder ein Zapfen.

## Überstand und Unterseite {#einsatz_ueberstand}

### Überstand {#ueberstand}

{{karte:ueberstand}}

Der Überstand ist je Seite 0 bis 41 mm, also weniger als eine Einheit; mehr wäre ein größerer Bin. Gedacht ist er für Schubladen, deren Rand nicht in ganzen Einheiten aufgeht: Der Einsatz füllt dann den Rest neben dem Raster aus.

Unter jedem Überstand wählst du die „Unterseite“:

- „Fuß“ (Standard) setzt das Fußmuster im Raster fort und schneidet es 0,25 mm vor dem Rand gerade ab. So sitzt der Einsatz in einer Teilzelle der Grundplatte.
- „flach“ endet auf Höhe der Grundplatte, etwa über einem freien Feld. Beim Druck braucht das Stützen.

Über dem Fuß ist der Überstand voll, Taschen haben darin die volle Tiefe. Im Planer schlägt „Überstand vorschlagen …“ den passenden Wert vor, siehe [Schublade](13_schublade.md#schublade_ueberstand). Exportdateien tragen „_Ueberstand“ im Namen.

## Fächer und Standard-Bin {#einsatz_faecher}

„Standard-Bin …“ in der Aktionsleiste legt einen neuen Bin an. Der Dialog fragt die Art, Größe (1 bis 20 Einheiten), Höhe, Fächer, Stapellippe, Löcher, Überstand und „Farbiger Boden“.

- Art „Fächer“: ein hohler Bin mit Trennwänden, etwa für Schrauben oder Kleinteile. Er nimmt keine Werkzeuge und Griffmulden auf, wohl aber Formen, Texte, Codes und Zapfen, siehe [Formen, Texte und Codes im Fach](#form_hoehe).
- Art „voll“: ein massiver Einsatz mit fester Größe und Höhe. In ihn setzt du Werkzeuge aus der Bibliothek, Formen und Raster, etwa Löcher für Bits.

Bei einem Bin mit Fächern zeigt die Draufsicht die Trennwände und in jedem Fach sein lichtes Maß. Ein Klick wählt eine Wand samt den fluchtenden Stücken, <kbd>Strg</kbd>+Klick nur das angeklickte Stück. Ziehen verschiebt die Wand; sie rastet auf gleiche Teilung und auf die Flucht anderer Wände, mit <kbd>Alt</kbd> frei in ganzen mm. Ein Doppelklick oder „Lage der Wand …“ fragt die lichte Weite. <kbd>Entf</kbd> entfernt die gewählte Wand. „Wand senkrecht“ und „Wand waagrecht“ in der Gruppe „Fächer“ setzen eine neue Wand per Klick ins Fach.

### Fächer gleich teilen {#faecher}

{{karte:faecher}}

„Gleich teilen …“ in der Gruppe „Fächer“ fragt x × y, je 1 bis 10. Hast du Wände von Hand geändert, fragt das Programm vorher. Kein Fach wird schmaler als 5 mm. Bei einem Einsatz ohne Fächer steht in der Gruppe nur ein Hinweis auf „Standard-Bin …“.

### Stärke der Trennwände {#trennwand}

{{karte:trennwand}}

Die Zeile „Trennwände“ im Dialog „Standard-Bin …“, bei „Gleich teilen …“ und in der Gruppe „Fächer“ stellt die Stärke aller Trennwände ein, 0,8 bis 3,0 mm, Standard 1,2 mm. Die Wände bleiben auf ihrer Mittellinie, die Fächer werden entsprechend schmaler; gleich geteilte Fächer teilt das Programm mit der neuen Stärke wieder gleich. Mit „Als Standard setzen …“ an einem Bin mit Fächern werden Stärke und Radius zum Standard für neue Standard-Bins.

### Radius der Trennwände {#wandradius}

{{karte:wandradius}}

Der Radius daneben rundet die senkrechten Kanten überall, wo zwei Trennwände aufeinanderstoßen oder eine Trennwand an die Außenwand stößt, 0 bis 10 mm. Zum Boden hin bleibt die Kante scharf, die Ecken des Innenraums behalten ihre Rundung. In ein schmales Fach passt höchstens die halbe lichte Weite; dort baut das Programm den kleineren Radius und nennt das gelb.

### Formen, Texte und Codes im Fach {#form_hoehe}

{{karte:form_hoehe}}

Im Bin mit Fächern setzt du Kreis, Rechteck, Langloch, Sechskant, „Raster …“, Text, Code und Zapfen wie im vollen Bin, auch über den Rechtsklick ins Fach. „Raster …“ legt das Raster mittig ins gewählte Fach. Griffmulde, Schnitt und Werkzeuge aus der Bibliothek bleiben gesperrt.

Die „Höhe“ einer Form zählt ab dem Fachboden: negativ vertieft, positiv erhöht als Sockel. Eine Vertiefung geht nur in den Fachboden, darunter bleiben 0,8 mm, mit „Farbiger Boden“ unter der Farbschicht. Über einem Magnet- oder Schraubloch zählen die 0,8 mm ab dessen Oberkante; bleibt kein Platz, wird die Form nicht gebaut. Ein Sockel reicht höchstens bis zur Oberkante der Trennwände. Was mehr verlangt, wird begrenzt, und ein gelber Hinweis nennt den nötigen Boden. Texte und Codes liegen auf dem Fachboden in der Ausführung des Einsatzes, mit derselben Grenze; im farbigen Boden kommen sie in die Einlage. Ein Code trägt den Namen des Einsatzes.

Jedes Element liegt ganz in einem Fach. Ein Sockel darf eine Wand berühren und verschmilzt mit ihr, höchstens bis zur Mitte der Wand. Auf der Rampe eines Scoops darf es auch nicht liegen. Sonst ist das Element rot gestrichelt und wird nicht gebaut, schon beim Ziehen; der Grund steht in der Statuszeile und in der Auswahl. Verschiebst du Wände oder teilst neu, bleiben die Elemente stehen. Beim Verschieben rasten sie auch an Mitte und Rand des Fachs.

### Scoop {#scoop}

{{karte:scoop}}

Ein Scoop ist eine gerundete Rampe zwischen Fachboden und einer Fachwand. Kleinteile wie Schrauben schiebst du mit dem Finger über sie aus dem Fach, statt sie aus der Ecke zu kratzen. Rechtsklick ins Fach, dann „Scoop“: Wand vorne, hinten, links oder rechts, „Kein Scoop“ schaltet ab, „Radius …“ fragt den Radius. Dasselbe geht auf der Seite „Fach“ im Reiter „Auswahl“.

Der Radius ist 10 mm, wenn du nichts änderst, mindestens 3 mm. Höher als das Fach oder breiter als die halbe Fachweite quer zur Wand wird er nicht: Dann baut das Programm den kleineren Radius und nennt den Grund gelb. Bleiben unter 3 mm, entfällt der Scoop.

Teilst du ein Fach mit Scoop von Hand, behält die Hälfte an der Scoop-Wand ihn; läuft die neue Wand quer zur Scoop-Wand, behalten ihn beide Hälften. „Gleich teilen …“ entfernt alle Scoops und fragt vorher. Auf der Rampe darf nichts liegen: Ein Zapfen dort entfällt, Formen, Texte und Codes werden rot gestrichelt und nicht gebaut. Bei farbigem Boden liegt unter der Rampe keine Farbschicht, die Einlage endet an ihrem Fuß.

Auch ein vertieftes Rechteck bekommt einen Scoop, im vollen Bin frei oder an einer Tasche und im Bin mit Fächern: auf der Seite „Form“ im Reiter „Auswahl“ in der Zeile „Scoop“ oder per Rechtsklick auf das Rechteck. Die Wand ist eine Seite des Rechtecks, „vorne“ die Seite, die ohne Drehung vorne liegt; drehst du das Rechteck, dreht die Rampe mit. Höher als die Form tief ist (an einer Tasche: als die Stufe unter dem Taschenboden) oder breiter als ihre halbe Weite quer zur Wand wird der Radius nicht. Die Fase der Öffnung läuft auch an der Scoop-Seite herum; dafür endet die Rampe knapp unter der Fase, fehlt ihr mehr als 1 mm, sagt es ein gelber Hinweis. Der farbige Boden der Form endet vor der Rampe. Stellst du das Rechteck auf erhöhend, bleibt der Scoop gespeichert, wird aber nicht gebaut; „keiner“ schaltet ihn ab. Kreis, Langloch und Sechskant haben keinen.

## Beschriftung {#einsatz_beschriftung}

Die Gruppe „Beschriftung“ legt die Ausführung aller Texte und Codes des Einsatzes fest:

- „vertieft“: Tiefe 0,2 bis 3 mm.
- „zweifarbig gefüllt (bündig)“: Die Schrift ist mit der zweiten Farbe gefüllt und schließt bündig ab. In der 3MF ist sie ein eigenes Teil „Farbe“.
- „erhaben“: Höhe 0,2 bis 2 mm, wahlweise „in zweiter Farbe“.

Ein neuer Einsatz beginnt mit „zweifarbig gefüllt (bündig)“ und 0,2 mm, bei einfarbigem Standarddrucker mit „vertieft“ und 0,6 mm. Reicht der Platz über dem Fuß nicht für die volle Tiefe, sagt ein gelber Hinweis, auf wie viel sie begrenzt ist.

Texte und Codes selbst setzt du mit der Zeichenleiste, siehe [Text](#text) und [Code](#code).

### Label separat {#label_separat}

{{karte:label_separat}}

Der Bin bekommt je Text oder Code eine flache Tasche, 1,2 mm tief, mit gerundeten Ecken und 1 mm Rand um die Schrift. Das Label ist ein Plättchen, um das Spiel kleiner als die Tasche, oben bündig mit dem Bin. Die Schrift steht um die eingestellte Tiefe erhaben darauf.

Auf einem einfarbigen Drucker bekommt das Label einen Farbwechsel dort, wo die Schrift beginnt. Auf einem zweifarbigen Drucker liegen Platte und Schrift auf den beiden Filamenten. Labels und Einlagen kommen in dieselbe zweite Datei, siehe [Einlagen und Labels](15_export_drucken.md#export_einlagen).

„Label separat“ ist unabhängig vom farbigen Boden. Es lohnt sich zum Beispiel, wenn du die Schrift in einer anderen Farbe willst, aber nur einen einfarbigen Drucker hast.

### Als Standard setzen {#einsatz_standard}

{{karte:einsatz_standard}}

Der Knopf „Als Standard setzen …“ steht unter der Gruppe „Beschriftung“, dazu im Rechtsklickmenü der leeren Draufsicht. Er öffnet einen Dialog mit einem Kästchen je Einstellung: Stapellippe, Löcher, Boden, Taschentiefe, Offset, Fase, Mindeststeg, Schrift und „Label separat“. Jede Zeile zeigt den Wert, darunter „bisher …“, wenn der Standard anders war. „Alle“ und „Keine“ schalten die Kästchen zusammen, „Übernehmen“ macht nur das Angehakte zur Vorgabe.

Neue Einsätze, „Neuer Einsatz aus Erfassung“ und Standard-Bins beginnen damit. Gespeicherte Einsätze ändern sich nicht. Bei einem Bin mit Fächern sind nur Lippe, Löcher, Boden und Trennwände frei, ohne Fächer sind die Trennwände gesperrt. Den eingebauten Standard stellt „Standard zurücksetzen …“ in den [Optionen](16_optionen.md#optionen_einsatz) wieder her.

## Reiter „Auswahl“ {#einsatz_auswahl}

Der Reiter „Auswahl“ zeigt die Felder des gewählten Elements: Werkzeug, Griffmulde, Form, Zone, Schnittlinie, Text, Code, Zapfen, Wand oder die Kante einer Öffnung. Beim Werkzeug sind das Lage, Drehung, „Spiegeln“, „Tasche dieses Werkzeugs“ mit Tiefe, Offset und, bei einem Werkzeug mit Linienebene, der [Werkzeuglinie](#werkzeuglinie), „Als Standard des Werkzeugs speichern“, „Duplizieren“ und „Entfernen“.

„Als Standard des Werkzeugs speichern“ schreibt die Formen, Schnittlinien, Zonen und Texte dieses Werkzeugs in die Bibliothek. Beim nächsten Platzieren kommen sie als Kopie mit. Ein vorhandener Standard wird nach Rückfrage ersetzt.

### Lage {#lage}

{{karte:lage}}

„Lage x“ und „Lage y“ stehen auf 0,1 mm genau, x nach rechts, y nach oben. Die Pfeiltasten verschieben um 1 mm, mit <kbd>Umschalt</kbd> um 0,1 mm. Sind mehrere Werkzeuge gewählt, hat das Rechtsklickmenü ein Untermenü „Ausrichten“, siehe [Raster und Ausrichten](#einsatz_rastung).

### Drehung {#drehung}

{{karte:drehung}}

Im Feld „Drehung“ steht der Winkel in Grad, gegen den Uhrzeigersinn. Die Knöpfe „↺ 90°“ und „↻ 90°“ drehen um 90°. Am Drehgriff in der Draufsicht dreht das Werkzeug in ganzen Grad und rastet an 5°-Vielfachen ein, mit <kbd>Umschalt</kbd> ohne Rasten. Formen, Texte, Linien und Zonen am Werkzeug drehen mit.

### Spiegeln {#spiegeln}

{{karte:spiegeln}}

Das Foto zeigt das Werkzeug von oben. Liegt es in der Schublade mit der anderen Seite nach oben, etwa eine Zange mit gebogenem Griff, muss die Tasche gespiegelt sein. Anordnen spiegelt nie von selbst.

## Zeichenleiste {#einsatz_zeichenleiste}

Die Zeichenleiste steht senkrecht oben links in der Draufsicht: „Auswahl“, „Griffmulde“, Kreis, Rechteck, Langloch, Sechskant, „Raster …“, „Schnitt“, „Text“, „Code“ und, nur bei „als Einlage“, „Zapfen“. Ein zweiter Klick auf denselben Knopf oder <kbd>Esc</kbd> beendet das Werkzeug. Solange eins läuft, stehen seine Bedienschritte in der Statuszeile.

Ist ein Zeichenwerkzeug aktiv und liegt ein Griff unter der Maus, geht der Griff vor: Ziehen dreht oder verschiebt, statt ein neues Element anzulegen.

### Griffmulde (G) {#griffmulde}

{{karte:griffmulde}}

Gezogen entsteht eine längliche Mulde von A nach B, ein Klick setzt eine runde. Im Reiter „Auswahl“ stehen „Breite“, „Länge“ (0 heißt rund), „Winkel“, „Tiefe“ und „Rundung“. Die Tiefe ist Standard „wie Tasche“; frei geht sie bis knapp über den Boden. „Zurücksetzen“ nimmt wieder die Tiefe der Tasche. Eine längliche Mulde hat einen Drehgriff, der sie um ihre Mitte dreht.

Eine Mulde an einem Werkzeug wandert mit ihm. Bleibt neben der Mulde ein Steg schmaler als die doppelte Rundung, trägt das Programm ihn im Körper gerade ab, wie es die Draufsicht zeigt. Mulden bleiben im farbigen Boden in der Grundfarbe.

### Kreis (K) {#kreis}

{{karte:kreis}}

Ein Klick setzt Ø 10 mm. Für viele gleiche Löcher, etwa Bits, ist „Raster …“ bequemer: Es legt in einem Schritt Spalten × Reihen gleicher Formen an, mit Spiel und Steg dazwischen. Vorbelegt sind zehn Sechskante mit 6,35 mm für 1/4"-Bits. Das neue Raster ist eine [Gruppe](#einsatz_gruppen), die du bei Bedarf auflöst.

Für alle Formen gilt: Liegt die Mitte über einem Werkzeug, hängt die Form an ihm und wandert mit. Ihre „Höhe relativ“ zählt dann ab dem Taschenboden, negativ tiefer, positiv als Sockel. Ohne Werkzeug darunter liegt die Form frei, zählt ab der Oberkante, bekommt oben die Fase und geht nur nach unten. Im Bin mit Fächern zählt sie ab dem Fachboden und darf auch erhöhen, siehe [Formen, Texte und Codes im Fach](#form_hoehe). Die Draufsicht färbt Formen nach Tiefe. Reicht eine Form zu tief oder ein Sockel über die Oberkante, wird sie begrenzt und gelb gestrichelt.

Der Griff in der Mitte verschiebt, der an der Ecke ändert die Größe, der Knauf darüber dreht in ganzen Grad und rastet an 5°-Vielfachen ein (<kbd>Umschalt</kbd> ohne Rasten).

### Rechteck (E) {#rechteck}

{{karte:rechteck}}

Aufgezogen wird von Ecke zu Ecke, ein Klick setzt 20 × 10 mm. Im Reiter „Auswahl“ stehen die Maße auf 0,1 mm, „Ecken“ (Eckenradius, höchstens die halbe kürzere Seite), „Seiten gleich“, Drehung und Höhe. Ein Rechteck an einem Werkzeug eignet sich etwa für den Vierkant einer Ratsche, der tiefer sitzt als der Rest.

### Langloch (O) {#langloch}

{{karte:langloch}}

Aufgezogen wird von Ecke zu Ecke, ein Klick setzt 20 × 8 mm. Die Enden sind immer halbrund. Gedreht wird es wie das Rechteck.

### Sechskant (H) {#sechskant}

{{karte:sechskant}}

Aufgezogen wird von der Mitte zur Flanke, ein Klick setzt die Schlüsselweite 6,35 mm für 1/4"-Bits. Das Maß ist die Schlüsselweite (SW), die Flanken liegen links und rechts. Für einen Bit-Halter gib im Raster-Dialog etwas Spiel dazu, Standard sind 0,2 mm, also 6,55 mm.

### Schnittlinie (L) {#schnitt}

{{karte:schnitt}}

Klicks setzen Punkte, Doppelklick, <kbd>Enter</kbd> oder Rechtsklick beendet die Linie, <kbd>Esc</kbd> bricht ab. Rechts-Ziehen verschiebt dabei weiter die Ansicht.

Die Punkte rasten auf die Ecken der grünen Ausschnittkontur und auf Anfang, Mitte und Ende von Bögen. Stücke, die höchstens 2° von waagrecht oder senkrecht abweichen, richten sich aus; ein Schild nennt etwa „waagrecht · 45 mm“. <kbd>Alt</kbd> schaltet Fang und Ausrichtung ab. Ein Ende in der Tasche läuft in der Rechnung geradeaus bis zur ersten Kante. Erreicht die Linie die Tasche nicht, bleibt sie rot gestrichelt und ohne Wirkung.

Danach wählt ein Klick auf einen Teil der Tasche diesen als Zone. Im Reiter „Auswahl“ steht dann „Höhe relativ“: positiv als höhere Auflage, etwa für einen Griff, negativ tiefer. Formen gelten vor Zonen. Linien und Zonen wandern mit dem Werkzeug. <kbd>Esc</kbd> geht von der Zone zurück zum Werkzeug, <kbd>Entf</kbd> entfernt Linie oder Zone.

### Text (T) {#text}

{{karte:text}}

Ein neuer Text trägt den Namen des nächsten Werkzeugs, das Textfeld hat sofort den Fokus mit markiertem Inhalt. Höchstens zwei Zeilen; <kbd>Strg</kbd>+<kbd>Enter</kbd> übernimmt. „Großbuchstabenhöhe“ geht von 4 bis 20 mm. Am Drehgriff dreht der Text in 15°-Schritten, mit <kbd>Alt</kbd> oder <kbd>Umschalt</kbd> frei.

„Schrift“ wählt je Text eine installierte TrueType- oder OpenType-Schrift, Vorgabe ist Atkinson Hyperlegible Bold. Die Liste entsteht beim ersten Aufklappen und braucht dafür ein paar Sekunden. Fehlt eine Schrift auf dem Rechner, steht sie als „Name (fehlt)“ da, gesetzt wird dann mit Atkinson.

Wie die Schrift gedruckt wird, steht unter [Beschriftung](#einsatz_beschriftung). Liegt ein Text über einer Kante zwischen zwei Ebenen, fallen Zeichen weg; die Prüfung sagt, wie viele.

### Code (D) {#code}

{{karte:code}}

Der Code trägt Hersteller und Artikelnummer aus dem Katalog des Werkzeugs, je Feld eine Zeile. Ohne Katalogdaten bleibt er leer, die Prüfung nennt das fehlende Feld. Eine Handykamera liest den gedruckten Code.

Die Kante steht auf „automatisch“: die kleinste, die Inhalt und Mindestmodul des Druckers zulassen, 5 bis 60 mm. Eine Änderung von Hand schaltet das ab. Ist der Code zu klein für das Mindestmodul, wird er rot und die Prüfung nennt die nötige Größe. Das Mindestmodul stellst du je Drucker in den [Optionen](16_optionen.md#optionen_drucker) ein, Standard 1,0 mm.

### Zapfen (Z) {#zapfen}

{{karte:zapfen}}

Das Werkzeug „Zapfen“ gibt es nur bei „Farbiger Boden: als Einlage“. Ein Zapfen ist Ø 2 mm und 1 mm hoch; im Bin entsteht darunter eine Bohrung, Ø 2 mm plus zweimal Spiel, 1,2 mm tief. Im Bin mit Fächern steht es zusätzlich im Rechtsklick eines Fachs. Ein Klick setzt nur dann einen Zapfen, wenn er dort erlaubt ist; sonst setzt er nichts, und die Statuszeile nennt den Grund. Der Modus bleibt bis <kbd>Esc</kbd>.

„Zapfen automatisch“ in der Gruppe „Taschen“ setzt je Einlage zwei Zapfen möglichst weit auseinander und ersetzt die vorhandenen. Bei sehr kleinen Einlagen kommt einer in die Mitte oder keiner.

Erlaubt ist ein Zapfen, wenn seine Bohrung ganz in einem farbigen Bereich innerhalb der Stapellippe liegt. Er entfällt, wenn sie ein Magnet- oder Schraubloch oder vertiefte bzw. ausgesparte Schrift trifft oder zu wenig Boden darunter bleibt. Unter zweifarbig gefüllter Schrift darf er sitzen. Die Draufsicht zeigt ihn dann rot gestrichelt, ein Klick darauf nennt den Grund. Sitzt er knapp am Rand der Einlage, kommt ein Hinweis.

Zapfen verschiebst du wie andere Elemente, <kbd>Entf</kbd> entfernt sie. Bei einer anderen Stufe des farbigen Bodens sind sie ausgeblendet, nicht gelöscht.

## Raster und Ausrichten {#einsatz_rastung}

Werkzeuge, Formen, Texte, Codes, Griffmulden und Zapfen rasten beim Verschieben und Anlegen ein, mit gedrückter <kbd>Alt</kbd>-Taste nicht. Bezug ist das Hüllrechteck des Elements, beim Werkzeug die Tasche mit Offset.

Die Leiste unter der Draufsicht hat vier Schalter mit Symbolen. Beim Ziehen zeigt eine grüne gestrichelte Linie, woran das Element gerade einrastet: ein Kreis an einer Mitte, ein Quadrat an einer Kante. Sind alle Schalter aus, ist alles frei. Die Einstellungen gelten je Rechner. Im Bin mit Fächern rastet die Mitte zusätzlich an der Fachmitte (mit „Mittellinien“), die Kanten am Fachrand (mit „Fluchten“).

Sind mehrere Werkzeuge gewählt, hat das Rechtsklickmenü ein Untermenü „Ausrichten“ mit „Links bündig“, „Rechts bündig“, „Oben bündig“, „Unten bündig“, „Mitten auf gleiche Höhe“, „Mitten übereinander“ sowie ab drei Werkzeugen „Waagrecht gleichmäßig verteilen“ und „Senkrecht gleichmäßig verteilen“. Jedes ist ein Schritt für <kbd>Strg</kbd>+<kbd>Z</kbd>.

### Raster {#rast_raster}

{{karte:rast_raster}}

Zur Wahl stehen 1, 2, 2,5, 5 und 10 mm sowie 42/2, 42/3, 42/4 und 42/6, Standard 5 mm. Bei Raster an zeigt die Draufsicht es als feine Punkte, und die Mitte springt immer auf den nächsten Punkt. Fluchten, Mittellinien und Abstände gehen vor, wenn sie höchstens einen halben Rasterschritt entfernt sind. x und y rasten unabhängig.

Der Größengriff einer Form legt die Kante auf eine Rasterlinie, solange die Form um ein Vielfaches von 90° gedreht ist. Beim Kreis und Sechskant gehen Durchmesser und Schlüsselweite in Rasterschritten, mit <kbd>Umschalt</kbd> in 0,5 mm.

### Fluchten {#rast_fluchten}

{{karte:rast_fluchten}}

Eine Flucht greift, sobald die Kante oder Mitte höchstens 8 Pixel auf dem Bildschirm entfernt ist. Zwei Taschen halten dabei den Mindeststeg. Der Rand des Bins ist keine Einrastart. Fluchten bleiben auch bei „Größe automatisch“ frei.

### Mittellinien {#rast_mitte}

{{karte:rast_mitte}}

Nützlich, um ein einzelnes Werkzeug oder einen Text genau mittig zu setzen. Bei Überstand liegen die Mittellinien in der Mitte der Grundfläche, nicht des ganzen Bins.

### Gleiche Abstände {#rast_abstaende}

{{karte:rast_abstaende}}

Gut für eine Reihe Schraubendreher: Den ersten Abstand legst du von Hand fest, die nächsten rasten auf denselben Wert. Für eine fertige Reihe ist „Waagrecht gleichmäßig verteilen“ im Rechtsklickmenü schneller. Gleiche Abstände bleiben auch bei „Größe automatisch“ frei.

## 3D-Vorschau {#einsatz_vorschau}

Die 3D-Vorschau zeigt den fertigen Bin und folgt einer Änderung nach etwa 0,1 bis 0,5 s; beim ersten Start dauert es einige Sekunden länger. Ein Einsatz mit Überstand braucht nach einer neuen Größe länger.

![3D-Vorschau](bild:einsatz_3d)

Linke Maustaste dreht, das Mausrad zoomt, die rechte Maustaste verschiebt. Doppelklick oder „Zurücksetzen“ im Kopf zeigt wieder die Startansicht. Ein Klick auf eine Kante wählt die Öffnung, etwa für eine eigene Fase. Der Schalter „3D-Vorschau anzeigen“ in der Aktionsleiste blendet die Vorschau aus; die Draufsicht bekommt dann die ganze Breite, und es wird nicht gerechnet.

Taschenböden sind nach Tiefe gefärbt, Einlagen und Labels in der zweiten Farbe.

## Speichern, öffnen, importieren {#einsatz_speichern}

„Speichern“ (<kbd>Strg</kbd>+<kbd>S</kbd>) legt den Einsatz als JSON im Ordner `Einsätze` des Hauptordners ab, mit Vorschaubild und einer STEP-Datei daneben. „Öffnen …“ holt einen Einsatz von dort. „Importieren …“ kopiert eine Einsatz-Datei von außerhalb in den Ordner und öffnet sie.

Schließt du das Programm mit einem ungespeicherten Einsatz, fragt es „Speichern“, „Verwerfen“ oder „Abbrechen“. <kbd>Strg</kbd>+<kbd>Z</kbd> nimmt jeden Schritt im Einsatz zurück.

Drucken und Exportieren stehen in [Export und Drucken](15_export_drucken.md).
