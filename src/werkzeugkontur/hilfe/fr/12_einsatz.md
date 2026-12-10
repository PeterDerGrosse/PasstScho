# Insert

Dans la zone « Insert » (<kbd>Ctrl</kbd>+<kbd>3</kbd>), vous disposez des outils de la bibliothèque dans un bac Gridfinity. Chaque outil reçoit un logement à sa forme. S'y ajoutent des encoches de préhension, des formes sans photo, des étiquettes et, si vous le souhaitez, un fond de logement coloré. Le résultat est une pièce à imprimer en STL, 3MF ou STEP.

Organisation de la page : la barre d'actions a à gauche « Nouveau », « Ouvrir… », « Enregistrer », « Importer… » et « Bac standard… », à droite l'interrupteur « Afficher l'aperçu 3D », « Imprimer… » et l'action principale « Exporter… ». À gauche se trouvent au choix les outils de la bibliothèque ou vos inserts enregistrés, au centre la vue de dessus avec la barre de dessin, à côté l'aperçu 3D. L'inspecteur à droite a deux onglets : « Insert » avec les réglages de tout le bac et « Sélection » avec les champs de l'élément sélectionné. Quand vous sélectionnez quelque chose, il passe à « Sélection » ; un clic dans le vide ramène en arrière.

![Insert vide](bild:einsatz_leer)

Si la souris reste une seconde sur une ligne de l'inspecteur ou un bouton de la barre de dessin, une carte d'aide apparaît avec un titre, une phrase et un petit graphique. <kbd>F1</kbd> mène de là à la section correspondante ci-dessous.

## Déroulement typique {#einsatz_ablauf}

1. « Nouveau » commence un insert vide.
2. Glisser les outils de la liste de gauche sur la vue de dessus ou double-cliquer dessus. Si la hauteur d'un outil manque, le programme la demande et l'enregistre dans la bibliothèque.
3. Avec « Taille automatique », PasstScho choisit la plus petite taille adaptée. « Disposer » place plusieurs outils de façon compacte.
4. Placer les encoches (<kbd>G</kbd>), au besoin des textes (<kbd>T</kbd>) ou des codes (<kbd>D</kbd>).
5. Sous « Logements », vérifier l'offset, le chanfrein et la paroi minimale.
6. « Enregistrer » (<kbd>Ctrl</kbd>+<kbd>S</kbd>), puis « Imprimer… » ou « Exporter… ».

![Insert avec la pince à dénuder](bild:einsatz_zange)

## Panneau de gauche : outils ou inserts {#einsatzbibliothek}

{{karte:einsatzbibliothek}}

Au-dessus de la liste de gauche, vous basculez entre « Outils » et « Inserts ». Le choix est conservé, même après un redémarrage.

« Outils » affiche la bibliothèque pour déposer dans le bac. « Inserts » affiche tous les inserts enregistrés avec une petite image, le nom, les dimensions et le nombre d'outils. Les bacs Gridfinity portent « GF » et leur taille en unités, les inserts plats « Plat » et leurs dimensions en mm. L'insert en cours d'édition a un fond bleu. Les noms longs sont abrégés, la carte d'aperçu montre le nom complet après une seconde.

Un double-clic sur un insert l'ouvre, de même que <kbd>Entrée</kbd> ou « Ouvrir » en bas. Si l'insert ouvert a des modifications non enregistrées, le programme demande d'abord. Recherche et filtre ne valent que pour cette liste ; le filtre propose les mêmes critères que l'onglet Bibliothèques › Inserts, plus le type.

## Outils dans la vue de dessus {#einsatz_werkzeuge}

La vue de dessus dessine le contour de l'outil en orange et la découpe avec offset en vert ; avec un offset de 0, le contour de l'outil est aussi vert. Sous chaque contour, la photo de l'outil apparaît en semi-transparence. <kbd>B</kbd> affiche ou masque les photos, le curseur « Photos » du groupe « Affichage » règle l'opacité. Une légende en bas à gauche indique les couleurs.

Vous déplacez un outil sélectionné à la souris ou avec les flèches : 1 mm par appui, avec <kbd>Maj</kbd> 0,1 mm. En haut, il a une poignée de rotation ronde : la faire glisser le tourne autour de son centre par degrés entiers et s'aimante sur les multiples de 5°, avec <kbd>Maj</kbd> sans aimantation. <kbd>Ctrl</kbd>+<kbd>D</kbd> duplique, <kbd>Suppr</kbd> retire.

Les logements qui passent sous la paroi minimale ou dépassent du bac deviennent rouges, dès le glissement et aussi dans l'aperçu 3D. Une étiquette sur l'outil et la barre d'état indiquent le problème. Ce n'est pas interdit ; avant l'export, le programme demande confirmation.

Si un outil change dans la bibliothèque, par exemple avec une nouvelle photo, l'insert demande à l'ouverture s'il doit reprendre la nouvelle version. Les outils dans une ancienne version portent « (ancienne version) » ; clic droit, « Reprendre la version de la bibliothèque » charge la nouvelle.

## Sélection multiple {#einsatz_mehrfachauswahl}

Vous sélectionnez plusieurs éléments avec un cadre de sélection : glissez avec le bouton gauche sur une surface vide. Comme dans Fusion 360, le sens compte. De gauche à droite, le cadre est continu et ne sélectionne que ce qui s'y trouve entièrement ; un outil compte avec son logement, offset compris. De droite à gauche, il est en pointillés, et il suffit qu'il touche un élément. Dans le bac à compartiments, un clic sélectionne toujours le compartiment ; seul un glissement ouvre le cadre. Avec <kbd>Maj</kbd>, pas de cadre : glisser depuis une cloison en trace toujours une nouvelle.

Sont sélectionnés les outils, les encoches libres, les formes, les textes, les codes et les ergots. Les cloisons, compartiments, lignes de coupe et zones n'en font pas partie. Ce qui est attaché à un outil, c'est-à-dire lignes, zones, codes et formes, encoches et textes attachés, suit l'outil.

Un cadre remplace la sélection actuelle, avec <kbd>Ctrl</kbd> il s'y ajoute. <kbd>Ctrl</kbd>+clic ajoute un seul élément ou le retire, même un code ou une forme sur un outil. <kbd>Ctrl</kbd>+<kbd>A</kbd> sélectionne tout.

Glisser un élément sélectionné déplace toute la sélection. Si vous glissez un outil avec <kbd>Ctrl</kbd>, il s'ajoute et suit. La sélection s'aimante avec son rectangle englobant commun, <kbd>Alt</kbd> la laisse libre. Les flèches déplacent de 1 mm, avec <kbd>Maj</kbd> de 0,1 mm. <kbd>Suppr</kbd> supprime tout ce qui est sélectionné, <kbd>Ctrl</kbd>+<kbd>D</kbd> place une copie 10 mm en bas à droite et la sélectionne. Chacune de ces actions est une étape d'annulation. Un clic sans glisser sur un élément sélectionné ne sélectionne plus que lui.

