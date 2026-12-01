# Fotografieren

Die Erkennung ist nur so gut wie das Foto. Ein Handy reicht, wenn ein paar Regeln stimmen. Auf jedem Bild unten zeigt die linke Hälfte den richtigen Fall und die rechte einen typischen Fehler.

## Was du brauchst {#foto_ausstattung}

- Ein weißes Blatt als Unterlage, glatt und ohne Knicke, am besten DIN A4.
- Einen Bezug für den Maßstab: das ganze A4-Blatt, ein Kalibrierquadrat (50 mm Kantenlänge, dunkel und matt, zum Beispiel gedruckt) oder ein Lineal für den [eigenen Maßstab](10_erfassung.md#eigener_massstab).
- Tageslicht oder eine helle, diffuse Lampe.

Welcher Bezug zu welchem Foto passt, steht in [Erfassung](10_erfassung.md#erfassung_massstab).

## Senkrecht von oben {#foto_senkrecht}

Halte das Handy parallel zum Tisch, genau über dem Werkzeug. Schräg aufgenommen wird die ferne Seite kürzer als die nahe, und der Umriss stimmt nicht mehr.

![Richtig: senkrecht von oben. Falsch: schräg von der Seite](bild:foto_senkrecht)

Geh lieber etwas weiter weg und zoome heran. Aus der Nähe sieht die Kamera an den Rändern seitlich an hohen Werkzeugen vorbei (Parallaxe), und der Umriss wird dort zu groß.

Eine leichte Schräge gleicht PasstScho nur beim Bezug „DIN-A4-Blatt (weiß)“ über die Blattecken aus. Beim Kalibrierquadrat und beim eigenen Maßstab bleibt sie.

## Gleichmäßiges Licht {#foto_licht}

Das Blatt soll überall gleich hell sein. Am besten ist Tageslicht am Fenster ohne direkte Sonne oder eine Deckenlampe mit Schirm. Ein heller Fleck auf der einen Seite und ein grauer Rand auf der anderen machen der Erkennung Mühe.

![Richtig: gleichmäßig ausgeleuchtet. Falsch: heller Fleck und dunkle Ecke](bild:foto_licht)

Glänzende Werkzeuge (Chrom) spiegeln die Lampe. Solche Stellen sieht die Erkennung als Papier. Hilft ein anderer Winkel des Lichts nicht, gibt es die Pipette und den Pinsel, siehe [Erkennung](10_erfassung.md#erfassung_erkennung).

## Kein Schatten {#foto_schatten}

Ein Schatten neben dem Werkzeug ist dunkel und hat eine klare Kante, genau wie das Werkzeug selbst. Die Erkennung schlägt ihn dann dem Werkzeug zu, und die Tasche wird zu groß.

![Richtig: ohne Schatten. Falsch: harter Schatten neben dem Werkzeug](bild:foto_schatten)

Schatten entstehen durch eine einzelne, seitliche Lichtquelle, auch durch das Handy selbst. Licht von oben oder von zwei Seiten hilft.

## Heller, ruhiger Untergrund {#foto_untergrund}

Das Werkzeug liegt auf weißem Papier, nicht auf Holz, Stoff oder einer Schneidematte. Muster und Maserung erkennt das Programm als Kanten. Erkannt wird nur auf der weißen Fläche: Zeigt das Foto auch den Tisch, grenzt PasstScho das Blatt selbst ab und ignoriert alles außerhalb.

![Richtig: weißes Blatt. Falsch: Werkzeug auf gemustertem Untergrund](bild:foto_untergrund)

Ein Werkzeug, das über die Blattkante ragt, endet in der Kontur an der Kante. Leg es deshalb ganz aufs Blatt und lass ringsum etwas Rand.

## Bezug ganz im Bild {#foto_bezug}

Beim Bezug „DIN-A4-Blatt (weiß)“ müssen alle vier Ecken des Blatts im Bild sein, mit etwas Tisch drumherum. Aus den Ecken rechnet das Programm Maßstab und Perspektive. Fehlt eine Ecke, nimmt es falsche Punkte, und alle Maße stimmen nicht.

Beim Bezug „Kalibrierquadrat, ohne Entzerrung“ muss das Quadrat ganz im Bild sein und frei liegen. Berührt ein Werkzeug das Quadrat, ist die Kontur dort unsicher; die Erkennung warnt dann.

![Richtig: Blatt und Quadrat ganz im Bild. Falsch: Blattecke abgeschnitten](bild:foto_bezug)

Das Beispielbild mit der Abisolierzange zeigt den zweiten Fall: Das Blatt ist links angeschnitten, das Quadrat liegt frei. Hier passt „Kalibrierquadrat, ohne Entzerrung“.

## Lineal für den eigenen Maßstab {#foto_lineal}

Hast du kein Kalibrierquadrat und passt das Werkzeug nicht samt Blattecken ins Bild, reicht ein Lineal oder Maßband als Bezug. Die weiße Unterlage brauchst du trotzdem.

Leg das Lineal flach neben das Werkzeug, auf dieselbe Unterlage und nicht obendrauf. Je länger die bekannte Strecke im Bild ist, desto genauer wird der Maßstab. Nimm mindestens ein Drittel der Bildbreite.

![Richtig: Lineal flach neben dem Werkzeug. Falsch: Lineal kurz und schräg auf dem Werkzeug](bild:foto_lineal)

Beim eigenen Maßstab entzerrt das Programm nichts. Das Foto muss deshalb besonders genau senkrecht von oben aufgenommen sein. Wie du die Strecke im Bild setzt, steht unter [Eigener Maßstab](10_erfassung.md#eigener_massstab).

## Mehrere Werkzeuge auf einem Foto {#foto_mehrere}

Es dürfen mehrere Werkzeuge auf einem Blatt liegen. Lass zwischen ihnen mindestens so viel Abstand, wie „Umriss vereinfachen“ eingestellt ist (Standard 5 mm). Liegen sie näher, verschmelzen sie zu einem gemeinsamen Umriss. Manchmal ist genau das gewollt, etwa bei einem Satz Innensechskantschlüssel, der in eine gemeinsame Tasche soll.
