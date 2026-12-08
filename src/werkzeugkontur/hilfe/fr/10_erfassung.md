# Capture

Dans la capture, une photo devient le contour à la bonne cote d'un ou de plusieurs outils. Vous ajoutez ce contour à la bibliothèque, le placez directement dans un nouvel insert ou l'exportez en DXF ou SVG, par exemple pour Fusion 360.

Organisation de la page : au centre la photo, à sa gauche la barre d'outils avec « Pointeur », « Pinceau », « Mesurer », « Contour » et « Miroir ». À droite, l'inspecteur guide en trois étapes à travers « Échelle », « Détection » et « Contour » ; en dessous se trouve la liste « OUTILS DANS L'IMAGE » et tout en bas la barre de pied avec l'ajout et l'export.

Un déroulement typique :

1. « Ouvrir une image » (<kbd>Ctrl</kbd>+<kbd>O</kbd>) ou glisser une photo jpg ou png sur la surface.
2. À l'étape « Échelle », vérifier la référence.
3. À l'étape « Détection », vérifier que tous les outils sont entièrement surlignés en orange.
4. À l'étape « Contour », régler le contour.
5. Donner un nom et « Ajouter à la bibliothèque ».

![Capture vide](bild:erfassung_start)

## Ouvrir une photo {#erfassung_oeffnen}

Sans image, la capture affiche la surface « Ouvrir la photo d'un outil » avec le bouton « Ouvrir une image ». Vous pouvez aussi y glisser une photo depuis l'Explorateur. La référence peut être choisie avant ; « Détection » et « Contour » restent verrouillés jusqu'à la première image.

Après l'ouverture, PasstScho sonde la sensibilité pour cette image et la règle lui-même. Cela prend un peu plus d'une seconde, la barre d'état indique la valeur. Ensuite la détection recalcule en direct à chaque modification : d'abord de façon approximative, puis finement 300 ms après votre dernier mouvement. Jusque-là, « · approx. » suit les indications.

## Échelle et référence {#erfassung_massstab}

À l'étape « Échelle », « Référence » définit d'où viennent l'échelle et la correction de perspective.

![Étape « Échelle »](bild:erfassung_bezug)

### Référence {#erfassung_bezug}

{{karte:erfassung_bezug}}

« Feuille A4 (blanche) » : l'échelle et la perspective viennent des quatre coins de la feuille. La feuille doit être entièrement dans l'image. Une prise de vue légèrement oblique est redressée.

« Carré de calibrage, sans correction » : seule l'échelle vient du carré, la photo reste telle quelle. Cela convient quand la feuille n'est pas entièrement dans l'image, comme dans l'exemple avec la pince à dénuder. La photo doit alors être prise à la verticale.

« Échelle personnalisée » : l'échelle vient d'un segment que vous tracez dans l'image sur une règle. Voir [Échelle personnalisée](#eigener_massstab).

### Cote du carré {#erfassung_sollmass}

{{karte:erfassung_sollmass}}

50 mm par défaut. Avec le carré de calibrage, la cote détermine l'échelle ; avec A4, elle sert seulement de valeur de comparaison pour le contrôle.

La référence et la cote appartiennent à la photo. « Tout réinitialiser » les conserve.

### Carré de calibrage comme contrôle {#erfassung_kontrolle}

{{karte:erfassung_kontrolle}}

La case s'appelle « Mesurer le carré comme contrôle ». Elle est utile avec la référence A4 ou l'échelle personnalisée, quand un carré se trouve aussi dans l'image. Avec la référence « Carré de calibrage, sans correction », elle est toujours cochée et verrouillée, puisque le carré y fournit l'échelle.

### Échelle personnalisée {#eigener_massstab}

{{karte:eigener_massstab}}

