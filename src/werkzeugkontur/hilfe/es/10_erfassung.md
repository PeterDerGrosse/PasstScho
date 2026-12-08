# Captura

En Captura, una foto se convierte en el contorno a escala de una o varias herramientas. El contorno lo añades a la biblioteca, lo colocas directamente en un inserto nuevo o lo exportas como DXF o SVG, por ejemplo para Fusion 360.

Estructura de la página: en el centro está la foto y a su izquierda la barra de herramientas con «Puntero», «Pincel», «Medir», «Contorno» y «Reflejar». A la derecha, el inspector te guía en tres pasos por «Escala», «Detección» y «Contorno»; debajo está la lista «HERRAMIENTAS EN LA IMAGEN» y abajo del todo la barra inferior para añadir y exportar.

Un flujo típico:

1. «Abrir imagen» (<kbd>Ctrl</kbd>+<kbd>O</kbd>) o arrastrar una foto jpg o png a la superficie.
2. En el paso «Escala», comprobar el patrón.
3. En el paso «Detección», comprobar que todas las herramientas estén resaltadas en naranja por completo.
4. En el paso «Contorno», ajustar el contorno.
5. Poner nombre y «Añadir a la biblioteca».

![Captura vacía](bild:erfassung_start)

## Abrir una foto {#erfassung_oeffnen}

Sin imagen, Captura muestra la superficie «Abrir la foto de una herramienta» con el botón «Abrir imagen». También puedes arrastrar una foto desde el Explorador. El patrón se puede elegir antes; «Detección» y «Contorno» quedan bloqueados hasta la primera imagen.

Al abrir, PasstScho analiza la sensibilidad para esa imagen y la ajusta solo. Tarda algo más de un segundo y la barra de estado muestra el valor. Después, la detección calcula en vivo con cada cambio: primero de forma aproximada y, 300 ms después de que dejes de mover algo, con precisión. Mientras tanto aparece «· aproximado» detrás de los datos.

## Escala y patrón {#erfassung_massstab}

En el paso «Escala», «Patrón» define de dónde salen la escala y la corrección de perspectiva.

![Paso «Escala»](bild:erfassung_bezug)

### Patrón {#erfassung_bezug}

{{karte:erfassung_bezug}}

«Hoja DIN A4 (blanca)»: la escala y la perspectiva salen de las cuatro esquinas de la hoja. La hoja tiene que estar entera en la imagen. Una foto algo inclinada se endereza por cálculo.

«Cuadrado de calibración, sin corrección»: solo la escala sale del cuadrado y la foto queda tal cual. Sirve cuando la hoja no cabe entera en la imagen, como en el ejemplo del pelacables. La foto tiene que estar hecha en vertical desde arriba.