Si plusieurs éléments sont sélectionnés, et pas seulement des outils, l'onglet « Sélection · Plusieurs » affiche le nombre par type avec « Dupliquer » et « Retirer », et le menu contextuel ne propose que ces deux actions. Rotation, miroir et alignement ne sont pas disponibles pour une telle sélection, la barre d'état le signale. Les ergots ne sont copiés qu'avec leur logement ou leur forme. Si seuls des outils sont sélectionnés, tout reste comme d'habitude, avec rotation, miroir et « Aligner ».

## Groupes {#einsatz_gruppen}

Les éléments qui doivent toujours rester ensemble se réunissent en un groupe : sélectionnez-les, puis <kbd>Ctrl</kbd>+<kbd>G</kbd> ou « Grouper » dans le menu contextuel. Un groupe peut contenir des outils, des encoches libres, des formes, des textes, des codes et des ergots. Ce qui est attaché à un outil en fait partie via l'outil. Le groupe est enregistré avec l'insert.

Autour de chaque groupe se trouve un cadre violet en pointillés à 2 mm de distance. Un clic sur un membre sélectionne tout le groupe, le cadre devient alors continu et plus épais. Glisser et les flèches déplacent le groupe en entier, chaque fois en une étape. <kbd>Ctrl</kbd>+clic ajoute ou retire tout le groupe. Un cadre de sélection attrape tout le groupe dès qu'il attrape un membre.

Un double-clic sur un membre vous fait entrer dans le groupe : seul cet élément est alors sélectionné, avec ses poignées et son menu contextuel, et vous pouvez le déplacer seul. <kbd>Échap</kbd> ou un clic à côté sélectionne à nouveau tout le groupe, un autre clic à côté annule la sélection.

Les groupes sont plats. Si vous groupez une sélection qui contient déjà des groupes, un seul nouveau groupe est créé. Chaque élément appartient au plus à un groupe. S'il ne reste qu'un membre après une suppression, le groupe se dissout. Les ergots restent membres même s'ils ne sont pas visibles pour le moment, parce que le fond coloré n'est pas imprimé « en incrustation » ; ils suivent le groupe. <kbd>Ctrl</kbd>+<kbd>Maj</kbd>+<kbd>G</kbd> ou « Dissocier » le dissout à la main, les éléments restent sélectionnés.

<kbd>Suppr</kbd> supprime tous les membres, <kbd>Ctrl</kbd>+<kbd>D</kbd> crée une copie qui est à nouveau un groupe. « Disposer » déplace un groupe comme un bloc fixe et ne le tourne pas. Rotation, miroir et alignement ne sont pas disponibles pour les groupes. Une nouvelle « Grille… » est d'emblée un groupe. Les cadres ne sont visibles que dans la vue de dessus, pas dans l'aperçu 3D, l'export, le PDF ou la vignette.

## Section {#querschnitt}

{{karte:querschnitt}}

« Section » dans l'en-tête de l'aperçu 3D coupe l'insert à la verticale. Dans la barre au-dessus, vous choisissez « X » ou « Y » et déplacez le plan avec le curseur. En le faisant glisser, il s'aimante sur les centres des trous d'aimant et des logements ; avec <kbd>Alt</kbd> enfoncée, il se déplace librement, les touches fléchées avancent par pas de 0,1 mm. Le champ à côté indique la position en mm depuis le bord gauche ou avant, et vous pouvez aussi la saisir. Le côté tourné vers vous disparaît, la face coupée est remplie en bleu. Les cavités fermées, par exemple des aimants noyés, y restent visibles comme des trous.

