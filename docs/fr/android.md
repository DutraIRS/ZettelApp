# ZettelApp sur Android

ZettelApp pour Android (8.0 ou version ultérieure) est disponible sur [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp). C’est le même ZettelApp, avec des écrans conçus pour le tactile : les mêmes coffres, notes de départ, liens, graphe, cartes mémoire et langues que sur l’ordinateur, et il se synchronise avec votre ordinateur via un dossier partagé ou en Wi-Fi.

## Ce qu’il fait

Le téléphone offre les fonctions de l’ordinateur, formulées et disposées pour le tactile. Ce qui reste sur l’ordinateur est indiqué plus bas.

**Notes**

- La **liste des notes** cherche par pertinence comme sur l’ordinateur : texte intégral, titres et tags tolérants aux fautes de frappe, ontologie des tags et proximité de sens. Elle filtre par tags et trie par dernière modification, création, titre, nombre de liens, proximité de sens ou nombre de liens le plus faible depuis la dernière note ouverte. **Appuyez longuement** sur une note pour en sélectionner plusieurs, puis dupliquez-les ou placez-les dans la Corbeille. La Corbeille restaure les notes ou les supprime définitivement, là aussi plusieurs à la fois.
- L’**éditeur** colore le Markdown pendant la saisie : titres, listes et listes de tâches, `[[liens]]`, tags, lignes de cartes mémoire et textes à trous, formules, code, citations, gras et italique. Taper `[[` propose des titres à relier ; taper `\`, ou le bouton **Type de lien**, affiche les types de lien, et un type qui n’existe pas apparaît en rouge. La barre d’outils met en forme le texte, indente les listes et insère des images, des dessins, des liens web et des formules (avec aperçu). **Rechercher et remplacer** fonctionne dans la note ouverte. Une note possède aussi un lien source et une image de titre.
- Le **mode lecture** affiche la note comme sur l’ordinateur. Les formules (`$…$` et `$$…$$`) s’affichent en MathML, mis en page par la WebView avec JavaScript toujours désactivé. `zettelapp/core/mathml.py` lit le LaTeX que dessine l’ordinateur, et la police fournie Noto Sans Math (SIL OFL) permet aux crochets, racines et grands opérateurs de s’étirer.
- **Liens et suggestions** (le bouton en haut d’une note) : liens et rétroliens avec leurs types, que l’on peut changer ou inverser ; liens suggérés à accepter ou à ignorer, qui apprennent des deux réponses ; et les cartes mémoire de la note, modifiables à cet endroit.
- **Alarmes** : *Alarme* dans le menu d’une note fixe une date et une heure ; Android affiche alors une notification, même application fermée, et un appui dessus ouvre la note.
- **Cartes mentales** : *Carte mentale* dans le menu d’une note modifie sa carte sous forme de plan ou de carte dessinée, comme sur l’ordinateur (pincez pour zoomer, faites glisser pour déplacer, touchez pour choisir une idée). Les idées peuvent être ajoutées, renommées, déplacées, indentées, reliées à des notes, annulées et rétablies. *Depuis les liens* construit une carte à partir des liens de la note, *Transformer les idées en notes* crée une note liée pour chaque idée, et la carte s’exporte en image PNG ou SVG ou en fichier FreeMind (que FreeMind, Freeplane et XMind savent ouvrir). Avec un clavier, les touches de la carte de l’ordinateur fonctionnent : Tab ajoute un enfant, Entrée un frère, F2 renomme, Suppr supprime et les flèches passent d’une idée à l’autre.
- **Historique** : *Historique* dans le menu d’une note liste ses versions, chacune comparée mot à mot à la précédente, et *Restaurer cette version* en rétablit une. **Activité** (dans le menu de la liste des notes) est l’historique du coffre, par vous, par d’autres appareils ou par des importations, avec *Annuler ce lot* et les conflits de synchronisation à régler.
- **Tags et concepts** affiche l’ontologie des tags sous forme de graphe et de liste modifiable ; **Types de lien** règle la couleur, le style de trait et l’infobulle de chaque type.

**Voir l’ensemble**

- Le **graphe** dispose les notes par forces en 2D ou en 3D, avec des groupes et leurs frontières, des étiquettes, des filtres, un graphe local autour d’une note à la profondeur choisie, la recherche, la diffusion depuis une note et *Enregistrer comme image*. Une note choisie dans le graphe s’ouvre, centre le graphe, ou lance un quiz sur son voisinage ou une exportation d’elle-même avec ses notes liées.
- **Insights** compte les notes, liens, tags, mots, cartes mémoire et cartes à réviser, trace des graphiques des notes par mois, des tags et des types de lien (chaque graphique existe aussi en tableau), liste les thèmes trouvés par regroupement et les notes en attente d’un lien, et décrit le réseau : composantes, regroupement, distribution des degrés et notes qui font le pont ou en assurent la cohésion.

**Mémoriser**

- **Révision** des cartes mémoire à réviser, cartes à trous comprises, et **quiz** : choix multiple, réponses saisies ou noms de notes, sur toute la collection, un tag, ou une note et les notes qui l’entourent.
- **Envoyer les cartes mémoire vers AnkiDroid** ajoute les nouvelles cartes à AnkiDroid et met à jour celles envoyées auparavant.

**Interroger**

- **Interroger vos notes** répond aux questions à partir de vos notes avec le fournisseur d’IA de votre choix, et cite les notes utilisées. Les clés sont stockées chiffrées avec une clé de l’Android Keystore, hors des sauvegardes. Une option place un bouton Demander sur la liste des notes.

**Coffres, synchronisation et fichiers**

- **Plusieurs coffres** : *Paramètres ▸ Coffre* liste les coffres du téléphone, en ouvre un autre ou en crée un nouveau. Un nouveau coffre commence avec les onze mêmes **notes de départ** que sur l’ordinateur, formulées pour le tactile.
- **Synchronisation avec l’ordinateur** via un dossier que les deux maintiennent synchronisé (Syncthing, Nextcloud, Drive…) : choisissez-le dans *Paramètres ▸ Synchronisation* et, sur l’ordinateur, choisissez le même dossier dans *Outils ▸ Synchroniser avec un dossier synchronisé…*. Les synchronisations ont lieu au démarrage de l’application, quand vous la quittez et via *Synchroniser maintenant* ; les images voyagent aussi. La première fois, le téléphone rejoint le coffre de l’ordinateur et demande ce que deviennent les notes qu’il contient déjà : les fusionner ou les remplacer (une copie de sauvegarde reste sur le téléphone). Le dossier synchronisé appartient au coffre dans lequel il a été choisi.
- **Synchronisation en Wi-Fi**, sans dossier : dans *Paramètres ▸ Synchroniser en Wi-Fi*, saisissez le code que l’ordinateur affiche dans *Outils ▸ Synchroniser en Wi-Fi…* (ou saisissez-y le code du téléphone). Les deux appareils s’associent une fois et retiennent le nom l’un de l’autre. Les appareils associés se synchronisent d’eux-mêmes quand ils sont à portée et peu après une modification, et un appui sur l’un d’eux dans la liste lance la synchronisation immédiatement. Les images ne passent pas encore par le Wi-Fi ; c’est le dossier synchronisé qui les transporte.
- **Importez** des archives ZettelApp, du JSON, des fichiers Markdown et des zips de ceux-ci, des exports Evernote et des **dossiers Markdown** entiers, comme un coffre Obsidian ou un export Notion. **Exportez** en archive ZettelApp, fichiers Markdown, site web, JSON, GraphML, DOT ou paquet Anki, toute la collection, un tag, ou une note et ses notes liées. Les **sauvegardes quotidiennes** conservent le nombre de copies choisi, et *Sauvegarder maintenant* en crée une tout de suite.
- **Liens profonds** : `zettelapp://note/<id>` ouvre la note correspondante, si bien que les liens des cartes Anki fonctionnent.

