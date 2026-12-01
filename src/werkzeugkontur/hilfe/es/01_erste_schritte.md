# Primeros pasos

Este capítulo recorre una vez toda la cadena: desde la foto con el móvil hasta el inserto impreso en el cajón. Como ejemplo sirve el pelacables de la carpeta `Beispielbild` (`Abisolierzange.JPG`). Si repites los pasos con esta imagen, obtienes los mismos resultados que en las imágenes de aquí.

PasstScho tiene cuatro áreas. Están arriba, en la barra de cabecera, como pestañas:

| Pestaña | Tecla | Para qué |
|---|---|---|
| «Captura» | <kbd>Ctrl</kbd>+<kbd>1</kbd> | La foto se convierte en un contorno. |
| «Bibliotecas» | <kbd>Ctrl</kbd>+<kbd>2</kbd> | Aquí están las herramientas, los insertos y los cajones. |
| «Inserto» | <kbd>Ctrl</kbd>+<kbd>3</kbd> | Los huecos se colocan en un inserto. |
| «Cajón» | <kbd>Ctrl</kbd>+<kbd>4</kbd> | Los insertos se reparten sobre la cuadrícula. |

Todas las páginas tienen la misma estructura: arriba la barra de acciones, a la izquierda la lista o el área de dibujo, a la derecha el inspector con los ajustes y abajo la barra de estado. La barra de estado casi siempre dice qué hacer a continuación.

## 1. Hacer la foto {#start_foto}

Coloca la herramienta plana sobre una hoja de papel blanca, con un cuadrado de calibración al lado (50 mm, oscuro), o asegúrate de que la hoja DIN A4 entera sale en la imagen. Haz la foto en vertical desde arriba, desde cierta distancia y con zoom. Lo que importa está en [Fotografiar](03_fotografieren.md).

En la imagen de ejemplo, el pelacables está sobre una hoja, con el cuadrado de calibración arriba a la derecha. La hoja no sale entera en la imagen: a la izquierda falta una franja. Es un caso típico para el patrón «Cuadrado de calibración, sin corrección».

## 2. Abrir la foto {#start_oeffnen}

Cambia a «Captura» y haz clic en «Abrir imagen» (<kbd>Ctrl</kbd>+<kbd>O</kbd>), o arrastra la foto desde el Explorador a la superficie.

![Captura vacía con la superficie «Abrir la foto de una herramienta»](bild:erfassung_start)

Después de abrirla, PasstScho ajusta solo la sensibilidad para esta imagen, lo que tarda algo más de un segundo. Luego las herramientas detectadas aparecen resaltadas en naranja.

## 3. Elegir el patrón {#start_bezug}

A la derecha, en el inspector, tres pasos te guían por la captura: «Escala», «Detección» y «Contorno». Solo uno está abierto a la vez; un clic en la cabecera de otro abre ese.

En el paso «Escala» eliges en «Patrón» de dónde sale la escala. Para el pelacables, toma «Cuadrado de calibración, sin corrección». La medida nominal del cuadrado está en «Medida del cuadrado».

Con «Hoja DIN A4 (blanca)» no funciona en la imagen de ejemplo: a la izquierda falta una franja de la hoja, PasstScho toma entonces esquinas equivocadas y avisa de que el cuadrado de calibración mide casi 60 mm en lugar de 50 mm.

![Paso «Escala» con el patrón cuadrado de calibración](bild:erfassung_bezug)

