# Problèmes fréquents

PasstScho signale lui-même la plupart des problèmes, dans la barre d'état, par un avertissement jaune ou en rouge dans la vue de dessus. Voici les cas les plus fréquents, avec leur cause et la solution.

## La détection ne trouve pas l'outil {#problem_erkennung}

Message : « Aucun outil détecté… », ou une partie manque, par exemple la pointe d'une pince. La surface minimale à partir de laquelle quelque chose compte comme outil est fixe ; ce sont les réglages ci-dessous qui se modifient.

Causes possibles et remèdes :

- L'outil est clair, brillant ou de la couleur du papier. Augmentez la « Sensibilité ». Pour le chrome, ouvrez « Réglages avancés » et prenez la « Pipette » : passez une fois sur la zone brillante.
- Le bord a des lacunes, par exemple aux endroits fins. « Combler les lacunes » sous « Réglages avancés » les comble.
- Une partie dépasse de la feuille. La détection ne se fait que sur la surface blanche, l'outil doit être entièrement sur la feuille.
- Si rien de tout cela n'aide, peignez la partie manquante avec le « Pinceau » (<kbd>B</kbd>).

Si le problème ne concerne qu'un outil parmi plusieurs, cliquez-le d'abord. Les réglages ne valent alors que pour lui.

## Ombre ou papier inclus dans le contour {#problem_schatten}

Le contour est trop grand d'un côté, souvent là où se trouve une ombre.

