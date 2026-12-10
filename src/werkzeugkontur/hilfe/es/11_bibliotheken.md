# Bibliotecas

El área «Bibliotecas» (<kbd>Ctrl</kbd>+<kbd>2</kbd>) guarda todo lo que has guardado: herramientas, insertos y cajones. Aquí buscas, filtras, renombras y eliminas. Se edita en las otras áreas: una herramienta en Captura, un inserto en Inserto y un cajón en el planificador.

Las tres subpestañas tienen la misma estructura. Las pestañas «Herramientas», «Insertos» y «Cajones» muestran el número de entradas. Debajo está la línea de filtros con el campo de búsqueda y el botón «Filtro»; a la izquierda, la lista, y a la derecha, el inspector con los datos de la entrada elegida. Las acciones para la selección están abajo en el inspector: primero la acción principal en azul y al lado «Eliminar…» con borde rojo. El número de entradas y la carpeta aparecen a la derecha en la barra de estado.

Cada cambio en las bibliotecas es un paso para <kbd>Ctrl</kbd>+<kbd>Z</kbd>, también eliminar, mientras el programa esté abierto. <kbd>Supr</kbd> en la lista hace lo mismo que «Eliminar…».

Las vistas se recargan solas en cuanto algo cambia en la carpeta principal, también desde fuera, por ejemplo en el Explorador o por una sincronización.

## Búsqueda y filtros {#bibliothek_filter}

En las herramientas, la búsqueda encuentra nombre, categoría, fabricante, referencia, designación, tamaño y tags. En los insertos y cajones encuentra también las herramientas que contienen y muestra el motivo bajo el resultado, por ejemplo «contiene: Pelacables». Si escribes varias palabras, tienen que coincidir todas; da igual mayúsculas o minúsculas.

«Filtro» despliega un panel cuyos ajustes se aplican al momento y se suman a la búsqueda. Con filtros activos, el botón se llama por ejemplo «Filtros (2)». «Restablecer» los quita todos; abajo aparece el resultado, por ejemplo «3 de 12 herramientas». Los límites desde–hasta se incluyen; «–» significa sin límite.

- Herramientas: categoría, fabricante, tags, largo y ancho en mm, «Solo sin usar (en ningún inserto)», «Falta la altura» y «Sin «nicht mehr verwenden»».
- Insertos: tipo (Todos, Gridfinity, Plano), tamaño y altura en unidades, tags, «Solo sin usar (en ningún cajón)» y compartimentos. Tamaño y altura solo valen para bins Gridfinity; con el tipo «Plano» están bloqueados.
- Cajones: tags y armario.

Cada lista conserva su filtro hasta cerrar el programa. Si saltas a una entrada que la búsqueda o el filtro ocultan, ambos se restablecen.

Si el ratón se queda un segundo sobre una entrada, junto a la lista aparece una tarjeta de vista previa con una imagen grande y los datos principales.

## Herramientas {#werkzeuge}

![Bibliotecas › Herramientas](bild:bibliothek_werkzeuge)

La lista muestra todas las herramientas como «Mosaico» o «Lista», agrupadas por categoría. Las herramientas de la sesión actual aparecen arriba, en «Esta sesión». Una herramienta lleva durante 24 horas el chip «neu»; desde el propio chip se puede ocultar antes.

El inspector muestra la foto y el contorno y, debajo, «Nombre», «Categoría», «Altura» y «Tags». Plegados están los grupos «Catálogo» (fabricante, referencia, designación, tamaño) y «Origen y plantilla»; abierto está «Se usa en».

El nombre, la altura y el tamaño los escribes libremente. La categoría, el fabricante, la referencia, la designación y los tags salen de listas; al escribir salta a la coincidencia. Un valor desconocido lo crea el programa tras preguntar. En cuanto cambias un campo aparecen «Guardar» (<kbd>Ctrl</kbd>+<kbd>S</kbd>) y «Descartar». Si eliges otra herramienta con cambios sin guardar, PasstScho pregunta.

La «Altura» es importante para los insertos: de ella sale la profundidad del hueco. Si falta, el inserto la pide la primera vez que colocas la herramienta.

«Se usa en» indica cada inserto y cada cajón con esta herramienta. Un clic en uno muestra la entrada en su propia pestaña.

### Acciones {#werkzeuge_aktionen}

«Exportar contorno…» guarda el contorno como DXF y SVG con dos capas: «Kontur», tal como está guardado, y «Tasche», con el offset por defecto de los insertos.