Más información: [Escala y patrón](10_erfassung.md#erfassung_massstab).

## 4. Comprobar la detección {#start_erkennung}

El paso «Detección» indica cuántos objetos se han encontrado. Con el pelacables es uno. La lista «HERRAMIENTAS EN LA IMAGEN» de debajo lo muestra como tarjeta con casilla, medidas y tamaño Gridfinity; para el pelacables, unos 195 × 105 mm, es decir, 5 × 3 unidades.

![Pelacables detectado con su tarjeta en la lista de herramientas](bild:erfassung_erkannt)

Si falta un trozo, por ejemplo un mango oscuro en el borde, suele ayudar la «Sensibilidad». Qué más puedes hacer está en [Detección](10_erfassung.md#erfassung_erkennung) y en [Problemas frecuentes](22_probleme.md#problem_erkennung).

## 5. Ajustar el contorno {#start_kontur}

En el paso «Contorno» decides lo liso que queda el contorno. «Simplificar silueta» (5 mm por defecto) cierra rendijas estrechas, por ejemplo entre los mangos del pelacables. Para un hueco en el inserto es lo correcto: el pelacables tiene que caber, no hace falta copiar cada muesca.

![Contorno terminado del pelacables](bild:erfassung_kontur)

Aquí no necesitas el «Offset». Vale para exportar como DXF o SVG; a la biblioteca el contorno va sin él. La holgura del hueco la ajustas más tarde en el inserto.

## 6. Añadir a la biblioteca {#start_bibliothek}

Haz clic abajo en «Añadir 1 herramienta a la biblioteca». En el diálogo «Añadir a la biblioteca» le das un nombre al pelacables, por ejemplo «Pelacables», y eliges una categoría. Rellena también la «Altura», es decir, el grosor del pelacables en su punto más grueso. El inserto calcula con ella la profundidad del hueco. Si dejas el campo vacío, el programa la pregunta en el primer inserto.

![Diálogo «Añadir a la biblioteca»](bild:uebernahme_dialog)

Con «Añadir», el pelacables pasa a la biblioteca. En la pestaña «Bibliotecas» aparece ahora en «Herramientas», primero en el grupo «Esta sesión».

![Bibliotecas › Herramientas con el pelacables nuevo](bild:bibliothek_werkzeuge)

Más rápido es «Nuevo inserto desde Captura» en la barra inferior: añade las herramientas a la biblioteca y las coloca directamente en un inserto nuevo.

## 7. Inserto nuevo {#start_einsatz}

Cambia al área «Inserto» y haz clic en «Nuevo». A la izquierda está la «BIBLIOTECA» con todas las herramientas, en el centro la vista superior y a su derecha la vista previa 3D.

![Inserto vacío](bild:einsatz_leer)

Arrastra el pelacables de la lista a la vista superior o haz doble clic en él. Con «Tamaño automático» (por defecto), PasstScho elige el tamaño más pequeño en el que cabe el hueco con la pared mínima. La altura del bin se rige por el hueco más profundo.

![Inserto con el pelacables en la vista superior](bild:einsatz_zange)

## 8. Ajustar {#start_anpassen}

Algunos gestos típicos:

- Girar: <kbd>R</kbd> gira 90° en sentido antihorario, <kbd>Mayús</kbd>+<kbd>R</kbd> en sentido horario.
- Muesca para dedos: pulsa <kbd>G</kbd> y arrastra en la vista superior sobre el borde del hueco. Así sacas el pelacables con dos dedos.
- Etiqueta: pulsa <kbd>T</kbd> y haz clic junto al hueco. El texto lleva entonces el nombre de la herramienta.
- En el inspector, en «Huecos», están «Offset», «Chaflán» y «Pared mínima» para todos los huecos.

Si el ratón se queda un segundo sobre una fila del inspector o un botón de la barra de dibujo, una tarjeta de ayuda explica qué hace. Desde ahí, <kbd>F1</kbd> salta a la sección correspondiente de esta ayuda.

La vista previa 3D muestra el bin terminado. El botón izquierdo gira, la rueda hace zoom y el botón derecho desplaza.

![Vista previa 3D del inserto](bild:einsatz_3d)

Con «Guardar» (<kbd>Ctrl</kbd>+<kbd>S</kbd>) y un nombre, el inserto queda en la biblioteca en «Insertos». Los detalles están en [Inserto](12_einsatz.md).

## 9. Exportar o imprimir {#start_drucken}

Hay dos caminos para imprimir:

- «Imprimir…» (<kbd>Ctrl</kbd>+<kbd>P</kbd>) escribe el estado actual como 3MF y lo abre en el slicer de la impresora elegida. Allí laminas e imprimes como siempre.
- «Exportar…» abre el diálogo de exportación. Allí marcas los formatos (STL, 3MF, STEP y otros), eliges carpeta y nombre, y ves abajo qué archivos se crean.

![Diálogo de exportación del inserto](bild:export_dialog)

Qué impresora y qué slicer se usan lo fijas una vez en las [Opciones](16_optionen.md#optionen_drucker). Más en [Exportar e imprimir](15_export_drucken.md).

## 10. Planificar el cajón {#start_schublade}

En la pestaña «Bibliotecas», en «Cajones», «+ Nuevo cajón» crea un cajón. Escribe a la derecha la medida interior, es decir, ancho y fondo en mm, y haz clic en «Planificar».

En el área «Cajón» arrastras el inserto del pelacables desde la lista de la izquierda al plano. Se ajusta a celdas enteras de la cuadrícula. Lo que en el borde no sale en unidades enteras lo muestra el plano como celdas parciales azules.

![Planificador del cajón con el inserto](bild:schublade_planer)

La baseplate correspondiente sale del plano, repartida en piezas que caben en la cama de impresión. «Exportar…» la escribe, «Crear trabajo de impresión…» escribe todo lo del cajón en una carpeta: piezas, insertos y lista de materiales. Más en [Cajón](13_schublade.md) y [Baseplate](14_grundplatte.md).

## ¿Y la ayuda? {#start_hilfe}

Esta ayuda se abre con <kbd>F1</kbd> o con el botón «?» de la barra de cabecera. <kbd>F1</kbd> salta al capítulo de la página abierta y, si el ratón está sobre un elemento con tarjeta de ayuda, directamente a su sección. A la izquierda están el índice y la búsqueda.

![Ventana de ayuda](bild:hilfe_fenster)

## Apoyar PasstScho {#start_kofi}

PasstScho es gratuito y software libre bajo la GPLv3. Si te resulta útil, puedes apoyar su desarrollo con un café en [Ko-fi](https://ko-fi.com/U4Y02BCIKA). La versión, la licencia y las licencias de las bibliotecas están en «Acerca de PasstScho», arriba a la derecha en la ventana de ayuda.
