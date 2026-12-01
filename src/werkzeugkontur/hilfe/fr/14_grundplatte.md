# Plaque de base

La plaque de base repose au fond du tiroir et porte la grille Gridfinity. PasstScho la calcule à partir du plan du tiroir : les zones Gridfinity reçoivent une plaque de base, les zones libres non. Elle n'a pas de page propre, tout se trouve dans la section [Tiroir](13_schublade.md).

![Plaque de base avec tuiles dans le planificateur](bild:grundplatte)

## Réglages {#grundplatte_variante}

L'inspecteur du tiroir contient le groupe « Plaque de base ».

« Variante » a trois valeurs :

- « fine » : seulement la grille, la plus légère et la plus rapide à imprimer.
- « avec trous d'aimant » : logements ronds sous chaque cellule, diamètre et profondeur indiqués en dessous. Convient aux inserts avec [trous d'aimant](12_einsatz.md#magnete).
- « avec fraisures pour vis » : perçage avec fraisure à 90° en haut, pour visser la plaque dans le tiroir.

« Jeu aux parois » est l'écart entre la plaque et la paroi du tiroir de chaque côté. Il faut un peu de jeu pour que la plaque entre sans forcer ; les tiroirs en bois sont rarement parfaitement d'équerre.

## Cellules partielles {#grundplatte_teilzellen}

Ce qui ne tombe pas en unités entières au bord devient une cellule partielle. Chaque cellule partielle, même un reste étroit, reçoit le logement d'une cellule entière, coupé verticalement au bord de la plaque. Un bac standard s'y emboîte si la cellule partielle fait au moins une demi-unité de large. Un insert avec [débord](12_einsatz.md#ueberstand) et le dessous « Base » s'y loge aussi avec sa base coupée.

Une zone plus étroite qu'une unité ne reçoit pas de plaque de base.

## Tuiles {#grundplatte_kacheln}

Si la plaque ne tient pas sur le plateau de l'imprimante par défaut, PasstScho la divise en tuiles. Le plan les montre en pointillés avec leur numéro (K1, K2…). La coupe se fait uniquement sur les lignes de la grille.

Les tuiles remplissent le plateau : tuiles pleines à partir de l'avant gauche, le reste à l'arrière droite, dans l'orientation du plateau qui demande le moins de tuiles. Un exemple : pour 10 × 8 unités sur la H2D, la tuile pleine mesure 296,5 × 296,5 mm.

Le plateau d'impression vient des [Options](16_optionen.md#optionen_drucker). Avec plusieurs imprimantes, le travail d'impression demande pour laquelle découper.

## Exporter {#grundplatte_export}

« Exporter… » dans la barre d'actions du tiroir, ou « Exporter les plaques de base… » dans le menu contextuel, ouvre la boîte de dialogue d'export. Au choix : STL (pour tout slicer), 3MF (fichier projet pour le slicer) et STEP (modèle exact pour la CAO), ainsi que le dossier et le nom.

La boîte de dialogue liste d'avance tous les fichiers et en écrit un par tuile, par exemple `Werkstatt-S1-1_FeldF1_Kachel2_6,1x4.stl`. S'y ajoute une liste d'impression en CSV avec numéro, taille en unités, cotes en mm et position dans le tiroir. Elle indique, lors de la mise en place, où va chaque tuile. Cela fonctionne aussi pour un tiroir qui ne contient encore aucun insert.

Pour imprimer directement, « Imprimer… » dans Bibliothèques › Tiroirs ouvre toute la plaque de base en 3MF dans le slicer, un objet par tuile. Dans le planificateur, le clic droit sur une tuile n'imprime que celle-ci.

## Conseils {#grundplatte_tipps}

Mesurez les dimensions intérieures à plusieurs endroits et prenez la plus petite. Pour un grand tiroir, imprimez d'abord une tuile et essayez-la avant de tout imprimer. Avec des aimants dans la plaque de base et dans les bacs, les bacs restent en place même si le tiroir s'ouvre brusquement.
