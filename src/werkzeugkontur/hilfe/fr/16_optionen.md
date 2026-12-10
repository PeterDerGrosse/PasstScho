# Options

La roue dentée en haut à droite ouvre la boîte de dialogue « Options ». À gauche se trouve la navigation avec « Général », « Stockage », « Sauvegarde », « Bibliothèques », « Imprimantes » et « Insert » ; les flèches changent de section. À droite se trouve la page de la section choisie. En bas figurent la version, « Annuler » (<kbd>Échap</kbd>) et en bleu « Appliquer » (<kbd>Entrée</kbd>). Les modifications ne prennent effet qu'avec « Appliquer ».

À la prochaine ouverture, la dernière section choisie revient, jusqu'à la fermeture de PasstScho. Sur un petit écran, la page défile, le pied avec les boutons reste visible.

![Boîte de dialogue « Options »](bild:optionen)

## Général {#optionen_allgemein}

« Thème » choisit entre « Sombre », « Clair » et « Comme Windows ». Le changement s'applique immédiatement avec « Appliquer ». « Comme Windows » suit aussi un changement ultérieur dans Windows.

« Langue » règle l'interface sur Deutsch, English, Français, Español ou 中文. Le choix s'applique après un redémarrage de PasstScho. « Comme Windows » prend la langue d'affichage de Windows ; s'il n'existe pas de traduction, l'anglais. S'il manque une page de cette aide dans la langue choisie, l'aide affiche la version allemande avec un avertissement.

### Mode expert {#optionen_experte}

« Mode expert : afficher tous les réglages » sous « Interface » affiche les réglages fins. Le même interrupteur existe sous le nom « Expert » en haut à droite à côté de la roue dentée ; il agit immédiatement et est enregistré tout de suite. Par défaut, le mode est désactivé.

Sans mode expert manquent entre autres la plage de luminosité et les contours intérieurs, la représentation Polygone/Géométrie, la création de miroirs, dans l'insert la lèvre d'empilage, la base, le débord, la paroi, le fond, la couche de couleur et le jeu, l'oblong, l'hexagone, la ligne de coupe et le code, ainsi que pour la plaque de base le jeu, les dimensions des trous et la grille. Les valeurs masquées restent valables. Les oblongs, codes ou lignes de coupe existants restent sélectionnables, déplaçables et supprimables ; en créer de nouveaux n'est possible qu'en mode expert, raccourcis clavier compris.

Si une valeur masquée diffère de la valeur par défaut, le groupe affiche « ● modifié ». En bas de l'onglet Insert, « Valeurs expert actives : … » nomme alors les groupes, ainsi que les logements d'outils, ouvertures, encoches ou formes avec des valeurs propres ; un clic dessus active le mode expert. Si un tel élément est sélectionné, sa page affiche « ● modifié – modifier en mode expert ». Un outil en miroir affiche « En miroir · Modifier en mode expert » dans la capture.

En mode simple, la boîte de dialogue « Grille… » ne propose que cercle et rectangle, sans « Fond coloré ».

### Internet et notifications {#optionen_internet}

Au démarrage, PasstScho demande au plus une fois par jour à GitHub s'il existe une nouvelle version. C'est la seule connexion Internet du programme. Seule cette requête vers la page publique des versions publiées est envoyée, sans compte et sans données sur vous ou vos fichiers. S'il existe une version plus récente, la notification « PasstScho x.y est disponible » apparaît en bas à droite avec « Page de téléchargement ». Rien n'est installé automatiquement. Sans Internet, rien ne se passe.

Décocher « Rechercher une nouvelle version une fois par jour » désactive la recherche. Pour chercher manuellement, utilisez « Rechercher une nouvelle version » sous « À propos de PasstScho » dans la fenêtre d'aide ; vous y voyez aussi si PasstScho est à jour ou si GitHub est injoignable.

Après le dixième export, un appel à Ko-fi apparaît une fois, ensuite au plus une fois par nouvelle version. « Ne plus afficher » dans la notification ou « Ne plus afficher l'appel aux dons » ici le désactive. Sous « Soutenir PasstScho » figurent la version, la licence (GPL-3.0-or-later) et le copyright ; « À propos de PasstScho et licences … » ouvre la même fenêtre que dans l'aide.

## Stockage {#optionen_ablage}

Le « Dossier principal » contient les dossiers `Bibliothek`, `Einsätze` et `Schubladen`. Par défaut, c'est `Documents\Werkzeugkontur`. « Choisir… » le change ; le programme charge alors le nouveau dossier et ne déplace rien. Si le dossier principal se trouve dans un dossier synchronisé, par exemple OneDrive, ou sur un lecteur réseau, plusieurs ordinateurs partagent la même bibliothèque.

« Nettoyer les photos inutilisées… » recherche dans `Bibliothek\Fotos` les photos auxquelles plus aucun outil, insert ou étape de l'historique ne fait référence. Il indique leur nombre et leur taille et, après confirmation, les déplace dans la corbeille de Windows. Rien n'est supprimé définitivement. Si un fichier de la bibliothèque est illisible, le programme ne nettoie rien du tout.

## Sauvegarde {#optionen_sicherung}