«Escala propia»: la escala sale de un tramo que trazas en la imagen sobre una regla. Consulta [Escala propia](#eigener_massstab).

### Medida del cuadrado {#erfassung_sollmass}

{{karte:erfassung_sollmass}}

Por defecto son 50 mm. Con el cuadrado de calibración, la medida determina la escala; con A4 solo es el valor de referencia para la comprobación.

El patrón y la medida del cuadrado pertenecen a la foto. «Restablecer todo» no los toca.

### Cuadrado de calibración como control {#erfassung_kontrolle}

{{karte:erfassung_kontrolle}}

La casilla se llama «Comprobar con cuadrado de calibración». Tiene sentido con el patrón A4 o con la escala propia, si además hay un cuadrado en la imagen. Con el patrón «Cuadrado de calibración, sin corrección» está siempre activada y bloqueada, porque ahí el cuadrado ya da la escala.

### Escala propia {#eigener_massstab}

{{karte:eigener_massstab}}

La escala propia sirve cuando no tienes a mano un cuadrado de calibración y las esquinas de la hoja no caben en la imagen, pero sí tienes una regla o una cinta métrica. Cómo debe ser la foto se explica en [Regla para la escala propia](03_fotografieren.md#foto_lineal).

Así se hace:

1. En «Patrón», elegir «Escala propia». La herramienta de medir arranca en el modo «Tramo patrón».
2. En la imagen, trazar una línea sobre la regla, de una marca a otra, lo más separadas posible.
3. En el paso «Escala», introducir en «Longitud del tramo» la longitud real en mm, por ejemplo 200 mm.

![Tramo patrón en diagonal sobre el cuadrado de calibración, con lupa en el extremo](bild:massstab_eigener)

El tramo se queda en la imagen con su propio color. Sus extremos se pueden mover; al arrastrar aparece junto al puntero una lupa con retícula. Las flechas mueven el extremo elegido un píxel. Cada cambio recalcula la escala y es un paso para <kbd>Ctrl</kbd>+<kbd>Z</kbd>.

Sobre la precisión: el programa indica la incertidumbre en porcentaje, calculada a partir de un píxel de error sobre la longitud del tramo. Si el tramo mide menos de un tercio del ancho de la imagen, un aviso recomienda uno más largo. Un ejemplo: con 2000 píxeles para 200 mm, un píxel es el 0,05 % de la longitud; con 200 píxeles ya es el 0,5 %, es decir, 1 mm en 200 mm.

Límites: la escala propia vale igual en x y en y. No corrige la perspectiva ni gira nada, por eso la foto tiene que estar hecha en vertical desde arriba. La detección sigue necesitando un fondo claro. Si además hay un cuadrado de calibración en la imagen, muestra como comprobación su medida y la desviación.

El tramo y su longitud pertenecen a la foto, igual que la medida del cuadrado. Quedan en el historial, vuelven a estar al [volver a capturar](#erfassung_neu_erfassen) y se mantienen con «Restablecer todo».

Si ya has trazado un tramo sobre la regla con «Medir», también puedes hacerlo así: clic derecho en el tramo medido, «Usar como tramo patrón…». Esto cambia a «Escala propia» y pide la longitud.

## Detección {#erfassung_erkennung}

El paso «Detección» separa las herramientas del papel. En la cabecera aparece cuántos objetos se han encontrado. Las herramientas detectadas se resaltan en naranja en la imagen.

![Pelacables detectado](bild:erfassung_erkannt)

«Detectar (F5)»: calcula con precisión al momento. Rara vez hace falta, porque los ajustes recalculan solos.

### Sensibilidad {#erfassung_empfindlichkeit}

{{karte:erfassung_empfindlichkeit}}

Con un valor alto cuentan como herramienta también los bordes débiles y las superficies gris oscuro o algo coloreadas; con uno bajo, solo los bordes claros y las superficies casi negras. PasstScho busca el valor inicial al abrir la imagen: recorre el control y toma el centro del rango en el que el número y la superficie de las herramientas apenas cambian. Después solo lo cambias tú.

### Ajustes avanzados {#erfassung_erweitert}

En «Ajustes avanzados» (plegado) están los ajustes menos frecuentes: «Cerrar espacios», «Rango de brillo como herramienta», «Incluir contornos interiores (agujeros)» y «Aplicar ajustes a todos los objetos».

### Cerrar espacios {#erfassung_luecken}

{{karte:erfassung_luecken}}

La detección inunda el papel desde el borde; lo que la inundación no alcanza es herramienta. Si el borde de una herramienta tiene un hueco, por ejemplo porque un reflejo es tan claro como el papel, la inundación entra y falta ese trozo. El control cierra esos huecos hasta el ancho ajustado; con «no», ninguno.

### Rango de brillo como herramienta {#erfassung_helligkeit}

{{karte:erfassung_helligkeit}}

La barra va del negro al 110 % del brillo del papel. **Por experiencia:** el cromo suele estar entre el 50 y el 80 %, los mangos negros por debajo del 30 %, las sombras y los reflejos por encima del 80 %. Arrastrar los marcadores fija los límites, arrastrar dentro de la banda desplaza el rango. Más cómodo es el botón «Cuentagotas» de la línea «Rango»: en la imagen, pasa con el botón del ratón pulsado por la zona que debe contar, y el rango se adapta. <kbd>Esc</kbd> cancela.

### Incluir contornos interiores (agujeros) {#erfassung_innen}

{{karte:erfassung_innen}}

Para la detección, un agujero se parece al papel, pero una pantalla clara también. Por eso es una casilla y no algo automático.

### Aplicar ajustes a todos los objetos {#erfassung_uebertragen}

{{karte:erfassung_uebertragen}}

El botón está disponible si hay una herramienta elegida y se han detectado al menos dos. Un clic es un paso en el historial.

### Ajustes por herramienta {#erfassung_eigene_regler}

Sin selección, los ajustes de «Detección» y «Contorno» valen para todas las herramientas. Si haces clic en una herramienta, solo valen para ella. El título del paso la nombra, por ejemplo «Detección (Alicates, ajustes propios)», y su tarjeta en la lista lleva «· ajustes propios». Así, un destornillador brillante recibe otro rango de brillo que el alicate de al lado.

### Pincel {#erfassung_pinsel}

{{karte:erfassung_pinsel}}

Elige a la izquierda el «Pincel» (<kbd>B</kbd>). «Mostrar correcciones», en la barra bajo la imagen, muestra los trazos semitransparentes.

Los trazos de pincel se guardan como `Name.korrektur.png` junto a la foto y se cargan de nuevo la próxima vez que la abras.

#### Tamaño del pincel {#erfassung_pinselgroesse}

{{karte:erfassung_pinselgroesse}}

El control está arriba a la izquierda, sobre la imagen, mientras el pincel está elegido, y va de 0,2 a 4 mm.

## Contorno {#erfassung_kontur}

El paso «Contorno» convierte la superficie detectada en el contorno que luego será el hueco.

![Contorno terminado](bild:erfassung_kontur)

### Simplificar silueta {#erfassung_umriss}

{{karte:erfassung_umriss}}

Por defecto son 5 mm, como máximo 60 mm. Se rellena donde un disco de este ancho no puede entrar desde fuera; los salientes se mantienen. Las piezas más cercanas entre sí que este valor reciben un contorno común. Así, un juego de llaves Allen da un solo contorno sin las ranuras entre ellas.

### Tolerancia {#erfassung_toleranz}

{{karte:erfassung_toleranz}}

Por defecto son 0,5 mm; el control llega hasta 2 mm. Los valores más pequeños generan muchísimos puntos.

### Offset {#erfassung_offset}

{{karte:erfassung_offset}}

El offset llega hasta 2 mm y afecta a la exportación, por ejemplo para modelos CAD propios. Los contornos interiores se reducen en el mismo valor. Solo un contorno retocado en el ajuste fino pasa tal cual a la biblioteca, con el offset que tenía en ese momento; la biblioteca lo muestra como «Contorno a mano».

### Representación {#erfassung_darstellung}

{{karte:erfassung_darstellung}}

«Geometría» es el valor por defecto: los mangos quedan como una línea y las empuñaduras y redondeces como arcos. En las esquinas, la geometría puede desviarse hasta el doble de la tolerancia. Mientras arrastras un control, la vista previa muestra provisionalmente el polígono.

## Barra de herramientas y ratón {#erfassung_werkzeugleiste}

A la izquierda de la imagen hay cinco herramientas: «Puntero» (<kbd>V</kbd>), «Pincel» (<kbd>B</kbd>, consulta [Pincel](#erfassung_pinsel)), «Medir» (<kbd>M</kbd>), «Contorno» (<kbd>F</kbd>, el ajuste fino) y «Reflejar» (<kbd>S</kbd>, el modo simetría, consulta [Simetría](#erfassung_symmetrie)).

La rueda del ratón hace zoom sobre el punto bajo el puntero y arrastrar con el botón derecho desplaza la imagen. Un clic en el porcentaje de abajo encaja la imagen entera.

### Puntero {#erfassung_zeiger}

{{karte:erfassung_zeiger}}

Arrastrar desplaza la imagen. Un clic en el papel quita la selección.

### Medir {#erfassung_messen}

{{karte:erfassung_messen}}

Varios tramos se quedan en la imagen, también al recalcular. El menú de un tramo ofrece «Quitar medición» y «Usar como tramo patrón…», consulta [Escala propia](#eigener_massstab). Las mediciones no entran en el historial.

### Ajuste fino {#erfassung_feinschliff}

{{karte:erfassung_feinschliff}}

Como último paso antes de añadirlo, el contorno se puede repasar a mano. Elige «Contorno» (<kbd>F</kbd>) y haz clic en la herramienta. Cada vértice lleva entonces un marcador:

- Arrastrar un marcador mueve el punto.
- Doble clic en la línea añade un punto.
- Clic derecho en un marcador lo quita.

Un tramo del contorno también se puede curvar en arco de circunferencia. Al pasar el ratón sobre la línea aparece un rombo en el centro del tramo. Arrástralo y el arco pasa por el inicio, el puntero y el final del tramo, como mucho hasta la semicircunferencia. Junto al rombo y en la barra de estado se ve el radio. Cerca de la unión recta, el tramo vuelve a ajustarse como recta. Si el arco empalma sin quiebro con el tramo anterior o el siguiente, se ajusta ahí, y un anillo verde marca el punto. Con <kbd>Alt</kbd> pulsada no se ajusta nada; <kbd>Esc</kbd> cancela el curvado. Un clic derecho en el rombo vuelve a enderezar el arco. En una herramienta reflejada, el tramo opuesto se curva a la vez; un tramo que cruza el eje sigue simétrico. Si un tramo termina en el eje, solo se puede curvar hasta que el arco toque el eje.

El contorno retocado se mantiene aunque cambies después los ajustes. «Restablecer contorno», encima de la imagen, vuelve al calculado. «Listo» o <kbd>Esc</kbd> termina el ajuste fino.

### Simetría {#erfassung_symmetrie}

{{karte:erfassung_symmetrie}}

Alicates, destornilladores y llaves suelen ser simétricos. Pero una sombra o un reflejo en un lado a menudo deforma el contorno detectado solo allí. Con «Reflejar» (<kbd>S</kbd>) editas solo una mitad y la otra se crea reflejada.

- Haz clic en la herramienta. El programa busca el eje en el que el contorno y su reflejo coinciden mejor. A partir de un 90 % de coincidencia aparece discontinuo como propuesta.
- Un clic en el eje discontinuo lo acepta. Nunca se refleja nada por sí solo.
- Si la propuesta no encaja, traza tu propio eje con dos clics. Casi horizontal o vertical (a partir de 1,5° de desviación) se ajusta a 0° o 90°; si pasa muy cerca del centro de gravedad, pasa por él. Con <kbd>Alt</kbd> al arrastrar, el eje queda sin este ajuste. Después puedes arrastrar los extremos; el otro extremo se queda en su sitio. El ajuste solo gira entonces el eje alrededor de él: a 0° o 90°, si no, por el centro de gravedad. En la propia línea (el puntero se convierte en una mano) mueves el eje en paralelo, el ángulo y la longitud se mantienen; también entonces se ajusta al centro de gravedad, <kbd>Alt</kbd> lo desactiva.

El lado de trabajo es la mitad cuyo contorno se ajusta mejor a los bordes reales de la imagen; la otra mitad se dibuja discontinua en violeta. El pincel y el ajuste fino actúan como siempre sobre el lado de trabajo. Si pintas en el lado reflejado, el trazo pasa reflejado al lado de trabajo. El borrador borra en ambos lados a la vez. En el ajuste fino, el punto reflejado se mueve a la vez y los puntos sobre el eje se quedan en él. Si un extremo queda algo inclinado respecto al eje, se forma una V muy abierta con un punto sobre el eje. Un clic derecho sobre ese punto en el ajuste fino lo elimina y el extremo queda recto. Si el eje corta el contorno varias veces, vale el trozo más grande; si se pierde un área apreciable, aparece una advertencia. Tras el offset, el contorno final es exactamente simétrico; los contornos interiores quedan como se detectaron.

«Cambiar lado» toma la otra mitad como lado de trabajo. Después del ajuste fino ya no es posible, porque el contorno ya es simétrico; primero «Restablecer contorno». «Liberar reflejo» conserva el contorno reflejado como contorno libre («a mano») y quita el eje. Ambas opciones están en el menú contextual de la herramienta y debajo de la lista de herramientas. Cada acción es un paso en el historial; «Listo» o <kbd>Esc</kbd> termina el modo. El eje se queda con la herramienta, también en la biblioteca: al seguir editando se vuelve a reflejar.

## Lista de herramientas {#erfassung_liste}

«HERRAMIENTAS EN LA IMAGEN» muestra cada herramienta detectada como una tarjeta con casilla, medidas y tamaño Gridfinity. La casilla decide si se exporta y se añade; las tarjetas desmarcadas aparecen pálidas y llevan «no se exporta». La tarjeta elegida tiene un campo de nombre (<kbd>F2</kbd>). El nombre pasa a la biblioteca.

Un clic derecho en una tarjeta ofrece «Renombrar…», «Exportar» (como la casilla), «Contorno», «Aplicar ajustes a todos los objetos» y añadir a la biblioteca.

### Capa de línea {#erfassung_linienebene}

Con «Elástico», el hueco se convierte en una envolvente lisa y la silueta real de la herramienta se pierde. La capa de línea la conserva: junto al hueco, cada herramienta puede tener una segunda capa «Línea». En el inserto pasa como línea fina al fondo de color del hueco; en DXF y SVG está en la capa «Linie». La capa de línea solo existe en el modo experto.

- «+ Crear capa de línea» en la tarjeta de la herramienta (o en el menú del clic derecho) toma el estado del hueco como punto de partida: reguladores, trazos de pincel en la zona de la herramienta, ajuste fino y eje. Después, las dos capas son independientes.
- La tarjeta muestra entonces las filas «Hueco» y «Línea» con una información breve. Un clic elige la capa. Los pasos «Detección» y «Contorno» llevan entonces «para: línea», y reguladores, pincel, ajuste fino y reflejo solo actúan sobre la línea. Con el hueco elegido pone «para: hueco». El rótulo sobre la herramienta indica «capa Línea». Pincel y borrador de la línea solo actúan alrededor de la herramienta elegida; lo que llega a la zona de una vecina se descarta.
- En la imagen, el hueco es naranja y la línea verde lima con un borde oscuro. La capa no elegida aparece pálida. Una línea reflejada muestra su mitad reflejada a trazos.
- Para la línea, el offset se llama «Retranqueo hacia dentro»: hace la línea más pequeña, nunca más grande. Recién creada, está sobre el borde de la herramienta (retranqueo 0), aunque el hueco tenga offset. Tras el ajuste fino, la línea es un contorno a mano y ya contiene su retranqueo; el regulador queda bloqueado y muestra «a mano – sin efecto».
- «Quitar capa de línea» está en el clic derecho sobre la fila «Línea» o sobre la tarjeta. También quita los trazos de pincel de la línea en esta herramienta. Igual que crearla, es un paso del historial.

Si la línea no encuentra nada, se divide en varias partes o no se puede reflejar, aparece un aviso sobre la lista de herramientas. Si el ancla de una capa de línea ya no coincide con ninguna herramienta, por ejemplo tras cambiar la sensibilidad, PasstScho pregunta antes de añadir la herramienta más cercana: esa línea no se guardaría ni se actualizaría. Vuelve a funcionar en cuanto se detecta de nuevo la herramienta. «Quitar» tras el aviso o «Quitar capas de línea huérfanas» en el clic derecho sobre la lista de herramientas la quita.

En el modo simple faltan las filas de capa y la opción de crear. Una línea existente sigue activa, la tarjeta lleva la insignia «Línea» y la imagen la muestra a trazos. Reguladores y pincel se aplican entonces siempre al hueco, y «Restablecer todo» deja las capas de línea como están.

## Añadir a la biblioteca {#erfassung_uebernehmen}

La acción principal de la barra inferior se llama «Añadir N herramientas a la biblioteca», con el número de herramientas. Toma la herramienta elegida o, sin selección, todas las marcadas.

![Diálogo «Añadir a la biblioteca»](bild:uebernahme_dialog)

En el diálogo «Añadir a la biblioteca» hay una fila por herramienta con «Nombre», «Categoría», «Altura», «Tags» y los campos de catálogo. «A todas» copia un valor a todas las herramientas de la lista.

- Cada herramienta necesita un nombre.
- La categoría, el fabricante y los tags salen de listas. Si escribes un valor nuevo, PasstScho pregunta si debe crearlo.
- «Altura» es el grosor en el punto más grueso, medido con un calibre. De ella sale la profundidad del hueco. Vacío significa: se pregunta en el primer inserto.

Si el nombre ya existe, PasstScho pregunta: «Sobrescribir» sustituye el contorno, la imagen, el origen y una línea (sin línea en Captura se mantiene la guardada, salvo que hayas quitado la capa de línea o la herramienta venga de otra foto; entonces la barra de estado dice «Capa de línea de la entrada antigua quitada»); «Como herramienta nueva» crea una segunda entrada. Al sobrescribir ganan los campos rellenos y los vacíos dejan los valores antiguos. Los insertos con esta herramienta reciben el contorno nuevo.

«Nuevo inserto desde Captura» va un paso más allá: primero aparece el mismo diálogo y después las herramientas quedan en la biblioteca y, a la vez, una debajo de otra en un inserto nuevo aún sin guardar.

## Exportar {#erfassung_export}

En «Como archivo», «Exportar…» abre el diálogo de exportación para las herramientas marcadas. Puedes elegir DXF (preseleccionado) y SVG. El destino es la carpeta de la foto, con su nombre.

El DXF tiene el origen en la esquina de la hoja que en la foto queda abajo a la izquierda, con unidad milímetros. En Fusion 360: Insertar, Insertar DXF, unidad milímetros y luego extruir el contorno.

## Deshacer y restablecer {#erfassung_zuruecksetzen}

<kbd>Ctrl</kbd>+<kbd>Z</kbd> deshace cualquier acción, también los movimientos de los ajustes, y <kbd>Ctrl</kbd>+<kbd>Y</kbd> la rehace. Un movimiento de un control deslizante cuenta como un paso.

«Restablecer todo», en la barra de acciones, deja todo en un solo paso como recién abierto: ajustes e interruptores por defecto, sensibilidad automática, y sin trazos de pincel, ajustes propios, ajuste fino ni tramos medidos; todas las herramientas vuelven a la exportación. El patrón, la medida del cuadrado y un tramo patrón se mantienen. <kbd>Ctrl</kbd>+<kbd>Z</kbd> lo recupera todo.

## Seguir editando y volver a capturar {#erfassung_neu_erfassen}

Un doble clic en una herramienta en Bibliotecas › Herramientas carga su foto de origen en Captura. El contorno guardado aparece entonces como contorno a mano en el ajuste fino; los marcadores y el pincel lo siguen modificando. Una [capa de línea](#erfassung_linienebene) vuelve con sus reguladores; si la línea detectada de nuevo difiere o la detección no la encuentra, la guardada cuenta como contorno a mano de la línea. La acción principal se llama ahora «Sustituye a…» con el nombre de la herramienta y guarda en la misma entrada. Si falta la foto o la detección no vuelve a encontrar la herramienta en ella, un mensaje lo indica y la biblioteca no cambia.

Una foto nueva para una herramienta existente se añade sin más con el mismo nombre, eligiendo «Sobrescribir». El contorno nuevo se desplaza sobre el antiguo según su centro de gravedad, para que las muescas para dedos, las formas y las zonas de los insertos sigan en su sitio. No se gira nada: si la herramienta está al revés en la foto nueva, PasstScho indica el ángulo y conviene revisar los insertos.
