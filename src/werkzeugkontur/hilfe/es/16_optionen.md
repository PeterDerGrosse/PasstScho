# Opciones

El engranaje de arriba a la derecha abre el diálogo «Opciones». A la izquierda está la navegación con «General», «Almacenamiento», «Copia de seguridad», «Bibliotecas», «Impresora» e «Inserto»; las flechas cambian de sección. A la derecha está la página de la sección elegida. Abajo están la versión, «Cancelar» (<kbd>Esc</kbd>) y, en azul, «Aplicar» (<kbd>Intro</kbd>). Los cambios solo tienen efecto con «Aplicar».

Al volver a abrirlo aparece la última sección elegida, hasta que se cierra PasstScho. En una pantalla pequeña la página se desplaza y el pie con los botones sigue visible.

![Diálogo «Opciones»](bild:optionen)

## General {#optionen_allgemein}

«Modo de color» elige entre «Oscuro», «Claro» y «Como Windows». El cambio se aplica al momento con «Aplicar». «Como Windows» sigue también un cambio posterior en Windows.

«Idioma» pone la interfaz en Deutsch, English, Français, Español o 中文. La elección se aplica tras reiniciar PasstScho. «Como Windows» toma el idioma de visualización de Windows; si no hay traducción para él, inglés. Si falta una página de esta ayuda en el idioma elegido, la ayuda muestra la versión alemana con un aviso.

### Modo experto {#optionen_experte}

«Modo experto: mostrar todos los ajustes» en «Interfaz» muestra los ajustes finos. El mismo interruptor está como «Experto» arriba a la derecha junto a la rueda dentada; actúa al momento y se guarda enseguida. De fábrica, el modo está desactivado.

Sin el modo experto faltan, entre otros, el rango de brillo y los contornos interiores, la representación Polígono/Geometría, la creación de reflejos, en el inserto el labio de apilado, la base, el voladizo, la pared, el fondo, la capa de color y la holgura, la ranura, el hexágono, la línea de corte y el código, y en la baseplate la holgura, las medidas de los orificios y la cuadrícula. Los valores ocultos siguen vigentes. Las ranuras, códigos o líneas de corte existentes siguen pudiendo seleccionarse, moverse y borrarse; crear nuevos solo es posible en el modo experto, también con sus atajos de teclado.

Si un valor oculto difiere del valor por defecto, el grupo muestra «● ajustado». Abajo en la pestaña Inserto, «Valores de experto activos: …» nombra entonces los grupos, además de huecos de herramientas, aberturas, muescas para dedos o formas con valores propios; un clic encima activa el modo experto. Si se elige uno de esos elementos, su página muestra «● ajustado – editar en el modo experto». Una herramienta reflejada muestra en Captura «Reflejado · Editar en el modo experto».

En el modo simple, el diálogo «Cuadrícula…» solo ofrece círculo y rectángulo, sin «Fondo de color».

### Internet y avisos {#optionen_internet}

Al iniciarse, PasstScho consulta GitHub como máximo una vez al día por si hay una versión nueva. Es la única conexión a Internet del programa. Solo se envía esta consulta a la página pública de versiones publicadas, sin cuenta y sin datos sobre ti o tus archivos. Si hay una versión más reciente, abajo a la derecha aparece el aviso «Ya está disponible PasstScho x.y» con «Ir a la página de descarga». No se instala nada automáticamente. Sin Internet no pasa nada.

Desmarcar «Buscar nueva versión una vez al día» desactiva la búsqueda. Para buscar a mano, usa «Buscar nueva versión ahora» en «Acerca de PasstScho» de la ventana de ayuda; ahí también se indica si PasstScho está actualizado o si no se pudo conectar con GitHub.

Tras la décima exportación aparece una vez un aviso de Ko-fi y después, como máximo, una vez por cada versión nueva. «No volver a mostrar» en el aviso o «No volver a mostrar el aviso de donación» aquí lo desactiva. En «Apoyar PasstScho» figuran la versión, la licencia (GPL-3.0-or-later) y el copyright; «Acerca de PasstScho y licencias …» abre el mismo diálogo que la ventana de ayuda.

## Almacenamiento {#optionen_ablage}

La «Carpeta principal» contiene las carpetas `Bibliothek`, `Einsätze` y `Schubladen`. Por defecto es `Dokumente\Werkzeugkontur`. «Elegir carpeta…» la cambia; el programa carga entonces la carpeta nueva y no mueve nada. Si la carpeta principal está en una carpeta sincronizada, como OneDrive, o en una unidad de red, varios equipos comparten la misma biblioteca.

«Limpiar fotos sin usar…» busca fotos en `Bibliothek\Fotos` a las que ya no remite ninguna herramienta, ningún inserto ni ningún paso del historial. Indica cantidad y tamaño y, tras confirmar, las mueve a la Papelera de Windows. No se borra nada de forma definitiva. Si un archivo de la biblioteca no se puede leer, el programa no limpia nada.

