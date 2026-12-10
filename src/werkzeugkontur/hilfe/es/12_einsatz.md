# Inserto

En la sección «Inserto» (<kbd>Ctrl</kbd>+<kbd>3</kbd>) organizas herramientas de la biblioteca en un bin Gridfinity. Cada herramienta recibe un hueco con su forma. Se añaden muescas para dedos, formas sin foto, etiquetas y, si quieres, un fondo de color en los huecos. El resultado es una pieza para imprimir en STL, 3MF o STEP.

Estructura de la página: la barra de acciones tiene a la izquierda «Nuevo», «Abrir…», «Guardar», «Importar…» y «Bin estándar…», y a la derecha el interruptor «Mostrar vista previa 3D», «Imprimir…» y la acción principal «Exportar…». A la izquierda están, a elegir, las herramientas de la biblioteca o tus insertos guardados, en el centro la vista superior con la barra de dibujo y al lado la vista previa 3D. El inspector de la derecha tiene dos pestañas: «Inserto» con los ajustes de todo el bin y «Selección» con los campos del elemento elegido. Si seleccionas algo, salta a «Selección»; un clic en una zona vacía te devuelve.

![Inserto vacío](bild:einsatz_leer)

Si el ratón se queda un segundo sobre una fila del inspector o un botón de la barra de dibujo, aparece una tarjeta de ayuda con título, una frase y un pequeño gráfico. Desde ahí, <kbd>F1</kbd> salta a la sección correspondiente de abajo.

## Flujo típico {#einsatz_ablauf}

1. «Nuevo» empieza un inserto vacío.
2. Arrastra herramientas de la lista de la izquierda a la vista superior o haz doble clic en ellas. Si falta la altura de una herramienta, el programa la pregunta y la guarda en la biblioteca.
3. Con «Tamaño automático», PasstScho elige el tamaño más pequeño que sirve. «Organizar» coloca varias herramientas ahorrando espacio.
4. Coloca muescas para dedos (<kbd>G</kbd>) y, si hace falta, textos (<kbd>T</kbd>) o códigos (<kbd>D</kbd>).
5. En «Huecos», revisa offset, chaflán y pared mínima.
6. «Guardar» (<kbd>Ctrl</kbd>+<kbd>S</kbd>) y después «Imprimir…» o «Exportar…».

![Inserto con el pelacables](bild:einsatz_zange)

## Panel izquierdo: herramientas o insertos {#einsatzbibliothek}

{{karte:einsatzbibliothek}}

Encima de la lista de la izquierda cambias entre «Herramientas» e «Insertos». La elección se mantiene, también tras un reinicio.

«Herramientas» muestra la biblioteca para colocar en el bin. «Insertos» muestra todos los insertos guardados con una imagen pequeña, nombre, medidas y número de herramientas. Los bins Gridfinity llevan «GF» y su tamaño en unidades; los insertos planos, «Plano» y su medida en mm. El inserto que estás editando tiene fondo azul. Los nombres largos se acortan; la tarjeta de vista previa muestra el nombre completo al cabo de un segundo.

Un doble clic en un inserto lo abre, igual que <kbd>Intro</kbd> o «Abrir» abajo. Si el inserto abierto tiene cambios sin guardar, el programa pregunta antes. La búsqueda y el filtro solo valen para esta lista; el filtro ofrece los mismos criterios que la pestaña Bibliotecas › Insertos, más el tipo.

## Herramientas en la vista superior {#einsatz_werkzeuge}

La vista superior dibuja el contorno de la herramienta en naranja y el recorte con offset en verde; con offset 0 también el contorno de la herramienta es verde. Debajo de cada contorno aparece semitransparente la foto de la herramienta. <kbd>B</kbd> muestra u oculta las fotos, y el control «Fotos» del grupo «Visualización» ajusta la opacidad. Una leyenda abajo a la izquierda indica los colores.

Una herramienta seleccionada se mueve con el ratón o con las flechas: 1 mm por pulsación, con <kbd>Mayús</kbd> 0,1 mm. Arriba tiene un tirador de giro redondo: al arrastrarlo gira alrededor de su centro en grados enteros y se ajusta a múltiplos de 5°, con <kbd>Mayús</kbd> sin ajuste. <kbd>Ctrl</kbd>+<kbd>D</kbd> duplica, <kbd>Supr</kbd> quita.

Los huecos que no llegan a la pared mínima o que sobresalen del bin se ponen en rojo, ya durante el arrastre y también en la vista previa 3D. Una etiqueta junto a la herramienta y la barra de estado indican el problema. No está prohibido; antes de exportar, el programa pregunta.

Si una herramienta cambia en la biblioteca, por ejemplo por una foto nueva, el inserto pregunta al abrirse si debe tomar la versión nueva. Las herramientas con versión antigua llevan «(versión anterior)»; clic derecho, «Tomar versión de la biblioteca» trae la nueva.

## Selección múltiple {#einsatz_mehrfachauswahl}

Eliges varios elementos con un marco de selección: arrastra con el botón izquierdo sobre una zona vacía. Como en Fusion 360, la dirección importa. De izquierda a derecha el marco es continuo y solo elige lo que queda dentro por completo; una herramienta cuenta con su hueco, offset incluido. De derecha a izquierda es discontinuo y basta con que toque un elemento. En el bin con compartimentos un clic sigue eligiendo el compartimento; solo al arrastrar se abre el marco. Con <kbd>Mayús</kbd> no hay marco: arrastrar desde un separador sigue dibujando uno nuevo.

Se eligen herramientas, muescas para dedos libres, formas, textos, códigos y espigas. Separadores, compartimentos, líneas de corte y zonas no entran. Lo que cuelga de una herramienta, es decir, líneas, zonas, códigos y formas, muescas y textos unidos a ella, va con la herramienta.

Un marco sustituye la selección anterior; con <kbd>Ctrl</kbd> se suma a ella. <kbd>Ctrl</kbd>+clic añade un solo elemento o lo vuelve a quitar, también un código o una forma de una herramienta. <kbd>Ctrl</kbd>+<kbd>A</kbd> lo selecciona todo.

Arrastrar un elemento elegido mueve toda la selección. Si arrastras una herramienta con <kbd>Ctrl</kbd>, se suma y se mueve con las demás. La selección se ajusta con su rectángulo envolvente común; <kbd>Alt</kbd> la deja libre. Las flechas mueven 1 mm, con <kbd>Mayús</kbd> 0,1 mm. <kbd>Supr</kbd> quita todo lo elegido, <kbd>Ctrl</kbd>+<kbd>D</kbd> coloca una copia 10 mm abajo a la derecha y la elige. Cada una de estas acciones es un paso para deshacer. Un clic sin arrastrar sobre un elemento elegido deja elegido solo ese.

