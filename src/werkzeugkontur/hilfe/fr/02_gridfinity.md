# Gridfinity en bref

Gridfinity est un système modulaire ouvert pour tiroirs et boîtes, imaginé par Zack Freedman. Aucune entreprise derrière, seulement une cote fixe : tout repose sur une grille de 42 × 42 mm. En respectant cette cote, vous pouvez mélanger des pièces de sources très différentes.

## Unités {#gridfinity_einheiten}

Une unité mesure 42 mm de large et 42 mm de profondeur. Un bac de 3 × 2 unités occupe donc une surface de 126 × 84 mm dans la grille ; à l'extérieur, il est un peu plus petit pour tenir entre ses voisins.

En hauteur, Gridfinity compte par pas de 7 mm. PasstScho indique la hauteur en nombre de ces pas, par exemple « 6 × 7 mm ». Sur les bacs avec lèvre d'empilage, la lèvre s'ajoute par-dessus.

Dans l'interface, les unités apparaissent souvent en abrégé « U », par exemple « 5 × 3 U » sur la carte d'un outil détecté.

## Bac {#gridfinity_bin}

Un bac est une boîte posée dans la grille. En dessous, il a une base avec un profil par unité qui s'emboîte dans la plaque de base. En haut, il peut avoir une lèvre d'empilage sur laquelle le bac suivant s'enclenche.

PasstScho connaît deux sortes de bacs :

- Les inserts avec logements : un bloc plein dans lequel les contours des outils sont découpés en logements. C'est le but principal du programme.
- Les bacs à compartiments : creux, divisés par des cloisons, pour les petites pièces. Ils se créent dans l'insert via « Bac standard… ».

La base peut recevoir des logements ronds pour aimants et des trous pour vis. Le bac tient alors sur une plaque de base par aimants ou peut être vissé.

## Plaque de base {#gridfinity_grundplatte}

La plaque de base repose au fond du tiroir et porte la grille. Chaque cellule a un creux dans lequel s'emboîte la base d'un bac. Ainsi rien ne glisse, et chaque bac peut se placer à n'importe quel endroit.

Les tiroirs tombent rarement juste en unités entières. PasstScho comble le reste avec des cellules partielles : des cellules plus étroites au bord, dont le creux est coupé à la verticale. Un bac standard s'y enclenche quand même si la cellule partielle fait au moins une demi-unité de large. Si la plaque de base ne tient pas d'un seul tenant sur le plateau d'impression, le programme la divise en tuiles, coupées sur les lignes de la grille.

Plus de détails dans [Plaque de base](14_grundplatte.md).

## Comment les pièces s'assemblent {#gridfinity_ablauf}

Le chemin habituel dans PasstScho :

1. Photographier les outils et déterminer leur contour dans la [Capture](10_erfassung.md).
2. Rassembler les contours dans la [Bibliothèque](11_bibliotheken.md#werkzeuge).
3. Dans l'[Insert](12_einsatz.md), disposer plusieurs outils dans un bac et l'imprimer.
4. Dans le [Tiroir](13_schublade.md), répartir les inserts sur la grille et imprimer la plaque de base correspondante.

Un atelier où chaque outil a sa place se construit ainsi tiroir après tiroir. S'il en manque un, le logement vide le montre.
