# Problemas frecuentes

La mayoría de los problemas los indica el propio PasstScho: en la barra de estado, como aviso amarillo o en rojo en la vista superior. Aquí están los casos más frecuentes con su causa y su solución.

## La detección no encuentra la herramienta {#problem_erkennung}

Mensaje: «No se detectó ninguna herramienta…», o falta una parte, por ejemplo la punta de unos alicates. La superficie mínima a partir de la cual algo cuenta como herramienta es fija; lo que sí se puede cambiar son los controles de abajo.

Posibles causas y qué ayuda:

- La herramienta es clara, brillante o tiene el color del papel. Sube la «Sensibilidad». Para el cromo, abre «Ajustes avanzados» y usa el «Cuentagotas»: pásalo una vez por la zona brillante.
- El borde tiene espacios abiertos, por ejemplo en las partes finas. «Cerrar espacios», en «Ajustes avanzados», los salva.
- Una parte queda fuera de la hoja. Solo se detecta sobre la superficie blanca; la herramienta tiene que estar entera sobre la hoja.
- Si nada de esto ayuda, pinta la parte que falta con el «Pincel» (<kbd>B</kbd>).

Si el problema afecta solo a una de varias herramientas, haz clic primero en ella. Así los controles valen solo para esa.

## Sombras o papel forman parte del contorno {#problem_schatten}

El contorno es demasiado grande por un lado, a menudo donde hay una sombra.

