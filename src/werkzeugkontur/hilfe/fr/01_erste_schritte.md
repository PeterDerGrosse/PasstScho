# Premiers pas

Ce chapitre parcourt une fois toute la chaîne : de la photo prise au téléphone jusqu'à l'insert imprimé dans le tiroir. L'exemple est la pince à dénuder du dossier `Beispielbild` (`Abisolierzange.JPG`). Si vous refaites les étapes avec cette image, vous obtenez les mêmes résultats que sur les images ici.

PasstScho a quatre zones. Elles se trouvent en haut, dans la barre d'en-tête, sous forme d'onglets :

| Onglet | Touche | À quoi il sert |
|---|---|---|
| « Capture » | <kbd>Ctrl</kbd>+<kbd>1</kbd> | La photo devient un contour. |
| « Bibliothèques » | <kbd>Ctrl</kbd>+<kbd>2</kbd> | Ici se trouvent outils, inserts et tiroirs. |
| « Insert » | <kbd>Ctrl</kbd>+<kbd>3</kbd> | Les logements sont disposés dans un insert. |
| « Tiroir » | <kbd>Ctrl</kbd>+<kbd>4</kbd> | Les inserts sont répartis sur la grille. |

Chaque page est organisée de la même façon : en haut la barre d'actions, à gauche la liste ou la surface de dessin, à droite l'inspecteur avec les réglages, en bas la barre d'état. La barre d'état indique presque toujours ce qu'il faut faire ensuite.

## 1. Photographier {#start_foto}

Posez l'outil à plat sur une feuille de papier blanche, avec à côté un carré de calibrage (50 mm, sombre), ou veillez à ce que toute la feuille A4 soit dans l'image. Photographiez à la verticale, d'un peu loin et avec le zoom. Ce qui compte est décrit dans [Photographier](03_fotografieren.md).

Sur l'image d'exemple, la pince est posée sur une feuille, le carré de calibrage en haut à droite. La feuille n'est pas entièrement dans l'image, il manque une bande à gauche. C'est un cas typique pour la référence « Carré de calibrage, sans correction ».

## 2. Ouvrir la photo {#start_oeffnen}

Passez à la « Capture » et cliquez sur « Ouvrir une image » (<kbd>Ctrl</kbd>+<kbd>O</kbd>), ou faites glisser la photo depuis l'Explorateur sur la surface.