- Baissez un peu la « Sensibilité ».
- Si l'ombre reste, seule une nouvelle photo aide.
- Éclairez autrement pour la prochaine photo, voir [Pas d'ombre](03_fotografieren.md#foto_schatten).

Un bord gris sur la feuille ou un pli dans le papier peut aussi gêner. Une feuille lisse et une lumière uniforme règlent cela le plus sûrement.

## Deux outils ont fusionné {#problem_verschmolzen}

Si deux outils sont plus proches que la valeur de « Simplifier le contour », ils reçoivent un contour commun. Sélectionnez l'un d'eux et réduisez « Simplifier le contour » pour lui ; un outil avec sa propre valeur ne fusionne pas avec ses voisins. Ou écartez davantage les outils pour la prochaine photo.

## Échelle fausse, les cotes ne correspondent pas {#problem_massstab}

Message : « Le carré de calibrage mesure … mm au lieu de 50,00 mm », ou le logement ne convient pas à l'impression d'essai.

- Avec la référence « Feuille A4 (blanche) », les quatre coins de la feuille doivent être dans l'image. S'il en manque un, le programme prend de mauvais points. C'est exactement ce qui se passe dans l'exemple de la pince à dénuder : la feuille est coupée, le carré mesure presque 60 mm. Solution : référence « Carré de calibrage, sans correction ».
- « Aucune feuille A4 trouvée » : le programme calcule alors avec le carré de calibrage. S'il n'y en a pas dans l'image, c'est impossible.
- Vérifiez « Cote du carré ». Si votre carré ne fait pas exactement 50 mm, mesurez-le au pied à coulisse et saisissez la valeur.
- Si la détection a pris une autre surface foncée pour le carré, cliquez sur « Choisir », puis sur le bon carré.
- Avec l'échelle personnalisée : tracez un segment plus long et placez les extrémités avec précision à la loupe. La valeur d'incertitude affichée indique la précision maximale possible.
- Les photos prises de biais déforment avec le carré de calibrage et l'échelle personnalisée. Là, seule une nouvelle photo prise bien à la verticale aide.

Pour contrôler : « Mesurer » (<kbd>M</kbd>) et mesurer dans l'image une longueur connue, par exemple le côté du carré.

## Logement trop serré ou trop large {#problem_tasche}

Si l'échelle est juste, c'est l'offset. Par défaut, il est de 0,5 mm par côté. Si l'outil coince, augmentez l'« Offset » dans l'Insert sous « Logements », pour un seul outil dans l'onglet « Sélection ». S'il a du jeu, réduisez-le.

Avant l'impression, le [PDF 1:1](15_export_drucken.md#export_pdf) vaut la peine : l'imprimer, mesurer les règles, poser l'outil dessus.

## Logements rouges dans l'insert {#problem_rot}

Rouge signifie : un logement est sous la paroi minimale, en chevauche un autre ou dépasse du bac. L'étiquette sur l'outil et la barre d'état indiquent le cas, par exemple « Paroi vers « Pince » de 1,2 mm seulement (minimum 2,0 mm) ».

Solution : déplacer l'outil, essayer « Disposer », activer « Taille automatique » ou agrandir le bac. Les formes en pointillés jaunes ont été limitées au bord supérieur ou à une profondeur maximale.

## Profondeur de logement incorrecte {#problem_tiefe}

Message : « Hauteur manquante : profondeur de logement de … mm supposée ». L'outil n'a pas de hauteur dans la bibliothèque. Saisissez-la dans Bibliothèques › Outils, mesurée à l'endroit le plus épais. L'insert la demande aussi de lui-même au prochain placement.

Message : « Le logement « … » fait … mm de profondeur, la hauteur … laisse … mm ». La hauteur fixe du bac ne suffit pas. Réglez « Hauteur » sur « auto » ou plus haut.

## Le slicer n'affiche pas la couleur {#problem_farbe}

- Seul le 3MF a deux parties. STL et STEP sont toujours d'une seule couleur.
- Si l'imprimante par défaut est monochrome, PasstScho imprime sans couche de couleur et avec un texte en creux. Vérifiez dans les [Options](16_optionen.md#optionen_drucker) que « bicolore » est coché pour l'imprimante.
- Bambu Studio : l'objet a les parties « Corps de base » et « Couleur ». Vérifiez dans la liste des objets que « Couleur » est sur le filament 2. Le message indiquant que le fichier ne vient pas de Bambu Lab est sans conséquence.
- PrusaSlicer avec deux extrudeurs ignore l'attribution par pièce. Attribuez à la main la partie « Couleur » au deuxième extrudeur.
- Texte en relief sur une imprimante monochrome : dans PrusaSlicer, l'imprimante s'arrête au changement de couleur M600. Bambu Studio ne lit pas ce changement ; placez-le à la hauteur qu'indique l'avertissement à l'impression.

## Les incrustations manquent dans le slicer {#problem_einlagen}

Les incrustations et étiquettes sont dans un deuxième fichier `<name>_einlagen.<format>` à côté du bac. « Ouvrir dans le slicer » lance donc le slicer deux fois, d'abord avec le bac, puis avec les incrustations. Si les incrustations manquent ensuite, ouvrez le fichier `<name>_einlagen.3mf` à la main dans le slicer.

Si le deuxième fichier manque complètement, la barre d'état affiche « Incrustations et étiquettes non écrites : … » avec la raison. Le bac est tout de même écrit.

Autres cas :

- Une incrustation coince : augmentez le « Jeu ». En pratique, 0,15 ou 0,2 mm aident souvent.
- Une surface colorée reste dans la couleur de base : après déduction du jeu, un cercle de 2 mm n'y tient pas, ou elle est hors de l'ouverture de la lèvre d'empilage.
- Un ergot est en pointillés rouges : il est supprimé, un clic dessus en indique la raison, par exemple un trou d'aimant en dessous. Voir [Ergot](12_einsatz.md#zapfen).

## STEP manquant ou bloqué {#problem_step}

Le modèle exact pour le STEP se calcule en arrière-plan. S'il n'est pas prêt à l'export, une fenêtre attend avec la progression ; « Ignorer le STEP » écrit le reste sans STEP. Si « STEP bloqué… » apparaît à droite dans la barre d'état, le modèle exact s'écarte trop du maillage ou n'a pas pu être construit. STL et 3MF ne sont pas concernés.

## Le slicer ne démarre pas {#problem_slicer}

Message : « … introuvable pour « … » ». Sous Options › Imprimantes, indiquez pour l'imprimante l'« Exécutable » du slicer, ou cliquez sur « Automatique » pour que PasstScho cherche de nouveau.

## L'insert ne tient pas sur le plateau {#problem_bett}

L'avertissement avant l'export indique une ligne de grille sans logement, le long de laquelle l'insert peut être coupé dans le slicer. Vérifiez aussi que la bonne imprimante par défaut est choisie ; la H2D à deux buses a un plateau plus petit qu'avec une seule.

## Trop de tuiles ou tuiles trop petites {#problem_kacheln}

Les tuiles dépendent du plateau de l'imprimante par défaut. Avec une plus grande imprimante par défaut, il y en a moins. Avec plusieurs imprimantes, le travail d'impression demande pour laquelle découper.

## La bibliothèque est vide ou inaccessible {#problem_bibliothek}

« La bibliothèque est inaccessible » signifie que le dossier principal manque, par exemple parce qu'un lecteur réseau n'est pas connecté. La vue le relit dès qu'il est de nouveau disponible. Le dossier principal se vérifie dans les [Options](16_optionen.md#optionen_ablage). Une sauvegarde plus ancienne s'y restaure sous « Sauvegarde » avec « Restaurer… ».

## Quelque chose s'est mal passé {#problem_rueckgaengig}

<kbd>Ctrl</kbd>+<kbd>Z</kbd> annule presque tout, y compris les suppressions dans les bibliothèques, tant que le programme tourne. Dans la Capture, il rétablit l'état d'avant « Tout réinitialiser ».
