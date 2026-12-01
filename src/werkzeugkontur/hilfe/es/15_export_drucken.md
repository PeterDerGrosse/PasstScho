# Exportar e imprimir

PasstScho no lamina por sí mismo. Escribe archivos y, si quieres, los abre en el slicer de la impresora elegida, es decir, en Bambu Studio o PrusaSlicer. Allí laminas e imprimes como siempre.

Hay tres caminos:

- «Exportar…»: escribir archivos en la carpeta que elijas.
- «Imprimir…» (impresión rápida): escribir el estado actual como 3MF y abrirlo enseguida en el slicer.
- «Crear trabajo de impresión…»: todo lo de un cajón en una carpeta, consulta [Cajón](13_schublade.md#schublade_stueckliste).

## El diálogo de exportación {#export_dialog}

En cada página se exporta con un botón «Exportar…»; en Bibliotecas › Herramientas se llama «Exportar contorno…». Siempre abre el mismo diálogo: arriba los «Formatos» para marcar, debajo «Destino» con «Carpeta» y «Nombre», abajo «Se crearán» con la lista de archivos. Si alguno ya existe, el diálogo lo indica y el botón pasa a llamarse «Sobrescribir». Cada página recuerda los formatos elegidos.

![Diálogo de exportación del inserto](bild:export_dialog)

## Formatos del inserto {#export_formate}

Antes de exportar, PasstScho comprueba el inserto. Si encuentra problemas, como huecos en rojo o paredes demasiado finas, pregunta antes.

STL: una pieza de impresión, de un solo color. El texto relleno queda hundido. Se carga en cualquier slicer.

3MF: pieza de impresión; con fondo de color o texto de color, con dos partes «Cuerpo base» y «Color». La opción «Abrir después en el slicer» solo existe con 3MF; abre el archivo en el slicer de la impresora predeterminada.

STEP: el modelo exacto para CAD, por ejemplo para seguir trabajando en Fusion 360. Se calcula en segundo plano tras cada cambio, sin que lo notes, y al guardar queda junto al inserto. Si al exportar aún no está listo, una ventana muestra el progreso; «Omitir STEP» escribe los demás archivos sin STEP. Si el modelo exacto se aparta demasiado de la malla, a la derecha de la barra de estado aparece «STEP bloqueado…» y la exportación no escribe ningún STEP.

DXF y SVG: la vista superior con los huecos como dibujo.

«Archivo de inserto»: una copia del inserto como JSON con imagen de vista previa, para compartir. No puede estar en la carpeta `Einsätze`; si no, tendría el mismo identificador que el original.

### PDF 1:1 {#export_pdf}

«PDF 1:1» escribe la vista superior a escala 1:1 como `<Name>_1zu1.pdf`. En negro grueso va el contorno de corte de los huecos con sus muescas para dedos; en trazo fino, el contorno de la herramienta, las formas, las etiquetas y el borde del bin.

Si el inserto no cabe en una hoja A4, se reparte en varias, en vertical o en horizontal, según lo que necesite menos hojas. Las hojas vecinas se solapan 10 mm; la línea discontinua con las cruces de registro aparece en ambas, y ahí las pegas. Cada hoja tiene a la izquierda y abajo una regla de 100 mm.

Así compruebas antes de imprimir que todo encaja: imprime al 100 %, mide las reglas y luego coloca encima la herramienta real. La entrada «PDF 1:1…» del menú contextual de la vista superior abre el diálogo directamente con este formato y no comprueba antes si hay problemas.

## Incrustaciones y etiquetas {#export_einlagen}

Con «Fondo de color: como incrustación» o «Etiqueta aparte», exportar e imprimir escriben las incrustaciones y etiquetas en un segundo archivo `<name>_einlagen.<format>` junto al bin, para 3MF, STL y STEP. El diálogo de exportación lo muestra en la lista de archivos.

«Abrir en el slicer» abre los dos archivos uno tras otro, primero el bin y luego las incrustaciones. Bambu Studio y PrusaSlicer no reparten un 3MF ajeno en dos placas; por eso son dos archivos.

Las piezas se colocan en filas dentro de la zona que alcanzan las boquillas. Las incrustaciones van boca abajo, con la cara vista sobre la cama, y las etiquetas tumbadas con el texto hacia arriba.

Qué filamento va dónde:

- Impresora bicolor: las incrustaciones enteras en el filamento 2; las etiquetas con la placa en el filamento 1 y el texto en el filamento 2.
- Impresora monocolor: todo en el filamento 1. Las etiquetas reciben un cambio de color una capa por encima de la placa. Las incrustaciones se imprimen entonces antes del cambio, en el color de las placas de las etiquetas; un aviso lo indica. Si quieres las incrustaciones en el color del texto, imprime incrustaciones y etiquetas por separado.
- PrusaSlicer con dos extrusores descarta el filamento asignado a cada pieza de un 3MF ajeno. Asigna allí a mano las incrustaciones y el texto de las etiquetas al segundo extrusor.

## Imprimir {#drucken_schnell}

«Imprimir…» (<kbd>Ctrl</kbd>+<kbd>P</kbd> o el botón de la barra de acciones del inserto) escribe el estado actual, aunque no esté guardado, como 3MF en `Druckauftraege\Schnelldruck` dentro de la carpeta principal, con fecha y hora en el nombre. Después abre el archivo en el slicer.

Antes, un pequeño diálogo pregunta por la impresora, con la predeterminada ya elegida. Muestra avisos sobre la cama de impresión y los colores, por ejemplo cuando una impresora monocolor imprime hundido el texto relleno.

Lo mismo existe en otros lugares:

- Bibliotecas › Insertos: para uno o varios insertos marcados. Van como objetos separados en un 3MF; organizarlos y repartirlos en placas lo hace el slicer.
- Bibliotecas › Cajones: la baseplate entera del cajón, un objeto por pieza.
- Planificador: con clic derecho, un inserto o la pieza en ese punto.

Para una herramienta suelta no hay «Imprimir…», solo «Exportar contorno…». Si el programa no encuentra el slicer, la barra de estado lo indica y remite a Opciones › Impresora.

## Colores e impresoras monocolor {#drucken_farben}

Si la impresora predeterminada es monocolor, el diseñador no ofrece texto relleno, y «integrado» queda bloqueado en el fondo de color; «como incrustación» sigue disponible. Un inserto con texto relleno se queda guardado tal cual. En la impresora monocolor se imprime sin capa de color y con el texto hundido, al menos 0,6 mm.

El texto en relieve en el segundo color también funciona en monocolor, con un cambio de filamento:

- PrusaSlicer: el 3MF contiene un cambio de color M600 una capa (0,2 mm) por encima del borde superior. La impresora se detiene ahí.
- Bambu Studio no lee este cambio. Un aviso indica la altura a la que pones a mano el cambio de filamento.

Con labio de apilado, a partir del cambio también el labio se imprime en el segundo color. El texto dentro de los huecos queda en el color base.

## Bambu Studio {#drucken_bambu}

Para una impresora con Bambu Studio, PasstScho escribe un objeto por inserto con las partes «Cuerpo base» (filamento 1) y «Color» (filamento 2). Al abrirlo, Bambu Studio avisa de que el archivo no procede de Bambu Lab; aun así, las partes y los filamentos se conservan.

Torre de purga: Bambu Studio coloca la torre en un punto fijo del perfil de la máquina, en la H2D detrás, a la derecha del centro, y en la H3C delante a la derecha. PasstScho coloca los objetos bicolor de modo que ese sitio quede libre; el rectángulo correspondiente está para cada impresora en «Torre de purga», en las opciones. Si no es posible, un aviso indica si tienes que mover el bin o la torre, o si junto al bin no hay sitio para la torre.

## No cabe en la cama {#drucken_bett}

Si un inserto es más grande que la cama de impresión, el aviso antes de exportar indica una línea de la cuadrícula sin hueco por la que se puede dividir en el slicer. El archivo se escribe igualmente. Las piezas de la baseplate las corta PasstScho a medida, consulta [Baseplate](14_grundplatte.md#grundplatte_kacheln).

## Contorno como archivo {#export_kontur}

Desde Captura, «Exportar…» exporta los contornos de las herramientas marcadas como DXF o SVG, consulta [Captura](10_erfassung.md#erfassung_export). En Bibliotecas › Herramientas, «Exportar contorno…» escribe una herramienta guardada con las capas «Kontur» y «Tasche».