Si hay varios elementos elegidos y no solo herramientas, la pestaña «Sel. · Varios» muestra el número por tipo con «Duplicar» y «Quitar», y el menú contextual ofrece solo esas dos opciones. Girar, reflejar y alinear no están disponibles para una selección así; la barra de estado lo indica. Las espigas solo se copian con su hueco o su forma. Si solo hay herramientas elegidas, todo sigue como siempre, con girar, reflejar y «Alinear».

## Grupos {#einsatz_gruppen}

Los elementos que deben permanecer siempre juntos se unen en un grupo: elígelos y pulsa <kbd>Ctrl</kbd>+<kbd>G</kbd> o «Agrupar» en el menú contextual. En un grupo entran herramientas, muescas para dedos libres, formas, textos, códigos y espigas. Lo que cuelga de una herramienta pertenece al grupo a través de ella. El grupo se guarda con el inserto.

Alrededor de cada grupo hay un marco violeta discontinuo a 2 mm de distancia. Un clic en un miembro elige todo el grupo; el marco pasa a ser continuo y más grueso. Arrastrar y las flechas mueven el grupo entero, cada vez en un paso. <kbd>Ctrl</kbd>+clic añade o quita todo el grupo. Un marco de selección atrapa todo el grupo en cuanto atrapa un miembro.

Con un doble clic en un miembro entras en el grupo: entonces solo ese elemento está elegido, con sus tiradores y su menú contextual, y puedes moverlo por separado. <kbd>Esc</kbd> o un clic al lado vuelve a elegir todo el grupo; otro clic al lado anula la selección.

Los grupos son planos. Si agrupas una selección que ya contiene grupos, se crea un único grupo nuevo. Cada elemento pertenece como mucho a un grupo. Si tras quitar elementos solo queda un miembro, el grupo se deshace. Las espigas siguen siendo miembros aunque ahora no se vean porque el fondo de color no se imprime «como incrustación»; se mueven con el grupo. <kbd>Ctrl</kbd>+<kbd>Mayús</kbd>+<kbd>G</kbd> o «Desagrupar» lo deshace a mano; los elementos siguen elegidos.

<kbd>Supr</kbd> quita todos los miembros, <kbd>Ctrl</kbd>+<kbd>D</kbd> crea una copia que vuelve a ser un grupo. «Organizar» mueve un grupo como un bloque fijo y no lo gira. Girar, reflejar y alinear no están disponibles para grupos. Una nueva «Cuadrícula» es directamente un grupo. Los marcos solo se ven en la vista superior, no en la vista previa 3D, la exportación, el PDF ni la imagen de vista previa.

## Sección {#querschnitt}

{{karte:querschnitt}}

«Sección», en la cabecera de la vista previa 3D, corta el inserto en vertical. En la barra de encima eliges «X» o «Y» y mueves el plano con el control deslizante. Al arrastrarlo se ajusta a los centros de los orificios para imán y de los huecos; con <kbd>Alt</kbd> pulsada se mueve libre, y las flechas lo mueven en pasos de 0,1 mm. En el campo de al lado está la posición en mm desde el borde izquierdo o delantero, y también puedes escribirla ahí. El lado que queda hacia ti desaparece y la cara de corte se rellena de azul. Las cavidades cerradas, como los imanes embebidos, se ven en ella como agujeros.

Además se abre una ventana pequeña con la sección a escala sobre una cuadrícula milimétrica. Arrástrala por la cabecera para moverla y cambia su tamaño en la esquina inferior derecha; la rueda del ratón hace zoom, el botón derecho desplaza la vista y un doble clic vuelve a encajar la sección. Bajo el ratón aparece el grosor de la pared, del fondo, del fondo bajo un imán embebido o del techo sobre él. Si es menor que la pared mínima (pared), 1 mm (fondo) o 0,6 mm (bajo y sobre el imán), sale en rojo. Sobre cada hueco cortado, una línea discontinua muestra a qué altura queda la herramienta: el punto más alto de su hueco sobre el que se apoya (por ejemplo un pedestal; las muescas y ranuras las salva), más la altura de la biblioteca. Al lado está la distancia al borde superior: «Sobresale» si asoma, «Hundido» si queda más baja y, si no, «enrasado»; sin altura en la biblioteca no hay línea. «✕» cierra la ventana y desactiva la sección.

## Pestaña «Inserto» {#einsatz_reiter}

La pestaña «Inserto» tiene los grupos «Tamaño y altura», «Colores», «Base», «Huecos», «Voladizo y parte inferior», «Compartimentos», «Visualización», «Etiquetas» y «Herramientas en el inserto». Cada grupo se puede plegar y entonces muestra un resumen en la cabecera.

## Tipo {#einsatz_bauart}

Arriba del todo en la pestaña «Inserto» eliges el tipo: «Gridfinity» es el bin con base, cuadrícula y medidas en unidades. «Plano» es un bloque con la parte inferior lisa para cajones sin baseplate, sin base, sin labio de apilado y sin voladizo. El tipo se puede cambiar en cualquier momento y cada cambio es un paso del historial. Al pasar a «Plano», la medida se queda como estaba. Al volver a Gridfinity, el programa redondea hacia arriba a unidades enteras y a pasos de 7 mm en altura. Un bin con compartimentos sigue siendo Gridfinity. Con qué empiezan los insertos nuevos se ajusta en [Opciones](16_optionen.md), en «Plantilla para insertos nuevos».

Con «Plano», «Tamaño y altura» muestra la medida exterior en mm. Con «automático» resulta del contenido más el «Margen» (6 mm por defecto) y se redondea al mm superior. «Usar como plantilla…» guarda el margen para los insertos nuevos. Sin la marca, la medida es una medida objetivo y los huecos se quedan donde están. La altura también va en mm: abajo del todo está «automático», que equivale a fondo más el hueco más profundo, redondeado al mm superior. Debajo se indica si el inserto cabe en la cama de impresión de la impresora predeterminada, recto o girado 90°. Si es más grande, aparece un aviso; se puede exportar igualmente, pero entonces hay que dividirlo en el slicer.

Imanes y tornillos también están con «Plano». El grupo se llama entonces «Imanes» y los orificios van solo en las cuatro esquinas, a 8 mm del borde, también en lados largos. Si el inserto es tan estrecho que no caben dos orificios uno junto a otro, en esa dirección va uno en el centro.

