# Tiroir

Dans la section « Tiroir » (<kbd>Ctrl</kbd>+<kbd>4</kbd>), vous planifiez où se trouve chaque insert dans un tiroir. Le plan donne la plaque de base, la nomenclature et le travail d'impression pour tout le tiroir.

Un tiroir se crée dans [Bibliothèques › Tiroirs](11_bibliotheken.md#schubladen), avec lieu, armoire et numéro. Là, « Planifier » ou un double-clic l'ouvre ici. Sans largeur ni profondeur dans les dimensions intérieures, rien n'est possible ; les dimensions se saisissent aussi dans l'inspecteur de cette page.

Structure de la page : la barre d'actions contient à gauche le choix du tiroir et « Enregistrer », à droite « Exporter… » pour les plaques de base et en bleu « Créer un travail d'impression… ». À gauche se trouve la liste « INSERTS », au milieu le plan avec la barre flottante des modes, à droite l'inspecteur.

![Planificateur de tiroir](bild:schublade_planer)

## Déroulement type {#schublade_ablauf}

1. Vérifier les dimensions intérieures : largeur et profondeur en mm, mesurées à l'intérieur. La hauteur utile est facultative.
2. Si besoin, ajouter des cloisons et basculer des zones, par exemple pour un compartiment sans grille.
3. Glisser des inserts depuis la liste de gauche sur le plan.
4. « Enregistrer » (<kbd>Ctrl</kbd>+<kbd>S</kbd>).
5. « Créer un travail d'impression… » écrit tout ce qu'il faut pour l'impression dans un dossier.

## Zones et grille {#schublade_felder}

Un nouveau tiroir est une seule zone Gridfinity sur toute la surface. Le plan montre la grille sous forme de lignes. Ce qui ne tombe pas en unités entières au bord devient des cellules partielles, en bleu avec leur cote. Chaque cellule partielle reçoit le logement d'une cellule entière, coupé verticalement au bord de la plaque. Les restes de moins de 0,1 mm restent du jeu aux parois.

Un clic près d'un bord de zone aligne la grille sur ce bord, un deuxième la recentre. Dans l'inspecteur, l'alignement se choisit aussi par axe : « aligné à gauche », « centré », « aligné à droite » et de même à l'avant et à l'arrière. Vous décidez ainsi où vont les cellules partielles, par exemple toutes à l'arrière, là où l'on attrape rarement quelque chose.

Chaque zone affiche sa surface libre en unités.

## Modes {#schublade_modi}

La barre flottante au-dessus du plan a trois modes :

« Sélection » (<kbd>V</kbd>) : cliquer une zone, une cloison ou un insert. Une cloison se déplace par la poignée ronde au milieu, un double-clic demande la cote exacte, <kbd>Suppr</kbd> la supprime.

« Cloison » (<kbd>W</kbd>) : dans l'inspecteur, choisir « Verticale » (de l'avant vers l'arrière) ou « Horizontale » (de gauche à droite) et cliquer dans la zone. La cloison traverse toute la zone, puis « Sélection » est de nouveau actif.

« Basculer la zone » (<kbd>F</kbd>) : un clic bascule une zone entre Gridfinity et libre. Les zones libres n'ont pas de plaque de base. Elles n'acceptent que des inserts plats, voir [Inserts plats et espace restant](#schublade_restmass), ou restent vides pour des petites pièces en vrac.

<kbd>Échap</kbd> ramène à « Sélection ».

## Cloisons {#schublade_waende}

Une cloison divise une zone en deux. Elle s'aimante là où une zone voisine fait exactement un nombre entier d'unités, soit n × 42 mm plus 2 × 0,5 mm de jeu. L'étiquette en dessous indique les deux côtés, par exemple « gauche 4 U + 0 mm | droite 8 U + 4 mm ». Avec <kbd>Alt</kbd>, elle s'aimante librement au mm entier.

C'est plus rapide par clic droit dans la zone : « Cloison verticale ici » ou « Cloison horizontale ici » place la cloison à l'endroit du clic. Si la zone est trop étroite, l'entrée est grisée ; une cloison a besoin de place des deux côtés.

Une cloison ne peut être supprimée que s'il y a une zone de chaque côté. Si elle porte d'autres cloisons, supprimez d'abord celles-ci.

## Placer des inserts {#schublade_einsaetze}

La liste « INSERTS » affiche tous les inserts avec vignette et décompte, par exemple « 2 sur 3 placés ». Recherche et filtres fonctionnent comme dans les bibliothèques.

Glissez un insert sur le plan. Son coin s'aimante sur une cellule entière de la grille. <kbd>R</kbd> le tourne de 90°, un clic droit pendant le glissement aussi. Les inserts placés se déplacent à la souris.

Un insert passe en rouge s'il chevauche un autre, dépasse des cellules entières de la zone, touche une cloison ou est plus haut que la hauteur utile. C'est tout de même autorisé. Jaune signifie : un débord plat se trouve au-dessus d'une cellule partielle ou entière ; il faut alors « Base » comme dessous.

L'inspecteur d'un insert contient taille, hauteur, rotation, position et débord, ainsi que les boutons :

- « Tourner de 90° »
- « Ouvrir dans l'éditeur d'insert »
- « Proposer un débord… »
- « Libérer l'emplacement » (<kbd>Suppr</kbd>) : l'insert reste dans le tiroir, mais n'est plus placé.
- « Retirer du tiroir » : libère l'emplacement et réduit le nombre d'un.

## Inserts plats et espace restant {#schublade_restmass}

Les inserts plats (type « plat » dans l'éditeur) vont seulement dans les zones libres, les inserts Gridfinity seulement dans les zones Gridfinity. Si vous faites glisser un insert sur une zone du mauvais type, un cadre en tirets rouges suit la souris, et le relâcher ne le dépose pas.

Dans une zone libre, un insert plat se place librement en mm. Ses bords s'aimantent à fleur sur les bords de la zone et sur ceux des autres inserts, sans jeu entre eux ; une ligne en tirets montre quels bords sont alignés. Sans aimantation, il tombe sur des mm entiers ; avec <kbd>Alt</kbd>, l'aimantation est désactivée. <kbd>R</kbd> le tourne de 90°. S'il chevauche un autre insert ou dépasse de la zone, il devient rouge. Comme le jeu s'additionne vite en millimètres avec plusieurs inserts côte à côte, le programme n'en impose pas. Si c'est trop serré, réduisez un peu les inserts dans l'éditeur.

L'insert sélectionné affiche des lignes de cote dans quatre directions jusqu'au prochain obstacle : bord de zone, cloison ou autre insert. Dans une zone Gridfinity, le nombre d'unités entières libres suit, par exemple « 253 mm · 6 U ». Les espaces restants de moins de 10 mm sont omis avec leur ligne, ce n'est que du jeu au bord. L'inspecteur indique les quatre valeurs sous « Espace restant ».

{{karte:schublade_restmass}}

Un clic droit sur une ligne de cote propose « Nouvel insert pour cet espace… ». L'espace s'étend dans la direction de la ligne jusqu'à l'obstacle et, perpendiculairement, jusqu'à ce que quelque chose gêne à gauche et à droite ou devant et derrière. Dans une zone libre, cela crée un insert plat exactement à ces dimensions, dans une zone Gridfinity un insert avec les unités libres. Il reprend la hauteur de l'insert sélectionné. Le nouvel insert s'ouvre vide dans l'éditeur, la taille y est fixe. Dans le même menu, « Masquer les espaces restants » masque les lignes.

## Proposer un débord {#schublade_ueberstand}

Les tiroirs tombent rarement en unités entières. Au lieu d'une cellule partielle, un insert peut dépasser de sa grille et remplir l'espace jusqu'à la paroi. « Proposer un débord… » mesure de chaque côté jusqu'à 0,5 mm avant l'obstacle suivant, paroi, bord ou voisin, et reprend la valeur après confirmation dans l'éditeur d'insert. L'enregistrement se fait là-bas.

Dans le planificateur, le débord peut passer au-dessus de cellules partielles. Il devient rouge contre une cloison, au bord ou contre un autre insert. L'aspect du débord dans l'insert est décrit sous [Débord](12_einsatz.md#ueberstand).

## Menus contextuels {#schublade_menues}

Un clic droit sur un insert, une cloison ou une zone ouvre un menu avec toutes les fonctions correspondantes. Sur une zone, ce sont entre autres « Zone Gridfinity » ou « Zone libre », l'alignement de la grille par axe, « Aligner sur ce bord », les deux cloisons et « Exporter les plaques de base… ». Sur une tuile de la plaque de base, « Imprimer… » imprime exactement cette tuile. En dehors des zones se trouvent « Exporter les plaques de base… », « Créer un travail d'impression… » et « Afficher la nomenclature… ».

Glisser avec le bouton droit déplace la vue, la molette zoome. Le menu s'ouvre au relâchement sans mouvement.

## Nomenclature et travail d'impression {#schublade_stueckliste}

Le groupe « Nomenclature » de l'inspecteur la résume : tuiles, inserts, aimants, vis. « Afficher la nomenclature… » l'affiche en entier.

« Créer un travail d'impression… » demande l'imprimante, le format (3MF ou STL) et le dossier. Le dossier proposé se trouve sous `Druckauftraege` dans le dossier principal, avec le tiroir et la date dans le nom. Sont écrits :

- toutes les tuiles de la plaque de base avec la liste d'impression,
- un fichier par insert avec le nombre dans le nom, par exemple `Ratsche 2x1x5_3x.3mf`,
- les incrustations et étiquettes dans un fichier séparé à côté,
- la nomenclature en CSV et en texte, avec une estimation de la quantité de filament.

Les inserts ou outils manquants figurent comme problème dans la nomenclature, les autres fichiers sont tout de même créés. Ensuite, une fenêtre liste les fichiers avec chacun un bouton « Ouvrir dans le slicer » et « Ouvrir le dossier ».

La plaque de base seule s'exporte avec « Exporter… », voir [Plaque de base](14_grundplatte.md).

## Enregistrer {#schublade_speichern}

« Enregistrer » (<kbd>Ctrl</kbd>+<kbd>S</kbd>) écrit les dimensions intérieures, le plan et les inserts avec leurs emplacements dans le fichier du tiroir. Si vous changez de tiroir ou de section avec des modifications non enregistrées, le programme demande confirmation. <kbd>Ctrl</kbd>+<kbd>Z</kbd> annule chaque étape.

Le lieu, l'armoire et le numéro sont en lecture seule dans l'inspecteur. Ils se modifient dans Bibliothèques › Tiroirs.