## Copia de seguridad {#optionen_sicherung}

La copia de seguridad escribe toda la carpeta principal como ZIP en hasta dos destinos, por ejemplo un segundo disco y una unidad de red.

- «Destino 1» y «Destino 2 (opcional)»: las carpetas para las copias.
- «Copia automática al cerrar»: como mucho una vez al día y solo tras cambios.
- «Conservar»: cuántas copias se quedan en cada destino. Las más antiguas que sobran se borran; otros archivos, nunca.
- «Copiar ahora»: hacer la copia al instante.

Si un destino no está accesible, el otro se escribe igualmente y aparece un aviso.

«Restaurar…» descomprime una copia de seguridad en una carpeta nueva y vacía y no sobrescribe nada. Después, un diálogo indica la carpeta; con «Aplicar» pasa a ser la carpeta principal.

## Bibliotecas {#optionen_bibliotheken}

En cada fila, para herramientas, insertos y cajones, están «Exportar…» e «Importar…». Es la forma de llevar un área a otro equipo o de compartirla con alguien.

La exportación escribe el área entera como ZIP, por ejemplo `PasstScho_Werkzeuge_2026-11-23.zip`. Con las herramientas van las listas; con los cajones, los armarios.

La importación combina y no borra nada. Reconoce las entradas por el identificador del archivo, no por el nombre. Lo nuevo se añade. Si una entrada ya existe, el programa pregunta una sola vez para todas: «Sustituir», «Omitir» o «Cancelar». Las listas y los armarios se unen. Después, un informe indica qué se importó, sustituyó y omitió, y qué herramientas o insertos faltan en la carpeta principal.

La importación rechaza un ZIP de otra área antes de escribir nada. Una copia de seguridad de toda la carpeta principal va en «Copia de seguridad», «Restaurar…».

Los insertos sueltos los compartes con «Exportar copia…» del menú contextual.

## Impresora {#optionen_drucker}

La lista muestra de cada impresora el nombre, la cama de impresión, el slicer y si es bicolor. La impresora predeterminada lleva el distintivo «Predeterminada». Al lado están «Añadir…», «Editar…», «Predeterminar» y «Eliminar».

Vienen de serie:

- Bambu Lab H2D con una boquilla (325 × 320 mm) y con dos boquillas (300 × 320 mm), ambas bicolor con Bambu Studio,
- Prusa MK3S (250 × 210 mm), monocolor con PrusaSlicer,
- Bambu Lab H3C (330 × 320 mm), multicolor con Bambu Studio.

La impresora predeterminada define la cama de impresión y el módulo mínimo de los códigos Data Matrix para inserto, cajón y etiquetas, y viene preseleccionada al imprimir. Si es monocolor, no hay capa de color en el fondo del hueco ni texto relleno.

En el diálogo de una impresora están:

- «Nombre» y «Cama» (ancho × fondo en mm),
- «Slicer»: PrusaSlicer o Bambu Studio,
- «bicolor (dos boquillas, AMS o MMU)»,
- «Ejecutable» del slicer. Mientras no haya ninguno elegido, PasstScho lo busca por sí mismo en Archivos de programa y en el registro. «Automático» vacía la elección.
- «Módulo mínimo»: el cuadradito más pequeño de un código Data Matrix que la impresora imprime limpio. Si un código es más pequeño, se marca en rojo en el inserto.
- «Torre de purga» con «dejar libre», solo para Bambu Studio: un rectángulo que el 3MF deja libre para la torre. x e y son la esquina delantera izquierda desde el centro de la cama, luego ancho × fondo. Los valores de serie para H2D y H3C son generosos, para torres de hasta 60 mm; si imprimes torres más estrechas, puedes reducirlo.

## Inserto {#optionen_einsatz}

«Fondo de color» con «no», «integrado» y «como incrustación», además de «Capa de color» y «Holgura». Es el mismo ajuste que en el grupo «Huecos» del inserto y vale para todos los insertos. Se explica en [Fondo de color](12_einsatz.md#zweifarbig) y [Holgura](12_einsatz.md#spiel). «integrado» depende de la impresora predeterminada elegida en ese momento en el diálogo.

«Plantilla para insertos nuevos» indica si hay una plantilla propia definida. «Tipo» fija si los insertos nuevos empiezan como bin Gridfinity o planos, e «Imanes», si los imanes van abiertos por abajo o embebidos (consulta [Tipo](12_einsatz.md#einsatz_bauart) e [Imanes embebidos](12_einsatz.md#magnete_eingedrueckt)). Los imanes se activan en el inserto. «Restablecer plantilla…» recupera la integrada; el botón está bloqueado mientras no haya una propia. Una plantilla propia la defines en el inserto, consulta [Usar como plantilla](12_einsatz.md#einsatz_standard).