## Tamaño y altura {#einsatz_groesse}

«Tamaño» es ancho × fondo en unidades, de 1 a 20 cada uno. Con «automático» (por defecto), tras cada cambio en las herramientas el programa elige el tamaño más pequeño y centra las herramientas. Al moverlas, se quedan donde las arrastraste mientras quepan en el bin. Una medida introducida a mano desactiva el modo automático.

«Altura» cuenta en unidades de 7 mm. «automático» toma la altura más pequeña en la que cabe el hueco más profundo con su fondo. Con altura fija, la comprobación avisa de huecos demasiado profundos.

La cabecera de la vista previa 3D indica tamaño, medida exterior y altura de impresión.

### Organizar {#anordnen}

{{karte:anordnen}}

Con «automático» en el tamaño, «Organizar» busca el tamaño más pequeño; si no, organiza dentro del tamaño ajustado. La pared mínima se mantiene entre todos los huecos. Las muescas para dedos, formas y textos de una herramienta se mueven con ella.

Si el programa no encuentra nada mejor, la barra de estado dice «No se encontró una disposición mejor. El inserto queda como estaba.». Si con tamaño fijo las herramientas no caben, aconseja activar «Tamaño automático» o aumentar el tamaño.

### Labio de apilado {#lippe}

{{karte:lippe}}

El labio mide 4,4 mm de alto y, con voladizo, llega hasta el borde exterior de este. Sin labio, el bin es plano por arriba. Eso ahorra algo de altura y material, y el texto en relieve sobre la superficie cuenta entonces para la altura total. En un cajón con poca altura puede ser decisivo.

