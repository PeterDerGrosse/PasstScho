# Bibliothèques

La section « Bibliothèques » (<kbd>Ctrl</kbd>+<kbd>2</kbd>) contient tout ce que vous avez enregistré : outils, inserts et tiroirs. C'est ici que vous recherchez, filtrez, renommez et supprimez. La modification se fait dans les autres sections : un outil dans la Capture, un insert dans l'Insert, un tiroir dans le planificateur.

Les trois sous-onglets sont construits de la même façon. Les onglets « Outils », « Inserts » et « Tiroirs » indiquent le nombre d'entrées. En dessous se trouve la ligne de filtre avec le champ de recherche et le bouton « Filtre », à gauche la liste, à droite l'inspecteur avec les données de l'entrée sélectionnée. Les actions pour la sélection se trouvent en bas de l'inspecteur, l'action principale bleue en premier, à côté « Supprimer… » bordé de rouge. Le nombre et le dossier figurent à droite dans la barre d'état.

Chaque modification dans les bibliothèques est une étape pour <kbd>Ctrl</kbd>+<kbd>Z</kbd>, y compris la suppression, tant que le programme tourne. <kbd>Suppr</kbd> dans la liste agit comme « Supprimer… ».

Les vues se rechargent d'elles-mêmes dès que quelque chose change dans le dossier principal, même de l'extérieur, par exemple dans l'Explorateur ou par une synchronisation.

## Recherche et filtres {#bibliothek_filter}

Pour les outils, la recherche porte sur le nom, la catégorie, le fabricant, la référence, la désignation, la taille et les tags. Pour les inserts et les tiroirs, elle trouve aussi les outils qu'ils contiennent et indique la raison sous le résultat, par exemple « contient : pince à dénuder ». Plusieurs mots doivent tous correspondre, majuscules et minuscules sont indifférentes.

« Filtre » déplie un panneau dont les réglages agissent immédiatement et s'ajoutent à la recherche. Avec des filtres actifs, le bouton s'appelle par exemple « Filtres (2) ». « Réinitialiser » les lève tous, en bas s'affiche le résultat, par exemple « 3 sur 12 outils ». Les bornes de–à sont incluses, « – » signifie ouvert.

- Outils : catégorie, fabricant, tags, longueur et largeur en mm, « Inutilisés seulement (dans aucun insert) », « Hauteur manquante » et « Sans « nicht mehr verwenden » ».
- Inserts : type (Tous, Gridfinity, Plat), taille et hauteur en unités, tags, « Inutilisés seulement (dans aucun tiroir) » et compartiments. Taille et hauteur ne valent que pour les bacs Gridfinity ; avec le type « Plat », elles sont bloquées.
- Tiroirs : tags et armoire.

Chaque liste garde son filtre jusqu'à la fermeture du programme. Si vous sautez vers une entrée masquée par la recherche ou le filtre, les deux sont réinitialisés.

Si la souris reste une seconde sur une entrée, une carte d'aperçu apparaît à côté de la liste avec une grande image et les données principales.

## Outils {#werkzeuge}

![Bibliothèques › Outils](bild:bibliothek_werkzeuge)

La liste affiche tous les outils en « Vignettes » ou en « Liste », groupés par catégorie. Les outils de la session en cours sont en haut sous « Cette session ». Un outil porte la puce « nouv. » pendant 24 heures ; on peut la masquer avant en cliquant dessus.

L'inspecteur montre la photo et le contour, en dessous « Nom », « Catégorie », « Hauteur » et « Tags ». Les groupes « Catalogue » (fabricant, référence, désignation, taille) et « Origine et défauts » sont repliés, « Utilisé dans » est ouvert.

Le nom, la hauteur et la taille se saisissent librement. Catégorie, fabricant, référence, désignation et tags viennent de listes ; la saisie saute à la correspondance. Une valeur inconnue est créée après confirmation. Dès qu'un champ est modifié, « Enregistrer » (<kbd>Ctrl</kbd>+<kbd>S</kbd>) et « Ignorer » apparaissent. Si vous sélectionnez un autre outil avec des modifications non enregistrées, PasstScho demande confirmation.

La « Hauteur » est importante pour les inserts : elle donne la profondeur du logement. Si elle manque, l'insert la demande au premier placement.

« Utilisé dans » cite chaque insert et chaque tiroir contenant cet outil. Un clic dessus affiche l'entrée dans son onglet.

### Actions {#werkzeuge_aktionen}

« Exporter le contour… » écrit le contour en DXF et SVG avec deux calques : « Kontur » tel qu'enregistré et « Tasche » avec l'offset par défaut des inserts.

« Listes… » en haut à droite gère les cinq listes catégories, fabricants, références, désignations et tags avec « Nouveau… », « Renommer… » et « Supprimer… ». Renommer met à jour tous les outils. Supprimer vide le champ dans les outils ; une catégorie supprimée devient « Sans catégorie ». Avant, une demande de confirmation indique le nombre d'outils concernés.

