# Export et impression

PasstScho ne tranche pas lui-même. Il écrit des fichiers et, si vous le souhaitez, les ouvre dans le slicer de l'imprimante choisie, donc dans Bambu Studio ou PrusaSlicer. Là, vous tranchez et imprimez comme d'habitude.

Il y a trois voies :

- « Exporter… » : écrire des fichiers dans le dossier de votre choix.
- « Imprimer… » (impression rapide) : écrire l'état actuel en 3MF et l'ouvrir directement dans le slicer.
- « Créer un travail d'impression… » : tout ce qu'il faut pour un tiroir dans un dossier, voir [Tiroir](13_schublade.md#schublade_stueckliste).

## La boîte de dialogue d'export {#export_dialog}

Sur chaque page, l'export passe par un bouton « Exporter… » ; dans Bibliothèques › Outils, il s'appelle « Exporter le contour… ». Il ouvre toujours la même boîte de dialogue : en haut les « Formats » à cocher, en dessous « Destination » avec « Dossier » et « Nom », en bas « Fichiers créés » avec la liste des fichiers. Si l'un d'eux existe déjà, la boîte de dialogue le signale et le bouton s'appelle « Remplacer ». Chaque page retient les formats choisis.

![Boîte de dialogue d'export de l'insert](bild:export_dialog)

## Formats de l'insert {#export_formate}

Avant l'export, PasstScho vérifie l'insert. S'il y a des problèmes, par exemple des logements rouges ou des parois trop fines, il demande d'abord confirmation.

STL : une pièce imprimable, d'une seule couleur. Le texte rempli y est en creux. Se charge dans tout slicer.

3MF : pièce imprimable ; avec fond coloré ou texte en couleur, en deux parties « Corps de base » et « Couleur ». L'option « Ouvrir ensuite dans le slicer » n'existe qu'avec le 3MF ; elle ouvre le fichier dans le slicer de l'imprimante par défaut.

STEP : le modèle exact pour la CAO, par exemple pour continuer dans Fusion 360. Il est calculé discrètement en arrière-plan après chaque modification et se trouve à côté de l'insert après l'enregistrement. S'il n'est pas encore prêt à l'export, une fenêtre montre la progression ; « Ignorer le STEP » écrit les autres fichiers sans STEP. Si le modèle exact s'écarte trop du maillage, « STEP bloqué… » apparaît à droite dans la barre d'état et l'export n'écrit pas de STEP.

DXF et SVG : la vue de dessus avec les logements, sous forme de dessin.

« Fichier d'insert » : une copie de l'insert en JSON avec vignette, pour la partager. Elle ne doit pas se trouver dans le dossier `Einsätze`, sinon elle aurait le même identifiant que l'original.

### PDF 1:1 {#export_pdf}

« PDF 1:1 » écrit la vue de dessus à l'échelle 1:1 sous `<Name>_1zu1.pdf`. En noir épais : le contour de découpe des logements avec les encoches ; en trait fin : le contour des outils, les formes, l'étiquetage et le bord du bac.

Si l'insert ne tient pas sur une page A4, il se répartit sur plusieurs, en portrait ou en paysage, selon ce qui demande le moins de pages. Les pages voisines se chevauchent de 10 mm ; la ligne pointillée avec les croix de repérage figure sur les deux pages, c'est là que vous les collez. Chaque page porte à gauche et en bas une règle de 100 mm.

Vous vérifiez ainsi avant l'impression que tout tient : imprimer à 100 %, mesurer les règles, puis poser l'outil réel dessus. L'entrée « PDF 1:1… » du menu contextuel de la vue de dessus ouvre directement la boîte de dialogue avec ce format et ne vérifie pas les problèmes avant.

## Incrustations et étiquettes {#export_einlagen}

Avec « Fond coloré : en incrustation » ou « Étiquette séparée », l'export et l'impression écrivent les incrustations et étiquettes dans un deuxième fichier `<name>_einlagen.<format>` à côté du bac, pour 3MF, STL et STEP. La boîte de dialogue d'export l'affiche dans la liste des fichiers.

« Ouvrir dans le slicer » ouvre les deux fichiers l'un après l'autre, d'abord le bac, puis les incrustations. Bambu Studio et PrusaSlicer ne répartissent pas un 3MF externe sur deux plateaux, d'où les deux fichiers.

Les pièces sont disposées en rangées dans la zone que les buses atteignent. Les incrustations sont retournées, face visible sur le plateau, les étiquettes à plat avec le texte vers le haut.

Quel filament va où :

- Imprimante bicolore : incrustations entièrement en filament 2, étiquettes avec la plaque en filament 1 et le texte en filament 2.
- Imprimante monochrome : tout en filament 1. Les étiquettes reçoivent un changement de couleur une couche au-dessus de la plaque. Les incrustations s'impriment alors avant le changement, dans la couleur des plaques d'étiquette ; un avertissement le signale. Pour des incrustations dans la couleur du texte, imprimez incrustations et étiquettes séparément.
- PrusaSlicer avec deux extrudeurs ignore le filament par pièce d'un 3MF externe. Attribuez-y à la main les incrustations et le texte des étiquettes au deuxième extrudeur.

## Imprimer {#drucken_schnell}

« Imprimer… » (<kbd>Ctrl</kbd>+<kbd>P</kbd> ou le bouton de la barre d'actions de l'insert) écrit l'état actuel, même non enregistré, en 3MF dans `Druckauftraege\Schnelldruck` du dossier principal, avec la date et l'heure dans le nom. Ensuite, il ouvre le fichier dans le slicer.

Une petite boîte de dialogue demande d'abord l'imprimante, l'imprimante par défaut est présélectionnée. Elle affiche des remarques sur le plateau et les couleurs, par exemple quand une imprimante monochrome imprime le texte rempli en creux.

La même fonction existe à d'autres endroits :

- Bibliothèques › Inserts : pour un ou plusieurs inserts marqués. Ils arrivent comme objets séparés dans un 3MF ; le slicer se charge de les disposer et de les répartir sur des plateaux.
- Bibliothèques › Tiroirs : toute la plaque de base du tiroir, un objet par tuile.
- Planificateur : par clic droit, un insert ou la tuile à cet endroit.

Pour un outil seul, il n'y a pas d'« Imprimer… », seulement « Exporter le contour… ». Si le programme ne trouve pas le slicer, la barre d'état le signale et renvoie à Options › Imprimantes.

## Couleurs et imprimantes monochromes {#drucken_farben}

Si l'imprimante par défaut est monochrome, l'éditeur ne propose pas de texte rempli, et « intégré » est bloqué pour le fond coloré ; « en incrustation » reste disponible. Un insert avec texte rempli reste enregistré tel quel. Sur l'imprimante monochrome, il s'imprime sans couche de couleur et avec un texte en creux, d'au moins 0,6 mm de profondeur.

Un texte en relief dans la deuxième couleur est aussi possible en monochrome, avec un changement de filament :

- PrusaSlicer : le 3MF contient un changement de couleur M600 une couche (0,2 mm) au-dessus du bord supérieur. L'imprimante s'y arrête.
- Bambu Studio ne lit pas ce changement. Un avertissement indique la hauteur à laquelle vous placez le changement de filament à la main.

Avec lèvre d'empilage, la lèvre s'imprime aussi dans la deuxième couleur à partir du changement. Le texte dans les logements reste dans la couleur de base.

## Bambu Studio {#drucken_bambu}

Pour une imprimante avec Bambu Studio, PasstScho écrit un objet par insert avec les parties « Corps de base » (filament 1) et « Couleur » (filament 2). À l'ouverture, Bambu Studio signale que le fichier ne vient pas de Bambu Lab ; les parties et les filaments sont tout de même conservés.

Tour de nettoyage : Bambu Studio place la tour à un endroit fixe tiré du profil machine, sur la H2D à l'arrière à droite du centre, sur la H3C à l'avant à droite. PasstScho place les objets bicolores de façon à laisser cet emplacement libre ; le rectangle correspondant figure par imprimante sous « Tour de nettoyage » dans les options. Si ce n'est pas possible, un avertissement indique s'il faut déplacer le bac ou la tour, ou s'il n'y a pas de place pour la tour à côté du bac.

## Trop grand pour le plateau {#drucken_bett}

Si un insert est plus grand que le plateau d'impression, l'avertissement avant l'export indique une ligne de grille sans logement, le long de laquelle il peut être coupé dans le slicer. Le fichier est tout de même écrit. PasstScho découpe lui-même les tuiles de la plaque de base à la bonne taille, voir [Plaque de base](14_grundplatte.md#grundplatte_kacheln).

## Contour en fichier {#export_kontur}

Depuis la Capture, « Exporter… » exporte les contours des outils cochés en DXF ou SVG, voir [Capture](10_erfassung.md#erfassung_export). Dans Bibliothèques › Outils, « Exporter le contour… » écrit un outil enregistré avec les calques « Kontur » et « Tasche ».