- Baja un poco la «Sensibilidad».
- Si la sombra sigue, solo ayuda una foto nueva.
- En la próxima foto, ilumina de otra forma; consulta [Sin sombras](03_fotografieren.md#foto_schatten).

Un borde gris en la hoja o un pliegue del papel también pueden molestar. Una hoja lisa y una luz uniforme son la solución más segura.

## Dos herramientas se han fusionado {#problem_verschmolzen}

Si dos herramientas están más cerca que el valor de «Simplificar silueta», reciben una silueta común. Elige una de ellas y baja para ella «Simplificar silueta»; una herramienta con valor propio no se fusiona con sus vecinas. O separa más las herramientas en la próxima foto.

## Escala incorrecta, las medidas no cuadran {#problem_massstab}

Mensaje: «El cuadrado de calibración mide … mm en lugar de 50,00 mm», o el hueco no encaja en la impresión de prueba.

- Con el patrón «Hoja DIN A4 (blanca)», las cuatro esquinas de la hoja tienen que estar en la imagen. Si falta una, el programa toma puntos equivocados. En el ejemplo del pelacables pasa justo eso: la hoja está cortada y el cuadrado mide casi 60 mm. Solución: patrón «Cuadrado de calibración, sin corrección».
- «No se encontró ninguna hoja A4»: el programa calcula entonces con el cuadrado de calibración. Si no hay ninguno en la imagen, no funciona.
- Revisa «Medida del cuadrado». Si tu cuadrado no mide exactamente 50 mm, mídelo con el calibre e introduce el valor.
- Si la detección ha tomado otra superficie oscura como cuadrado, haz clic en «Volver a elegir» y luego en el cuadrado correcto.
- Con escala propia: traza un tramo más largo y coloca los extremos con precisión usando la lupa. El valor de incertidumbre que se muestra indica la máxima precisión posible.
- Las fotos tomadas en ángulo salen distorsionadas con el cuadrado de calibración y con la escala propia. Ahí solo ayuda una foto nueva, tomada en perpendicular desde arriba.

Para comprobarlo: «Medir» (<kbd>M</kbd>) y medir un tramo conocido de la imagen, por ejemplo el lado del cuadrado.

## Hueco demasiado estrecho o demasiado holgado {#problem_tasche}

Si la escala es correcta, el motivo es el offset. Por defecto es 0,5 mm por lado. Si la herramienta se atasca, sube el «Offset» del inserto en «Huecos»; para una sola herramienta, en la pestaña «Selección». Si baila, redúcelo.

Antes de imprimir merece la pena el [PDF 1:1](15_export_drucken.md#export_pdf): imprimirlo, medir las reglas y colocar la herramienta encima.

## Huecos en rojo en el inserto {#problem_rot}

Rojo significa que un hueco no llega a la pared mínima, se solapa con otro o sobresale del bin. El rótulo de la herramienta y la barra de estado indican el caso, por ejemplo «Pared hasta “Alicates” de solo 1,2 mm (mínimo 2,0 mm)».

Solución: mueve la herramienta, prueba «Organizar», activa «Tamaño automático» o haz el bin más grande. Las formas con línea discontinua amarilla se han limitado al borde superior o a una profundidad máxima.

## La profundidad del hueco no es correcta {#problem_tiefe}

Mensaje: «Falta la altura: se asume una profundidad de hueco de … mm». La herramienta no tiene altura en la biblioteca. Introdúcela en Bibliotecas › Herramientas, medida en la parte más gruesa. El inserto también la pide por sí mismo la próxima vez que colocas la herramienta.

Mensaje: «El hueco … tiene … mm de profundidad, la altura … deja … mm». La altura fija del bin no basta. Pon «Altura» en «automático» o en un valor mayor.

## El slicer no muestra el color {#problem_farbe}

- Solo el 3MF tiene dos partes. STL y STEP son siempre de un solo color.
- Si la impresora predeterminada es monocolor, PasstScho imprime sin capa de color y con el texto hundido. Comprueba en las [Opciones](16_optionen.md#optionen_drucker) si la impresora tiene marcado «bicolor».
- Bambu Studio: el objeto tiene las partes «Cuerpo base» y «Color». Comprueba en la lista de objetos si «Color» está en el filamento 2. El aviso de que el archivo no procede de Bambu Lab es inofensivo.
- PrusaSlicer con dos extrusores descarta la asignación de cada pieza. Asigna a mano la parte «Color» al segundo extrusor.
- Texto en relieve en una impresora monocolor: en PrusaSlicer, la impresora se detiene en el cambio de color M600. Bambu Studio no lee el cambio; ponlo a la altura que indica el aviso al imprimir.

## Faltan las incrustaciones en el slicer {#problem_einlagen}

Las incrustaciones y etiquetas están en un segundo archivo `<name>_einlagen.<format>` junto al bin. Por eso «Abrir en el slicer» inicia el slicer dos veces, primero con el bin y luego con las incrustaciones. Si después faltan las incrustaciones, abre a mano en el slicer el archivo `<name>_einlagen.3mf`.

Si el segundo archivo falta del todo, la barra de estado muestra «Incrustaciones y etiquetas no escritas: …» con el motivo. El bin se ha escrito igualmente.

Otros casos:

- Una incrustación se atasca: sube la «Holgura». Por experiencia, suelen bastar 0,15 o 0,2 mm.
- Un área de color se queda en el color base: ahí, tras restar la holgura, no cabe un círculo de 2 mm, o el área queda fuera de la abertura del labio de apilado.
- Una espiga aparece con línea discontinua roja: se omite; un clic en ella indica el motivo, por ejemplo un orificio para imán debajo. Consulta [Espiga](12_einsatz.md#zapfen).

## Falta STEP o está bloqueado {#problem_step}

El modelo exacto para STEP se calcula en segundo plano. Si al exportar aún no está listo, una ventana espera mostrando el progreso; «Omitir STEP» escribe el resto sin STEP. Si a la derecha de la barra de estado aparece «STEP bloqueado…», el modelo exacto se aparta demasiado de la malla o no se pudo construir. STL y 3MF no se ven afectados.

## El slicer no arranca {#problem_slicer}

Mensaje: «No se encontró … para “…”». En Opciones › Impresora, introduce en la impresora el «Ejecutable» del slicer, o haz clic en «Automático» para que PasstScho vuelva a buscarlo.

## El inserto no cabe en la cama de impresión {#problem_bett}

El aviso antes de exportar indica una línea de la cuadrícula sin hueco por la que se puede dividir el inserto en el slicer. Comprueba también que esté elegida la impresora predeterminada correcta; la H2D con dos boquillas tiene una cama más pequeña que con una.

## Demasiadas piezas de baseplate o demasiado pequeñas {#problem_kacheln}

Las piezas dependen de la cama de impresión de la impresora predeterminada. Con una impresora más grande como predeterminada salen menos. Si hay varias impresoras, el trabajo de impresión pregunta para cuál debe cortar.

## La biblioteca está vacía o no accesible {#problem_bibliothek}

«No se puede acceder a la biblioteca» significa que falta la carpeta principal, por ejemplo porque una unidad de red no está conectada. La vista la vuelve a leer en cuanto está disponible de nuevo. La carpeta principal la compruebas en las [Opciones](16_optionen.md#optionen_ablage). Una copia de seguridad anterior la recuperas allí, en «Copia de seguridad», con «Restaurar…».

## Algo salió mal {#problem_rueckgaengig}

<kbd>Ctrl</kbd>+<kbd>Z</kbd> deshace casi todo, también lo eliminado en las bibliotecas, mientras el programa esté abierto. En Captura, después de «Restablecer todo», recupera el estado anterior.
