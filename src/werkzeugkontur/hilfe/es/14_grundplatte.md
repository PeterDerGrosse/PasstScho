# Baseplate

La baseplate va en el fondo del cajón y lleva la cuadrícula Gridfinity. PasstScho la calcula a partir del plan del cajón: los campos Gridfinity llevan baseplate y los campos libres no. No tiene página propia; todo está en el área [Cajón](13_schublade.md).

![Baseplate con piezas en el planificador](bild:grundplatte)

## Ajustes {#grundplatte_variante}

En el inspector del cajón está el grupo «Baseplate».

«Variante» tiene tres valores:

- «delgada»: solo la cuadrícula, la más ligera y rápida de imprimir.
- «con orificios para imán»: huecos redondos bajo cada celda; el diámetro y la profundidad aparecen debajo. Combina con insertos con [orificios para imán](12_einsatz.md#magnete).
- «con avellanados para tornillo»: taladro con avellanado de 90° arriba, para atornillarla al cajón.

«Holgura a pared» es la distancia de la placa a la pared del cajón por cada lado. Hace falta algo de holgura para que la placa entre sin forzar; los cajones de madera rara vez son exactamente rectangulares.

## Celdas parciales {#grundplatte_teilzellen}

Lo que en el borde no llega a unidades enteras se convierte en celda parcial. Cada celda parcial, incluso un resto estrecho, recibe el hueco de una celda entera, cortado en vertical en el borde de la placa. Un bin estándar encaja en ella si la celda parcial mide al menos media unidad de ancho. Un inserto con [voladizo](12_einsatz.md#ueberstand) y la parte inferior «Base» también asienta ahí con su base cortada.

Un campo más estrecho que una unidad no lleva baseplate.

## Piezas {#grundplatte_kacheln}

Si la placa no cabe en la cama de impresión de la impresora predeterminada, PasstScho la divide en piezas. El plan las muestra con línea discontinua y número (P1, P2…). Solo se corta por las líneas de la cuadrícula.

Las piezas llenan la cama: piezas completas desde delante a la izquierda y el resto detrás a la derecha, en la orientación de la cama que necesite menos piezas. Un ejemplo: con 10 × 8 unidades en la H2D, la pieza completa mide 296,5 × 296,5 mm.

La cama de impresión sale de las [Opciones](16_optionen.md#optionen_drucker). Si hay varias impresoras, el trabajo de impresión pregunta para cuál debe dividir.

## Exportar {#grundplatte_export}

«Exportar…» en la barra de acciones del cajón, o «Exportar baseplates…» en el menú contextual, abre el diálogo de exportación. Puedes elegir STL (para cualquier slicer), 3MF (archivo de proyecto para el slicer) y STEP (modelo exacto para CAD), además de la carpeta y el nombre.

El diálogo lista de antemano todos los archivos y guarda uno por pieza, por ejemplo `Werkstatt-S1-1_FeldF1_Kachel2_6,1x4.stl`. Se añade una lista de impresión en CSV con número, tamaño en unidades, medida en mm y posición en el cajón. Con ella ves al colocarlas qué pieza va en cada sitio. Funciona también con un cajón que aún no tiene ningún inserto.

Para imprimir directamente, «Imprimir…» en Bibliotecas › Cajones abre toda la baseplate como 3MF en el slicer, con un objeto por pieza. En el planificador, el clic derecho en una pieza imprime solo esa.

## Consejos {#grundplatte_tipps}

Mide la medida interior en varios puntos y quédate con la menor. En un cajón grande, imprime primero una pieza y pruébala antes de imprimirlas todas. Si hay imanes en la baseplate y en los bins, los bins se quedan en su sitio aunque el cajón se abra de golpe.