![Capture vide avec la surface « Ouvrir la photo d'un outil »](bild:erfassung_start)

Après l'ouverture, PasstScho règle lui-même la sensibilité pour cette image, ce qui prend un peu plus d'une seconde. Ensuite, les outils détectés sont surlignés en orange.

## 3. Choisir la référence {#start_bezug}

À droite, dans l'inspecteur, trois étapes guident la capture : « Échelle », « Détection » et « Contour ». Une seule est ouverte à la fois ; un clic sur l'en-tête d'une autre ouvre celle-ci.

À l'étape « Échelle », vous choisissez sous « Référence » d'où vient l'échelle. Pour la pince, prenez « Carré de calibrage, sans correction ». La cote du carré se trouve sous « Cote du carré ».

Avec « Feuille A4 (blanche) », l'image d'exemple ne fonctionne pas : il manque une bande de la feuille à gauche, PasstScho prend alors de mauvais coins de feuille et avertit que le carré de calibrage mesure près de 60 mm au lieu de 50 mm.

![Étape « Échelle » avec la référence carré de calibrage](bild:erfassung_bezug)

Pour en savoir plus : [Échelle et référence](10_erfassung.md#erfassung_massstab).

## 4. Vérifier la détection {#start_erkennung}

L'étape « Détection » indique combien d'objets ont été trouvés. Pour la pince, il y en a un. La liste « OUTILS DANS L'IMAGE » en dessous le montre sous forme de carte avec case à cocher, dimensions et taille Gridfinity, pour la pince environ 195 × 105 mm, soit 5 × 3 unités.

![Pince à dénuder détectée avec sa carte dans la liste des outils](bild:erfassung_erkannt)

S'il manque un morceau, par exemple une poignée sombre au bord, la « Sensibilité » aide le plus souvent. Les autres possibilités sont décrites dans [Détection](10_erfassung.md#erfassung_erkennung) et dans [Problèmes fréquents](22_probleme.md#problem_erkennung).

## 5. Régler le contour {#start_kontur}

À l'étape « Contour », vous décidez à quel point le contour sera lisse. « Simplifier le contour » (5 mm par défaut) ferme les fentes étroites, par exemple entre les poignées de la pince. Pour un logement dans l'insert, c'est ce qu'il faut : la pince doit y entrer, inutile de reproduire chaque encoche.

![Contour terminé de la pince](bild:erfassung_kontur)

L'« Offset » n'est pas nécessaire ici. Il vaut pour l'export en DXF ou SVG ; le contour entre dans la bibliothèque sans lui. Le jeu du logement se règle plus tard dans l'insert.

## 6. Ajouter à la bibliothèque {#start_bibliothek}

Cliquez en bas sur « Ajouter 1 outil à la bibliothèque ». Dans le dialogue « Ajouter à la bibliothèque », donnez un nom à la pince, par exemple « Pince à dénuder », et choisissez une catégorie. Saisissez aussi la « Hauteur », c'est-à-dire l'épaisseur de la pince à son point le plus épais. L'insert en déduit la profondeur du logement. Si vous laissez le champ vide, le programme la demande au premier insert.

![Dialogue « Ajouter à la bibliothèque »](bild:uebernahme_dialog)

Avec « Ajouter », la pince arrive dans la bibliothèque. Dans l'onglet « Bibliothèques », elle figure maintenant sous « Outils », d'abord dans le groupe « Cette session ».

![Bibliothèques › Outils avec la nouvelle pince](bild:bibliothek_werkzeuge)

Plus rapide : « Nouvel insert depuis la capture » dans la barre de pied. Il ajoute les outils à la bibliothèque et les place aussitôt dans un nouvel insert.

## 7. Nouvel insert {#start_einsatz}

Passez à la zone « Insert » et cliquez sur « Nouveau ». À gauche se trouve la « BIBLIOTHÈQUE » avec tous les outils, au centre la vue de dessus, à droite à côté l'aperçu 3D.

![Insert vide](bild:einsatz_leer)

Faites glisser la pince à dénuder de la liste sur la vue de dessus ou double-cliquez dessus. Avec « Taille automatique » (par défaut), PasstScho choisit la plus petite taille où le logement tient avec la paroi minimale. La hauteur du bac suit le logement le plus profond.

![Insert avec la pince dans la vue de dessus](bild:einsatz_zange)

## 8. Ajuster {#start_anpassen}

Quelques gestes typiques :

- Tourner : <kbd>R</kbd> tourne de 90° dans le sens inverse des aiguilles d'une montre, <kbd>Maj</kbd>+<kbd>R</kbd> dans le sens des aiguilles.
- Encoche : appuyez sur <kbd>G</kbd> et faites glisser sur le bord du logement dans la vue de dessus. Vous ressortez ainsi la pince avec deux doigts.
- Étiquette : appuyez sur <kbd>T</kbd> et cliquez à côté du logement. Le texte porte alors le nom de l'outil.
- Dans l'inspecteur, sous « Logements », se trouvent « Offset », « Chanfrein » et « Paroi minimale » pour tous les logements.

Si la souris reste une seconde sur une ligne de l'inspecteur ou un bouton de la barre de dessin, une carte d'aide explique ce qu'il fait. <kbd>F1</kbd> mène de là à la section correspondante de cette aide.

L'aperçu 3D montre le bac terminé. Le bouton gauche fait tourner, la molette zoome, le bouton droit déplace.

![Aperçu 3D de l'insert](bild:einsatz_3d)

Avec « Enregistrer » (<kbd>Ctrl</kbd>+<kbd>S</kbd>) et un nom, l'insert est rangé dans la bibliothèque sous « Inserts ». Les détails sont dans [Insert](12_einsatz.md).

## 9. Exporter ou imprimer {#start_drucken}

Deux chemins mènent à l'impression :

- « Imprimer… » (<kbd>Ctrl</kbd>+<kbd>P</kbd>) écrit l'état actuel en 3MF et l'ouvre dans le slicer de l'imprimante choisie. Là, vous tranchez et imprimez comme d'habitude.
- « Exporter… » ouvre le dialogue d'export. Vous y cochez les formats (STL, 3MF, STEP et d'autres), choisissez dossier et nom, et voyez en bas quels fichiers seront créés.

![Dialogue d'export de l'insert](bild:export_dialog)

L'imprimante et le slicer utilisés se définissent une fois pour toutes dans les [Options](16_optionen.md#optionen_drucker). Plus de détails dans [Export et impression](15_export_drucken.md).

## 10. Planifier le tiroir {#start_schublade}

Dans l'onglet « Bibliothèques », sous « Tiroirs », « + Nouveau tiroir » crée un tiroir. Saisissez à droite les cotes intérieures, c'est-à-dire largeur et profondeur en mm, et cliquez sur « Planifier ».

Dans la zone « Tiroir », faites glisser l'insert de la pince depuis la liste de gauche dans le plan. Il s'aimante sur des cellules entières de la grille. Ce qui ne tombe pas juste en unités entières au bord apparaît dans le plan sous forme de cellules partielles bleues.

![Planificateur de tiroir avec l'insert](bild:schublade_planer)

La plaque de base correspondante naît du plan, répartie en tuiles qui tiennent sur le plateau. « Exporter… » l'écrit, « Travail d'impression… » écrit tout ce qu'il faut pour le tiroir dans un dossier : tuiles, inserts et nomenclature. Plus de détails dans [Tiroir](13_schublade.md) et [Plaque de base](14_grundplatte.md).

## Et l'aide ? {#start_hilfe}

Cette aide s'ouvre avec <kbd>F1</kbd> ou le bouton « ? » de la barre d'en-tête. <kbd>F1</kbd> mène au chapitre de la page ouverte et, si la souris se trouve sur un élément avec carte d'aide, directement à sa section. À gauche se trouvent le sommaire et la recherche.

![Fenêtre d'aide](bild:hilfe_fenster)

## Soutenir PasstScho {#start_kofi}

PasstScho est gratuit et un logiciel libre sous GPLv3. S'il vous est utile, vous pouvez soutenir son développement avec un café sur [Ko-fi](https://ko-fi.com/U4Y02BCIKA). La version, la licence et les licences des bibliothèques se trouvent sous « À propos de PasstScho » en haut à droite de la fenêtre d'aide.
