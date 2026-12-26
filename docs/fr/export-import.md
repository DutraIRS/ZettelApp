# Exporter et importer

## Exporter

*Fichier ▸ Exporter…* (Ctrl+Shift+E) exporte **toute la collection ou une partie de celle-ci** :

| Portée | Contenu exporté |
|---|---|
| **Collection entière** | Toutes les notes (sauf celles de la corbeille). |
| **Note actuelle et notes liées** | La note ouverte et les notes situées à **Profondeur** liens ou moins, en suivant les liens dans les deux sens : un *sous-graphe*. |
| **Notes avec le tag** | Les notes portant le tag, y compris les tags imbriqués (`math` inclut `math/algebra`). |

La boîte de dialogue indique le nombre de notes, de liens et de cartes mémoire dans la portée. Vous pouvez aussi exporter depuis la liste des notes (clic droit ▸ *Exporter avec les notes liées…*), le menu ⋯ d’une note, le graphe (le bouton d’exportation inclut les notes affichées) ou le menu d’un nœud du graphe.

### Formats

| Format | Fichier | Contenu |
|---|---|---|
| **Archive ZettelApp** | `.zip` | Tout, y compris les images : notes, liens typés, types de liens (avec leurs couleurs, styles de ligne et pointes de flèche), cartes mémoire, cartes mentales et l’ontologie des tags. Réimportez-la dans ZettelApp sur n’importe quel ordinateur. Idéale pour les sauvegardes et le transfert de coffres. |
| **Fichiers Markdown** | `.zip` | Un fichier `.md` par note, avec front matter YAML (id, titre, tags, lien source, dates, liens typés, carte mentale) et des `[[liens wiki]]` entre fichiers. Les liens absents du texte sont répertoriés sous *Liens* sous la forme `type:: [[Note]]`, et les cartes mémoire manuelles sous *Cartes mémoire* au format `Q:`/`A:`. Les images se trouvent dans `assets/`. Ouvrable dans Obsidian et d’autres éditeurs Markdown. |
| **Site web** | `.zip` | Un site statique autonome : un index avec un aperçu du graphe, un index des tags et une page par note. Les liens y sont dessinés avec les couleurs et styles de ligne de leur type ; le site comprend aussi les cartes mentales et cartes mémoire (réponses révélées au clic). Aucun script : il fonctionne hors ligne en ouvrant `index.html`. Thèmes clair et sombre. |
| **JSON** | `.json` | Données structurées destinées aux scripts et autres outils (les images sont référencées, mais pas incluses). |
| **GraphML** | `.graphml` | Le graphe des liens pour Gephi, yEd, Cytoscape ou NetworkX, avec titres, tags et dates sur les nœuds, types de liens sur les arêtes (orientées ou non), et couleur, style de ligne et pointe de flèche pour chaque type. |
| **Graphviz DOT** | `.dot` | Le graphe sous forme de diagramme Graphviz, avec des types de liens colorés, nommés et stylisés : lignes pleines, tiretées ou pointillées (Graphviz représente les lignes tiret-point et tirets longs par des tirets), ainsi que la pointe de flèche de chaque type ; les types non orientés n’ont pas de flèche. |
| **Paquet Anki** | `.apkg` | Les cartes mémoire des notes exportées. Consultez [Anki](review-and-anki.md#anki). |

Les exportations sont écrites dans un fichier temporaire, puis déplacées à leur emplacement définitif uniquement une fois terminées : une interruption ne laisse donc jamais de fichier incomplet. Elles s’exécutent en arrière-plan ; **Afficher dans le dossier** ouvre le résultat dans votre gestionnaire de fichiers.

Les cartes mentales disposent également de leur propre exportation (PNG, SVG ou FreeMind `.mm`) dans l’onglet **Carte mentale**. Le graphe peut être enregistré en image PNG.

## Importer

*Fichier ▸ Importer…* accepte :

- les **archives ZettelApp** (`.zip`) et les exportations **JSON** ;
- les **fichiers Markdown** (`.md`) ou une **archive `.zip` de fichiers Markdown** ;
- les **exports Evernote** (`.enex`) ;
- les **paquets et collections Anki** (`.apkg`, `.colpkg`) avec leurs cartes : voir [Depuis Anki](#depuis-anki) ;
- *Fichier ▸ Importer un dossier Markdown…* pour importer un dossier de fichiers Markdown, par exemple un **coffre Obsidian**.
- Les autres applications qui exportent en Markdown, comme **Notion**, Joplin, Bear ou Logseq, s’importent de la même façon.

Éléments conservés :

- **Archives ZettelApp et JSON :** les notes conservent leurs identifiants, liens typés, cartes mémoire, cartes mentales et images. Les types de liens absents du coffre sont ajoutés avec leurs couleurs et styles ; ceux qui existent déjà conservent leurs propres réglages. La réimportation d’une archive identique ignore les notes inchangées. Si un identifiant est déjà attribué à une autre note, l’importation en crée un nouveau et met à jour les liens.
- **Markdown :**
  - le titre provient du front matter `title`, du premier `# heading` ou du nom du fichier ;
  - les tags proviennent du front matter `tags` et des `#hashtags` dans le texte ;
  - le lien source provient de `url` ou `source`, et la date de création de `created` ;
  - les `[[liens wiki]]` (y compris les liens de nom de fichier d’Obsidian) et les `type:: [[liens]]` deviennent des liens ;
  - les images référencées par `![](path)` ou `![[image.png]]` dans Obsidian sont copiées dans le coffre ;
  - les liens vers d’autres fichiers Markdown (`[texte](Note.md)`, comme les écrit Notion), les noms
    listés sous `aliases` dans le front matter et les notes intégrées (`![[Note]]`) deviennent des liens ;
    les longs identifiants de Notion ne figurent pas dans les titres ;
  - les dossiers masqués tels que `.obsidian` et `.trash` sont ignorés ;
  - l’export Markdown de ZettelApp peut être réimporté avec ses liens typés, cartes mémoire et cartes mentales.
- **Depuis Evernote :** chaque note garde son titre, son texte (titres, listes, cases à cocher, gras,
  italique, liens et tableaux en lignes de texte), ses tags, son lien source et sa date de création. Les
  images sont copiées dans le coffre ; les autres pièces jointes non, et leur nom reste dans le texte. Le
  texte chiffré est omis.

### Depuis Anki

Choisissez un paquet (`.apkg`) ou une collection entière (`.colpkg`) exportés depuis Anki ou AnkiDroid.
Avant tout import, une fenêtre demande ce qu’ils deviennent et montre une note telle qu’elle arrivera
(parcourez les notes avec **Précédent** et **Suivant**) :

- **Paquets** : décochez les paquets à laisser de côté. Un paquet dans un autre apparaît comme *Parent ▸ Enfant*.
- **Chaque note**, choisie pour chaque type de note (*Basic*, *Basic (and reversed card)*, *Cloze*, les vôtres) :
  - **Titre** : n’importe lequel de ses champs, ou **La question de la première carte**. Par défaut, le
    champ de tri d’Anki (*Front* pour Basic). Si ce champ est vide, le premier champ qui a du texte sert.
  - **Texte** : les champs qui forment le texte de la note, dans l’ordre voulu (glissez-les sur
    l’ordinateur, utilisez les flèches sur Android). **Chaque champ sous son nom, en titre** place chacun
    sous un titre `### Nom du champ`.
  - **Types de cartes** : quelles cartes du type de note deviennent des cartes mémoire, nommées par ce
    qu’elles demandent : *Card 1 · Front → Back*, *Card 2 · Back → Front*. Une note *Basic (and reversed
    card)* donne donc deux cartes, ou seulement celle que vous gardez.
- **Cartes mémoire** : sans **Créer des cartes mémoire**, seules les notes arrivent. **Garder le planning
  d’Anki** reprend l’échéance, l’intervalle, la facilité et les oublis de chaque carte ; **Les commencer
  comme nouvelles cartes** les rend toutes dues pour une première révision. Les cartes suspendues restent
  de côté sauf si vous les incluez.
- **Tags** : les tags d’Anki suivent (`lang::spanish` devient `lang/spanish`), et **Taguer chaque note
  avec son paquet** ajoute le nom du paquet en tag.

Chaque carte devient celle qu’Anki affiche : sa question et sa réponse tirées de son modèle, avec gras,
italique, listes et images. Une note **à trous** donne une carte par trou, la partie cachée affichée
**[…]** (ou **[indice]**) sur la question et en gras sur la réponse ; dans le texte de la note, les trous
se lisent comme du texte ordinaire. Les cartes à réponse à saisir affichent la réponse attendue. Les formules MathJax et LaTeX deviennent des formules ZettelApp.

Les images sont copiées dans le coffre. Les sons sont laissés de côté, un coffre gardant les images et
non les sons, de même que les cartes d’occlusion d’image, que seul Anki sait dessiner (leurs notes
arrivent quand même) ; l’import indique combien. Importer à nouveau le même paquet ignore les notes déjà
importées.

Anki 2.1.50 et les versions suivantes compressent leurs paquets avec Zstandard, que ZettelApp sait lire. Si un paquet ne
peut toujours pas être lu, exportez-le à nouveau dans Anki en cochant **Prendre en charge les anciennes versions d’Anki**.

Sur Android, ouvrez **Paramètres ▸ Importer des notes** et choisissez le fichier : les mêmes choix
apparaissent sur un seul écran.

### Sécurité

Les fichiers importés sont considérés comme non fiables :

- les chemins des archives sont vérifiés afin qu’aucun fichier ne puisse être écrit hors du dossier d’importation (« zip-slip ») ;
- les archives contenant trop de fichiers ou de données, ou présentant des taux de compression suspects (des « bombes » de décompression), sont refusées ;
- le type et la taille de chaque champ sont contrôlés ;
- le contenu des images est vérifié à nouveau ;
- les images distantes et les liens vers d’autres emplacements du disque ne sont pas importés.

Une sauvegarde quotidienne est créée à l’ouverture d’un coffre. Vous pouvez aussi en créer une à tout moment avec *Fichier ▸ Sauvegarder le coffre maintenant*. Consultez [Confidentialité et sécurité](privacy-and-security.md).

## Synchroniser entre appareils

*Outils ▸ Synchroniser avec un dossier synchronisé…* garde un coffre identique sur plusieurs ordinateurs grâce à n’importe quel dossier qu’ils maintiennent tous synchronisé : OneDrive, Dropbox, Google Drive, Nextcloud, Syncthing, un lecteur réseau ou une clé USB. Il n’y a ni compte ni serveur : ZettelApp écrit des fichiers dans ce dossier, et votre service de synchronisation les transporte.

1. **Partez sur chaque appareil d’une copie du même coffre.** Fermez ZettelApp, copiez le dossier du coffre sur l’autre ordinateur et ouvrez-le avec *Fichier ▸ Ouvrir un coffre…*. Gardez chaque copie hors du dossier synchronisé, pour que le service de synchronisation ne copie pas la base de données elle-même. Un coffre reconstruit à partir d’une archive avec *Fichier ▸ Importer…* est un autre coffre et ne se synchronise pas avec l’original.
2. **Synchronisez sur chaque appareil** : choisissez *Outils ▸ Synchroniser avec un dossier synchronisé…* et sélectionnez le dossier synchronisé, le même sur chaque appareil, à chaque fois. Une synchronisation envoie ce qui a changé sur cet appareil depuis sa dernière synchronisation, puis récupère ce que les autres appareils ont envoyé. La barre d’état indique combien de notes sont parties et arrivées.
   ZettelApp se souvient du dossier : *Outils ▸ Options ▸ Synchronisation* l’affiche, synchronise avec lui en un clic (*Synchroniser maintenant*), le change ou l’oublie, et propose en dessous l’interrupteur de la synchronisation Wi-Fi.
3. **Respectez l’ordre.** Les modifications d’un appareil atteignent les autres une fois que le service de synchronisation les a copiées : synchronisez sur l’ordinateur où vous avez travaillé, laissez le dossier se mettre à jour, puis synchronisez sur le suivant.

Dans le dossier synchronisé, ZettelApp écrit dans un dossier masqué `.zettelapp-sync`, un journal par appareil et par coffre. Chaque appareil n’écrit que son propre journal : le service de synchronisation n’a donc jamais deux appareils qui modifient le même fichier. Les images affichées par vos notes vont dans son dossier `assets`, et chaque appareil y copie celles qui lui manquent ; les images sont nommées d’après leur contenu, une copie ne remplace donc jamais une image différente.

### Synchroniser en Wi-Fi

*Outils ▸ Synchroniser en Wi-Fi…* transporte les mêmes journaux sans aucun dossier : les appareils d’un même réseau local se les transmettent directement. Un coffre dont la synchronisation Wi-Fi est activée s’annonce sur le réseau sous une empreinte de l’identifiant du coffre (le réseau n’apprend aucun nom) et trouve les appareils qui annoncent la même empreinte.

L’appairage se fait une seule fois pour chaque paire d’appareils : avec la boîte de dialogue ouverte sur les deux, l’un affiche un code à neuf chiffres et l’autre le saisit. Le code ne circule jamais : il permet aux deux appareils de se reconnaître pendant qu’ils conviennent d’une clé aléatoire, que personne ne peut découvrir en écoutant le réseau. Les deux conservent cette clé, et dès lors ils ne communiquent que par une connexion chiffrée qui exige cette clé — un appareil non appairé ne reçoit aucune réponse. *Oublier* met fin à un appairage.

Après cinq essais erronés, le code change. Si l’un des deux appareils a une version plus ancienne de ZettelApp, mettez-la à jour avant l’appairage. Les appareils marqués *appairer à nouveau* ont été appairés par une ancienne version, avec une clé que quelqu’un présent sur le réseau à ce moment-là aurait pu découvrir : appairez-les une nouvelle fois.

Lorsque l’autre appareil conserve un autre coffre, l’un des deux demande s’il doit le rejoindre : le téléphone ou, entre deux ordinateurs ou deux téléphones, celui qui a saisi le code. **Fusionner** apporte ses notes dans l’autre coffre, **Remplacer** les abandonne au profit de celles de l’autre (une copie de sauvegarde est conservée) et, dans les deux cas, il se synchronise désormais avec ce coffre. *Pas maintenant* laisse les deux coffres tels quels.

Une synchronisation a lieu à l’ouverture du coffre, de nouveau peu après chaque modification, et via *Outils ▸ Synchroniser maintenant en Wi-Fi* : chaque côté indique jusqu’où il a lu les journaux de l’autre et ne reçoit que ce qui lui manque, puis la même fusion que celle du dossier synchronisé l’applique. Les appareils se relaient : une note peut atteindre le troisième appareil en passant par le deuxième. La même règle de *Quand une note a changé sur deux appareils* désigne la gagnante, et les mêmes éléments voyagent ou non. Les deux à la fois ne posent pas de problème : si le dossier du coffre se trouve lui-même dans un dossier synchronisé, la synchronisation par dossier et la synchronisation Wi-Fi transportent les mêmes journaux.

### Quand une note a changé sur deux appareils

La modification la plus récente d’une note l’emporte, sur tous les appareils. Si la modification perdante a été faite sur cet ordinateur, elle n’est pas jetée : elle attend dans la page **Activité** (Ctrl+6), sous *Conflits*, avec une comparaison allant de votre modification à la sienne. *Conserver l’autre* règle le conflit ; *Conserver la mienne* remet votre modification, et la synchronisation suivante l’envoie aux autres appareils.

### Ce qui voyage

- **Synchronisé :** le titre, le texte, les tags, le lien source, l’image, la carte mentale et l’alarme de chaque note ; les nouvelles notes ; les notes mises à la corbeille ou restaurées depuis celle-ci. Les liens et cartes mémoire écrits dans le texte d’une note l’accompagnent.
- **Images :** via le dossier synchronisé, les images affichées par les notes voyagent avec elles. En Wi-Fi, non : copiez-les dans le dossier `assets` des coffres des autres appareils, ou synchronisez aussi via un dossier.
- **Non synchronisé :** les liens ajoutés uniquement dans le panneau *Liens* et les cartes mémoire ajoutées uniquement dans l’onglet *Cartes mémoire* ; le vidage de la corbeille ; les types de liens, l’ontologie des tags et l’historique des révisions ; vos options.