La sauvegarde écrit tout le dossier principal en ZIP sur deux destinations au plus, par exemple un deuxième disque et un lecteur réseau.

- « Destination 1 » et « Destination 2 (facultatif) » : les dossiers des sauvegardes.
- « Sauvegarder automatiquement à la fermeture » : au plus une fois par jour et seulement après des modifications.
- « Conserver » : nombre de sauvegardes conservées par destination. Les plus anciennes au-delà sont supprimées, jamais d'autres fichiers.
- « Sauvegarder » : sauvegarder immédiatement.

Si une destination est inaccessible, l'autre est tout de même écrite et un avertissement apparaît.

« Restaurer… » décompresse une sauvegarde dans un nouveau dossier vide et n'écrase rien. Ensuite, une boîte de dialogue indique le dossier ; avec « Appliquer », il devient le dossier principal.

## Bibliothèques {#optionen_bibliotheken}

Chaque ligne pour les outils, les inserts et les tiroirs porte « Exporter… » et « Importer… ». C'est ainsi qu'on transfère une section sur un autre ordinateur ou qu'on la partage avec quelqu'un.

L'export écrit toute la section en ZIP, par exemple `PasstScho_Werkzeuge_2026-11-23.zip`. Les listes accompagnent les outils, les armoires accompagnent les tiroirs.

L'import fusionne et ne supprime rien. La reconnaissance se fait par l'identifiant dans le fichier, pas par le nom. Ce qui est nouveau s'ajoute. Si une entrée existe déjà, le programme demande une seule fois pour toutes : « Remplacer », « Ignorer » ou « Annuler ». Les listes et les armoires sont fusionnées. Ensuite, un rapport indique ce qui a été importé, remplacé et ignoré, et quels outils ou inserts manquent dans le dossier principal.

L'import refuse un ZIP destiné à une autre section avant d'écrire quoi que ce soit. Une sauvegarde de tout le dossier principal relève de « Sauvegarde », « Restaurer… ».

Les inserts isolés se partagent avec « Exporter une copie… » dans le menu contextuel.

## Imprimantes {#optionen_drucker}

La liste affiche pour chaque imprimante le nom, le plateau, le slicer et si elle est bicolore. L'imprimante par défaut porte la mention « (par défaut) ». À côté se trouvent « Ajouter… », « Modifier… », « Par défaut » et « Supprimer ».

Sont prédéfinies :

- Bambu Lab H2D avec une buse (325 × 320 mm) et avec deux buses (300 × 320 mm), toutes deux bicolores avec Bambu Studio,
- Prusa MK3S (250 × 210 mm), monochrome avec PrusaSlicer,
- Bambu Lab H3C (330 × 320 mm), multicolore avec Bambu Studio.

L'imprimante par défaut fixe le plateau et le module minimal des codes Data Matrix pour l'insert, le tiroir et l'étiquetage, et elle est présélectionnée à l'impression. Si elle est monochrome, il n'y a ni couche de couleur dans le fond des logements ni texte rempli.

La boîte de dialogue d'une imprimante contient :

- « Nom » et « Plateau » (largeur × profondeur en mm),
- « Slicer » : PrusaSlicer ou Bambu Studio,
- « bicolore (deux buses, AMS ou MMU) »,
- « Exécutable » du slicer. Tant qu'aucun n'est choisi, PasstScho le cherche lui-même dans Programmes et dans le registre. « Automatique » vide de nouveau le choix.
- « Module minimal » : le plus petit carré d'un code Data Matrix que l'imprimante imprime proprement. Si un code est plus petit, il devient rouge dans l'insert.
- « Tour de nettoyage » avec « laisser libre », seulement pour Bambu Studio : un rectangle que le 3MF laisse libre pour la tour. x et y sont le coin avant gauche depuis le centre du plateau, puis largeur × profondeur. Les valeurs prédéfinies pour la H2D et la H3C sont généreuses, pour des tours jusqu'à 60 mm ; si vous imprimez des tours plus étroites, vous pouvez le réduire.

## Insert {#optionen_einsatz}

« Fond coloré » avec « non », « intégré » et « en incrustation », ainsi que « Couche de couleur » et « Jeu ». C'est le même réglage que dans le groupe « Logements » de l'Insert, et il vaut pour tous les inserts. Il est expliqué sous [Fond coloré](12_einsatz.md#zweifarbig) et [Jeu](12_einsatz.md#spiel). « intégré » suit l'imprimante par défaut actuellement choisie dans la boîte de dialogue.

« Valeurs par défaut des nouveaux inserts » indique si des valeurs par défaut personnalisées sont définies. « Type » détermine si les nouveaux inserts commencent en bac Gridfinity ou plats, « Aimants » si les aimants sont ouverts par dessous ou noyés (voir [Type](12_einsatz.md#einsatz_bauart) et [Aimants noyés](12_einsatz.md#magnete_eingedrueckt)). Les aimants eux-mêmes s'activent dans l'insert. « Rétablir les défauts… » rétablit les valeurs intégrées ; le bouton est bloqué tant qu'aucune valeur personnalisée n'est définie. Vos propres valeurs par défaut se définissent dans l'Insert, voir [Définir par défaut](12_einsatz.md#einsatz_standard).
