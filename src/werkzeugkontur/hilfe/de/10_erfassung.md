# Erfassung

In der Erfassung wird aus einem Foto der maßhaltige Umriss eines oder mehrerer Werkzeuge. Den Umriss übernimmst du in die Bibliothek, legst ihn direkt in einen neuen Einsatz oder exportierst ihn als DXF oder SVG, etwa für Fusion 360.

Aufbau der Seite: In der Mitte liegt das Foto, links daneben die Werkzeugleiste mit „Zeiger“, „Pinsel“, „Messen“, „Kontur“ und „Spiegeln“. Rechts führt der Inspektor in drei Schritten durch „Maßstab“, „Erkennung“ und „Kontur“, darunter steht die Liste „WERKZEUGE IM BILD“ und ganz unten die Fußleiste mit Übernahme und Export.

Ein typischer Ablauf:

1. „Bild öffnen“ (<kbd>Strg</kbd>+<kbd>O</kbd>) oder ein jpg- oder png-Foto auf die Fläche ziehen.
2. Im Schritt „Maßstab“ den Bezug prüfen.
3. Im Schritt „Erkennung“ prüfen, ob alle Werkzeuge vollständig orange hinterlegt sind.
4. Im Schritt „Kontur“ den Umriss einstellen.
5. Namen vergeben und „In Bibliothek übernehmen“.

![Leere Erfassung](bild:erfassung_start)

## Foto öffnen {#erfassung_oeffnen}

Ohne Bild zeigt die Erfassung die Fläche „Foto eines Werkzeugs öffnen“ mit dem Knopf „Bild öffnen“. Ein Foto lässt sich auch aus dem Explorer darauf ziehen. Den Bezug kannst du schon vorher wählen; „Erkennung“ und „Kontur“ sind bis zum ersten Bild gesperrt.

Nach dem Öffnen tastet PasstScho die Empfindlichkeit für dieses Bild ab und stellt sie selbst ein. Das dauert gut eine Sekunde, die Statuszeile nennt den Wert. Danach rechnet die Erkennung bei jeder Änderung live: erst grob, und 300 ms nachdem du nichts mehr bewegst, fein. Bis dahin steht „· grob“ hinter den Angaben.

## Maßstab und Bezug {#erfassung_massstab}

Im Schritt „Maßstab“ legt „Bezug“ fest, woher Maßstab und Entzerrung kommen.

![Schritt „Maßstab“](bild:erfassung_bezug)

### Bezug {#erfassung_bezug}

{{karte:erfassung_bezug}}

„DIN-A4-Blatt (weiß)“: Maßstab und Perspektive kommen aus den vier Blattecken. Das Blatt muss ganz im Bild sein. Eine leicht schräge Aufnahme wird dabei gerade gerechnet.

„Kalibrierquadrat, ohne Entzerrung“: Nur der Maßstab kommt aus dem Quadrat, das Foto bleibt, wie es ist. Das passt, wenn das Blatt nicht ganz im Bild ist, wie beim Beispiel mit der Abisolierzange. Das Foto muss dann senkrecht von oben aufgenommen sein.