« Catalogue… » charge des catalogues de fabricants en CSV avec l'en-tête `Hersteller;Artikelnummer;Bezeichnung;Größe`, enregistrés en CSV depuis Excel. Sélectionner une ligne puis « Lier à l'outil sélectionné » reprend fabricant, référence, désignation et taille. Si l'outil portait encore le nom proposé, il reçoit la désignation comme nom. Les lignes sans référence sont signalées avec leur numéro de ligne.

Un double-clic sur un outil l'ouvre dans la Capture pour continuer à le modifier, voir [Continuer à modifier](10_erfassung.md#erfassung_neu_erfassen). Pour n'ouvrir que la photo d'origine, utilisez « Ouvrir la photo » dans le menu contextuel.

Si un outil a des défauts (formes, lignes de coupe et zones qui l'accompagnent au placement), « Origine et défauts » les affiche. « Supprimer les défauts » dans le menu contextuel les efface ; les inserts existants restent tels quels.

Le tag « nicht mehr verwenden » est réservé. Un outil ainsi marqué peut encore être placé dans des inserts, mais y arrive avec un avertissement.

## Inserts {#einsaetze}

![Bibliothèques › Inserts](bild:bibliothek_einsaetze)

La liste affiche chaque insert enregistré avec une vignette, son type (« GF » ou « Plat »), sa taille et le nombre d'outils. Les bacs Gridfinity sont indiqués en unités, les inserts plats en mm. Les inserts avec débord portent le badge « Débord ».

L'inspecteur contient « Nom », « Remarque » et « Tags », en dessous « Outils » (les outils contenus) et « Rangé dans » (les tiroirs). Un clic sur un outil ou un tiroir l'affiche dans son onglet. Un nouveau nom ne change pas le nom du fichier.

Actions :

- « Ouvrir » (aussi <kbd>Entrée</kbd> ou double-clic) ouvre l'insert dans la section Insert.
- « Dupliquer » crée une copie avec un nouvel identifiant dans le dossier Einsätze.
- « Imprimer… » écrit les inserts marqués en 3MF et les ouvre dans le slicer. <kbd>Ctrl</kbd>+clic ou <kbd>Maj</kbd>+clic en marque plusieurs ; ils arrivent comme objets séparés dans un seul fichier.
- « Exporter une copie… » dans le menu contextuel écrit l'insert en JSON à un autre endroit, par exemple pour le partager. Un tel fichier s'ouvre dans l'Insert avec « Importer… ».

Un nouvel insert se crée dans la section [Insert](12_einsatz.md).

## Tiroirs {#schubladen}

![Bibliothèques › Tiroirs](bild:bibliothek_schubladen)

Les tiroirs sont rangés dans une arborescence : lieu, dedans des armoires, dedans des tiroirs numérotés. « + Nouveau tiroir » en haut à droite en crée un sous le prochain numéro libre. La numérotation va de haut en bas, le tiroir du haut est le 1.

Selon la sélection, l'inspecteur affiche :

- pour un lieu, le nom ; un nouveau nom vaut pour tous les tiroirs de ce lieu,
- pour une armoire, le lieu, le numéro et la remarque ; renuméroter modifie tous les tiroirs de l'armoire en une étape,
- pour un tiroir, l'emplacement, la remarque, les tags, les « Dimensions intérieures en mm (0 = vide) » avec largeur, profondeur et hauteur utile, un aperçu du plan et le « Contenu (du planificateur) ».

Sans largeur ni profondeur, pas de plan ni de plaque de base. La hauteur utile est facultative ; si elle est saisie, le programme avertit pour les inserts plus hauts.

Seul le planificateur fixe le contenu. L'inspecteur liste les inserts placés avec leur nombre, ceux pas encore placés figurent avec « non placé ».

Actions :

- « Planifier » (aussi double-clic) ouvre le tiroir dans la section [Tiroir](13_schublade.md).
- « Dupliquer » crée un tiroir de même contenu sous le prochain numéro libre.
- « Nomenclature » affiche la nomenclature du tiroir, de l'armoire ou de tout le lieu.
- « Imprimer… » ouvre la plaque de base du tiroir en 3MF dans le slicer, un objet par tuile. Sans dimensions intérieures, le bouton est grisé.

## Bibliothèque vide {#bibliothek_leer}

Quand une liste est vide, elle indique comment y ajouter des entrées. Les outils viennent de la [Capture](10_erfassung.md#erfassung_uebernehmen), les inserts de l'[Insert](12_einsatz.md), les tiroirs de « + Nouveau tiroir ». Si vous débutez, lisez d'abord [Premiers pas](01_erste_schritte.md).

Des bibliothèques d'un autre ordinateur s'importent en ZIP via les [Options](16_optionen.md#optionen_bibliotheken).
