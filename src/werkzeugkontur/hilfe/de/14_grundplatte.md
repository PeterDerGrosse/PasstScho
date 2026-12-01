# Grundplatte

Die Grundplatte liegt im Boden der Schublade und trägt das Gridfinity-Raster. PasstScho rechnet sie aus dem Plan der Schublade: Gridfinity-Felder bekommen Grundplatte, freie Felder nicht. Eine eigene Seite hat sie nicht, alles steht im Bereich [Schublade](13_schublade.md).

![Grundplatte mit Kacheln im Planer](bild:grundplatte)

## Einstellungen {#grundplatte_variante}

Im Inspektor der Schublade steht die Gruppe „Grundplatte“.

„Variante“ hat drei Werte:

- „schlank“: nur das Raster, am leichtesten und schnellsten gedruckt.
- „mit Magnetlöchern“: runde Taschen unter jeder Zelle, Durchmesser und Tiefe stehen darunter. Passt zu Einsätzen mit [Magnetlöchern](12_einsatz.md#magnete).
- „mit Schraubensenkungen“: Bohrung mit 90°-Senkung oben, zum Festschrauben in der Schublade.

„Spiel zur Wand“ ist der Abstand der Platte zur Schubladenwand je Seite. Etwas Spiel braucht es, damit die Platte ohne Kraft hineingeht; Holzschubladen sind selten genau rechtwinklig.

## Teilzellen {#grundplatte_teilzellen}

Was am Rand nicht in ganzen Einheiten aufgeht, wird zur Teilzelle. Jede Teilzelle, auch ein schmaler Rest, bekommt die Tasche einer ganzen Zelle, am Plattenrand senkrecht geschnitten. Ein Standard-Bin rastet darin ein, wenn die Teilzelle mindestens eine halbe Einheit breit ist. Ein Einsatz mit [Überstand](12_einsatz.md#ueberstand) und der Unterseite „Fuß“ sitzt mit seinem geschnittenen Fuß ebenfalls darin.

Ein Feld, das schmaler als eine Einheit ist, bekommt keine Grundplatte.

## Kacheln {#grundplatte_kacheln}

Passt die Platte nicht aufs Druckbett des Standarddruckers, teilt PasstScho sie in Kacheln. Der Plan zeigt sie gestrichelt mit Nummer (K1, K2 …). Geschnitten wird nur auf Rasterlinien.

Die Kacheln füllen das Bett: volle Kacheln ab vorne links, der Rest hinten rechts, in der Bettausrichtung, die weniger Kacheln braucht. Ein Beispiel: Bei 10 × 8 Einheiten auf dem H2D ist die volle Kachel 296,5 × 296,5 mm groß.

Das Druckbett kommt aus den [Optionen](16_optionen.md#optionen_drucker). Der Druckauftrag fragt bei mehreren Druckern, für welchen er schneiden soll.

## Exportieren {#grundplatte_export}

„Exportieren …“ in der Aktionsleiste der Schublade, im Rechtsklickmenü „Grundplatten exportieren …“, öffnet den Export-Dialog. Zur Wahl stehen STL (für jeden Slicer), 3MF (Projektdatei für den Slicer) und STEP (exaktes Modell für CAD), dazu Ordner und Name.

Der Dialog listet vorab alle Dateien und schreibt je Kachel eine, etwa `Werkstatt-S1-1_FeldF1_Kachel2_6,1x4.stl`. Dazu kommt eine Druckliste als CSV mit Nummer, Größe in Einheiten, Maß in mm und Lage in der Schublade. Daran siehst du beim Einlegen, welche Kachel wohin gehört. Das geht auch für eine Schublade, in der noch kein Einsatz liegt.

Zum direkten Drucken öffnet „Drucken …“ in Bibliotheken › Schubladen die ganze Grundplatte als 3MF im Slicer, je Kachel ein Objekt. Im Planer druckt der Rechtsklick auf eine Kachel nur diese.

## Tipps {#grundplatte_tipps}

Miss das Innenmaß an mehreren Stellen und nimm das kleinste. Drucke bei einer großen Schublade erst eine Kachel und probier sie aus, bevor du alle druckst. Sitzen Magnete in Grundplatte und Bins, bleiben die Bins auch an ihrem Platz, wenn die Schublade ruckartig aufgeht.