„Eigener Maßstab“: Der Maßstab kommt aus einer Strecke, die du im Bild über ein Lineal ziehst. Siehe [Eigener Maßstab](#eigener_massstab).

### Quadrat Sollmaß {#erfassung_sollmass}

{{karte:erfassung_sollmass}}

Standard sind 50 mm. Beim Kalibrierquadrat bestimmt das Sollmaß den Maßstab, bei A4 ist es nur der Vergleichswert für die Kontrolle.

Bezug und Sollmaß gehören zum Foto. „Alles zurücksetzen“ lässt sie stehen.

### Kalibrierquadrat als Kontrolle {#erfassung_kontrolle}

{{karte:erfassung_kontrolle}}

Der Schalter heißt „Kalibrierquadrat als Kontrolle messen“. Sinnvoll ist er beim Bezug A4 oder beim eigenen Maßstab, wenn zusätzlich ein Quadrat im Bild liegt. Beim Bezug „Kalibrierquadrat, ohne Entzerrung“ ist er immer an und gesperrt, dort liefert das Quadrat ja den Maßstab.

### Eigener Maßstab {#eigener_massstab}

{{karte:eigener_massstab}}

Den eigenen Maßstab nimmst du, wenn kein Kalibrierquadrat zur Hand ist und die Blattecken nicht ins Bild passen, aber ein Lineal oder Maßband. Wie das Foto dafür aussehen soll, steht unter [Lineal für den eigenen Maßstab](03_fotografieren.md#foto_lineal).

So gehst du vor:

1. Unter „Bezug“ „Eigener Maßstab“ wählen. Das Messwerkzeug startet im Modus „Bezugsstrecke“.
2. Im Bild eine Linie über das Lineal ziehen, von einem Teilstrich zu einem anderen, möglichst weit auseinander.
3. Im Schritt „Maßstab“ in „Länge der Strecke“ die echte Länge in mm eintragen, etwa 200 mm.

![Bezugsstrecke diagonal über das Kalibrierquadrat, mit Lupe am Endpunkt](bild:massstab_eigener)

Die Strecke bleibt in eigener Farbe im Bild. Ihre Endpunkte lassen sich verschieben; beim Ziehen erscheint neben dem Mauszeiger eine Lupe mit Fadenkreuz. Die Pfeiltasten verschieben den gewählten Endpunkt um ein Pixel. Jede Änderung rechnet den Maßstab neu und ist ein Schritt für <kbd>Strg</kbd>+<kbd>Z</kbd>.

Zur Genauigkeit: Das Programm nennt die Unsicherheit in Prozent, gerechnet aus einem Pixel Fehler an der Länge der Strecke. Ist die Strecke kürzer als ein Drittel der Bildbreite, rät ein Hinweis zu einer längeren. Ein Beispiel: Bei 2000 Pixeln über 200 mm ist ein Pixel 0,05 % der Länge, bei 200 Pixeln schon 0,5 %, also 1 mm auf 200 mm.

Grenzen: Der eigene Maßstab gilt gleich in x und y. Er entzerrt nichts und dreht nichts, deshalb muss das Foto senkrecht von oben aufgenommen sein. Die Erkennung braucht weiter eine helle Unterlage. Liegt zusätzlich ein Kalibrierquadrat im Bild, zeigt es als Kontrolle sein Maß und die Abweichung.

Strecke und Länge gehören zum Foto wie das Sollmaß des Quadrats. Sie stehen im Verlauf, sind beim [Neu erfassen](#erfassung_neu_erfassen) wieder da und bleiben bei „Alles zurücksetzen“.

Hast du schon mit „Messen“ eine Strecke über das Lineal gezogen, geht es auch so: Rechtsklick auf die Messstrecke, „Als Bezugsstrecke verwenden …“. Das schaltet auf „Eigener Maßstab“ und fragt nach der Länge.

## Erkennung {#erfassung_erkennung}

Der Schritt „Erkennung“ trennt die Werkzeuge vom Papier. Im Kopf steht, wie viele Objekte gefunden wurden. Erkannte Werkzeuge sind im Bild orange hinterlegt.

![Erkannte Abisolierzange](bild:erfassung_erkannt)

„Erkennen (F5)“: Rechnet sofort fein. Nötig ist das selten, weil die Regler von selbst rechnen.

### Empfindlichkeit {#erfassung_empfindlichkeit}

{{karte:erfassung_empfindlichkeit}}

Hoch gestellt zählen auch schwache Kanten, dunkelgraue und leicht farbige Flächen als Werkzeug, niedrig nur deutliche Kanten und fast schwarze Flächen. Den Startwert sucht PasstScho beim Öffnen: Es probiert den Regler durch und nimmt die Mitte des Bereichs, in dem sich Zahl und Fläche der Werkzeuge kaum ändern. Danach änderst nur noch du ihn.

### Erweiterte Einstellungen {#erfassung_erweitert}

Unter „Erweiterte Einstellungen“ (eingeklappt) liegen die selteneren Regler: „Lücken schließen“, „Helligkeitsbereich als Werkzeug“, „Innenkonturen (Löcher) ausgeben“ und „Einstellungen auf alle Objekte übertragen“.

### Lücken schließen {#erfassung_luecken}

{{karte:erfassung_luecken}}

Die Erkennung flutet das Papier vom Rand aus; was die Flut nicht erreicht, ist Werkzeug. Hat die Kante eines Werkzeugs eine Lücke, etwa weil eine Spiegelung so hell ist wie Papier, läuft die Flut hinein und das Stück fehlt. Der Regler schließt solche Lücken bis zur eingestellten Breite, bei „Aus“ gar nicht.

### Helligkeitsbereich als Werkzeug {#erfassung_helligkeit}

{{karte:erfassung_helligkeit}}

Die Leiste reicht von Schwarz bis 110 % der Papierhelligkeit. **Erfahrungswert:** Chrom liegt meist bei 50 bis 80 %, schwarze Griffe unter 30 %, Schatten und Spiegelungen über 80 %. Fahnen ziehen setzt die Grenzen, im Band ziehen verschiebt den Bereich. Bequemer ist der Knopf „Pipette“ in der Zeile „Bereich“: Im Bild mit gedrückter Maustaste über die Stelle streichen, die dazugehören soll, und der Bereich passt sich an. <kbd>Esc</kbd> bricht ab.

### Innenkonturen (Löcher) ausgeben {#erfassung_innen}

{{karte:erfassung_innen}}

Ein Loch sieht für die Erkennung aus wie Papier, ein helles Display aber auch. Deshalb ist das ein Schalter und keine Automatik.

### Einstellungen auf alle Objekte übertragen {#erfassung_uebertragen}

{{karte:erfassung_uebertragen}}

Der Knopf ist frei, wenn ein Werkzeug gewählt ist und mindestens zwei erkannt sind. Ein Klick ist ein Schritt im Verlauf.

### Regler je Werkzeug {#erfassung_eigene_regler}

Ohne Auswahl gelten die Regler unter „Erkennung“ und „Kontur“ für alle Werkzeuge. Klickst du ein Werkzeug an, gelten sie nur noch für dieses. Der Titel des Schritts nennt es dann, etwa „Erkennung (Zange, eigene Regler)“, und die Karte in der Liste trägt „· eigene Regler“. So bekommt ein glänzender Schraubendreher einen anderen Helligkeitsbereich als die Zange daneben.

### Pinsel {#erfassung_pinsel}

{{karte:erfassung_pinsel}}

Wähle links den „Pinsel“ (<kbd>B</kbd>). „Korrekturen anzeigen“ in der Leiste unter dem Bild zeigt die Striche halbtransparent.

Die Pinselstriche werden als `Name.korrektur.png` neben dem Foto gespeichert und beim nächsten Öffnen wieder geladen.

#### Pinselgröße {#erfassung_pinselgroesse}

{{karte:erfassung_pinselgroesse}}

Der Regler steht oben links über dem Bild, solange der Pinsel gewählt ist, und reicht von 0,2 bis 4 mm.

## Kontur {#erfassung_kontur}

Der Schritt „Kontur“ macht aus der erkannten Fläche den Umriss, der später die Tasche wird.

![Fertige Kontur](bild:erfassung_kontur)

### Umriss vereinfachen {#erfassung_umriss}

{{karte:erfassung_umriss}}

Standard sind 5 mm, höchstens 60 mm. Gefüllt wird, wo eine Kreisscheibe dieser Breite von außen nicht hineinpasst; Vorsprünge bleiben. Teile, die näher beieinander liegen als der Wert, bekommen einen gemeinsamen Umriss. So wird aus einem Satz Innensechskantschlüssel ein Umriss ohne die Spalte dazwischen.

### Toleranz {#erfassung_toleranz}

{{karte:erfassung_toleranz}}

Standard sind 0,5 mm, der Regler reicht bis 2 mm. Kleinere Werte ergeben sehr viele Punkte.

### Offset {#erfassung_offset}

{{karte:erfassung_offset}}

Der Offset reicht bis 2 mm und wirkt auf den Export, etwa für eigene CAD-Modelle. Innenkonturen werden um denselben Wert kleiner. Nur eine im Feinschliff angepasste Kontur wird so in die Bibliothek übernommen, wie sie ist, samt dem Offset, der dabei galt; die Bibliothek zeigt das als „Hand-Kontur“ an.

### Darstellung {#erfassung_darstellung}

{{karte:erfassung_darstellung}}

„Geometrie“ ist Standard: Schäfte werden eine Linie, Griffe und Rundungen Bögen. An Ecken kann die Geometrie bis zur doppelten Toleranz abweichen. Während du einen Regler ziehst, zeigt die Vorschau vorläufig das Polygon.

## Werkzeugleiste und Maus {#erfassung_werkzeugleiste}

Links neben dem Bild stehen fünf Werkzeuge: „Zeiger“ (<kbd>V</kbd>), „Pinsel“ (<kbd>B</kbd>, siehe [Pinsel](#erfassung_pinsel)), „Messen“ (<kbd>M</kbd>), „Kontur“ (<kbd>F</kbd>, der Feinschliff) und „Spiegeln“ (<kbd>S</kbd>, der Symmetrie-Modus, siehe [Symmetrie](#erfassung_symmetrie)).

Das Mausrad zoomt um die Stelle unter dem Mauszeiger, Ziehen mit der rechten Maustaste verschiebt das Bild. Ein Klick auf den Prozentwert unten passt das ganze Bild ein.

### Zeiger {#erfassung_zeiger}

{{karte:erfassung_zeiger}}

Ziehen verschiebt das Bild. Ein Klick aufs Papier hebt die Auswahl auf.

### Messen {#erfassung_messen}

{{karte:erfassung_messen}}

Mehrere Strecken bleiben stehen, auch beim Neurechnen. Das Menü auf einer Strecke bietet „Messung entfernen“ und „Als Bezugsstrecke verwenden …“, siehe [Eigener Maßstab](#eigener_massstab). Messungen stehen nicht im Verlauf.

### Feinschliff {#erfassung_feinschliff}

{{karte:erfassung_feinschliff}}

Als letzter Schritt vor der Übernahme lässt sich der Umriss von Hand nachziehen. Wähle „Kontur“ (<kbd>F</kbd>) und klick das Werkzeug an. Auf jedem Eckpunkt sitzt dann ein Marker:

- Marker ziehen verschiebt den Punkt.
- Doppelklick auf die Linie fügt einen Punkt ein.
- Rechtsklick auf einen Marker entfernt ihn.

Ein Stück der Kontur lässt sich auch zum Kreisbogen biegen. Fährst du mit der Maus über die Linie, erscheint in der Mitte des Stücks eine Raute. Zieh an ihr, und der Bogen läuft durch Anfang, Mauszeiger und Ende des Stücks, höchstens bis zum Halbkreis. Neben der Raute und in der Statuszeile steht dabei der Radius. Nahe der geraden Verbindung rastet das Stück wieder als Gerade ein. Passt der Bogen ohne Knick an das Stück davor oder danach, rastet er dort ein, und ein grüner Ring markiert den Punkt. Mit gedrückter <kbd>Alt</kbd>-Taste rastet nichts ein, <kbd>Esc</kbd> bricht das Biegen ab. Ein Rechtsklick auf die Raute macht den Bogen wieder gerade. Bei einem gespiegelten Werkzeug biegt das Gegenstück mit; ein Stück quer über die Achse bleibt symmetrisch. Endet ein Stück auf der Achse, lässt es sich nur so weit biegen, dass der Bogen die Achse berührt.

Die angepasste Kontur bleibt, auch wenn du danach Regler verstellst. „Kontur zurücksetzen“ über dem Bild nimmt wieder die gerechnete. „Fertig“ oder <kbd>Esc</kbd> beendet den Feinschliff.

### Symmetrie {#erfassung_symmetrie}

{{karte:erfassung_symmetrie}}

Zangen, Schraubendreher und Schlüssel sind meist spiegelgleich. Ein Schatten oder eine Spiegelung auf einer Seite verbiegt die erkannte Kontur aber oft nur dort. Mit „Spiegeln“ (<kbd>S</kbd>) bearbeitest du nur eine Hälfte, die andere entsteht gespiegelt.

- Klick das Werkzeug an. Das Programm sucht die Achse, an der Umriss und Spiegelbild am besten übereinander liegen. Ab etwa 90 % Deckung erscheint sie gestrichelt als Vorschlag.
- Ein Klick auf die gestrichelte Achse übernimmt sie. Von selbst wird nie gespiegelt.
- Passt der Vorschlag nicht, ziehst du mit zwei Klicks eine eigene Achse. Fast waagrecht oder senkrecht (ab 1,5° Abweichung) rastet sie auf 0° oder 90° ein, knapp am Schwerpunkt vorbei läuft sie durch ihn. Mit <kbd>Alt</kbd> beim Ziehen bleibt die Achse ohne diesen Fang. Die Endpunkte lassen sich danach ziehen, der andere Endpunkt bleibt dabei liegen. Der Fang dreht die Achse nur um ihn: auf 0° oder 90°, sonst durch den Schwerpunkt. An der Linie selbst (Zeiger wird zur Hand) verschiebst du die Achse parallel, Winkel und Länge bleiben; auch dabei rastet sie am Schwerpunkt ein, <kbd>Alt</kbd> schaltet das ab.

Als Arbeitsseite gilt die Hälfte, deren Kontur besser an echten Bildkanten liegt; die andere Hälfte ist violett gestrichelt gezeichnet. Pinsel und Feinschliff wirken wie gewohnt auf die Arbeitsseite. Malst du auf der Spiegelseite, landet der Strich gespiegelt auf der Arbeitsseite. Der Radierer löscht auf beiden Seiten zugleich. Im Feinschliff wandert der Spiegelpunkt mit, Punkte auf der Achse bleiben auf ihr. Steht ein Ende leicht schief zur Achse, wird daraus ein flaches V mit einem Punkt auf der Achse. Ein Rechtsklick auf diesen Punkt im Feinschliff entfernt ihn, dann ist das Ende gerade. Schneidet die Achse den Umriss mehrfach, gilt das größte Stück; fällt dabei spürbar Fläche weg, steht eine Warnung da. Die fertige Kontur ist nach dem Offset genau symmetrisch, Innenkonturen bleiben, wie sie erkannt sind.

„Seite tauschen“ nimmt die andere Hälfte als Arbeitsseite. Nach dem Feinschliff geht das nicht mehr, die Kontur ist dann schon symmetrisch; erst „Kontur zurücksetzen“. „Spiegelung lösen“ behält die gespiegelte Kontur als freie Kontur („von Hand“) und nimmt die Achse weg. Beides steht im Rechtsklickmenü des Werkzeugs und unter der Werkzeugliste. Jede Aktion ist ein Schritt im Verlauf; „Fertig“ oder <kbd>Esc</kbd> beendet den Modus. Die Achse bleibt beim Werkzeug, auch in der Bibliothek: Beim Weiterbearbeiten wird wieder gespiegelt.

## Werkzeugliste {#erfassung_liste}

„WERKZEUGE IM BILD“ zeigt jedes erkannte Werkzeug als Karte mit Haken, Maßen und Gridfinity-Größe. Der Haken bestimmt, ob es exportiert und übernommen wird; abgewählte Karten sind blass und tragen „nicht im Export“. Die gewählte Karte hat ein Namensfeld (<kbd>F2</kbd>). Der Name geht in die Bibliothek mit.

Rechtsklick auf eine Karte bietet „Umbenennen …“, „Exportieren“ (wie der Haken), „Kontur“, „Einstellungen auf alle Objekte übertragen“ und die Übernahme in die Bibliothek.

### Linienebene {#erfassung_linienebene}

Mit „Gummiband“ wird die Tasche zur glatten Hülle, die echte Silhouette des Werkzeugs geht dabei verloren. Die Linienebene hält sie fest: Jedes Werkzeug kann neben der Tasche eine zweite Ebene „Linie“ haben. Im Einsatz kommt sie als feine Linie in den farbigen Taschenboden, im DXF und SVG steht sie auf dem Layer „Linie“. Die Linienebene gibt es nur im Expertenmodus.

- „+ Linienebene anlegen“ in der Werkzeugkarte (oder im Rechtsklickmenü) übernimmt den Stand der Tasche als Startpunkt: Regler, Pinselstriche im Bereich des Werkzeugs, Feinschliff und Achse. Danach sind beide Ebenen unabhängig.
- Die Karte zeigt dann die Zeilen „Tasche“ und „Linie“ mit einer Kurzinfo. Ein Klick wählt die Ebene. Die Schritte „Erkennung“ und „Kontur“ tragen dann „gilt für: Linie“, und Regler, Pinsel, Feinschliff und Spiegeln wirken nur auf die Linie. Ist die Tasche gewählt, steht dort „gilt für: Tasche“. Das Schild über dem Werkzeug nennt „Ebene Linie“. Pinsel und Radierer der Linie wirken nur rund um das gewählte Werkzeug; was in den Bereich eines Nachbarn reicht, fällt weg.
- Im Bild ist die Tasche orange und die Linie Lime mit dunklem Saum. Die nicht gewählte Ebene ist blass. Eine gespiegelte Linie zeigt ihre Spiegelhälfte gestrichelt.
- Für die Linie heißt der Offset „Einzug nach innen“: Er macht die Linie kleiner, nie größer. Neu angelegt liegt sie auf der Werkzeugkante (Einzug 0), auch wenn die Tasche einen Offset hat. Nach dem Feinschliff ist die Linie eine Hand-Kontur und enthält ihren Einzug schon; der Regler ist dann gesperrt und zeigt „von Hand – wirkt nicht“.
- „Linienebene entfernen“ steht im Rechtsklick auf die Zeile „Linie“ oder auf die Karte. Es nimmt auch die Pinselstriche der Linie an diesem Werkzeug weg. Wie das Anlegen ist es ein Schritt im Verlauf.

Findet die Linie nichts, zerfällt sie in mehrere Teile oder geht das Spiegeln nicht, steht ein Hinweis über der Werkzeugliste. Trifft der Anker einer Linienebene kein Werkzeug mehr, etwa nach einer anderen Empfindlichkeit, fragt PasstScho vor dem Übernehmen des nächstgelegenen Werkzeugs nach: Diese Linie würde nicht gespeichert und nicht aktualisiert. Sie greift wieder, sobald das Werkzeug wieder erkannt ist. „Entfernen“ hinter dem Hinweis oder „Verwaiste Linienebenen entfernen“ im Rechtsklick auf die Werkzeugliste nimmt sie weg.

Im einfachen Modus fehlen Ebenenzeilen und Anlegen. Eine vorhandene Linie bleibt wirksam, die Karte trägt das Abzeichen „Linie“, und im Bild erscheint sie gestrichelt. Regler und Pinsel gelten dann immer der Tasche, und „Alles zurücksetzen“ lässt die Linienebenen stehen.

## In die Bibliothek übernehmen {#erfassung_uebernehmen}

Die Hauptaktion in der Fußleiste heißt „N Werkzeuge in Bibliothek übernehmen“, mit der Zahl der Werkzeuge. Sie nimmt das gewählte Werkzeug, ohne Auswahl alle angehakten.

![Dialog „In Bibliothek übernehmen“](bild:uebernahme_dialog)

Im Dialog „In Bibliothek übernehmen“ steht je Werkzeug eine Zeile mit „Name“, „Kategorie“, „Höhe“, „Tags“ und den Katalogfeldern. „Auf alle“ überträgt einen Wert auf alle Werkzeuge der Liste.

- Jedes Werkzeug braucht einen Namen.
- Kategorie, Hersteller und Tags kommen aus Listen. Tippst du einen neuen Wert, fragt PasstScho, ob es ihn anlegen soll.
- „Höhe“ ist die Dicke an der dicksten Stelle, mit dem Messschieber gemessen. Daraus folgt die Taschentiefe. Leer heißt: Abfrage beim ersten Einsatz.

Gibt es den Namen schon, fragt PasstScho nach: „Überschreiben“ ersetzt Kontur, Bild, Herkunft und eine Linie (ohne Linie in der Erfassung bleibt die gespeicherte, außer du hast die Linienebene entfernt oder das Werkzeug stammt aus einem anderen Foto; dann sagt die Statuszeile „Linienebene des alten Eintrags entfernt“), „Als neues Werkzeug“ legt einen zweiten Eintrag an. Beim Überschreiben gewinnen ausgefüllte Felder, leere lassen die alten Werte stehen. Einsätze mit diesem Werkzeug bekommen die neue Kontur.

„Neuer Einsatz aus Erfassung“ geht einen Schritt weiter: Erst kommt derselbe Dialog, dann liegen die Werkzeuge in der Bibliothek und gleich untereinander in einem neuen, noch ungespeicherten Einsatz.

## Exportieren {#erfassung_export}

Unter „Als Datei“ öffnet „Exportieren …“ den Export-Dialog für die angehakten Werkzeuge. Zur Wahl stehen DXF (vorgewählt) und SVG. Ziel ist der Ordner des Fotos mit seinem Namen.

Die DXF hat ihren Nullpunkt an der Blattecke, die im Foto unten links liegt, Einheit Millimeter. In Fusion 360: Einfügen, DXF einfügen, Einheit Millimeter, dann die Kontur extrudieren.

## Rückgängig und Zurücksetzen {#erfassung_zuruecksetzen}

<kbd>Strg</kbd>+<kbd>Z</kbd> nimmt jede Aktion zurück, auch Reglerbewegungen, <kbd>Strg</kbd>+<kbd>Y</kbd> wiederholt sie. Ein Reglerzug zählt als ein Schritt.

„Alles zurücksetzen“ in der Aktionsleiste stellt in einem Schritt alles auf Anfang wie nach dem Öffnen: Regler und Schalter auf Standard, Empfindlichkeit automatisch, Pinselstriche, eigene Regler, Feinschliff und Messstrecken weg, alle Werkzeuge wieder im Export. Bezug, Sollmaß und eine Bezugsstrecke bleiben. <kbd>Strg</kbd>+<kbd>Z</kbd> holt alles zurück.

## Weiterbearbeiten und neu erfassen {#erfassung_neu_erfassen}

Ein Doppelklick auf ein Werkzeug in Bibliotheken › Werkzeuge lädt sein Herkunftsfoto in die Erfassung. Die gespeicherte Kontur steht dann als Hand-Kontur im Feinschliff; Marker und Pinsel ändern sie weiter. Eine [Linienebene](#erfassung_linienebene) kommt mit ihren Reglern wieder; weicht die neu erkannte Linie ab oder findet die Erkennung sie nicht, gilt die gespeicherte als Hand-Kontur der Linie. Die Hauptaktion heißt jetzt „Ersetzt …“ mit dem Namen des Werkzeugs und speichert in denselben Eintrag. Fehlt das Foto oder findet die Erkennung das Werkzeug darauf nicht wieder, sagt eine Meldung das, und die Bibliothek bleibt unverändert.

Ein neues Foto für ein vorhandenes Werkzeug übernimmst du einfach unter demselben Namen und wählst „Überschreiben“. Die neue Kontur wird über ihren Flächenschwerpunkt auf die alte geschoben, damit Griffmulden, Formen und Zonen in den Einsätzen sitzen bleiben. Gedreht wird dabei nicht: Liegt das Werkzeug auf dem neuen Foto anders herum, nennt PasstScho den Winkel, und du solltest die Einsätze prüfen.
