# Fotografiar

La detección solo es tan buena como la foto. Basta con un móvil si se cumplen unas pocas reglas. En cada imagen de abajo, la mitad izquierda muestra el caso correcto y la derecha un error típico.

## Qué necesitas {#foto_ausstattung}

- Una hoja blanca como base, lisa y sin dobleces, mejor DIN A4.
- Un patrón para la escala: la hoja A4 entera, un cuadrado de calibración (50 mm de lado, oscuro y mate, por ejemplo impreso) o una regla para la [escala propia](10_erfassung.md#eigener_massstab).
- Luz de día o una lámpara clara y difusa.

Qué patrón va con qué foto está en [Captura](10_erfassung.md#erfassung_massstab).

## En vertical desde arriba {#foto_senkrecht}

Sujeta el móvil paralelo a la mesa, justo encima de la herramienta. En una foto inclinada, el lado lejano sale más corto que el cercano y el contorno deja de ser correcto.

![Correcto: en vertical desde arriba. Incorrecto: inclinada desde un lado](bild:foto_senkrecht)

Mejor aléjate un poco y usa el zoom. De cerca, en los bordes la cámara ve el lateral de las herramientas altas (paralaje), y ahí el contorno sale demasiado grande.

PasstScho solo compensa una ligera inclinación con el patrón «Hoja DIN A4 (blanca)», mediante las esquinas de la hoja. Con el cuadrado de calibración y la escala propia, la inclinación se queda.

## Luz uniforme {#foto_licht}

La hoja debe estar igual de clara en todas partes. Lo mejor es la luz de día junto a una ventana sin sol directo o una lámpara de techo con pantalla. Una mancha clara en un lado y un borde gris en el otro le complican la vida a la detección.

![Correcto: iluminación uniforme. Incorrecto: mancha clara y esquina oscura](bild:foto_licht)

Las herramientas brillantes (cromo) reflejan la lámpara. La detección toma esas zonas por papel. Si otro ángulo de luz no ayuda, quedan el cuentagotas y el pincel, consulta [Detección](10_erfassung.md#erfassung_erkennung).

## Sin sombra {#foto_schatten}

Una sombra junto a la herramienta es oscura y tiene un borde nítido, igual que la propia herramienta. La detección la suma entonces a la herramienta y el hueco sale demasiado grande.

![Correcto: sin sombra. Incorrecto: sombra dura junto a la herramienta](bild:foto_schatten)

Las sombras vienen de una sola fuente de luz lateral, también del propio móvil. Ayuda la luz desde arriba o desde dos lados.

## Fondo claro y liso {#foto_untergrund}

La herramienta va sobre papel blanco, no sobre madera, tela o una alfombrilla de corte. El programa detecta los dibujos y las vetas como bordes. Solo se detecta sobre la superficie blanca: si la foto muestra también la mesa, PasstScho delimita la hoja por sí solo e ignora todo lo que queda fuera.

![Correcto: hoja blanca. Incorrecto: herramienta sobre un fondo con dibujo](bild:foto_untergrund)

Una herramienta que sobresale del borde de la hoja termina en ese borde en el contorno. Por eso colócala entera sobre la hoja y deja algo de margen alrededor.

## Patrón entero en la imagen {#foto_bezug}

Con el patrón «Hoja DIN A4 (blanca)», las cuatro esquinas de la hoja tienen que salir en la imagen, con algo de mesa alrededor. El programa calcula la escala y la perspectiva a partir de las esquinas. Si falta una esquina, toma puntos equivocados y ninguna medida es correcta.

Con el patrón «Cuadrado de calibración, sin corrección», el cuadrado tiene que salir entero en la imagen y estar libre. Si una herramienta toca el cuadrado, el contorno ahí es dudoso; la detección avisa entonces.

![Correcto: hoja y cuadrado enteros en la imagen. Incorrecto: esquina de la hoja cortada](bild:foto_bezug)

La imagen de ejemplo con el pelacables muestra el segundo caso: la hoja está cortada a la izquierda y el cuadrado está libre. Aquí va bien «Cuadrado de calibración, sin corrección».

## Regla para la escala propia {#foto_lineal}

Si no tienes cuadrado de calibración y la herramienta no cabe en la imagen junto con las esquinas de la hoja, basta una regla o una cinta métrica como patrón. La base blanca sigue haciendo falta.

Coloca la regla plana junto a la herramienta, sobre la misma base y no encima. Cuanto más largo sea el tramo conocido en la imagen, más precisa es la escala. Usa al menos un tercio del ancho de la imagen.

![Correcto: regla plana junto a la herramienta. Incorrecto: regla corta e inclinada sobre la herramienta](bild:foto_lineal)

Con la escala propia, el programa no corrige la perspectiva. Por eso la foto tiene que estar hecha con especial cuidado en vertical desde arriba. Cómo colocar el tramo en la imagen está en [Escala propia](10_erfassung.md#eigener_massstab).

## Varias herramientas en una foto {#foto_mehrere}

Puede haber varias herramientas sobre una misma hoja. Deja entre ellas al menos tanta separación como el valor de «Simplificar silueta» (5 mm por defecto). Si están más cerca, se funden en un contorno común. A veces es justo lo que se busca, por ejemplo con un juego de llaves Allen que debe ir en un hueco común.
