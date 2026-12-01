# Gridfinity in Kürze

Gridfinity ist ein offenes Baukastensystem für Schubladen und Kästen, ausgedacht von Zack Freedman. Es gibt keine Firma dahinter, nur ein festes Maß: Alles baut auf einem Raster von 42 × 42 mm auf. Wer sich an dieses Maß hält, kann Teile aus ganz verschiedenen Quellen mischen.

## Einheiten {#gridfinity_einheiten}

Eine Einheit ist 42 mm breit und 42 mm tief. Ein Bin mit 3 × 2 Einheiten belegt also eine Fläche von 126 × 84 mm im Raster; außen ist er etwas kleiner, damit er zwischen die Nachbarn passt.

In der Höhe zählt Gridfinity in Schritten von 7 mm. PasstScho schreibt die Höhe als Zahl dieser Schritte, etwa „6 × 7 mm“. Dazu kommt bei Bins mit Stapellippe die Lippe obendrauf.

In der Oberfläche stehen Einheiten oft kurz als „E“, etwa „5 × 3 E“ auf der Karte eines erkannten Werkzeugs.

## Bin {#gridfinity_bin}

Ein Bin ist ein Kasten, der in das Raster gesetzt wird. Unten hat er einen Fuß mit einem Profil je Einheit, das in die Grundplatte greift. Oben kann er eine Stapellippe haben, auf der der nächste Bin einrastet.

PasstScho kennt zwei Arten von Bins:

- Einsätze mit Taschen: ein massiver Block, in den die Umrisse der Werkzeuge als Taschen eingeschnitten sind. Das ist der Hauptzweck des Programms.
- Bins mit Fächern: hohl, durch Trennwände geteilt, für Kleinteile. Sie entstehen im Einsatz über „Standard-Bin …“.

Im Fuß können runde Taschen für Magnete und Bohrungen für Schrauben sitzen. Dann hält der Bin auf einer Grundplatte mit Magneten oder lässt sich festschrauben.

## Grundplatte {#gridfinity_grundplatte}

Die Grundplatte liegt im Schubladenboden und trägt das Raster. Jede Zelle hat eine Vertiefung, in die der Fuß eines Bins passt. Dadurch verrutscht nichts, und jeder Bin lässt sich an jede Stelle setzen.

Schubladen gehen selten in ganzen Einheiten auf. PasstScho füllt den Rest mit Teilzellen: schmaleren Zellen am Rand, deren Vertiefung senkrecht abgeschnitten ist. Ein Standard-Bin rastet darin trotzdem ein, wenn die Teilzelle mindestens eine halbe Einheit breit ist. Passt die Grundplatte nicht in einem Stück aufs Druckbett, teilt das Programm sie in Kacheln, geschnitten auf Rasterlinien.

Mehr dazu in [Grundplatte](14_grundplatte.md).

## Wie die Teile zusammenspielen {#gridfinity_ablauf}

Der übliche Weg in PasstScho:

1. Werkzeuge fotografieren und in der [Erfassung](10_erfassung.md) ihren Umriss bestimmen.
2. Die Umrisse in der [Bibliothek](11_bibliotheken.md#werkzeuge) sammeln.
3. Im [Einsatz](12_einsatz.md) mehrere Werkzeuge in einem Bin anordnen und drucken.
4. In der [Schublade](13_schublade.md) die Einsätze auf dem Raster verteilen und die Grundplatte dazu drucken.

Eine Werkstatt mit festen Plätzen für jedes Werkzeug entsteht so Schublade für Schublade. Fehlt eines, sieht man es an der leeren Tasche.