L'échelle personnalisée sert quand vous n'avez pas de carré de calibrage et que les coins de la feuille ne tiennent pas dans l'image, mais qu'une règle ou un mètre ruban est à portée de main. L'aspect que doit avoir la photo est décrit sous [Règle pour l'échelle personnalisée](03_fotografieren.md#foto_lineal).

Procédure :

1. Sous « Référence », choisir « Échelle personnalisée ». L'outil de mesure démarre en mode « Segment de référence ».
2. Dans l'image, tracer un segment sur la règle, d'une graduation à une autre, aussi éloignées que possible.
3. À l'étape « Échelle », saisir la longueur réelle en mm dans « Longueur du segment », par exemple 200 mm.

![Segment de référence en diagonale sur le carré de calibrage, avec loupe à l'extrémité](bild:massstab_eigener)

Le segment reste affiché dans l'image dans sa propre couleur. Ses extrémités peuvent être déplacées ; pendant le glissement, une loupe avec réticule apparaît à côté du pointeur. Les flèches déplacent l'extrémité sélectionnée d'un pixel. Chaque modification recalcule l'échelle et compte comme une étape pour <kbd>Ctrl</kbd>+<kbd>Z</kbd>.

Précision : le programme indique l'incertitude en pourcentage, calculée à partir d'une erreur d'un pixel sur la longueur du segment. Si le segment est plus court qu'un tiers de la largeur de l'image, un message conseille d'en choisir un plus long. Exemple : avec 2000 pixels sur 200 mm, un pixel représente 0,05 % de la longueur, avec 200 pixels déjà 0,5 %, soit 1 mm sur 200 mm.

Limites : l'échelle personnalisée est la même en x et en y. Elle ne corrige ni la perspective ni la rotation, la photo doit donc être prise à la verticale. La détection a toujours besoin d'un fond clair. Si un carré de calibrage se trouve aussi dans l'image, il affiche sa cote et l'écart comme contrôle.

Le segment et la longueur appartiennent à la photo, comme la cote du carré. Ils figurent dans l'historique, reviennent lors d'une [nouvelle capture](#erfassung_neu_erfassen) et restent avec « Tout réinitialiser ».

Si vous avez déjà tracé un segment sur la règle avec « Mesurer », vous pouvez aussi procéder ainsi : clic droit sur le segment de mesure, « Utiliser comme segment de référence… ». Cela passe à « Échelle personnalisée » et demande la longueur.

## Détection {#erfassung_erkennung}

L'étape « Détection » sépare les outils du papier. L'en-tête indique combien d'objets ont été trouvés. Les outils détectés sont surlignés en orange dans l'image.

![Pince à dénuder détectée](bild:erfassung_erkannt)

« Détecter (F5) » : calcule tout de suite finement. C'est rarement nécessaire, car les réglages recalculent d'eux-mêmes.

### Sensibilité {#erfassung_empfindlichkeit}

{{karte:erfassung_empfindlichkeit}}

Réglée haut, les arêtes faibles ainsi que les surfaces gris foncé ou légèrement colorées comptent aussi comme outil ; réglée bas, seulement les arêtes nettes et les surfaces presque noires. PasstScho cherche la valeur de départ à l'ouverture : il parcourt le réglage et prend le milieu de la plage dans laquelle le nombre et la surface des outils changent à peine. Ensuite, vous seul la modifiez.

### Réglages avancés {#erfassung_erweitert}

Sous « Réglages avancés » (repliés) se trouvent les réglages moins fréquents : « Combler les lacunes », « Plage de luminosité de l'outil », « Contours intérieurs (trous) » et « Appliquer les réglages à tous les objets ».

### Combler les lacunes {#erfassung_luecken}

{{karte:erfassung_luecken}}

La détection inonde le papier depuis le bord ; ce que le flot n'atteint pas est l'outil. Si l'arête d'un outil a une lacune, par exemple parce qu'un reflet est aussi clair que le papier, le flot y entre et le morceau manque. Le réglage ferme ces lacunes jusqu'à la largeur réglée, sur « non » pas du tout.

### Plage de luminosité de l'outil {#erfassung_helligkeit}

{{karte:erfassung_helligkeit}}

La barre va du noir à 110 % de la luminosité du papier. **En pratique :** le chrome se situe le plus souvent entre 50 et 80 %, les poignées noires sous 30 %, les ombres et les reflets au-dessus de 80 %. Glisser un curseur fixe une limite, glisser dans la bande déplace la plage. Plus pratique, le bouton « Pipette » dans la ligne « Plage » : dans l'image, passez bouton enfoncé sur la zone qui doit en faire partie, et la plage s'adapte. <kbd>Échap</kbd> annule.

### Contours intérieurs (trous) {#erfassung_innen}

{{karte:erfassung_innen}}

Pour la détection, un trou ressemble à du papier, mais un écran clair aussi. C'est pourquoi c'est une case à cocher et pas un automatisme.

### Appliquer les réglages à tous les objets {#erfassung_uebertragen}

{{karte:erfassung_uebertragen}}

Le bouton est disponible quand un outil est sélectionné et qu'au moins deux sont détectés. Un clic est une étape de l'historique.

### Réglages par outil {#erfassung_eigene_regler}

Sans sélection, les réglages sous « Détection » et « Contour » valent pour tous les outils. Si vous cliquez sur un outil, ils ne valent plus que pour lui. Le titre de l'étape le nomme alors, par exemple « Détection (Pince, réglages propres) », et la carte de la liste porte « · réglages propres ». Ainsi un tournevis brillant reçoit une autre plage de luminosité que la pince à côté.

### Pinceau {#erfassung_pinsel}

{{karte:erfassung_pinsel}}

Choisissez le « Pinceau » à gauche (<kbd>B</kbd>). « Afficher les corrections » dans la barre sous l'image montre les traits en semi-transparence.

Les traits de pinceau sont enregistrés sous `Name.korrektur.png` à côté de la photo et rechargés à la prochaine ouverture.

#### Taille du pinceau {#erfassung_pinselgroesse}

{{karte:erfassung_pinselgroesse}}

Le réglage se trouve en haut à gauche au-dessus de l'image tant que le pinceau est choisi, et va de 0,2 à 4 mm.

## Contour {#erfassung_kontur}

L'étape « Contour » transforme la surface détectée en contour, qui deviendra plus tard le logement.

![Contour terminé](bild:erfassung_kontur)

### Simplifier le contour {#erfassung_umriss}

{{karte:erfassung_umriss}}

5 mm par défaut, 60 mm au plus. Le contour est rempli là où un disque de cette largeur ne peut pas entrer depuis l'extérieur ; les saillies restent. Les pièces plus proches les unes des autres que la valeur reçoivent un contour commun. Ainsi un jeu de clés Allen devient un seul contour, sans les fentes entre les clés.

### Tolérance {#erfassung_toleranz}

{{karte:erfassung_toleranz}}

0,5 mm par défaut, le réglage va jusqu'à 2 mm. Des valeurs plus petites donnent beaucoup de points.

### Offset {#erfassung_offset}

{{karte:erfassung_offset}}

L'offset va jusqu'à 2 mm et agit sur l'export, par exemple pour vos propres modèles CAO. Les contours intérieurs rétrécissent d'autant. Seul un contour ajusté en finition entre tel quel dans la bibliothèque, avec l'offset qui valait alors ; la bibliothèque l'affiche comme « Contour manuel ».

### Représentation {#erfassung_darstellung}

{{karte:erfassung_darstellung}}

« Géométrie » est le réglage par défaut : les tiges deviennent une ligne, les poignées et arrondis des arcs. Aux angles, la géométrie peut s'écarter jusqu'au double de la tolérance. Pendant que vous faites glisser un réglage, l'aperçu montre provisoirement le polygone.

## Barre d'outils et souris {#erfassung_werkzeugleiste}

À gauche de l'image se trouvent cinq outils : « Pointeur » (<kbd>V</kbd>), « Pinceau » (<kbd>B</kbd>, voir [Pinceau](#erfassung_pinsel)), « Mesurer » (<kbd>M</kbd>), « Contour » (<kbd>F</kbd>, la finition) et « Miroir » (<kbd>S</kbd>, le mode symétrie, voir [Symétrie](#erfassung_symmetrie)).

La molette zoome autour du point sous le pointeur, glisser avec le bouton droit déplace l'image. Un clic sur le pourcentage en bas ajuste l'image entière.

### Pointeur {#erfassung_zeiger}

{{karte:erfassung_zeiger}}

Glisser déplace l'image. Un clic sur le papier annule la sélection.

### Mesurer {#erfassung_messen}

{{karte:erfassung_messen}}

Plusieurs segments restent en place, même lors d'un nouveau calcul. Le menu d'un segment propose « Supprimer la mesure » et « Utiliser comme segment de référence… », voir [Échelle personnalisée](#eigener_massstab). Les mesures ne figurent pas dans l'historique.

### Finition {#erfassung_feinschliff}

{{karte:erfassung_feinschliff}}

Dernière étape avant l'ajout, le contour peut être retouché à la main. Choisissez « Contour » (<kbd>F</kbd>) et cliquez sur l'outil. Chaque sommet porte alors une poignée :

- Glisser une poignée déplace le point.
- Un double-clic sur la ligne ajoute un point.
- Un clic droit sur une poignée la supprime.

Un tronçon du contour peut aussi être courbé en arc de cercle. Quand vous passez la souris sur la ligne, un losange apparaît au milieu du tronçon. Faites-le glisser : l'arc passe par le début, le pointeur et la fin du tronçon, au plus jusqu'au demi-cercle. Le rayon s'affiche à côté du losange et dans la barre d'état. Près de la liaison droite, le tronçon s'aimante de nouveau en ligne droite. Si l'arc se raccorde sans cassure au tronçon précédent ou suivant, il s'y aimante, et un anneau vert marque le point. Avec <kbd>Alt</kbd> enfoncée, rien ne s'aimante ; <kbd>Échap</kbd> annule le cintrage. Un clic droit sur le losange redresse l'arc. Sur un outil en miroir, le tronçon opposé se courbe aussi ; un tronçon qui traverse l'axe reste symétrique. Si un tronçon se termine sur l'axe, il ne se courbe que jusqu'à ce que l'arc touche l'axe.

Le contour ajusté reste, même si vous modifiez ensuite des réglages. « Réinitialiser le contour » au-dessus de l'image reprend le contour calculé. « Terminé » ou <kbd>Échap</kbd> termine la finition.

### Symétrie {#erfassung_symmetrie}

{{karte:erfassung_symmetrie}}

Pinces, tournevis et clés sont le plus souvent symétriques. Une ombre ou un reflet d'un seul côté déforme pourtant souvent le contour détecté à cet endroit seulement. Avec « Miroir » (<kbd>S</kbd>), vous ne modifiez qu'une moitié, l'autre est créée en miroir.

- Cliquez sur l'outil. Le programme cherche l'axe pour lequel le contour et son reflet se superposent le mieux. À partir d'environ 90 % de recouvrement, il apparaît en pointillés comme proposition.
- Un clic sur l'axe en pointillés l'adopte. Rien n'est jamais mis en miroir de lui-même.
- Si la proposition ne convient pas, tracez votre propre axe en deux clics. Presque horizontal ou vertical (dès 1,5° d'écart), il s'aimante à 0° ou 90° ; s'il passe tout près du centre de gravité, il passe par celui-ci. Avec <kbd>Alt</kbd> en glissant, l'axe reste sans cet aimantage. Vous pouvez ensuite faire glisser les extrémités, l'autre extrémité reste en place. L'aimantation fait alors seulement tourner l'axe autour d'elle : à 0° ou 90°, sinon par le centre de gravité. Sur la ligne elle-même (le pointeur devient une main), vous déplacez l'axe en parallèle, angle et longueur restent ; il s'aimante alors aussi au centre de gravité, <kbd>Alt</kbd> le désactive.

Le côté de travail est la moitié dont le contour suit le mieux les vrais bords de l'image ; l'autre moitié est dessinée en pointillés violets. Le pinceau et la finition agissent comme d'habitude sur le côté de travail. Si vous peignez sur le côté miroir, le trait arrive en miroir sur le côté de travail. La gomme efface des deux côtés à la fois. En finition, le point miroir suit, les points sur l'axe y restent. Si une extrémité est légèrement de biais par rapport à l'axe, elle devient un V très ouvert avec un point sur l'axe. Un clic droit sur ce point en finition le supprime, l'extrémité est alors droite. Si l'axe coupe le contour plusieurs fois, le plus grand morceau compte ; si une surface notable disparaît, un avertissement s'affiche. Après l'offset, le contour fini est exactement symétrique, les contours intérieurs restent tels qu'ils ont été détectés.

« Inverser le côté » prend l'autre moitié comme côté de travail. Après la finition, ce n'est plus possible, le contour est alors déjà symétrique ; d'abord « Réinitialiser le contour ». « Détacher le miroir » garde le contour en miroir comme contour libre (« à la main ») et supprime l'axe. Les deux se trouvent dans le menu contextuel de l'outil et sous la liste des outils. Chaque action est une étape de l'historique ; « Terminé » ou <kbd>Échap</kbd> termine le mode. L'axe reste attaché à l'outil, aussi dans la bibliothèque : quand vous reprenez l'édition, le miroir s'applique à nouveau.

## Liste des outils {#erfassung_liste}

« OUTILS DANS L'IMAGE » montre chaque outil détecté sous forme de carte avec case à cocher, dimensions et taille Gridfinity. La case décide s'il est exporté et ajouté ; les cartes décochées sont pâles et portent « hors export ». La carte sélectionnée a un champ de nom (<kbd>F2</kbd>). Le nom est repris dans la bibliothèque.

Un clic droit sur une carte propose « Renommer… », « Exporter » (comme la case), « Contour », « Appliquer les réglages à tous les objets » et l'ajout à la bibliothèque.

### Calque de ligne {#erfassung_linienebene}

Avec « Élastique », le logement devient une enveloppe lisse et la vraie silhouette de l'outil se perd. Le calque de ligne la conserve : à côté du logement, chaque outil peut avoir un deuxième calque « Ligne ». Dans l'insert, il devient une ligne fine dans le fond coloré du logement ; en DXF et SVG, il se trouve sur le calque « Linie ». Le calque de ligne n'existe qu'en mode expert.

- « + Créer un calque de ligne » dans la carte de l'outil (ou dans le menu du clic droit) reprend l'état du logement comme point de départ : curseurs, traits de pinceau dans la zone de l'outil, finition et axe. Ensuite, les deux calques sont indépendants.
- La carte montre alors les lignes « Logement » et « Ligne » avec une info courte. Un clic choisit le calque. Les étapes « Détection » et « Contour » portent alors « pour : ligne », et curseurs, pinceau, finition et miroir n'agissent que sur la ligne. Si le logement est choisi, elles portent « pour : logement ». L'étiquette au-dessus de l'outil indique « calque Ligne ». Pinceau et gomme de la ligne n'agissent qu'autour de l'outil choisi ; ce qui déborde dans la zone d'un voisin disparaît.
- Dans l'image, le logement est orange et la ligne vert lime avec un liseré sombre. Le calque non choisi est pâle. Une ligne en miroir montre sa moitié miroir en pointillés.
- Pour la ligne, l'offset s'appelle « Retrait vers l'intérieur » : il rend la ligne plus petite, jamais plus grande. À la création, elle se trouve sur le bord de l'outil (retrait 0), même si le logement a un offset. Après la finition, la ligne est un contour manuel et contient déjà son retrait ; le curseur est alors verrouillé et affiche « manuel – sans effet ».
- « Supprimer le calque de ligne » se trouve dans le clic droit sur la ligne « Ligne » ou sur la carte. Il retire aussi les traits de pinceau de la ligne sur cet outil. Comme la création, c'est une étape de l'historique.

Si la ligne ne trouve rien, se divise en plusieurs parties ou ne peut pas être mise en miroir, un avertissement apparaît au-dessus de la liste des outils. Si l'ancre d'un calque de ligne ne touche plus aucun outil, par exemple après un changement de sensibilité, PasstScho demande avant d'ajouter l'outil le plus proche : cette ligne ne serait ni enregistrée ni mise à jour. Elle reprend effet dès que l'outil est de nouveau détecté. « Supprimer » derrière l'avertissement ou « Supprimer les calques de ligne orphelins » dans le clic droit sur la liste des outils la retire.

En mode simple, les lignes de calque et la création manquent. Une ligne existante reste active, la carte porte le badge « Ligne », et l'image la montre en pointillés. Curseurs et pinceau s'appliquent alors toujours au logement, et « Tout réinitialiser » laisse les calques de ligne en place.

## Ajouter à la bibliothèque {#erfassung_uebernehmen}

L'action principale de la barre de pied s'appelle « Ajouter N outils à la bibliothèque », avec le nombre d'outils. Elle prend l'outil sélectionné, sans sélection tous ceux qui sont cochés.

![Dialogue « Ajouter à la bibliothèque »](bild:uebernahme_dialog)

Dans le dialogue « Ajouter à la bibliothèque », chaque outil a une ligne avec « Nom », « Catégorie », « Hauteur », « Tags » et les champs du catalogue. « À tous » reporte une valeur sur tous les outils de la liste.

- Chaque outil a besoin d'un nom.
- La catégorie, le fabricant et les tags viennent de listes. Si vous saisissez une nouvelle valeur, PasstScho demande s'il doit la créer.
- « Hauteur » est l'épaisseur à l'endroit le plus épais, mesurée au pied à coulisse. Elle donne la profondeur du logement. Vide signifie : demandée au premier insert.

Si le nom existe déjà, PasstScho demande : « Remplacer » remplace contour, image, origine et une ligne (sans ligne dans la capture, celle enregistrée reste, sauf si vous avez supprimé le calque de ligne ou si l'outil vient d'une autre photo ; la barre d'état indique alors « Calque de ligne de l'ancienne entrée supprimé »), « Comme nouvel outil » crée une deuxième entrée. Au remplacement, les champs remplis l'emportent, les champs vides conservent les anciennes valeurs. Les inserts contenant cet outil reçoivent le nouveau contour.

« Nouvel insert depuis la capture » va un pas plus loin : d'abord le même dialogue, puis les outils sont dans la bibliothèque et en même temps les uns sous les autres dans un nouvel insert pas encore enregistré.

## Exporter {#erfassung_export}

Sous « En fichier », « Exporter… » ouvre le dialogue d'export pour les outils cochés. Au choix : DXF (présélectionné) et SVG. La destination est le dossier de la photo, avec son nom.

Le DXF a son origine au coin de la feuille situé en bas à gauche sur la photo, unité millimètre. Dans Fusion 360 : Insérer, Insérer un DXF, unité millimètre, puis extruder le contour.

## Annuler et réinitialiser {#erfassung_zuruecksetzen}

<kbd>Ctrl</kbd>+<kbd>Z</kbd> annule chaque action, y compris les mouvements de réglages, <kbd>Ctrl</kbd>+<kbd>Y</kbd> la rétablit. Un mouvement de curseur compte comme une étape.

« Tout réinitialiser » dans la barre d'actions remet tout à zéro en une étape, comme après l'ouverture : réglages et interrupteurs par défaut, sensibilité automatique, traits de pinceau, réglages propres, finition et segments de mesure supprimés, tous les outils de nouveau dans l'export. La référence, la cote et un segment de référence restent. <kbd>Ctrl</kbd>+<kbd>Z</kbd> rétablit tout.

## Reprendre et nouvelle capture {#erfassung_neu_erfassen}

Un double-clic sur un outil dans Bibliothèques › Outils charge sa photo d'origine dans la capture. Le contour enregistré devient alors un contour manuel en finition ; les poignées et le pinceau continuent de le modifier. Un [calque de ligne](#erfassung_linienebene) revient avec ses curseurs ; si la ligne détectée à nouveau s'écarte ou si la détection ne la trouve pas, celle enregistrée est traitée comme contour manuel de la ligne. L'action principale s'appelle maintenant « Remplace … » avec le nom de l'outil et enregistre dans la même entrée. Si la photo manque ou si la détection n'y retrouve pas l'outil, un message le signale et la bibliothèque reste inchangée.

Pour une nouvelle photo d'un outil existant, ajoutez-la simplement sous le même nom et choisissez « Remplacer ». Le nouveau contour est placé sur l'ancien par son centre de gravité, pour que les encoches, formes et zones restent en place dans les inserts. Aucune rotation n'est appliquée : si l'outil est orienté autrement sur la nouvelle photo, PasstScho indique l'angle et vous devriez vérifier les inserts.