«Listas…», arriba a la derecha, gestiona las cinco listas de categorías, fabricantes, referencias, designaciones y tags con «Nuevo…», «Renombrar…» y «Eliminar…». Renombrar actualiza todas las herramientas. Eliminar vacía el campo en las herramientas; una categoría eliminada pasa a «Sin categoría». Antes, una pregunta indica cuántas herramientas se ven afectadas.

«Catálogo…» carga catálogos de fabricantes en CSV con la cabecera `Hersteller;Artikelnummer;Bezeichnung;Größe`, guardados desde Excel como CSV. Al elegir una fila, «Vincular con la herramienta elegida» copia fabricante, referencia, designación y tamaño. Si la herramienta aún tenía el nombre propuesto, recibe la designación como nombre. Las filas sin referencia las indica el programa con su número de fila.

Un doble clic en una herramienta la abre en Captura para seguir editándola; consulta [Seguir editando](10_erfassung.md#erfassung_neu_erfassen). Para abrir solo la foto de origen está «Abrir foto en Captura» en el menú contextual.

Si una herramienta tiene una plantilla (formas, líneas de corte y zonas que la acompañan al colocarla), «Origen y plantilla» la muestra. «Quitar plantilla» en el menú contextual la elimina; los insertos existentes quedan como están.

El tag «nicht mehr verwenden» está reservado. Una herramienta marcada así se puede seguir colocando en insertos, pero aparece con un aviso.

## Insertos {#einsaetze}

![Bibliotecas › Insertos](bild:bibliothek_einsaetze)

La lista muestra cada inserto guardado con su miniatura, el tipo («GF» o «Plano»), el tamaño y el número de herramientas. Los bins Gridfinity aparecen en unidades y los insertos planos en mm. Los insertos con voladizo llevan la insignia «Voladizo».

En el inspector están «Nombre», «Nota» y «Tags» y, debajo, «Herramientas» (las herramientas que contiene) y «Está en» (los cajones). Un clic en una herramienta o en un cajón lo muestra en su propia pestaña. Un nombre nuevo no cambia el nombre del archivo.

Acciones:

- «Abrir» (también <kbd>Intro</kbd> o doble clic) abre el inserto en el área Inserto.
- «Duplicar» crea una copia con un identificador nuevo en la carpeta Einsätze.
- «Imprimir…» guarda los insertos marcados como 3MF y los abre en el slicer. Con <kbd>Ctrl</kbd>+clic o <kbd>Mayús</kbd>+clic se pueden marcar varios; quedan como objetos separados en un solo archivo.
- «Exportar copia…», en el menú contextual, guarda el inserto como JSON en otro sitio, por ejemplo para compartirlo. Un archivo así se abre en Inserto con «Importar…».

Un inserto nuevo se crea en el área [Inserto](12_einsatz.md).

## Cajones {#schubladen}

![Bibliotecas › Cajones](bild:bibliothek_schubladen)

Los cajones se ordenan en un árbol: ubicación, dentro armarios y dentro cajones con número. «+ Nuevo cajón», arriba a la derecha, crea uno con el siguiente número libre. Se numera de arriba abajo: el cajón superior es el 1.

Según la selección, el inspector muestra:

- en la ubicación, el nombre; un nombre nuevo vale para todos sus cajones,
- en el armario, ubicación, número y nota; renumerar cambia todos los cajones del armario en un solo paso,
- en el cajón, sitio, nota, tags, la «Medida interior en mm (0 = vacío)» con ancho, fondo y altura útil, una vista previa del plan y el «Contenido (del planificador)».

Sin ancho y fondo no hay plan ni baseplate. La altura útil es opcional; si está puesta, el programa avisa de los insertos más altos.

El contenido solo lo define el planificador. El inspector lista los insertos colocados con su cantidad; los que aún no están colocados aparecen como «sin colocar».

Acciones:

- «Planificar» (también doble clic) abre el cajón en el área [Cajón](13_schublade.md).
- «Duplicar» crea un cajón con el mismo contenido con el siguiente número libre.
- «Lista de materiales…» muestra la lista de materiales del cajón, del armario o de toda la ubicación.
- «Imprimir…» abre la baseplate del cajón como 3MF en el slicer, con un objeto por pieza. Sin medida interior, el botón está en gris.

## Biblioteca vacía {#bibliothek_leer}

Si una lista está vacía, indica cómo se añaden entradas. Las herramientas vienen de [Captura](10_erfassung.md#erfassung_uebernehmen), los insertos de [Inserto](12_einsatz.md) y los cajones de «+ Nuevo cajón». Si empiezas desde cero, lo mejor es leer [Primeros pasos](01_erste_schritte.md).

Las bibliotecas de otro ordenador se importan como ZIP desde las [Opciones](16_optionen.md#optionen_bibliotheken).
