# Cajón

En el área «Cajón» (<kbd>Ctrl</kbd>+<kbd>4</kbd>) planificas dónde va cada inserto dentro de un cajón. Del plan salen la baseplate, la lista de materiales y el trabajo de impresión de todo el cajón.

Un cajón se crea en [Bibliotecas › Cajones](11_bibliotheken.md#schubladen), con ubicación, armario y número. Allí, «Planificar» o un doble clic lo abren aquí. Sin ancho y fondo en la medida interior no se puede planificar; la medida también se puede introducir en el inspector de esta página.

Estructura de la página: la barra de acciones tiene a la izquierda la selección del cajón y «Guardar», y a la derecha «Exportar…» para las baseplates y, en azul, «Crear trabajo de impresión…». A la izquierda está la lista «INSERTOS», en el centro el plan con la barra flotante de modos y a la derecha el inspector.

![Planificador de cajones](bild:schublade_planer)

## Flujo típico {#schublade_ablauf}

1. Comprobar la medida interior: ancho y fondo en mm, medidos por dentro. La altura útil es opcional.
2. Si hace falta, poner separadores y cambiar campos, por ejemplo para un hueco sin cuadrícula.
3. Arrastrar insertos de la lista de la izquierda al plan.
4. «Guardar» (<kbd>Ctrl</kbd>+<kbd>S</kbd>).
5. «Crear trabajo de impresión…» guarda todo lo necesario para imprimir en una carpeta.

## Campos y cuadrícula {#schublade_felder}

Un cajón nuevo es un único campo Gridfinity que ocupa toda la superficie. El plan muestra la cuadrícula como líneas. Lo que en el borde no llega a unidades enteras se convierte en celdas parciales, en azul y con su medida. Cada celda parcial recibe el hueco de una celda entera, cortado en vertical en el borde de la placa. Los restos de menos de 0,1 mm quedan como holgura a la pared.

Un clic cerca del borde de un campo alinea la cuadrícula con ese borde y un segundo clic la vuelve a centrar. En el inspector también se puede elegir la alineación por eje: «a la izquierda», «centrada», «a la derecha», y lo mismo delante y detrás. Así decides tú dónde van las celdas parciales, por ejemplo todas al fondo, donde rara vez se mete la mano.

Cada campo muestra su superficie libre en unidades.

## Modos {#schublade_modi}

La barra flotante sobre el plan tiene tres modos:

«Seleccionar» (<kbd>V</kbd>): hacer clic en un campo, un separador o un inserto. Un separador se mueve por el asa redonda del centro; un doble clic pide la medida exacta y <kbd>Supr</kbd> lo quita.

«Separador» (<kbd>W</kbd>): en el inspector, elegir «Vertical» (de delante a detrás) u «Horizontal» (de izquierda a derecha) y hacer clic en el campo. El separador atraviesa todo el campo y después vuelve a estar activo «Seleccionar».

«Cambiar campo» (<kbd>F</kbd>): un clic cambia un campo entre Gridfinity y libre. Los campos libres no llevan baseplate. Solo admiten insertos planos, consulta [Insertos planos y espacio restante](#schublade_restmass), o se quedan vacíos para piezas pequeñas sueltas.

<kbd>Esc</kbd> vuelve a «Seleccionar».

## Separadores {#schublade_waende}

Un separador divide un campo en dos. Se ajusta donde el campo de al lado mide justo unidades enteras, es decir, n × 42 mm más 2 × 0,5 mm de holgura. La etiqueta de debajo indica los dos lados, por ejemplo «izquierda 4 U + 0 mm | derecha 8 U + 4 mm». Con <kbd>Alt</kbd> se ajusta libremente en mm enteros.

Más rápido es con clic derecho en el campo: «Separador vertical aquí» o «Separador horizontal aquí» pone el separador en el punto del clic. Si el campo es demasiado estrecho, la entrada aparece en gris; un separador necesita sitio a ambos lados.

Un separador solo se puede quitar si a cada lado hay un único campo. Si sostiene otros separadores, quita primero esos.

## Colocar insertos {#schublade_einsaetze}

La lista «INSERTOS» muestra todos los insertos con su miniatura y un recuento, por ejemplo «2 de 3 colocados». La búsqueda y los filtros funcionan como en las bibliotecas.

Arrastra un inserto al plan. Su esquina se ajusta a una celda entera de la cuadrícula. <kbd>R</kbd> lo gira 90°, igual que un clic derecho mientras arrastras. Los insertos colocados se mueven con el ratón.

Un inserto se marca en rojo si se solapa con otro, sobresale de las celdas enteras del campo, choca con un separador o es más alto que la altura útil. Aun así, se permite. Amarillo significa que un voladizo plano está sobre una celda parcial o una celda entera; ahí corresponde «Base» como parte inferior.

En el inspector de un inserto aparecen el tamaño, la altura, la rotación, la posición y el voladizo, además de los botones:

- «Girar 90°»
- «Abrir en el diseñador de insertos»
- «Proponer voladizo…»
- «Liberar sitio» (<kbd>Supr</kbd>): el inserto sigue en el cajón, pero sin colocar.
- «Sacar del cajón»: libera el sitio y reduce la cantidad en uno.

## Insertos planos y espacio restante {#schublade_restmass}

Los insertos planos (tipo «plano» en el diseñador) solo van en campos libres, y los insertos Gridfinity solo en campos Gridfinity. Si arrastras un inserto sobre un campo del tipo equivocado, un marco rojo discontinuo sigue al ratón, y al soltar no se coloca ahí.

En un campo libre, un inserto plano se coloca libremente en mm. Sus bordes se ajustan a ras de los bordes del campo y de los de otros insertos, sin holgura entre ellos; una línea discontinua muestra qué bordes quedan alineados. Sin ajuste cae en mm enteros; con <kbd>Alt</kbd> el ajuste se desactiva. <kbd>R</kbd> lo gira 90°. Si se solapa con otro o sobresale del campo, se pone rojo. Como la holgura de varios insertos uno junto a otro suma milímetros enseguida, el programa no añade ninguna. Si queda justo, haz los insertos algo más pequeños en el diseñador.

En el inserto seleccionado aparecen líneas de cota en cuatro direcciones hasta el siguiente obstáculo: borde del campo, separador u otro inserto. En un campo Gridfinity se añade el número de unidades enteras libres, por ejemplo «253 mm · 6 U». Los espacios restantes de menos de 10 mm se omiten junto con su línea, porque solo son holgura al borde. El inspector muestra los cuatro valores en «Espacio restante».

{{karte:schublade_restmass}}

Un clic derecho en una línea de cota ofrece «Nuevo inserto para este espacio…». El espacio libre llega en la dirección de la línea hasta el obstáculo y, en transversal, hasta que algo estorba a izquierda y derecha o delante y detrás. En un campo libre se crea un inserto plano exactamente con esa medida; en un campo Gridfinity, uno con las unidades libres. La altura la toma del inserto seleccionado. El inserto nuevo se abre vacío en el diseñador, con el tamaño fijo. En el mismo menú, «Ocultar espacios restantes» oculta las líneas.

## Proponer voladizo {#schublade_ueberstand}

Los cajones rara vez miden unidades enteras. En lugar de una celda parcial, un inserto puede sobresalir de su cuadrícula y llenar el espacio hasta la pared. «Proponer voladizo…» mide por cada lado hasta 0,5 mm antes del siguiente obstáculo, es decir, separador, borde o vecino, y tras preguntar pasa el valor al diseñador de insertos. Se guarda allí.

En el planificador, el voladizo puede sobresalir sobre celdas parciales. Se marca en rojo junto a un separador, en el borde o junto a otro inserto. Cómo queda el voladizo en el inserto se explica en [Voladizo](12_einsatz.md#ueberstand).

## Menús contextuales {#schublade_menues}

Un clic derecho en un inserto, un separador o un campo abre un menú con todas sus funciones. En un campo son, entre otras, «Campo Gridfinity» o «Campo libre», la alineación de la cuadrícula por eje, «Alinear con este borde», los dos separadores y «Exportar baseplates…». En una pieza de la baseplate, «Imprimir…» imprime justo esa pieza. Fuera de los campos están «Exportar baseplates…», «Crear trabajo de impresión…» y «Ver lista de materiales…».

Arrastrar con el botón derecho desplaza la vista y la rueda del ratón hace zoom. El menú se abre al soltar sin haber movido el ratón.

## Lista de materiales y trabajo de impresión {#schublade_stueckliste}

El grupo «Lista de materiales» del inspector la muestra resumida: piezas, insertos, imanes y tornillos. «Ver lista de materiales…» la muestra completa.

«Crear trabajo de impresión…» pregunta la impresora, el formato (3MF o STL) y la carpeta. Se propone una carpeta dentro de `Druckauftraege` en la carpeta principal, con el cajón y la fecha en el nombre. Se guardan:

- todas las piezas de la baseplate con lista de impresión,
- un archivo por inserto con la cantidad en el nombre, por ejemplo `Ratsche 2x1x5_3x.3mf`,
- las incrustaciones y etiquetas en un archivo aparte al lado,
- la lista de materiales como CSV y texto, con una cantidad aproximada de filamento.

Los insertos o herramientas que faltan aparecen como problema en la lista de materiales; los demás archivos se crean igualmente. Después, una ventana muestra los archivos, cada uno con un botón «Abrir en el slicer» y otro «Abrir carpeta».

Solo la baseplate se exporta con «Exportar…»; consulta [Baseplate](14_grundplatte.md).

## Guardar {#schublade_speichern}

«Guardar» (<kbd>Ctrl</kbd>+<kbd>S</kbd>) escribe la medida interior, el plan y los insertos con sus sitios en el archivo del cajón. Si cambias de cajón o de área con cambios sin guardar, el programa pregunta. <kbd>Ctrl</kbd>+<kbd>Z</kbd> deshace cada paso.

La ubicación, el armario y el número aparecen en el inspector solo para leer. Se cambian en Bibliotecas › Cajones.