Las incrustaciones se recortan a la abertura interior del labio para que se puedan colocar desde arriba, ver [Fondo de color](#zweifarbig).

## Colores {#farben}

{{karte:farben}}

Se imprime con dos filamentos: el filamento 1 es el cuerpo base y en el filamento 2 va todo lo que deba ser de color. El grupo «Colores» lo muestra en un solo sitio. Los ajustes son los mismos que en los grupos «Huecos» y «Etiquetas» y en las [Opciones](16_optionen.md#optionen_einsatz); lo que cambies aquí cambia también allí, y al revés.

- «Impresora» indica la impresora predeterminada y si imprime en dos colores. Se elige en las opciones, el enlace de debajo lleva allí. Con una impresora monocolor, «integrado» está bloqueado; «como incrustación» funciona siempre.
- «Fondo de color», «Capa de color» y «Holgura» como en [Fondo de color](#zweifarbig) y [Holgura](#spiel). «Espigas automáticas» solo está en «Huecos».
- «Texto» con «en segundo color» (solo en relieve) y «Etiqueta aparte» como en [Etiquetas](#einsatz_beschriftung).
- «Formas» cuenta las formas rebajadas con fondo de color. «todas» y «ninguna» activan o desactivan la casilla «Fondo de color» de todas las formas rebajadas en un solo paso, también en un bin con compartimentos y en cuadrículas. Los pedestales no llevan capa de color y no cuentan.

El resumen de la cabecera dice, por ejemplo, «Fondo: como incrustación · Texto: en relieve, color 2 · 3 formas de color»; con una impresora monocolor, delante pone «monocolor».

## Base {#einsatz_fuss}

La base es el perfil bajo el bin que encaja en la baseplate. Los insertos nuevos no tienen orificios para imán; los archivos antiguos sin este dato se siguen leyendo con imanes.

### Orificios para imán {#magnete}

{{karte:magnete}}

Por defecto son Ø 6,5 mm y 2,4 mm de profundidad, adecuados para imanes de disco de 6 × 2 mm. Se permiten Ø 1 a 20 mm y 0,2 a 10 mm de profundidad. La baseplate necesita entonces la variante «con orificios para imán», ver [Baseplate](14_grundplatte.md#grundplatte_variante).

> **Por experiencia:** los imanes se suelen fijar con una gota de pegamento.

Los orificios para imán y para tornillo no son compatibles con espigas en el mismo sitio. Lo que se pierde se explica en [Espiga](#zapfen).

### Imanes embebidos {#magnete_eingedrueckt}

{{karte:magnete_eingedrueckt}}

En «Montaje» eliges cómo entran los imanes en el bin: «abierto por abajo», como hasta ahora, pegados en orificios abiertos, o «embebido». Entonces cada imán queda en una cavidad cerrada dentro del fondo. Debajo queda el «Fondo debajo» (0,6 mm por defecto) y encima un techo de al menos 0,6 mm. Cavidad y techo siguen la rejilla de capas de 0,2 mm.

La impresora tiene que detenerse antes de imprimir el techo. La línea bajo «Fondo debajo» indica la altura de la pausa, y el diálogo de exportación también. PrusaSlicer recibe la pausa dentro del 3MF; se aplica si abres el archivo como proyecto. En Bambu Studio añades la pausa a mano en el control de capas de la vista previa, en la capa con la altura indicada. La altura vale para capas de 0,2 mm.

**Polaridad:** coloca todos los imanes con la misma cara hacia arriba. Un imán puesto al revés repele al vecino, y eso solo lo notas cuando el techo ya está cerrado. Lo más fácil es tomar los imanes en una pila y separar cada vez el de abajo.

Con imanes embebidos, el fondo está cerrado por abajo. Entonces no hay orificios para tornillo: el interruptor «Tornillos» está bloqueado, pero sus valores se conservan y vuelven a valer con «abierto por abajo».

### Orificios para tornillo {#schrauben}

{{karte:schrauben}}

Por defecto son Ø 3 mm y 6 mm de profundidad. Se permiten Ø 1 a 10 mm y 0,5 a 20 mm de profundidad. Para atornillar, la baseplate necesita la variante «con avellanados para tornillo».

### Patrón de orificios {#lochmuster}

{{karte:lochmuster}}

«cuatro por unidad» es la forma habitual de Gridfinity. «solo esquinas del bin» ahorra imanes en bins grandes: un bin de 4 × 3 necesita entonces cuatro en lugar de 48. La selección está en gris mientras no haya orificios para imán ni para tornillo activados.

## Huecos {#einsatz_taschen}

El grupo «Huecos» se aplica a todos los huecos del inserto. «Profundidad del hueco» es por defecto «Altura de la herramienta», es decir, la altura de la herramienta en la biblioteca; la herramienta queda entonces enrasada con el borde superior. Bajo el campo aparece la altura de herramienta con la que calcula el inserto (la versión de la herramienta en el inserto); con varias herramientas de alturas distintas, la menor y la mayor. En la pestaña «Selección», bajo la profundidad de la herramienta elegida aparece su altura, así ves también tras un cambio lo que de verdad necesita. Si la biblioteca tiene ahora otra altura, aparece detrás, por ejemplo «Altura de la herramienta 10,0 mm · Biblioteca 14,0 mm»; si la herramienta se borró allí, pone «no está en la biblioteca». La profundidad y el offset se pueden sobrescribir por herramienta en la pestaña «Selección»; los valores propios aparecen en la lista «Herramientas en el inserto» en negrita y azul, y «Por defecto» los restablece.

### Fondo {#boden}

{{karte:boden}}

Por defecto son 2 mm, se permiten de 0,4 a 20 mm. Más fondo hace el bin más rígido y más pesado.

### Offset {#offset}

{{karte:offset}}

Por defecto es 0,5 mm por lado, se permite de 0 a 5 mm.

![Offset alrededor entre la herramienta y la pared del hueco, vista superior](bild:offset)

> **Por experiencia:** para herramientas lisas de metal suelen bastar 0,5 a 1 mm. Los mangos blandos o una foto poco precisa necesitan más. En caso de duda, prueba con una pequeña impresión de prueba o con el [PDF 1:1](15_export_drucken.md#export_pdf) para colocar encima.

El offset de cada herramienta se cambia en la pestaña «Selección», en «Hueco de esta herramienta».

### Chaflán {#fase}

{{karte:fase}}

Por defecto son 0,5 mm, se permiten de 0 a 3 mm, con un ángulo de 45°. 0 significa sin chaflán. Cada abertura puede tener su propio valor: haz clic en el borde en la vista superior o en la vista previa 3D; <kbd>Ctrl</kbd> selecciona varios. La pestaña «Selección» muestra entonces «Chaflán de la abertura», y «Por defecto» descarta el valor propio. En el menú contextual de un borde están «Chaflán…» y «Chaflán por defecto».

Si la pared es más baja que el chaflán, el programa limita el chaflán y lo indica en la comprobación.

### Pared mínima {#steg}

{{karte:steg}}

Por defecto son 2 mm, se permiten de 0 a 10 mm.

> **Por experiencia:** por debajo de unos 1,2 mm, las paredes quedan finas al imprimir y se rompen con facilidad. Depende de la boquilla y del material.

La pared mínima también se aplica al organizar y al ajustarse: dos huecos se ajustan uno al otro a la distancia de la pared, no al tocarse.

### Fondo de color {#zweifarbig}

{{karte:zweifarbig}}

La selección tiene tres niveles:

- «no»: sin fondo de color.
- «integrado»: la segunda boquilla imprime la capa de color dentro del bin. Solo funciona con una impresora predeterminada bicolor; con una monocolor el nivel está bloqueado y el motivo aparece en la entrada.
- «como incrustación»: la capa de color pasa a ser una pieza propia. El bin recibe ahí un rebaje del grosor de la capa; la incrustación la imprimes aparte y la colocas. Funciona con cualquier impresora.

«Capa de color» es el grosor, de 0,2 a 3 mm, por defecto 0,6 mm. La capa está en los fondos de los huecos de herramienta, incluidas sus zonas. Las muescas para dedos quedan en el color base. Una forma solo recibe la capa de color si en sus propiedades está marcada la casilla «Fondo de color», por ejemplo el círculo para un vaso de llave.

El ajuste vale para todos los insertos; el mismo está en las [Opciones](16_optionen.md#optionen_einsatz) y en el diálogo «Bin estándar».

Sobre las incrustaciones:

- Las áreas que se tocan forman una sola pieza. Si hay áreas de color a distintas alturas de fondo, por ejemplo por zonas o formas más profundas, cada altura recibe su propia incrustación plana.
- La incrustación se imprime del revés, con la cara visible sobre la cama.
- Los restos pequeños en los que no cabe un círculo de 2 mm quedan en el color base.
- Los textos y códigos del fondo de color pasan a la incrustación. Con «relleno bicolor», la incrustación es bicolor: el texto queda a ras dentro de ella en el color base, lo que necesita una impresora de dos colores. Con «hundido», el texto se hunde en la incrustación desde la cara vista, como máximo capa de color − 0,2 mm. Si la capa de color mide menos de 0,4 mm, el texto se vacía. El texto en relieve se vacía como hasta ahora.
- En STL o STEP, una incrustación bicolor es de un solo color, con el texto hundido.
- Exportar e imprimir escriben las incrustaciones en un segundo archivo, ver [Incrustaciones y etiquetas](15_export_drucken.md#export_einlagen).

### Línea de herramienta {#werkzeuglinie}

Si una herramienta de la biblioteca tiene capa de línea, por ejemplo el contorno real bajo un hueco elástico, el inserto imprime ese contorno como línea en el fondo de color integrado del hueco. Las tres filas están en el grupo «Huecos» debajo de «Holgura» y solo se ven en el modo experto:

- «Línea de herramienta» activa o desactiva la línea para todas las herramientas con capa de línea; por defecto, sí. A la derecha pone cuántas herramientas del inserto tienen capa de línea.
- «Ancho» es el ancho de la línea, por defecto 1,0 mm.
- «Distancia» es el retranqueo hacia dentro desde el contorno de la línea, por defecto 1,0 mm, como mínimo 0,1 mm. Un retranqueo que la capa de línea ya tiene en Captura se suma: medida desde el borde de la herramienta, la línea queda hacia dentro el retranqueo de la capa de línea más la distancia.

Así se imprime:

- «integrado»: la línea se vacía en la capa de color y se rellena a ras en el color base, como el texto en el fondo de color.
- «como incrustación» y «no»: sin línea. La incrustación sigue siendo una pieza, las filas aparecen en gris y los valores se mantienen.

Entre los dos lados de la línea queda siempre al menos un ancho de línea de color. Donde la herramienta es demasiado estrecha para ello (menos de dos veces la distancia más tres veces el ancho, 5 mm con los valores por defecto), falta la línea. En una punta, los dos lados se unen en un pequeño arco. Los restos de menos de 3 mm se descartan; un tramo que cruza un límite de zona cuenta como un todo. Si el hueco tiene zonas o formas con fondo de color a otra altura, la línea también está allí, cada vez sobre su fondo. Lo que sobresale del fondo de color se recorta, y el texto o el código en el fondo interrumpen la línea.

En la vista superior, un trazo fino verde lima marca su centro; en la vista previa 3D, del color base, tal como se imprime. Para cada herramienta se pueden cambiar interruptor, ancho y distancia en «Hueco de esta herramienta» de la pestaña «Selección»; los valores propios aparecen en negrita y «Por defecto» los revierte. Si el ancho es menor que el módulo mínimo de la impresora, aparece un aviso amarillo. Se imprime igualmente. Para ello, el dibujo (DXF, SVG, PDF) tiene la capa «Linie» con los bordes de la línea. Sin fondo de color integrado, muestra a título informativo el contorno de la línea de la herramienta.

### Holgura {#spiel}

{{karte:spiel}}

La holgura es por lado: de 0 a 0,5 mm, por defecto 0,1 mm. El orificio para una espiga mide Ø 2 mm más dos veces la holgura. El campo solo está disponible con «como incrustación» o «Etiqueta aparte»; si no, está en gris.

> **Por experiencia:** si la incrustación queda apretada tras la primera impresión, prueba con 0,15 o 0,2 mm. Si se cae, ayuda menos holgura o una espiga.

## Voladizo y parte inferior {#einsatz_ueberstand}

### Voladizo {#ueberstand}

{{karte:ueberstand}}

El voladizo mide de 0 a 41 mm por lado, es decir, menos de una unidad; más sería un bin más grande. Está pensado para cajones cuyo borde no coincide con un número entero de unidades: el inserto rellena entonces el resto junto a la cuadrícula.

Bajo cada voladizo eliges la «Parte inferior»:

- «base» (por defecto) continúa el patrón de la base en la cuadrícula y lo corta recto 0,25 mm antes del borde. Así el inserto se asienta en una celda parcial de la baseplate.
- «plana» termina a la altura de la baseplate, por ejemplo sobre un campo libre. Al imprimir necesita soportes.

Sobre la base, el voladizo es macizo y los huecos tienen en él la profundidad completa. En el planificador, «Proponer voladizo…» propone el valor adecuado, ver [Cajón](13_schublade.md#schublade_ueberstand). Los archivos exportados llevan «_Ueberstand» en el nombre.

## Compartimentos y bin estándar {#einsatz_faecher}

«Bin estándar…» en la barra de acciones crea un bin nuevo. El diálogo pregunta el tipo, el tamaño (de 1 a 20 unidades), la altura, los compartimentos, el labio de apilado, los orificios, el voladizo y «Fondo de color».

- Tipo «Compartimentos»: un bin vacío por dentro con separadores, por ejemplo para tornillos o piezas pequeñas. No admite herramientas ni muescas para dedos, pero sí formas, textos, códigos y espigas, consulta [Formas, textos y códigos en un compartimento](#form_hoehe).
- Tipo «macizo»: un inserto macizo de tamaño y altura fijos. En él colocas herramientas de la biblioteca, formas y cuadrículas, por ejemplo orificios para puntas.

En un bin con compartimentos, la vista superior muestra los separadores y, en cada compartimento, su medida interior. Un clic selecciona un separador con los tramos alineados con él; <kbd>Ctrl</kbd>+clic, solo el tramo pulsado. Al arrastrar se mueve el separador; se ajusta a divisiones iguales y a la línea de otros separadores, con <kbd>Alt</kbd> libre en mm enteros. Un doble clic o «Posición del separador…» pregunta la medida interior. <kbd>Supr</kbd> quita el separador seleccionado. «Separador vertical» y «Separador horizontal» del grupo «Compartimentos» colocan un separador nuevo con un clic en el compartimento.

### Compartimentos iguales {#faecher}

{{karte:faecher}}

«Dividir por igual…» del grupo «Compartimentos» pregunta x × y, de 1 a 10 cada uno. Si has cambiado separadores a mano, el programa pregunta antes. Ningún compartimento queda más estrecho de 5 mm. En un inserto sin compartimentos, el grupo solo muestra una indicación sobre «Bin estándar…».

### Grosor de los separadores {#trennwand}

{{karte:trennwand}}

La fila «Separadores» del diálogo «Bin estándar…», de «Dividir por igual…» y del grupo «Compartimentos» ajusta el grosor de todos los separadores, de 0,8 a 3,0 mm, 1,2 mm por defecto. Los separadores se quedan sobre su línea central y los compartimentos se estrechan en proporción; si estaban divididos por igual, el programa los vuelve a dividir por igual con el nuevo grosor. «Usar como plantilla…» en un bin con compartimentos convierte grosor y radio en la plantilla para bins estándar nuevos.

### Radio de los separadores {#wandradius}

{{karte:wandradius}}

El radio de al lado redondea las aristas verticales allí donde se unen dos separadores o un separador toca la pared exterior, de 0 a 10 mm. Hacia el fondo la arista queda viva y las esquinas del interior conservan su redondeo. En un compartimento estrecho cabe como máximo la mitad de su ancho interior; allí el programa construye el radio menor y lo indica en amarillo.

### Formas, textos y códigos en un compartimento {#form_hoehe}

{{karte:form_hoehe}}

En un bin con compartimentos colocas círculo, rectángulo, ranura, hexágono, «Cuadrícula…», texto, código y espiga como en un bin macizo, también con clic derecho en el compartimento. «Cuadrícula…» coloca la cuadrícula centrada en el compartimento seleccionado. La muesca para dedos, la línea de corte y las herramientas de la biblioteca siguen bloqueadas.

La «Altura» de una forma cuenta desde el fondo del compartimento: negativa rebajada, positiva elevada como pedestal. Un rebaje solo entra en el fondo del compartimento, debajo quedan 0,8 mm, con «Fondo de color» por debajo de la capa de color. Sobre un orificio para imán o tornillo, los 0,8 mm cuentan desde su borde superior; si no queda sitio, la forma no se construye. Un pedestal llega como mucho hasta el borde superior de los separadores. Lo que pida más se limita, y un aviso amarillo indica el fondo necesario. Los textos y códigos quedan sobre el fondo del compartimento en el acabado del inserto, con el mismo límite; en un fondo de color van a la incrustación. Un código lleva el nombre del inserto.

Cada elemento queda por completo en un compartimento. Un pedestal puede tocar un separador y se funde con él, como mucho hasta la mitad del separador. Tampoco puede quedar sobre la rampa de un scoop. Si no, el elemento se marca con trazos rojos y no se construye, ya al arrastrar; el motivo aparece en la barra de estado y en la selección. Si mueves separadores o divides de nuevo, los elementos se quedan donde están. Al moverlos, también se ajustan al centro y al borde del compartimento.

### Scoop {#scoop}

{{karte:scoop}}

Un scoop es una rampa redondeada entre el fondo del compartimento y una pared del compartimento. Las piezas pequeñas, como tornillos, las empujas con el dedo por ella fuera del compartimento en lugar de rascarlas de la esquina. Clic derecho en el compartimento y luego «Scoop»: pared delante, detrás, izquierda o derecha; «Sin scoop» lo desactiva y «Radio …» pregunta el radio. Lo mismo puedes hacer en la página «Compartimento» de la pestaña «Selección».

El radio es de 10 mm si no cambias nada, como mínimo 3 mm. No supera la altura del compartimento ni la mitad del ancho del compartimento en perpendicular a la pared: entonces el programa construye el radio menor e indica el motivo en amarillo. Si quedan menos de 3 mm, el scoop se omite.

Si divides a mano un compartimento con scoop, la mitad junto a la pared del scoop lo conserva; si el nuevo separador va en perpendicular a la pared del scoop, lo conservan las dos mitades. «Dividir por igual…» elimina todos los scoops y pregunta antes. Sobre la rampa no puede haber nada: una espiga allí se omite, las formas, textos y códigos se marcan con trazos rojos y no se construyen. Con fondo de color no hay capa de color bajo la rampa, la incrustación termina en su pie.

También un rectángulo rebajado puede llevar un scoop, en un bin macizo suelto o en un hueco, y en un bin con compartimentos: en la página «Forma» de la pestaña «Selección», en la fila «Scoop», o con clic derecho sobre el rectángulo. La pared es un lado del rectángulo; «delante» es el lado que queda delante sin giro, y si giras el rectángulo, la rampa gira con él. El radio no supera la profundidad de la forma (en un hueco: el escalón bajo el fondo del hueco) ni la mitad de su ancho en perpendicular a la pared. El chaflán de la abertura también rodea el lado del scoop; a cambio, la rampa termina justo bajo el chaflán, y si le falta más de 1 mm, lo indica un aviso amarillo. El fondo de color de la forma termina antes de la rampa. Si pones el rectángulo como elevado, el scoop se queda guardado pero no se construye; «ninguno» lo desactiva. Círculo, ranura y hexágono no tienen.

## Etiquetas {#einsatz_beschriftung}

El grupo «Etiquetas» define la ejecución de todos los textos y códigos del inserto:

- «hundido»: profundidad de 0,2 a 3 mm.
- «relleno bicolor (a ras)»: el texto se rellena con el segundo color y queda a ras. En el 3MF es una pieza propia «Color».
- «en relieve»: altura de 0,2 a 2 mm, opcionalmente «en segundo color».

Un inserto nuevo empieza con «relleno bicolor (a ras)» y 0,2 mm; con una impresora predeterminada monocolor, con «hundido» y 0,6 mm. Si el espacio sobre la base no basta para la profundidad completa, un aviso amarillo indica a cuánto se limita.

Los textos y códigos en sí se colocan con la barra de dibujo, ver [Texto](#text) y [Código](#code).

### Etiqueta aparte {#label_separat}

{{karte:label_separat}}

El bin recibe por cada texto o código un hueco plano de 1,2 mm de profundidad, con esquinas redondeadas y 1 mm de margen alrededor del texto. La etiqueta es una placa, más pequeña que el hueco en la holgura, a ras con la parte superior del bin. El texto sobresale de ella en la profundidad ajustada.

En una impresora monocolor, la etiqueta recibe un cambio de color donde empieza el texto. En una impresora bicolor, placa y texto van en los dos filamentos. Las etiquetas y las incrustaciones van al mismo segundo archivo, ver [Incrustaciones y etiquetas](15_export_drucken.md#export_einlagen).

«Etiqueta aparte» es independiente del fondo de color. Merece la pena, por ejemplo, si quieres el texto en otro color pero solo tienes una impresora monocolor.

### Usar como plantilla {#einsatz_standard}

{{karte:einsatz_standard}}

El botón «Usar como plantilla…» está bajo el grupo «Etiquetas» y también en el menú contextual de la vista superior vacía. Abre un diálogo con una casilla por ajuste: labio de apilado, orificios, fondo, profundidad del hueco, offset, chaflán, pared mínima, texto y «Etiqueta aparte». Cada fila muestra el valor y, debajo, «antes …» si la plantilla era distinta. «Todos» y «Ninguno» cambian todas las casillas a la vez, y «Aplicar» convierte en plantilla solo lo marcado.

Los insertos nuevos, «Nuevo inserto desde Captura» y los bins estándar empiezan con ella. Los insertos guardados no cambian. En un bin con compartimentos solo están disponibles labio, orificios, fondo y separadores; sin compartimentos, los separadores están bloqueados. «Restablecer plantilla…» en las [Opciones](16_optionen.md#optionen_einsatz) recupera la plantilla de fábrica.

## Pestaña «Selección» {#einsatz_auswahl}

La pestaña «Selección» muestra los campos del elemento elegido: herramienta, muesca para dedos, forma, zona, línea de corte, texto, código, espiga, separador o el borde de una abertura. Para una herramienta son posición, rotación, «Reflejar», «Hueco de esta herramienta» con profundidad, offset y, en una herramienta con capa de línea, la [línea de herramienta](#werkzeuglinie), «Guardar como plantilla de la herramienta», «Duplicar» y «Quitar».

«Guardar como plantilla de la herramienta» escribe en la biblioteca las formas, líneas de corte, zonas y textos de esta herramienta. La próxima vez que la coloques, vienen con ella como copia. Una plantilla existente se sustituye tras confirmar.

### Posición {#lage}

{{karte:lage}}

«Posición x» y «Posición y» tienen precisión de 0,1 mm, x hacia la derecha, y hacia arriba. Las flechas mueven 1 mm, con <kbd>Mayús</kbd> 0,1 mm. Si hay varias herramientas seleccionadas, el menú contextual tiene un submenú «Alinear», ver [Cuadrícula y alineación](#einsatz_rastung).

### Rotación {#drehung}

{{karte:drehung}}

El campo «Rotación» muestra el ángulo en grados, en sentido antihorario. Los botones «↺ 90°» y «↻ 90°» giran 90°. Con el tirador de giro de la vista superior, la herramienta gira en grados enteros y se ajusta a múltiplos de 5°, con <kbd>Mayús</kbd> sin ajuste. Las formas, textos, líneas y zonas de la herramienta giran con ella.

### Reflejar {#spiegeln}

{{karte:spiegeln}}

La foto muestra la herramienta desde arriba. Si en el cajón está con el otro lado hacia arriba, por ejemplo unos alicates con mango curvado, el hueco tiene que estar reflejado. Organizar nunca refleja por su cuenta.

## Barra de dibujo {#einsatz_zeichenleiste}

La barra de dibujo está en vertical arriba a la izquierda de la vista superior: «Selección», «Muesca», círculo, rectángulo, ranura, hexágono, «Cuadrícula», «Corte», «Texto», «Código» y, solo con «como incrustación», «Espiga». Un segundo clic en el mismo botón o <kbd>Esc</kbd> termina la herramienta. Mientras está activa, sus pasos aparecen en la barra de estado.

Si hay una herramienta de dibujo activa y un tirador queda bajo el ratón, el tirador tiene prioridad: arrastrar gira o mueve en lugar de crear un elemento nuevo.

### Muesca para dedos (G) {#griffmulde}

{{karte:griffmulde}}

Al arrastrar se crea una muesca alargada de A a B; un clic coloca una redonda. En la pestaña «Selección» están «Ancho», «Longitud» (0 significa redonda), «Ángulo», «Profundidad» y «Redondeo». La profundidad es por defecto «como el hueco»; libre llega hasta justo por encima del fondo. «Restablecer» vuelve a tomar la profundidad del hueco. Una muesca alargada tiene un tirador de giro que la gira alrededor de su centro.

Una muesca junto a una herramienta se mueve con ella. Si junto a la muesca queda una pared más estrecha que el doble del redondeo, el programa la rebaja en recto en el cuerpo, como muestra la vista superior. Las muescas quedan en el color base dentro del fondo de color.

### Círculo (K) {#kreis}

{{karte:kreis}}

Un clic coloca Ø 10 mm. Para muchos orificios iguales, por ejemplo para puntas, «Cuadrícula» es más cómodo: crea en un paso columnas × filas de formas iguales, con holgura y pared entre ellas. Por defecto son diez hexágonos de 6,35 mm para puntas de 1/4". La cuadrícula nueva es un [grupo](#einsatz_gruppen) que puedes desagrupar si hace falta.

Para todas las formas vale: si el centro queda sobre una herramienta, la forma depende de ella y se mueve con ella. Su «Altura relativa» cuenta entonces desde el fondo del hueco, negativa más profunda, positiva como pedestal. Sin herramienta debajo, la forma queda libre, cuenta desde el borde superior, recibe el chaflán arriba y solo va hacia abajo. En un bin con compartimentos cuenta desde el fondo del compartimento y también puede elevarse, consulta [Formas, textos y códigos en un compartimento](#form_hoehe). La vista superior colorea las formas según la profundidad. Si una forma llega demasiado hondo o un pedestal supera el borde superior, se limita y se marca con trazos amarillos.

El tirador del centro mueve, el de la esquina cambia el tamaño y el pomo de encima gira en grados enteros y se ajusta a múltiplos de 5° (<kbd>Mayús</kbd> sin ajuste).

### Rectángulo (E) {#rechteck}

{{karte:rechteck}}

Se traza de esquina a esquina; un clic coloca 20 × 10 mm. En la pestaña «Selección» están las medidas con precisión de 0,1 mm, «Esquinas» (radio de esquina, como máximo la mitad del lado más corto), «Lados iguales», rotación y altura. Un rectángulo junto a una herramienta sirve, por ejemplo, para el cuadradillo de una carraca, que va más hondo que el resto.

### Ranura (O) {#langloch}

{{karte:langloch}}

Se traza de esquina a esquina; un clic coloca 20 × 8 mm. Los extremos son siempre semicirculares. Se gira como el rectángulo.

### Hexágono (H) {#sechskant}

{{karte:sechskant}}

Se traza del centro al flanco; un clic coloca una entrecaras de 6,35 mm para puntas de 1/4". La medida es la entrecaras (EC); los flancos quedan a izquierda y derecha. Para un portapuntas, añade algo de holgura en el diálogo de cuadrícula; por defecto son 0,2 mm, es decir, 6,55 mm.

### Línea de corte (L) {#schnitt}

{{karte:schnitt}}

Los clics colocan puntos; doble clic, <kbd>Intro</kbd> o clic derecho terminan la línea, <kbd>Esc</kbd> cancela. Arrastrar con el botón derecho sigue moviendo la vista mientras tanto.

Los puntos se ajustan a las esquinas del contorno verde del recorte y al inicio, centro y final de los arcos. Los tramos que se desvían como máximo 2° de la horizontal o la vertical se enderezan; una etiqueta indica, por ejemplo, «horizontal · 45 mm». <kbd>Alt</kbd> desactiva el ajuste y el enderezado. Un extremo dentro del hueco se prolonga en el cálculo en línea recta hasta el primer borde. Si la línea no llega al hueco, queda con trazos rojos y sin efecto.

Después, un clic en una parte del hueco la selecciona como zona. En la pestaña «Selección» aparece entonces «Altura relativa»: positiva como apoyo más alto, por ejemplo para un mango, negativa más profunda. Las formas tienen prioridad sobre las zonas. Las líneas y zonas se mueven con la herramienta. <kbd>Esc</kbd> vuelve de la zona a la herramienta, <kbd>Supr</kbd> quita la línea o la zona.

### Texto (T) {#text}

{{karte:text}}

Un texto nuevo lleva el nombre de la herramienta más cercana; el campo de texto recibe el foco al instante con el contenido seleccionado. Como máximo dos líneas; <kbd>Ctrl</kbd>+<kbd>Intro</kbd> confirma. «Altura de mayúsculas» va de 4 a 20 mm. Con el tirador de giro, el texto gira en pasos de 15°, con <kbd>Alt</kbd> o <kbd>Mayús</kbd> libremente.

«Fuente» elige para cada texto una fuente TrueType u OpenType instalada; la predeterminada es Atkinson Hyperlegible Bold. La lista se crea al desplegarla por primera vez y para ello tarda unos segundos. Si una fuente falta en el equipo, aparece como «Nombre (no instalada)» y se usa Atkinson.

Cómo se imprime el texto se explica en [Etiquetas](#einsatz_beschriftung). Si un texto queda sobre un borde entre dos niveles, se pierden caracteres; la comprobación dice cuántos.

### Código (D) {#code}

{{karte:code}}

El código lleva el fabricante y la referencia del catálogo de la herramienta, una línea por campo. Sin datos de catálogo queda vacío, y la comprobación indica el campo que falta. La cámara de un móvil lee el código impreso.

El lado está en «automático»: el más pequeño que permiten el contenido y el módulo mínimo de la impresora, de 5 a 60 mm. Un cambio a mano lo desactiva. Si el código es demasiado pequeño para el módulo mínimo, se pone en rojo y la comprobación indica el tamaño necesario. El módulo mínimo se ajusta por impresora en las [Opciones](16_optionen.md#optionen_drucker), por defecto 1,0 mm.

### Espiga (Z) {#zapfen}

{{karte:zapfen}}

La herramienta «Espiga» solo existe con «Fondo de color: como incrustación». Una espiga mide Ø 2 mm y 1 mm de alto; en el bin se crea debajo un orificio de Ø 2 mm más dos veces la holgura y 1,2 mm de profundidad. En un bin con compartimentos está además en el menú contextual de cada compartimento. Un clic solo coloca una espiga si ahí está permitida; si no, no coloca nada y la barra de estado indica el motivo. El modo sigue activo hasta <kbd>Esc</kbd>.

«Espigas automáticas» del grupo «Huecos» coloca dos espigas por incrustación lo más separadas posible y sustituye las existentes. En incrustaciones muy pequeñas se coloca una en el centro o ninguna.

Una espiga está permitida si su orificio queda entero dentro de un área de color en el interior del labio de apilado. Se descarta si el orificio toca un orificio para imán o para tornillo o un texto hundido o vaciado, o si queda poco fondo debajo. Bajo un texto con relleno bicolor sí puede ir. La vista superior la muestra entonces con trazos rojos, y un clic en ella indica el motivo. Si está muy cerca del borde de la incrustación, aparece un aviso.

Las espigas se mueven como los demás elementos, <kbd>Supr</kbd> las quita. Con otro nivel del fondo de color quedan ocultas, no borradas.

## Cuadrícula y alineación {#einsatz_rastung}

Las herramientas, formas, textos, códigos, muescas para dedos y espigas se ajustan al moverlos y al crearlos, salvo con la tecla <kbd>Alt</kbd> pulsada. La referencia es el rectángulo envolvente del elemento; en una herramienta, el hueco con offset.

La barra bajo la vista superior tiene cuatro interruptores con iconos. Al arrastrar, una línea verde discontinua muestra a qué se está ajustando el elemento: un círculo en un centro, un cuadrado en un borde. Con todos los interruptores apagados, todo queda libre. Los ajustes valen por equipo. En un bin con compartimentos, el centro se ajusta además al centro del compartimento (con «Líneas centrales») y los bordes al borde del compartimento (con «Guías de alineación»).

Si hay varias herramientas seleccionadas, el menú contextual tiene un submenú «Alinear» con «Alinear a la izquierda», «Alinear a la derecha», «Alinear arriba», «Alinear abajo», «Centros en una misma horizontal», «Centros en una misma vertical» y, a partir de tres herramientas, «Distribuir en horizontal» y «Distribuir en vertical». Cada uno es un paso para <kbd>Ctrl</kbd>+<kbd>Z</kbd>.

### Cuadrícula {#rast_raster}

{{karte:rast_raster}}

Se puede elegir entre 1, 2, 2,5, 5 y 10 mm, así como 42/2, 42/3, 42/4 y 42/6; por defecto 5 mm. Con la cuadrícula activada, la vista superior la muestra como puntos finos, y el centro salta siempre al punto más cercano. Las guías de alineación, líneas centrales y espaciados tienen prioridad si están a media celda de cuadrícula como máximo. x e y se ajustan por separado.

El tirador de tamaño de una forma lleva el borde a una línea de la cuadrícula mientras la forma esté girada un múltiplo de 90°. En el círculo y el hexágono, el diámetro y la entrecaras avanzan en pasos de cuadrícula, con <kbd>Mayús</kbd> en 0,5 mm.

### Guías de alineación {#rast_fluchten}

{{karte:rast_fluchten}}

Una guía actúa en cuanto el borde o el centro está a 8 píxeles de pantalla como máximo. Dos huecos mantienen la pared mínima. El borde del bin no es un tipo de ajuste. Las guías de alineación siguen disponibles también con «Tamaño automático».

### Líneas centrales {#rast_mitte}

{{karte:rast_mitte}}

Útil para colocar una sola herramienta o un texto exactamente en el centro. Con voladizo, las líneas centrales están en el centro de la superficie base, no del bin completo.

### Espaciado igual {#rast_abstaende}

{{karte:rast_abstaende}}

Bueno para una fila de destornilladores: la primera distancia la fijas a mano y las siguientes se ajustan al mismo valor. Para una fila ya hecha, «Distribuir en horizontal» del menú contextual es más rápido. El espaciado igual sigue disponible también con «Tamaño automático».

## Vista previa 3D {#einsatz_vorschau}

La vista previa 3D muestra el bin terminado y sigue a un cambio en unos 0,1 a 0,5 s; en el primer arranque tarda unos segundos más. Un inserto con voladizo tarda más tras un tamaño nuevo.

![Vista previa 3D](bild:einsatz_3d)

El botón izquierdo gira, la rueda del ratón hace zoom y el botón derecho desplaza. Doble clic o «Restablecer» en la cabecera vuelve a la vista inicial. Un clic en un borde selecciona la abertura, por ejemplo para un chaflán propio. El interruptor «Mostrar vista previa 3D» de la barra de acciones oculta la vista previa; la vista superior ocupa entonces todo el ancho y no se calcula nada.

Los fondos de los huecos se colorean según la profundidad, y las incrustaciones y etiquetas en el segundo color.

## Guardar, abrir, importar {#einsatz_speichern}

«Guardar» (<kbd>Ctrl</kbd>+<kbd>S</kbd>) guarda el inserto como JSON en la carpeta `Einsätze` de la carpeta principal, con una imagen de vista previa y un archivo STEP al lado. «Abrir…» carga un inserto desde ahí. «Importar…» copia un archivo de inserto desde fuera a la carpeta y lo abre.

Si cierras el programa con un inserto sin guardar, pregunta «Guardar», «Descartar» o «Cancelar». <kbd>Ctrl</kbd>+<kbd>Z</kbd> deshace cada paso en el inserto.

Imprimir y exportar se explican en [Exportar e imprimir](15_export_drucken.md).