**Le reste**

- Les **paramètres** couvrent le thème (clair, sombre, noir, contraste élevé, couleurs du fond d’écran, couleurs personnalisées), la langue, la taille et l’espacement du texte, l’endroit où s’ouvrent les notes, le délai d’enregistrement automatique, la mise en miroir des liens, le réglage des suggestions, le classement de la recherche qui apprend des marques *Résultat pertinent*, et plus encore.
- **Le prince perdu des Archives**, la courte aventure de l’ordinateur à travers les fonctions, est proposée une fois après une nouvelle installation et peut être rejouée depuis *⋮ ▸ À propos de ZettelApp*. Elle remarque ce que vous faites : il n’y a donc jamais de bouton « C’est fait ».
- *⋮ ▸ À propos de ZettelApp* donne aussi accès à la documentation, aux mises à jour et au suivi des problèmes.
- **Stockage** : les coffres résident dans le stockage privé de l’application. (Le stockage délimité monte le dossier partagé `Documents`, mais ne permet pas à SQLite d’y verrouiller une base de données ; il n’est donc pas utilisé.) Les journaux, les sauvegardes et les paramètres de l’application suivent la même organisation que sur l’ordinateur, dans les répertoires privés de l’application.

### Ce qui reste sur l’ordinateur

- Le **serveur MCP**, et la validation des modifications que des agents d’IA effectuent par son intermédiaire.
- Les citations **Zotero**. Les liens `zotero://` ouvrent toujours l’application Zotero via un intent Android.
- Le **modèle de recherche sémantique** (onnxruntime). Sur le téléphone, la proximité de sens provient plutôt d’une analyse sémantique latente (LSA) des notes.
