# Photographier

La détection n'est jamais meilleure que la photo. Un téléphone suffit si quelques règles sont respectées. Sur chaque image ci-dessous, la moitié gauche montre le bon cas et la moitié droite une erreur typique.

## Ce qu'il vous faut {#foto_ausstattung}

- Une feuille blanche comme support, lisse et sans plis, de préférence A4.
- Une référence pour l'échelle : la feuille A4 entière, un carré de calibrage (50 mm de côté, sombre et mat, par exemple imprimé) ou une règle pour l'[échelle personnalisée](10_erfassung.md#eigener_massstab).
- La lumière du jour ou une lampe claire et diffuse.

Quelle référence convient à quelle photo est décrit dans [Capture](10_erfassung.md#erfassung_massstab).

## À la verticale {#foto_senkrecht}

Tenez le téléphone parallèle à la table, juste au-dessus de l'outil. Sur une photo prise en biais, le côté éloigné paraît plus court que le côté proche, et le contour n'est plus juste.

![Correct : à la verticale. Faux : en biais depuis le côté](bild:foto_senkrecht)

Reculez plutôt un peu et zoomez. De près, la caméra voit sur les bords le côté des outils hauts (parallaxe), et le contour y devient trop grand.

PasstScho ne compense une légère inclinaison qu'avec la référence « Feuille A4 (blanche) », grâce aux coins de la feuille. Avec le carré de calibrage et l'échelle personnalisée, elle reste.

## Lumière homogène {#foto_licht}

La feuille doit être partout aussi claire. Le mieux est la lumière du jour près d'une fenêtre sans soleil direct, ou un plafonnier avec abat-jour. Une tache claire d'un côté et un bord gris de l'autre compliquent la détection.

![Correct : éclairage homogène. Faux : tache claire et coin sombre](bild:foto_licht)

Les outils brillants (chrome) reflètent la lampe. La détection prend ces endroits pour du papier. Si un autre angle de lumière n'aide pas, il reste la pipette et le pinceau, voir [Détection](10_erfassung.md#erfassung_erkennung).

## Pas d'ombre {#foto_schatten}

Une ombre à côté de l'outil est sombre et a une arête nette, exactement comme l'outil lui-même. La détection l'attribue alors à l'outil, et le logement devient trop grand.

![Correct : sans ombre. Faux : ombre dure à côté de l'outil](bild:foto_schatten)

Les ombres viennent d'une seule source de lumière latérale, y compris le téléphone lui-même. Une lumière venant d'en haut ou de deux côtés aide.

## Fond clair et uni {#foto_untergrund}

L'outil est posé sur du papier blanc, pas sur du bois, du tissu ou un tapis de découpe. Le programme détecte les motifs et le veinage comme des arêtes. La détection ne travaille que sur la surface blanche : si la photo montre aussi la table, PasstScho délimite lui-même la feuille et ignore tout ce qui est à l'extérieur.

![Correct : feuille blanche. Faux : outil sur un fond à motifs](bild:foto_untergrund)

Un outil qui dépasse du bord de la feuille s'arrête au bord dans le contour. Posez-le donc entièrement sur la feuille et laissez un peu de marge tout autour.

## Référence entièrement dans l'image {#foto_bezug}

Avec la référence « Feuille A4 (blanche) », les quatre coins de la feuille doivent être dans l'image, avec un peu de table autour. Le programme calcule l'échelle et la perspective à partir des coins. S'il manque un coin, il prend de mauvais points, et aucune cote n'est juste.

Avec la référence « Carré de calibrage, sans correction », le carré doit être entièrement dans l'image et dégagé. Si un outil touche le carré, le contour y est incertain ; la détection avertit alors.

![Correct : feuille et carré entièrement dans l'image. Faux : coin de feuille coupé](bild:foto_bezug)

L'image d'exemple avec la pince à dénuder montre le deuxième cas : la feuille est coupée à gauche, le carré est dégagé. Ici, « Carré de calibrage, sans correction » convient.

## Règle pour l'échelle personnalisée {#foto_lineal}

Si vous n'avez pas de carré de calibrage et que l'outil ne tient pas dans l'image avec les coins de la feuille, une règle ou un mètre ruban suffit comme référence. Le support blanc reste nécessaire.

Posez la règle à plat à côté de l'outil, sur le même support et pas dessus. Plus la distance connue est longue dans l'image, plus l'échelle est précise. Prenez au moins un tiers de la largeur de l'image.

![Correct : règle à plat à côté de l'outil. Faux : règle courte et en biais sur l'outil](bild:foto_lineal)

Avec l'échelle personnalisée, le programme ne corrige pas la perspective. La photo doit donc être prise bien exactement à la verticale. La façon de placer le segment dans l'image est décrite sous [Échelle personnalisée](10_erfassung.md#eigener_massstab).

## Plusieurs outils sur une photo {#foto_mehrere}

Plusieurs outils peuvent être posés sur une même feuille. Laissez entre eux au moins autant d'espace que la valeur de « Simplifier le contour » (5 mm par défaut). S'ils sont plus proches, ils fusionnent en un contour commun. C'est parfois exactement ce que l'on veut, par exemple pour un jeu de clés Allen qui doit aller dans un logement commun.