Une petite fenêtre s'ouvre aussi, avec la section à l'échelle sur une grille millimétrique. Faites-la glisser par son en-tête pour la déplacer, changez sa taille par le coin en bas à droite ; la molette zoome, le bouton droit de la souris déplace la vue, un double-clic recadre la section. Sous la souris s'affiche l'épaisseur de la paroi, du fond, du fond sous un aimant noyé ou du plafond au-dessus. Si elle est inférieure à la paroi minimale (paroi), à 1 mm (fond) ou à 0,6 mm (sous et au-dessus de l'aimant), elle est en rouge. Au-dessus de chaque logement coupé, une ligne en tirets montre à quelle hauteur l'outil s'y trouve : le point le plus haut de son logement sur lequel il repose (par exemple un socle ; il enjambe encoches et rainures), plus la hauteur de la bibliothèque. À côté figure la distance au bord supérieur : « Dépasse » s'il dépasse, « Enfoncé » s'il est plus bas, sinon « affleurant » ; sans hauteur dans la bibliothèque, pas de ligne. « ✕ » ferme la fenêtre et désactive la section.

## Onglet « Insert » {#einsatz_reiter}

L'onglet « Insert » contient les groupes « Taille et hauteur », « Couleurs », « Base », « Logements », « Débord et dessous », « Compartiments », « Affichage », « Étiquetage » et « Outils de l'insert ». Chaque groupe peut se replier et affiche alors un résumé dans son en-tête.

## Type {#einsatz_bauart}

Tout en haut de l'onglet « Insert », vous choisissez le type : « Gridfinity » est le bac avec base, grille et dimensions en unités. « Plat » est un bloc à dessous lisse pour les tiroirs sans plaque de base, sans base, sans lèvre d'empilage et sans débord. Le type peut être changé à tout moment, chaque changement est une étape de l'historique. Après « Plat », les dimensions restent telles quelles. Le retour à Gridfinity arrondit aux unités entières et, en hauteur, à des pas de 7 mm. Un bac à compartiments reste Gridfinity. Le type des nouveaux inserts se règle dans les [Options](16_optionen.md) sous « Valeurs par défaut des nouveaux inserts ».

Avec « Plat », « Taille et hauteur » affiche l'encombrement en mm. Avec « auto », il découle du contenu plus la « Marge » (6 mm par défaut) et est arrondi au mm supérieur. « Définir par défaut… » reprend la marge pour les nouveaux inserts. Sans la coche, les dimensions sont une cote cible, les logements restent où ils sont. La hauteur est aussi en mm : tout en bas se trouve « auto », c'est alors le fond plus le logement le plus profond, arrondi au mm supérieur. En dessous, une ligne indique si l'insert tient sur le plateau de l'imprimante par défaut, droit ou tourné de 90°. S'il est plus grand, un avertissement apparaît ; l'export reste possible, mais il faut alors le découper dans le slicer.

Aimants et vis existent aussi avec « Plat ». Le groupe s'appelle alors « Aimants », les trous se trouvent seulement dans les quatre coins, à 8 mm du bord, même sur les côtés longs. Si l'insert est si étroit que deux trous côte à côte n'auraient pas la place, un seul trou se trouve au milieu dans cette direction.

## Taille et hauteur {#einsatz_groesse}

« Taille » est largeur × profondeur en unités, de 1 à 20 chacune. Avec « auto » (par défaut), le programme choisit après chaque modification des outils la plus petite taille et centre les outils. Quand vous les déplacez, ils restent où vous les avez glissés, tant qu'ils tiennent dans le bac. Une cote saisie à la main désactive l'automatisme.

« Hauteur » compte en unités de 7 mm. « auto » prend la plus petite hauteur dans laquelle le logement le plus profond tient avec le fond. Avec une hauteur fixe, la vérification signale les logements trop profonds.

L'en-tête de l'aperçu 3D indique la taille, les dimensions extérieures et la hauteur d'impression.

### Disposer {#anordnen}

{{karte:anordnen}}

Avec « auto » pour la taille, « Disposer » cherche la plus petite taille, sinon il dispose dans la taille réglée. La paroi minimale est respectée entre tous les logements. Les encoches, formes et textes liés à un outil le suivent.

Si le programme ne trouve rien de mieux, la barre d'état indique « Aucune meilleure disposition trouvée. L'insert reste inchangé. » Si les outils ne tiennent pas dans une taille fixe, elle conseille d'activer « Taille automatique » ou d'augmenter la taille.

### Lèvre d'empilage {#lippe}

{{karte:lippe}}

La lèvre mesure 4,4 mm de haut et, avec un débord, va jusqu'à son bord extérieur. Sans lèvre, le dessus du bac est plat. Cela économise un peu de hauteur et de matière, et un texte en relief sur la surface compte alors dans la hauteur totale. Dans un tiroir peu haut, cela peut faire la différence.

Les incrustations sont réduites à l'ouverture libre de la lèvre pour pouvoir être posées par le haut, voir [Fond coloré](#zweifarbig).

## Couleurs {#farben}

{{karte:farben}}

L'impression utilise deux filaments : le filament 1 est le corps principal, le filament 2 reçoit tout ce qui doit être coloré. Le groupe « Couleurs » le montre en un seul endroit. Les réglages sont les mêmes que dans les groupes « Logements » et « Étiquetage » et dans les [Options](16_optionen.md#optionen_einsatz) ; ce que vous modifiez ici change aussi là-bas, et inversement.

- « Imprimante » indique l'imprimante par défaut et si elle imprime en deux couleurs. Elle se choisit dans les options, le lien en dessous y mène. Avec une imprimante monochrome, « intégré » est verrouillé, « en incrustation » fonctionne toujours.
- « Fond coloré », « Couche de couleur » et « Jeu » comme sous [Fond coloré](#zweifarbig) et [Jeu](#spiel). « Ergots automatiques » ne se trouve que dans « Logements ».
- « Texte » avec « 2e couleur » (seulement en relief) et « Étiquette séparée » comme sous [Étiquetage](#einsatz_beschriftung).
- « Formes » compte les formes en creux avec fond coloré. « toutes » et « aucune » activent ou désactivent la case « Fond coloré » de toutes les formes en creux en une seule étape, aussi dans un bac à compartiments et dans les grilles. Les socles n'ont pas de couche de couleur et ne sont pas comptés.

Le résumé dans l'en-tête indique par exemple « Fond : en incrustation · Texte : en relief, couleur 2 · 3 formes colorées » ; avec une imprimante monochrome, « monochrome » vient devant.

## Base {#einsatz_fuss}

La base est le profil sous le bac qui s'emboîte dans la plaque de base. Les nouveaux inserts n'ont pas de trous d'aimant ; les anciens fichiers sans indication se lisent toujours avec aimants.

### Trous d'aimant {#magnete}

{{karte:magnete}}

Par défaut Ø 6,5 mm et 2,4 mm de profondeur, adaptés aux aimants disques 6 × 2 mm. Sont admis Ø 1 à 20 mm et 0,2 à 10 mm de profondeur. La plaque de base doit alors être en variante « avec trous d'aimant », voir [Plaque de base](14_grundplatte.md#grundplatte_variante).

> **En pratique :** une goutte de colle suffit le plus souvent à tenir les aimants.

Les trous d'aimant et de vis ne s'accordent pas avec les ergots au même endroit. Ce qui est alors supprimé est décrit sous [Ergot](#zapfen).

### Aimants noyés {#magnete_eingedrueckt}

{{karte:magnete_eingedrueckt}}

Sous « Montage », vous choisissez comment les aimants entrent dans le bac : « ouvert par dessous » comme avant, collés dans des trous ouverts, ou « noyé ». Chaque aimant est alors dans une cavité fermée dans le fond. En dessous reste le « Fond dessous » (0,6 mm par défaut), au-dessus un plafond d'au moins 0,6 mm. Cavité et plafond suivent la grille des couches de 0,2 mm.

L'imprimante doit s'arrêter avant d'imprimer le plafond. La ligne sous « Fond dessous » indique la hauteur de la pause, la boîte de dialogue d'export aussi. PrusaSlicer reçoit la pause dans le 3MF ; elle s'applique si vous ouvrez le fichier comme projet. Dans Bambu Studio, vous placez la pause à la main dans le curseur des couches de l'aperçu, sur la couche à la hauteur indiquée. La hauteur vaut pour des couches de 0,2 mm.

**Polarité :** insérez tous les aimants avec la même face vers le haut. Un aimant posé à l'envers repousse son voisin, et on ne s'en aperçoit qu'une fois le plafond fermé. Le plus simple est de prendre les aimants en pile et de faire glisser à chaque fois celui du dessous.

Avec des aimants noyés, le fond est fermé dessous. Les trous de vis ne sont alors pas possibles, l'interrupteur « Vis » est bloqué, mais ses valeurs sont conservées et s'appliquent de nouveau avec « ouvert par dessous ».

### Trous de vis {#schrauben}

{{karte:schrauben}}

Par défaut Ø 3 mm et 6 mm de profondeur. Sont admis Ø 1 à 10 mm et 0,5 à 20 mm de profondeur. Pour visser le bac, la plaque de base doit être en variante « avec fraisures pour vis ».

### Motif de trous {#lochmuster}

{{karte:lochmuster}}

« quatre par unité » est la façon habituelle de Gridfinity. « coins du bac seulement » économise des aimants sur les grands bacs : un bac 4 × 3 en demande alors quatre au lieu de 48. Le choix reste grisé tant que ni les trous d'aimant ni les trous de vis ne sont activés.

## Logements {#einsatz_taschen}

Le groupe « Logements » vaut pour tous les logements de l'insert. « Profondeur des logements » vaut par défaut « Hauteur de l'outil », c'est-à-dire la hauteur de l'outil dans la bibliothèque ; l'outil affleure alors le bord supérieur. Sous le champ s'affiche la hauteur d'outil utilisée par l'insert (la version de l'outil dans l'insert), avec plusieurs outils de hauteurs différentes la plus petite et la plus grande. Dans l'onglet « Sélection », la hauteur de l'outil sélectionné figure sous sa profondeur ; vous voyez ainsi, même après une modification, ce dont il a vraiment besoin. Si la bibliothèque a entre-temps une autre hauteur, elle suit, par exemple « Hauteur de l'outil 10,0 mm · Bibliothèque 14,0 mm » ; si l'outil y a été supprimé, on lit « absent de la bibliothèque ». La profondeur et l'offset peuvent être modifiés par outil dans l'onglet « Sélection » ; les valeurs propres apparaissent en gras et en bleu dans la liste « Outils de l'insert », « Par défaut » les réinitialise.

### Fond {#boden}

{{karte:boden}}

Par défaut 2 mm, admis 0,4 à 20 mm. Un fond plus épais rend le bac plus rigide et plus lourd.

### Offset {#offset}

{{karte:offset}}

Par défaut 0,5 mm par côté, admis 0 à 5 mm.

![Offset tout autour entre l'outil et la paroi du logement, vue de dessus](bild:offset)

> **En pratique :** pour des outils lisses en métal, 0,5 à 1 mm suffisent le plus souvent. Des poignées souples ou une photo imprécise demandent plus. En cas de doute, essayez une petite impression de test ou le [PDF 1:1](15_export_drucken.md#export_pdf) à poser dessus.

Pour un outil donné, vous modifiez l'offset dans l'onglet « Sélection » sous « Logement de cet outil ».

### Chanfrein {#fase}

{{karte:fase}}

Par défaut 0,5 mm, admis 0 à 3 mm, à 45°. 0 signifie pas de chanfrein. Chaque ouverture peut recevoir sa propre valeur : cliquez sur l'arête dans la vue de dessus ou l'aperçu 3D, <kbd>Ctrl</kbd> en sélectionne plusieurs. L'onglet « Sélection » affiche alors « Chanfrein de l'ouverture », « Par défaut » annule la valeur propre. Le menu contextuel d'une arête contient « Chanfrein… » et « Chanfrein par défaut ».

Si la paroi est moins haute que le chanfrein, le programme limite le chanfrein et le signale dans la vérification.

### Paroi minimale {#steg}

{{karte:steg}}

Par défaut 2 mm, admis 0 à 10 mm.

> **En pratique :** en dessous d'environ 1,2 mm, les parois deviennent minces à l'impression et cassent facilement. Cela dépend de la buse et du matériau.

La paroi minimale s'applique aussi lors de la disposition et de l'aimantation : deux logements s'aimantent à la distance de la paroi, pas au contact.

### Fond coloré {#zweifarbig}

{{karte:zweifarbig}}

Le choix a trois niveaux :

- « non » : pas de fond coloré.
- « intégré » : la deuxième buse imprime la couche de couleur dans le bac. Cela ne fonctionne qu'avec une imprimante par défaut bicolore ; avec une imprimante monocolore, ce niveau est verrouillé et la raison figure sur l'entrée.
- « en incrustation » : la couche de couleur devient une pièce à part. Le bac reçoit à cet endroit un évidement de l'épaisseur de la couche ; vous imprimez l'incrustation séparément et la posez dedans. Cela fonctionne avec n'importe quelle imprimante.

« Couche de couleur » est l'épaisseur, 0,2 à 3 mm, 0,6 mm par défaut. La couche se trouve dans les fonds des logements d'outils, zones comprises. Les encoches restent dans la couleur de base. Une forme ne reçoit la couche de couleur que si la case « Fond coloré » est cochée dans ses propriétés, par exemple le cercle d'une douille.

Le réglage vaut pour tous les inserts ; le même se trouve dans les [Options](16_optionen.md#optionen_einsatz) et dans le dialogue « Bac standard ».

À propos des incrustations :

- Les surfaces qui se touchent forment une seule pièce. Si des surfaces colorées sont à des hauteurs de fond différentes, par exemple à cause de zones ou de formes plus profondes, chaque hauteur reçoit sa propre incrustation plate.
- L'incrustation s'imprime retournée, la face visible sur le plateau.
- Les petits restes où un cercle de 2 mm ne tient pas restent dans la couleur de base.
- Les textes et codes dans le fond coloré passent dans l'incrustation. Avec « rempli bicolore », l'incrustation devient bicolore : le texte y affleure dans la couleur de base, ce qui demande une imprimante à deux couleurs. Avec « en creux », le texte est creusé dans l'incrustation depuis la face visible, au plus couche de couleur − 0,2 mm. Si la couche de couleur fait moins de 0,4 mm, le texte est évidé. Un texte en relief est évidé comme avant.
- En STL ou STEP, une incrustation bicolore est monocolore, avec le texte en creux.
- L'export et l'impression écrivent les incrustations dans un deuxième fichier, voir [Incrustations et étiquettes](15_export_drucken.md#export_einlagen).

### Ligne d'outil {#werkzeuglinie}

Si un outil de la bibliothèque a un calque de ligne, par exemple le vrai contour sous un logement en élastique, l'insert imprime ce contour comme une ligne dans le fond coloré intégré du logement. Les trois réglages se trouvent dans le groupe « Logements » sous « Jeu » et ne sont visibles qu'en mode expert :

- « Ligne d'outil » active ou désactive la ligne pour tous les outils avec calque de ligne, par défaut oui. À droite, on lit combien d'outils de l'insert ont un calque de ligne.
- « Largeur » est la largeur de la ligne, par défaut 1,0 mm.
- « Distance » est le retrait vers l'intérieur depuis le contour de la ligne, par défaut 1,0 mm, au moins 0,1 mm. Un retrait que le calque de ligne a déjà dans la capture s'y ajoute : mesurée depuis le bord de l'outil, la ligne se trouve à l'intérieur du retrait du calque de ligne plus la distance.

Impression :

- « intégré » : la ligne est évidée dans la couche de couleur et remplie à fleur dans la couleur de base, comme un texte dans le fond coloré.
- « en incrustation » et « non » : pas de ligne. L'incrustation reste d'une pièce, les réglages sont grisés, les valeurs restent.

Entre les deux côtés de la ligne, il reste toujours au moins une largeur de ligne de couleur. Là où l'outil est trop étroit pour cela (moins de deux fois la distance plus trois fois la largeur, 5 mm avec les valeurs par défaut), la ligne manque. À une pointe, les deux côtés se rejoignent en un petit arc. Les morceaux restants de moins de 3 mm disparaissent ; un morceau qui traverse une limite de zone compte comme un tout. Si le logement a des zones ou des formes à fond coloré à une autre hauteur, la ligne s'y trouve aussi, chaque fois sur leur fond. Ce qui dépasse du fond coloré est coupé, et un texte ou un code dans le fond interrompt la ligne.

Dans la vue de dessus, un trait fin vert lime marque son milieu ; dans l'aperçu 3D, elle est dans la couleur de base, telle qu'elle sera imprimée. Pour chaque outil, interrupteur, largeur et distance se modifient sous « Logement de cet outil » dans l'onglet « Sélection » ; les valeurs propres sont en gras, « Par défaut » les annule. Si la largeur est inférieure au module minimal de l'imprimante, un avertissement jaune apparaît. Elle est imprimée quand même. Le dessin (DXF, SVG, PDF) a pour cela le calque « Linie » avec les bords de la ligne. Sans fond coloré intégré, il montre le contour de la ligne de l'outil à titre d'information.

### Jeu {#spiel}

{{karte:spiel}}

Le jeu s'entend par côté : 0 à 0,5 mm, 0,1 mm par défaut. Le trou d'un ergot fait Ø 2 mm plus deux fois le jeu. Le champ n'est actif qu'avec « en incrustation » ou « Étiquette séparée », sinon il est grisé.

> **En pratique :** si l'incrustation coince après la première impression, essayez 0,15 ou 0,2 mm. Si elle tombe, moins de jeu ou un ergot aide.

## Débord et dessous {#einsatz_ueberstand}

### Débord {#ueberstand}

{{karte:ueberstand}}

Le débord va de 0 à 41 mm par côté, donc moins d'une unité ; au-delà, ce serait un bac plus grand. Il est prévu pour les tiroirs dont le bord ne tombe pas juste en unités entières : l'insert remplit alors le reste à côté de la grille.

Sous chaque débord, vous choisissez le « Dessous » :

- « Base » (par défaut) prolonge le motif de la base dans la grille et le coupe droit 0,25 mm avant le bord. L'insert repose ainsi dans une cellule partielle de la plaque de base.
- « plat » s'arrête à la hauteur de la plaque de base, par exemple au-dessus d'une zone libre. À l'impression, cela demande des supports.

Au-dessus de la base, le débord est plein, les logements y ont toute leur profondeur. Dans le planificateur, « Proposer un débord… » propose la valeur adaptée, voir [Tiroir](13_schublade.md#schublade_ueberstand). Les fichiers exportés portent « _Ueberstand » dans leur nom.

## Compartiments et bac standard {#einsatz_faecher}

« Bac standard… » dans la barre d'actions crée un nouveau bac. Le dialogue demande le type, la taille (1 à 20 unités), la hauteur, les compartiments, la lèvre d'empilage, les trous, le débord et « Fond coloré ».

- Type « Compartiments » : un bac creux avec cloisons, par exemple pour des vis ou des petites pièces. Il n'accueille ni outils ni encoches, mais bien des formes, des textes, des codes et des ergots, voir [Formes, textes et codes dans un compartiment](#form_hoehe).
- Type « plein » : un insert massif de taille et de hauteur fixes. Vous y placez des outils de la bibliothèque, des formes et des grilles, par exemple des trous pour embouts.

Pour un bac à compartiments, la vue de dessus montre les cloisons et dans chaque compartiment sa cote intérieure. Un clic sélectionne une cloison avec les segments alignés, <kbd>Ctrl</kbd>+clic seulement le segment cliqué. Glisser déplace la cloison ; elle s'aimante sur une division égale et sur l'alignement d'autres cloisons, avec <kbd>Alt</kbd> librement par mm entiers. Un double-clic ou « Position de la cloison… » demande la largeur intérieure. <kbd>Suppr</kbd> retire la cloison sélectionnée. « Cloison verticale » et « Cloison horizontale » dans le groupe « Compartiments » placent une nouvelle cloison d'un clic dans le compartiment.

### Compartiments égaux {#faecher}

{{karte:faecher}}

« Diviser… » dans le groupe « Compartiments » demande x × y, de 1 à 10 chacun. Si vous avez modifié des cloisons à la main, le programme demande d'abord. Aucun compartiment ne devient plus étroit que 5 mm. Pour un insert sans compartiments, le groupe ne contient qu'un renvoi vers « Bac standard… ».

### Épaisseur des cloisons {#trennwand}

{{karte:trennwand}}

La ligne « Cloisons » du dialogue « Bac standard… », de « Diviser… » et du groupe « Compartiments » règle l'épaisseur de toutes les cloisons, de 0,8 à 3,0 mm, 1,2 mm par défaut. Les cloisons restent sur leur axe, les compartiments deviennent plus étroits d'autant ; le programme redivise en parts égales les compartiments égaux avec la nouvelle épaisseur. « Définir par défaut… » sur un bac à compartiments fait de l'épaisseur et du rayon les valeurs par défaut des nouveaux bacs standard.

### Rayon des cloisons {#wandradius}

{{karte:wandradius}}

Le rayon à côté arrondit les arêtes verticales partout où deux cloisons se rejoignent ou une cloison touche la paroi extérieure, de 0 à 10 mm. Vers le fond, l'arête reste vive, les coins de l'intérieur gardent leur arrondi. Un compartiment étroit accepte au plus la moitié de sa largeur libre ; le programme y construit le rayon plus petit et le signale en jaune.

### Formes, textes et codes dans un compartiment {#form_hoehe}

{{karte:form_hoehe}}

Dans un bac à compartiments, vous placez cercle, rectangle, oblong, hexagone, « Grille… », texte, code et ergot comme dans un bac plein, aussi par un clic droit dans le compartiment. « Grille… » place la grille au centre du compartiment sélectionné. L'encoche, la ligne de coupe et les outils de la bibliothèque restent verrouillés.

La « Hauteur » d'une forme se mesure depuis le fond du compartiment : négative en creux, positive en relief comme socle. Un creux ne va que dans le fond du compartiment, il reste 0,8 mm dessous, avec « Fond coloré » sous la couche de couleur. Au-dessus d'un trou d'aimant ou de vis, les 0,8 mm comptent depuis le haut du trou ; s'il ne reste pas de place, la forme n'est pas construite. Un socle monte au plus jusqu'au bord supérieur des cloisons. Ce qui demande davantage est limité, et une indication jaune donne le fond nécessaire. Les textes et codes se trouvent sur le fond du compartiment, dans l'exécution de l'insert, avec la même limite ; dans un fond coloré, ils vont dans l'incrustation. Un code porte le nom de l'insert.

Chaque élément se trouve entièrement dans un compartiment. Un socle peut toucher une cloison et se fond avec elle, au plus jusqu'au milieu de la cloison. Il ne doit pas non plus se trouver sur la rampe d'un scoop. Sinon l'élément est affiché en tirets rouges et n'est pas construit, dès le glissement ; la raison s'affiche dans la barre d'état et dans la sélection. Si vous déplacez des cloisons ou redivisez, les éléments restent en place. Lors du déplacement, ils s'aimantent aussi au centre et au bord du compartiment.

### Scoop {#scoop}

{{karte:scoop}}

Un scoop est une rampe arrondie entre le fond du compartiment et une paroi du compartiment. Vous poussez les petites pièces comme des vis hors du compartiment du bout du doigt, au lieu de les gratter dans le coin. Clic droit dans le compartiment, puis « Scoop » : paroi avant, arrière, gauche ou droite ; « Pas de scoop » le désactive, « Rayon … » demande le rayon. La même chose se fait sur la page « Compartiment » de l'onglet « Sélection ».

Le rayon est de 10 mm si vous ne changez rien, au moins 3 mm. Il ne dépasse ni la hauteur du compartiment ni la moitié de sa largeur perpendiculaire à la paroi : le programme construit alors le rayon plus petit et en donne la raison en jaune. S'il reste moins de 3 mm, le scoop est supprimé.

Si vous divisez à la main un compartiment avec scoop, la moitié côté paroi du scoop le garde ; si la nouvelle cloison est perpendiculaire à la paroi du scoop, les deux moitiés le gardent. « Diviser… » supprime tous les scoops et demande d'abord. Rien ne doit se trouver sur la rampe : un ergot y est supprimé, les formes, textes et codes sont affichés en tirets rouges et ne sont pas construits. Avec un fond coloré, il n'y a pas de couche de couleur sous la rampe, l'incrustation s'arrête à son pied.

Un rectangle en creux peut aussi recevoir un scoop, dans un bac plein libre ou sur un logement, et dans un bac à compartiments : sur la page « Forme » de l'onglet « Sélection », ligne « Scoop », ou par clic droit sur le rectangle. La paroi est un côté du rectangle, « avant » étant le côté qui se trouve devant sans rotation ; si vous tournez le rectangle, la rampe tourne avec lui. Le rayon ne dépasse ni la profondeur de la forme (sur un logement : la marche sous le fond du logement) ni la moitié de sa largeur perpendiculaire à la paroi. Le chanfrein de l'ouverture fait aussi le tour du côté du scoop ; en contrepartie, la rampe s'arrête juste sous le chanfrein, et s'il lui manque plus de 1 mm, une indication jaune le signale. Le fond coloré de la forme s'arrête avant la rampe. Si vous rendez le rectangle surélevé, le scoop reste enregistré mais n'est pas construit ; « aucun » le désactive. Cercle, oblong et hexagone n'en ont pas.

## Étiquetage {#einsatz_beschriftung}

Le groupe « Étiquetage » définit le rendu de tous les textes et codes de l'insert :

- « en creux » : profondeur 0,2 à 3 mm.
- « rempli bicolore (affleurant) » : le texte est rempli de la deuxième couleur et affleure. Dans le 3MF, c'est une pièce à part « Couleur ».
- « en relief » : hauteur 0,2 à 2 mm, au choix « 2e couleur ».

Un nouvel insert commence avec « rempli bicolore (affleurant) » et 0,2 mm, avec une imprimante par défaut monocolore avec « en creux » et 0,6 mm. Si la place au-dessus de la base ne suffit pas pour toute la profondeur, un message jaune indique à combien elle est limitée.

Vous placez les textes et codes eux-mêmes avec la barre de dessin, voir [Texte](#text) et [Code](#code).

### Étiquette séparée {#label_separat}

{{karte:label_separat}}

Le bac reçoit pour chaque texte ou code un logement plat de 1,2 mm de profondeur, aux coins arrondis, avec 1 mm de marge autour du texte. L'étiquette est une plaquette, plus petite que le logement de la valeur du jeu, affleurant avec le dessus du bac. Le texte y est en relief de la profondeur réglée.

Sur une imprimante monocolore, l'étiquette reçoit un changement de couleur là où commence le texte. Sur une imprimante bicolore, la plaque et le texte sont sur les deux filaments. Étiquettes et incrustations vont dans le même deuxième fichier, voir [Incrustations et étiquettes](15_export_drucken.md#export_einlagen).

« Étiquette séparée » est indépendante du fond coloré. Elle est utile par exemple si vous voulez le texte dans une autre couleur mais n'avez qu'une imprimante monocolore.

### Définir par défaut {#einsatz_standard}

{{karte:einsatz_standard}}

Le bouton « Définir par défaut… » se trouve sous le groupe « Étiquetage », ainsi que dans le menu contextuel de la vue de dessus vide. Il ouvre un dialogue avec une case par réglage : lèvre d'empilage, trous, fond, profondeur des logements, offset, chanfrein, paroi minimale, texte et « Étiquette séparée ». Chaque ligne montre la valeur et, en dessous, « avant : … » si la valeur par défaut était différente. « Tous » et « Aucun » basculent toutes les cases, « Appliquer » ne retient comme valeur par défaut que ce qui est coché.

Les nouveaux inserts, « Nouvel insert depuis la capture » et les bacs standard commencent avec ces valeurs. Les inserts enregistrés ne changent pas. Pour un bac à compartiments, seuls la lèvre, les trous, le fond et les cloisons sont disponibles ; sans compartiments, les cloisons sont verrouillées. « Rétablir les défauts… » dans les [Options](16_optionen.md#optionen_einsatz) restaure les valeurs par défaut d'origine.

## Onglet « Sélection » {#einsatz_auswahl}

L'onglet « Sélection » affiche les champs de l'élément sélectionné : outil, encoche, forme, zone, ligne de coupe, texte, code, ergot, cloison ou arête d'une ouverture. Pour un outil, ce sont la position, la rotation, « Miroir », « Logement de cet outil » avec profondeur, offset et, pour un outil avec calque de ligne, la [ligne d'outil](#werkzeuglinie), « Enregistrer comme défaut de l'outil », « Dupliquer » et « Retirer ».

« Enregistrer comme défaut de l'outil » écrit les formes, lignes de coupe, zones et textes de cet outil dans la bibliothèque. Au prochain placement, ils sont copiés avec lui. Des valeurs par défaut existantes sont remplacées après confirmation.

### Position {#lage}

{{karte:lage}}

« Position x » et « Position y » sont précises à 0,1 mm, x vers la droite, y vers le haut. Les flèches déplacent de 1 mm, avec <kbd>Maj</kbd> de 0,1 mm. Si plusieurs outils sont sélectionnés, le menu contextuel a un sous-menu « Aligner », voir [Grille et alignement](#einsatz_rastung).

### Rotation {#drehung}

{{karte:drehung}}

Le champ « Rotation » contient l'angle en degrés, dans le sens antihoraire. Les boutons « ↺ 90° » et « ↻ 90° » tournent de 90°. Avec la poignée de rotation dans la vue de dessus, l'outil tourne par degrés entiers et s'aimante sur les multiples de 5°, avec <kbd>Maj</kbd> sans aimantation. Les formes, textes, lignes et zones liés à l'outil tournent avec lui.

### Miroir {#spiegeln}

{{karte:spiegeln}}

La photo montre l'outil vu de dessus. S'il est rangé dans le tiroir l'autre face vers le haut, par exemple une pince à poignée coudée, le logement doit être en miroir. « Disposer » n'applique jamais de miroir de lui-même.

## Barre de dessin {#einsatz_zeichenleiste}

La barre de dessin est verticale, en haut à gauche de la vue de dessus : « Sélection », « Encoche », cercle, rectangle, oblong, hexagone, « Grille… », « Coupe », « Texte », « Code » et, seulement avec « en incrustation », « Ergot ». Un deuxième clic sur le même bouton ou <kbd>Échap</kbd> termine l'outil. Tant qu'un outil est actif, ses étapes s'affichent dans la barre d'état.

Si un outil de dessin est actif et qu'une poignée se trouve sous la souris, la poignée a la priorité : glisser tourne ou déplace au lieu de créer un nouvel élément.

### Encoche de préhension (G) {#griffmulde}

{{karte:griffmulde}}

En glissant, vous créez une encoche allongée de A vers B, un clic en place une ronde. L'onglet « Sélection » contient « Largeur », « Longueur » (0 signifie ronde), « Angle », « Profondeur » et « Arrondi ». La profondeur vaut par défaut « = logement » ; librement, elle descend jusqu'un peu au-dessus du fond. « Réinit. » reprend la profondeur du logement. Une encoche allongée a une poignée de rotation qui la tourne autour de son centre.

Une encoche liée à un outil le suit. S'il reste à côté de l'encoche une paroi plus étroite que le double de l'arrondi, le programme la rabote droit dans le corps, comme le montre la vue de dessus. Les encoches restent dans la couleur de base dans le fond coloré.

### Cercle (K) {#kreis}

{{karte:kreis}}

Un clic place Ø 10 mm. Pour de nombreux trous identiques, par exemple des embouts, « Grille… » est plus pratique : en une étape, il crée colonnes × rangées de formes identiques, avec jeu et paroi entre elles. Préréglage : dix hexagones de 6,35 mm pour embouts 1/4". La nouvelle grille est un [groupe](#einsatz_gruppen) que vous pouvez dissocier au besoin.

Pour toutes les formes : si le centre se trouve au-dessus d'un outil, la forme est liée à lui et le suit. Sa « Hauteur relative » compte alors à partir du fond du logement, négative plus profond, positive comme socle. Sans outil dessous, la forme est libre, compte à partir du bord supérieur, reçoit le chanfrein en haut et ne va que vers le bas. Dans un bac à compartiments, elle se mesure depuis le fond du compartiment et peut aussi être en relief, voir [Formes, textes et codes dans un compartiment](#form_hoehe). La vue de dessus colore les formes selon leur profondeur. Si une forme va trop profond ou un socle dépasse le bord supérieur, elle est limitée et affichée en tirets jaunes.

La poignée au centre déplace, celle au coin change la taille, le bouton au-dessus tourne par degrés entiers et s'aimante sur les multiples de 5° (<kbd>Maj</kbd> sans aimantation).

### Rectangle (E) {#rechteck}

{{karte:rechteck}}

Il se trace d'un coin à l'autre, un clic place 20 × 10 mm. L'onglet « Sélection » contient les cotes à 0,1 mm, « Coins » (rayon des coins, au plus la moitié du côté le plus court), « Côtés égaux », la rotation et la hauteur. Un rectangle lié à un outil convient par exemple au carré d'une clé à cliquet, placé plus bas que le reste.

### Oblong (O) {#langloch}

{{karte:langloch}}

Il se trace d'un coin à l'autre, un clic place 20 × 8 mm. Les extrémités sont toujours en demi-cercle. Il se tourne comme le rectangle.

### Hexagone (H) {#sechskant}

{{karte:sechskant}}

Il se trace du centre vers un pan, un clic place un surplat de 6,35 mm pour embouts 1/4". La cote est le surplat (S/P), les pans sont à gauche et à droite. Pour un porte-embouts, ajoutez un peu de jeu dans le dialogue de grille, 0,2 mm par défaut, soit 6,55 mm.

### Ligne de coupe (L) {#schnitt}

{{karte:schnitt}}

Les clics placent des points, un double-clic, <kbd>Entrée</kbd> ou un clic droit termine la ligne, <kbd>Échap</kbd> annule. Glisser avec le bouton droit continue de déplacer la vue.

Les points s'aimantent sur les coins du contour de découpe vert et sur le début, le milieu et la fin des arcs. Les segments qui s'écartent d'au plus 2° de l'horizontale ou de la verticale s'alignent ; une étiquette indique par exemple « horizontale · 45 mm ». <kbd>Alt</kbd> désactive l'aimantation et l'alignement. Une extrémité dans le logement est prolongée en ligne droite dans le calcul jusqu'à la première arête. Si la ligne n'atteint pas le logement, elle reste en tirets rouges et sans effet.

Ensuite, un clic sur une partie du logement la sélectionne comme zone. L'onglet « Sélection » affiche alors « Hauteur relative » : positive pour un appui plus haut, par exemple pour une poignée, négative pour plus profond. Les formes priment sur les zones. Les lignes et zones suivent l'outil. <kbd>Échap</kbd> revient de la zone à l'outil, <kbd>Suppr</kbd> retire la ligne ou la zone.

### Texte (T) {#text}

{{karte:text}}

Un nouveau texte porte le nom de l'outil le plus proche ; le champ de texte a aussitôt le focus avec le contenu sélectionné. Deux lignes au plus ; <kbd>Ctrl</kbd>+<kbd>Entrée</kbd> valide. « Hauteur des majuscules » va de 4 à 20 mm. Avec la poignée de rotation, le texte tourne par pas de 15°, avec <kbd>Alt</kbd> ou <kbd>Maj</kbd> librement.

« Police » choisit pour chaque texte une police TrueType ou OpenType installée, par défaut Atkinson Hyperlegible Bold. La liste se crée à la première ouverture et demande pour cela quelques secondes. Si une police manque sur l'ordinateur, elle apparaît comme « Nom (absent) » et le texte est composé en Atkinson.

Le rendu du texte à l'impression est décrit sous [Étiquetage](#einsatz_beschriftung). Si un texte se trouve sur une arête entre deux niveaux, des caractères disparaissent ; la vérification indique combien.

### Code (D) {#code}

{{karte:code}}

Le code contient le fabricant et la référence issus du catalogue de l'outil, une ligne par champ. Sans données catalogue, il reste vide, la vérification nomme le champ manquant. La caméra d'un téléphone lit le code imprimé.

Le côté est sur « auto » : le plus petit que permettent le contenu et le module minimal de l'imprimante, de 5 à 60 mm. Une modification à la main désactive cet automatisme. Si le code est trop petit pour le module minimal, il devient rouge et la vérification indique la taille nécessaire. Vous réglez le module minimal par imprimante dans les [Options](16_optionen.md#optionen_drucker), 1,0 mm par défaut.

### Ergot (Z) {#zapfen}

{{karte:zapfen}}

L'outil « Ergot » n'existe qu'avec « Fond coloré : en incrustation ». Un ergot fait Ø 2 mm et 1 mm de haut ; dans le bac, un trou se forme dessous, Ø 2 mm plus deux fois le jeu, 1,2 mm de profondeur. Dans un bac à compartiments, il figure aussi dans le menu du clic droit d'un compartiment. Un clic ne place un ergot que s'il y est permis ; sinon, il ne place rien et la barre d'état indique la raison. Le mode reste actif jusqu'à <kbd>Échap</kbd>.

« Ergots automatiques » dans le groupe « Logements » place deux ergots par incrustation, aussi éloignés que possible, et remplace ceux qui existent. Sur de très petites incrustations, il en place un au centre ou aucun.

Un ergot est permis si son trou se trouve entièrement dans une surface colorée à l'intérieur de la lèvre d'empilage. Il est supprimé si le trou touche un trou d'aimant ou de vis ou un texte en creux ou évidé, ou s'il reste trop peu de fond dessous. Il peut en revanche se trouver sous un texte rempli bicolore. La vue de dessus l'affiche alors en tirets rouges, un clic dessus indique la raison. S'il est tout près du bord de l'incrustation, un message apparaît.

Vous déplacez les ergots comme les autres éléments, <kbd>Suppr</kbd> les retire. Avec un autre niveau de fond coloré, ils sont masqués, pas supprimés.

## Grille et alignement {#einsatz_rastung}

Les outils, formes, textes, codes, encoches et ergots s'aimantent lors du déplacement et de la création, pas avec la touche <kbd>Alt</kbd> enfoncée. La référence est le rectangle englobant de l'élément, pour un outil le logement avec offset.

La barre sous la vue de dessus a quatre interrupteurs avec symboles. Pendant le glissement, une ligne verte en tirets montre sur quoi l'élément s'aimante : un cercle pour un centre, un carré pour une arête. Si tous les interrupteurs sont désactivés, tout est libre. Les réglages valent par ordinateur. Dans un bac à compartiments, le centre s'aimante en plus au centre du compartiment (avec « Axes médians »), les arêtes au bord du compartiment (avec « Repères d'alignement »).

Si plusieurs outils sont sélectionnés, le menu contextuel a un sous-menu « Aligner » avec « Aligner à gauche », « Aligner à droite », « Aligner en haut », « Aligner en bas », « Centres sur une même horizontale », « Centres sur une même verticale » ainsi que, à partir de trois outils, « Répartir horizontalement » et « Répartir verticalement ». Chacun compte comme une étape pour <kbd>Ctrl</kbd>+<kbd>Z</kbd>.

### Grille {#rast_raster}

{{karte:rast_raster}}

Au choix : 1, 2, 2,5, 5 et 10 mm ainsi que 42/2, 42/3, 42/4 et 42/6, 5 mm par défaut. Quand la grille est activée, la vue de dessus l'affiche en points fins, et le centre saute toujours au point le plus proche. Les repères d'alignement, axes médians et écarts priment s'ils sont à une demi-maille au plus. x et y s'aimantent indépendamment.

La poignée de taille d'une forme place l'arête sur une ligne de la grille, tant que la forme est tournée d'un multiple de 90°. Pour le cercle et l'hexagone, le diamètre et le surplat varient par pas de grille, avec <kbd>Maj</kbd> par 0,5 mm.

### Repères d'alignement {#rast_fluchten}

{{karte:rast_fluchten}}

Un repère d'alignement agit dès que l'arête ou le centre est à 8 pixels au plus à l'écran. Deux logements conservent alors la paroi minimale. Le bord du bac n'est pas un point d'aimantation. Les repères d'alignement restent disponibles aussi avec « Taille automatique ».

### Axes médians {#rast_mitte}

{{karte:rast_mitte}}

Utile pour centrer exactement un outil seul ou un texte. Avec un débord, les axes médians sont au milieu de la surface de base, pas de tout le bac.

### Espacement égal {#rast_abstaende}

{{karte:rast_abstaende}}

Pratique pour une rangée de tournevis : vous fixez le premier écart à la main, les suivants s'aimantent sur la même valeur. Pour une rangée terminée, « Répartir horizontalement » dans le menu contextuel est plus rapide. L'espacement égal reste disponible aussi avec « Taille automatique ».

## Aperçu 3D {#einsatz_vorschau}

L'aperçu 3D montre le bac terminé et suit une modification après environ 0,1 à 0,5 s ; au premier démarrage, cela prend quelques secondes de plus. Un insert avec débord demande plus de temps après une nouvelle taille.

![Aperçu 3D](bild:einsatz_3d)

Le bouton gauche tourne, la molette zoome, le bouton droit déplace. Un double-clic ou « Réinitialiser la vue » dans l'en-tête affiche de nouveau la vue de départ. Un clic sur une arête sélectionne l'ouverture, par exemple pour un chanfrein propre. L'interrupteur « Afficher l'aperçu 3D » dans la barre d'actions masque l'aperçu ; la vue de dessus prend alors toute la largeur, et rien n'est calculé.

Les fonds de logement sont colorés selon la profondeur, les incrustations et étiquettes dans la deuxième couleur.

## Enregistrer, ouvrir, importer {#einsatz_speichern}

« Enregistrer » (<kbd>Ctrl</kbd>+<kbd>S</kbd>) range l'insert en JSON dans le dossier `Einsätze` du dossier principal, avec une vignette et un fichier STEP à côté. « Ouvrir… » charge un insert depuis ce dossier. « Importer… » copie un fichier d'insert venant d'ailleurs dans le dossier et l'ouvre.

Si vous fermez le programme avec un insert non enregistré, il propose « Enregistrer », « Ignorer » ou « Annuler ». <kbd>Ctrl</kbd>+<kbd>Z</kbd> annule chaque étape dans l'insert.

L'impression et l'export sont décrits dans [Export et impression](15_export_drucken.md).
