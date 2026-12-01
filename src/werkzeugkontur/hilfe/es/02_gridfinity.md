# Gridfinity en breve

Gridfinity es un sistema modular abierto para cajones y cajas, ideado por Zack Freedman. No hay ninguna empresa detrás, solo una medida fija: todo se basa en una cuadrícula de 42 × 42 mm. Si respetas esa medida, puedes combinar piezas de fuentes muy distintas.

## Unidades {#gridfinity_einheiten}

Una unidad mide 42 mm de ancho y 42 mm de fondo. Un bin de 3 × 2 unidades ocupa, por tanto, una superficie de 126 × 84 mm en la cuadrícula; por fuera es algo más pequeño para que quepa entre sus vecinos.

En altura, Gridfinity cuenta en pasos de 7 mm. PasstScho indica la altura como número de esos pasos, por ejemplo «6 × 7 mm». En los bins con labio de apilado, el labio se suma encima.

En la interfaz, las unidades aparecen a menudo abreviadas como «U», por ejemplo «5 × 3 U» en la tarjeta de una herramienta detectada.

## Bin {#gridfinity_bin}

Un bin es una caja que se coloca en la cuadrícula. Abajo tiene una base con un perfil por unidad que encaja en la baseplate. Arriba puede tener un labio de apilado en el que encaja el siguiente bin.

PasstScho conoce dos tipos de bins:

- Insertos con huecos: un bloque macizo en el que los contornos de las herramientas están recortados como huecos. Es el propósito principal del programa.
- Bins con compartimentos: vacíos por dentro, divididos por separadores, para piezas pequeñas. Se crean en el inserto con «Bin estándar…».

En la base puede haber alojamientos redondos para imanes y orificios para tornillos. Así el bin se sujeta con imanes sobre una baseplate o se puede atornillar.

## Baseplate {#gridfinity_grundplatte}

La baseplate se coloca en el fondo del cajón y lleva la cuadrícula. Cada celda tiene un rebaje en el que encaja la base de un bin. Así nada se desliza y cada bin se puede poner en cualquier sitio.

Los cajones rara vez miden un número entero de unidades. PasstScho rellena el resto con celdas parciales: celdas más estrechas en el borde, cuyo rebaje está cortado en vertical. Un bin estándar encaja igualmente si la celda parcial mide al menos media unidad de ancho. Si la baseplate no cabe de una pieza en la cama de impresión, el programa la divide en piezas, cortadas por las líneas de la cuadrícula.

Más información en [Baseplate](14_grundplatte.md).

## Cómo encajan las piezas {#gridfinity_ablauf}

El camino habitual en PasstScho:

1. Fotografiar las herramientas y determinar su contorno en [Captura](10_erfassung.md).
2. Reunir los contornos en la [biblioteca](11_bibliotheken.md#werkzeuge).
3. En [Inserto](12_einsatz.md), organizar varias herramientas en un bin e imprimirlo.
4. En [Cajón](13_schublade.md), distribuir los insertos en la cuadrícula e imprimir la baseplate correspondiente.

Así, cajón a cajón, se crea un taller con un sitio fijo para cada herramienta. Si falta una, se nota por el hueco vacío.
