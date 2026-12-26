# Notes et liens

## Rédiger des notes

Les notes sont écrites en **Markdown** : `**gras**`, `*italique*`, `# titres`, listes, `> citations`,
`` `code` ``, blocs de code clôturés, tableaux et `~~texte barré~~`. La barre d’outils au-dessus de l’éditeur
insère les éléments courants, et Ctrl+B / Ctrl+I fonctionnent comme d’habitude. Les listes continuent
lorsque vous appuyez sur Entrée.

L’éditeur propose trois modes (Ctrl+E permet de passer de l’un à l’autre) : **Modifier**, **Vue partagée** (texte et
aperçu côte à côte) et **Mode lecture** : l’aperçu seul, en une colonne de largeur confortable, avec le
titre et le lien source verrouillés pour que rien ne change par mégarde. L’onglet entre le texte et l’aperçu
masque le texte pour lire et le fait revenir (faites-le glisser pour redimensionner). Le mode choisi est
conservé au prochain démarrage ; une nouvelle note s’ouvre toujours avec son texte, prête à être écrite.

*Options ▸ Général ▸ Aperçu et mode lecture* règle la mise en page de l’aperçu : un simple retour à la ligne commence une nouvelle ligne (comme dans l’éditeur) ou les lignes forment un seul paragraphe jusqu’à une ligne vide (Markdown standard), l’alignement au début ou justifié, l’interligne et l’espace entre les paragraphes.

Par sécurité, le HTML brut d’une note est affiché comme texte et n’est jamais rendu. Dans l’aperçu, les liens
ouvrent uniquement des pages web (`http`, `https`), des e-mails (`mailto`), des notes, des éléments Zotero
et des fichiers locaux (affichés dans votre gestionnaire de fichiers ; consultez [Liens vers des fichiers locaux](#liens-vers-des-fichiers-locaux)). Consultez [Confidentialité et sécurité](privacy-and-security.md).

### Suivre des liens

- **Dans l’éditeur**, **Ctrl+clic** suit un `[[lien vers une note]]` (et crée la note si elle n’existe pas encore),
  un lien web, e-mail ou Zotero, un lien vers un fichier local, ou un `#tag` (qui répertorie les notes portant ce tag).
  Survolez le texte pour afficher une infobulle décrivant l’action du clic. Un simple clic place le curseur afin que
  vous puissiez modifier le texte du lien.
- **Dans l’aperçu**, un clic normal suit les liens.

### Liens vers des fichiers locaux

*Insertion ▸ Lien vers un fichier…* (ou le bouton de dossier de la barre d’outils) permet de choisir un fichier et insère
un lien tel que `[report.pdf](file:///C:/Users/me/Documents/report.pdf)`. Vous pouvez aussi faire glisser dans
le texte de la note un fichier qui n’est pas une image. Le lien pointe vers l’emplacement d’origine ; rien n’est
copié dans le coffre.

Cliquer sur le lien dans l’aperçu ou faire Ctrl+clic dessus dans l’éditeur ouvre **votre gestionnaire de fichiers avec
le fichier sélectionné**. Le fichier lui-même n’est jamais ouvert ni exécuté. Seuls les chemins sur un disque local
sont autorisés : les chemins réseau (UNC) comme `\\server\share\file.pdf` sont refusés, car leur consultation
pourrait transmettre vos identifiants réseau à ce serveur.

Sous KDE Plasma, quand Dolphin est votre gestionnaire de fichiers par défaut, c’est Dolphin qui montre le
fichier, même si un autre gestionnaire est installé.

Chaque note possède :

- un **titre** (le grand champ en haut) ;
- un **identifiant**, horodaté, par exemple `20261027153012`, affiché sous le titre (*Plus ▸ Copier l’ID de la note*) ;
- éventuellement des **tags**, un **lien source**, une **image**, une **carte mentale** et des **cartes mémoire**.

## Liens entre les notes

### Liens wiki

Saisissez `[[` puis commencez à taper un titre : ZettelApp le complète à partir de vos notes. Dans une note, les
formes suivantes créent toutes un lien :

```markdown
See [[Forgetting curve]].
See [[20261027153012]].              (by ID)
See [[Forgetting curve|the curve]].  (custom link text)
```

Ctrl+K (*Insertion ▸ Lien vers une note…*) ouvre un sélecteur qui recherche dans les titres et le texte et permet de choisir
le type de lien. Dans l’aperçu, un lien vers un titre inexistant apparaît en gris ; cliquez dessus pour créer la note.
Lorsque vous créez ou renommez ensuite une note, les liens mentionnant son titre sont mis à jour.

Si plusieurs notes ont le même titre, chacune est affichée avec un tag que les autres n’ont pas, comme
*Impératif (latin)*, ou avec sa date de création. En choisir une écrit un lien avec l’identifiant de la note,
`[[20261027153012|Impératif (latin)]]`, qui mène toujours à cette note ; vous pouvez modifier le texte après `|`.
Un titre saisi à la main, `[[Impératif]]`, mène à la plus ancienne d’entre elles.

### Liens typés

Les liens peuvent préciser **comment** deux notes sont liées. Placez le type de lien avant celui-ci, suivi de `::` :

```markdown
supports:: [[Forgetting curve]]
contradicts:: [[Rereading notes]]
part_of:: [[Zettelkasten method]]
```

Types de liens intégrés :

| Type | Nom | Nom inverse | Orienté | Ligne | Pointe de flèche |
|---|---|---|---|---|---|
| `related` | Lié à | Lié à | non | continue, grise | aucune |
| `supports` | Soutient | Soutenu par | oui | tiretée, verte | triangle plein |
| `contradicts` | Contredit | Contredit | non | pointillée, rouge | aucune |
| `extends` | Étend | Étendu par | oui | tiret-point, bleue | triangle plein |
| `example` | Exemple de | A pour exemple | oui | tiret-point-point, ambre | cercle |
| `part_of` | Fait partie de | Contient | oui | tirets longs, violette | losange |
| `cites` | Cite | Cité par | oui | continue, turquoise | flèche ouverte |

Voici les styles d’un nouveau coffre ; vous pouvez les modifier (voir ci-dessous). Un coffre créé avec une version
antérieure conserve ses lignes.

Un simple `[[lien]]` signifie *Lié à*. Au lieu de l’identifiant, vous pouvez écrire le nom du type, dans n’importe quelle langue utilisée par le coffre (`soutient::` aussi bien que `supports::`).

Un type orienté peut aussi s’écrire depuis l’autre extrémité avec son **nom inverse** : dans la note B, `supported_by:: [[A]]` est le même lien que `supports:: [[B]]` écrit dans A. Ainsi, avec un type *Discute* / *Discuté par*, une note peut écrire `discute_par:: [[Gramsci]]`.

### Choisir un type en écrivant

Saisissez `\` au début d’une ligne ou après une espace pour voir les types de lien ; un type orienté y figure dans les deux
sens (*Fait partie de* et *Contient*). Continuez la saisie pour réduire la liste. Le choix écrit `part_of::[[` à la place du `\`, et la
liste des notes s’ouvre pour l’autre moitié du lien. Devant un lien déjà écrit, seul `part_of::` est écrit, et ce lien prend le
type. Si aucun type ne correspond à ce que vous avez saisi, la liste propose d’en créer un avec ce nom.

Rien n’est choisi tant que vous n’avez pas saisi une lettre ou appuyé sur ↓ : `\` puis Entrée reste un saut de ligne. La liste
n’apparaît ni dans le code ni dans les formules. Sur Android, le bouton **Type de lien** au-dessus du clavier ouvre la même liste.

### Les types qui n’existent pas

Un lien écrit avec un nom qu’aucun type ne porte, comme `equivalent_to::[[B]]`, relie quand même les deux notes, en tant que
*Lié à*. Le nom est signalé dans le texte, par un soulignement ondulé sur l’ordinateur et en rouge sur Android, et
le panneau latéral indique *type inconnu*. Faites un clic droit dessus pour
**créer le type de lien**, ou pour le remplacer par celui auquel il ressemble si c’est une faute de frappe (`suports`) ; sur
Android, placez-y le curseur. ZettelApp ne crée jamais un type de lui-même.

Dès que le type existe, tous les liens déjà écrits avec son nom, dans n’importe quelle note, deviennent des liens de ce type.

### Liens orientés et non orientés

Un type **orienté** se lit différemment selon le côté. Si la note A *soutient* la note B, les rétroliens de B
présentent A comme *Soutenu par*. Les liens orientés ont des pointes de flèche dans le graphe et restent orientés
lors des exportations. Les types **non orientés**, comme *Lié à* et *Contredit*, se lisent de la même façon
dans les deux sens. Quand les deux notes s’écrivent mutuellement un lien non orienté, il n’est affiché qu’une fois.

Pour garder le texte des deux notes en accord, réglez *Outils ▸ Options ▸ Types de lien ▸ Quand une note en lie une autre dans son texte* pour écrire le lien à la fin ou au début de la note liée : écrire `discute:: [[B]]` dans A ajoute alors `discute_par:: [[A]]` à B (et `related:: [[A]]` pour un lien simple), et supprimer le lien du texte de A retire cette ligne de B. C’est désactivé par défaut.

Pour inverser un lien orienté dans le mauvais sens, faites un clic droit dessus dans le panneau latéral et choisissez
**Inverser le sens**. Pour inverser un lien écrit dans le texte, modifiez le texte.

### Liens implicites

Un type de lien peut être **transitif** : un lien de A vers B et un autre de B vers C signifient alors aussi un lien de A vers C.
Cochez **Transitif** pour ce type dans *Outils ▸ Options ▸ Types de lien*. L’option est désactivée pour tous les types tant que vous ne l’avez pas cochée.

- Un type **non orienté** est suivi dans les deux sens. Avec un type *Équivalent à*, si A équivaut à B et B à C, les trois
  sont équivalentes, quelle que soit la note où chaque lien a été écrit.
- Un type **orienté** n’est suivi que dans son sens. Si une roue *fait partie d’*une voiture et la voiture d’une flotte,
  la roue fait partie de la flotte ; la flotte ne fait pas partie de la roue, et deux parties de la même voiture ne sont
  pas liées entre elles.

Le panneau latéral affiche ces liens sous **Liens implicites**, avec les notes par lesquelles ils passent. Ils sont déduits de
vos liens, jamais écrits dans vos notes et ne comptent pas comme des liens ; pour en retirer un, retirez un lien dont il
découle. Le graphe les trace, plus pâles que les autres, quand vous cochez **Afficher les liens implicites** dans son menu
**Types de lien**.

Laissez la case décochée là où la règle est fausse : une note qui contredit ce qui contredit la vôtre peut très bien être
d’accord avec vous.

### Liens dans le panneau latéral

Le panneau latéral répertorie les **Liens** sortants et les **Rétroliens** entrants de la note, chacun accompagné
de son type.

- **Ajouter un lien…** crée un lien sans l’écrire dans le texte.
- Faites un clic droit sur un lien pour ouvrir l’autre note, modifier le type, inverser le sens ou le supprimer.
  Les liens écrits dans le texte doivent être supprimés en modifiant celui-ci.
- Dans la liste des notes, faites un clic droit sur une autre note et choisissez **Lier depuis la note ouverte comme**.

### Vos propres types de liens

Ajoutez, renommez, redéfinissez le style ou supprimez des types de liens dans *Outils ▸ Options ▸ Types de lien*. Sélectionnez
un type dans la liste et modifiez ses propriétés à côté :

- **Nom** et **Nom inverse** : libellés du lien depuis sa source et sa cible. Le nom inverse (et la pointe de flèche) n’apparaissent que pour
  les types orientés ; tant que vous n’en définissez pas un, il reprend le nom (« Nameon » se lit alors « Nameon (inverse) »). Dans le texte, `reverse_nameon::` fonctionne toujours pour le sens inverse, quel que soit le nom inverse.
- **Orienté** : indique si le type se lit différemment dans les deux sens et possède une pointe de flèche.
- **Transitif** : indique si A vers B et B vers C signifient aussi A vers C (voir [Liens implicites](#liens-implicites)).
- **Couleur** : cliquez sur le bouton de couleur pour choisir une couleur.
- **Ligne** : ligne continue, tiretée, pointillée, tiret-point, tiret-point-point ou à tirets longs.
- **Pointe de flèche** : pointe à l’arrivée d’un lien orienté : triangle plein, flèche ouverte, losange, cercle ou barre.

L’aperçu montre deux notes reliées, le nom du lien et sa lecture depuis l’autre côté. Le style est utilisé partout où
les liens apparaissent : dans le graphe, sa légende, le panneau latéral, le sélecteur de liens, ainsi que les
exportations vers le site web, GraphML et Graphviz. Attribuez à chaque type un style de ligne et une couleur propres
pour les distinguer facilement, y compris par les personnes daltoniennes et sur papier. Lors de la création d’un type,
choisissez une couleur et une ligne peu utilisées par les autres.

Dans le texte, utilisez l’identifiant du type affiché sous l’aperçu (par exemple, un type nommé « Inspiré par » devient
`inspire_par::`). Cet identifiant est défini à la création ; renommer le type ne casse donc pas les liens déjà présents
dans vos notes. La suppression d’un type personnalisé transforme ses liens en liens *Lié à* : rien n’est perdu.
Les types intégrés peuvent être renommés et redéfinis, mais pas supprimés.

## Tags

Ajoutez des tags dans le champ sous le titre (appuyez sur Entrée après chacun) ou écrivez-les **dans le texte** avec
un signe dièse, par exemple `#welcome` ou `#math/algebra`. Les tags sont en minuscules et peuvent être imbriqués
avec une barre oblique, comme `math/algebra`. Un filtre sur `math` trouve également les notes portant `math/algebra`.
Utilisez le filtre de tags au-dessus de la liste des notes ou saisissez `tag:name` dans le champ de recherche. Le nombre à côté de chaque tag indique les notes affichées par ce filtre.

Les tags écrits dans le texte sont de vrais tags, affichés sous forme de **pastilles à contour** près du champ *Ajouter un tag*.
Ils disparaissent lorsque vous supprimez le `#tag` du texte. Un `#tag` est ignoré dans le code, les cibles de liens et
les `[[#titres]]`. Les tags saisis dans le champ *Ajouter un tag* sont distincts : ils restent jusqu’à ce que vous les supprimiez
avec leur ✕. Dans l’éditeur, faites Ctrl+clic sur un `#tag` pour répertorier les notes qui le portent.

### Ontologie des tags

Vous pouvez aussi indiquer comment les tags sont liés entre eux, sans les renommer. Ouvrez *Outils ▸ Ontologie
des tags…*, ou le petit bouton à côté du filtre de tags, et ajoutez des relations :

| Relation | Exemple | Un filtre sur le premier tag trouve aussi… |
|---|---|---|
| **Parent → enfant** | `statistiques` est le parent de `bayes` | les notes portant `bayes` et, à leur tour, celles de ses enfants. Un tag peut avoir plusieurs parents. |
| **Synonyme / alias** | `ml` est un synonyme de `apprentissage-automatique` | les notes portant l’un ou l’autre, quel que soit celui du filtre. |
| **Concept associé** | `mémoire` est associé à `sommeil` | rien de plus, tant que vous ne cochez pas *Trouver aussi les notes aux tags associés* dans le menu du petit bouton. |

Un tag d’une relation n’a pas besoin de figurer sur une note : `statistiques` peut exister uniquement pour
rassembler d’autres tags. Les relations changent seulement ce que trouvent les filtres et les recherches : vos
notes et leurs tags restent tels quels. Les archives ZettelApp contiennent l’ontologie, et les clients MCP
peuvent la lire.

La fenêtre s’ouvre sur son **Graphe**, qui dessine toute l’ontologie : les flèches vont des parents aux
enfants, les tirets relient les synonymes et les pointillés les tags associés. Double-cliquez sur un tag pour
voir ses notes. L’onglet **Liste** énumère les relations, pour en retirer une ; double-cliquez sur une relation
pour voir les notes de son premier tag.

## Lien source

Le champ avec l’icône de globe contient la **source** de la note : une page Web (`https://…`), une adresse e-mail ou un
élément Zotero (`zotero://select/library/items/…`). Le bouton voisin ouvre le lien. Les autres types de lien sont refusés.
Consultez [Zotero](zotero.md) pour créer directement des notes depuis votre bibliothèque Zotero.

## Images

Insérez des images avec *Insertion ▸ Image…* (Ctrl+Shift+I), en les **collant** depuis le presse-papiers ou en faisant
**glisser** des fichiers image dans l’éditeur. Formats pris en charge : PNG, JPEG, GIF, WebP et BMP, jusqu’à 25 Mo.
Le format SVG est volontairement refusé, car les fichiers SVG peuvent contenir des scripts.

Les images sont vérifiées d’après leur contenu (et non leur nom), enregistrées une seule fois dans le dossier `assets`
du coffre sous un nom dérivé de leur contenu, puis référencées ainsi :

```markdown
![Diagram](asset:3f2a9c0b1d4e5f6a7b8c.png)
```

La première image ajoutée à une note devient son **image de titre**. Elle s’affiche sous forme de vignette arrondie dans
la liste et dans le cercle de la note sur le graphe. Faites un clic droit sur une image dans l’éditeur ou l’aperçu, puis
choisissez *Utiliser comme image du titre* pour en sélectionner une autre, ou *Retirer l’image du titre* pour n’en choisir aucune.
Supprimer l’image du titre du texte de la note la retire aussi comme image du titre.

### Dessins

*Insertion ▸ Dessin…*, ou le bouton de la barre d’outils montrant un stylo et un gribouillis, ouvre un bloc
à dessin. Dessinez à la souris, au doigt ou avec une tablette graphique : choisissez le stylo, le
surligneur ou la gomme, l’une des six couleurs (ou toute autre avec le bouton de la palette) et un trait
fin, moyen ou épais. Le stylet d’une tablette trace d’autant plus épais que vous appuyez fort, et son
extrémité gomme efface. Annuler (Ctrl+Z), Rétablir (Ctrl+Y) et la corbeille, qui efface la page, sont à
droite.

*Insérer* place le dessin dans la note sous forme d’image PNG, recadrée sur ce que vous avez dessiné et sur
papier blanc, pour qu’elle se lise de la même façon en thème clair et en thème sombre. Dès lors, c’est une
image comme les autres : rangée dans `assets`, et image de titre de la note si elle n’en avait pas. Pour
modifier un dessin, redessinez-le. Le stylo, la couleur et l’épaisseur choisis sont gardés pour le suivant.
Sur le téléphone, le même bouton de la barre de mise en forme ouvre le même bloc, avec les six couleurs.

## Listes de tâches

Commencez une ligne par `- [ ]` (ou cliquez sur le bouton de liste de tâches de la barre d’outils) pour créer une tâche.
`- [x]` indique une tâche terminée. Dans l’aperçu, cliquez sur la case pour la cocher ; appuyez sur Entrée à la fin d’une
tâche pour en commencer une autre, ou sur Entrée dans une tâche vide pour terminer la liste.

## Alarmes

Cliquez sur le bouton d’alarme (ou utilisez *Insertion ▸ Alarme…*) pour définir une date et, facultativement, une heure pour
une note. À l’échéance, ZettelApp affiche une notification ; cliquez dessus pour ouvrir la note. ZettelApp doit être ouvert
pour vous avertir. Les alarmes arrivées à échéance pendant sa fermeture se déclenchent peu après l’ouverture du coffre.
Les notes avec alarme portent une cloche dans la liste. Utilisez *Supprimer l’alarme* dans la même boîte de dialogue pour
supprimer l’alarme.

## Formules

Écrivez du LaTeX entre signes dollar : `$E = mc^2$` pour une formule en ligne et `$$\int_0^1 x^2\,dx$$` pour une formule
affichée. Le bouton de formule (*Insertion ▸ Formule…*) ouvre une boîte de dialogue avec aperçu instantané. Les formules
s’affichent dans l’aperçu ; les exportations conservent le code source LaTeX.

## Cartes mentales

Chaque note peut contenir une carte mentale (onglet **Carte mentale** ou *Insertion ▸ Carte mentale*). Les branches sont colorées
automatiquement.

| Touche | Action |
|---|---|
| Tab | Ajouter une idée enfant |
| Entrée | Ajouter une idée sœur |
| F2 ou double-clic | Renommer |
| Suppr | Supprimer l’idée sélectionnée |
| Touches fléchées | Déplacer la sélection |
| Molette / glisser | Zoom / panoramique |

Faites un clic droit sur une idée pour la **relier à une note** ; une idée liée affiche une icône de lien et ouvre cette note.
Tant que cette note est dans la corbeille, l’idée n’affiche aucun lien, et **En notes** lui en crée une nouvelle.
**En notes** crée une note pour chaque idée qui n’en a pas, liée à la note de son idée parente. Pour annuler une de ces
opérations, choisissez l’une de ses lignes dans *Activité ▸ Historique* puis **Annuler ce lot…** : les notes vont à la
corbeille et la carte redevient ce qu’elle était.
**Depuis les liens** crée une carte à partir des liens de la note, regroupés par type, et développe d’un niveau les liens propres aux
notes associées. **Exporter** enregistre la carte en image PNG ou SVG, ou en fichier FreeMind (`.mm`) ouvrable dans FreeMind,
Freeplane et XMind.

## Cartes mémoire

Les cartes mémoire transforment les notes en matériel de révision (voir [Révision, quiz et Anki](review-and-anki.md)).
Vous pouvez en créer de deux façons :

**Dans le texte de la note.** Les cartes sont créées automatiquement et mises à jour pendant vos modifications :

```markdown
Q: Who described the forgetting curve?
A: Hermann Ebbinghaus

{{c1::Retrieval practice}} is also called active recall.
```

Une question peut s’étendre sur plusieurs lignes, jusqu’à la ligne `A:`. Tout paragraphe contenant `{{c1::…}}` devient une
carte **à trous**, qui masque chaque trou tour à tour. `{{c1::text::hint}}` affiche un indice au lieu de `[…]`. En révision, le trou est en gras et la réponse vient le remplir sur place, ce qui fonctionne aussi pour les trous placés dans un tableau.

**Dans l’onglet Cartes mémoire.** Utilisez *Insertion ▸ Carte mémoire…* (Ctrl+Shift+F) pour les cartes qui ne doivent pas apparaître
dans la note. Les cartes provenant du texte portent la mention *depuis le texte de la note* et se modifient dans le texte.

## Recherche

Le champ de recherche (Ctrl+F) parcourt les titres, le texte et les tags, ignore les accents et reconnaît les
préfixes de mots : `forget` trouve ainsi *forgetting*. Ajoutez `tag:name` pour ne garder que les notes portant un
tag, par exemple `memory tag:psychology`. Les meilleures correspondances viennent en premier et chacune montre
le passage de la note autour de votre mot ; sans requête, les notes suivent le tri choisi avec le bouton de tri, à côté du filtre de tags (*Dernière
modification*, *Créée*, *Titre*, *Les plus liées*, *Les plus proches par le sens de la note ouverte* ou *Les plus proches par les liens de la note ouverte*). Les deux derniers placent la note ouverte en premier et la suivent quand vous passez d’une note à l’autre ; *Les plus proches par le sens*, l’ordre par défaut, compare les mots des notes (LSA) et se met à jour un instant après vos modifications.

Plusieurs types de correspondance travaillent ensemble, et *Outils ▸ Options ▸ Recherche* règle le poids de chacun :

- **Plein texte** : vos mots n’importe où dans la note.
- **Approximative** : de petites fautes de frappe dans les titres et les tags, ainsi `quantom` trouve *Quantum*.
- **Tags et ontologie** : un mot qui nomme un tag trouve les notes de ce tag, ainsi que celles de ses enfants et
  de ses synonymes.
- **Sémantique** (facultative) : des notes de sens proche, comme expliqué ci-dessous.

### Recherche sémantique

La recherche sémantique trouve les notes d’après leur sens, même si elles n’ont aucun mot en commun avec votre
recherche : *comment les plantes se nourrissent* peut trouver une note sur la photosynthèse, et cela fonctionne
d’une langue à l’autre. Elle reste désactivée tant que vous ne l’avez pas configurée, soit en cochant *Configurer la recherche sémantique* dans l’installateur (ZettelApp télécharge alors le modèle à son premier démarrage), soit ici :

1. Dans *Outils ▸ Options ▸ Recherche*, cliquez sur **Télécharger le modèle** (135 Mo, une seule fois, depuis Hugging Face).
2. Cochez **Utiliser la recherche sémantique** et cliquez sur **OK**.

ZettelApp indexe alors vos notes en arrière-plan et suit vos modifications. Les résultats pour les mots saisis
apparaissent aussitôt ; les notes trouvées d’après leur sens les rejoignent un instant plus tard, avec la mention *≈ sens proche*. Le modèle
s’exécute sur votre ordinateur et vos notes n’en sortent jamais. Lorsqu’il est utilisé, il occupe environ 500 Mo
de mémoire, libérés deux minutes après votre dernière recherche. **Supprimer le modèle et l’index**, sur la même
page, efface le tout.

### De meilleurs résultats grâce à vos évaluations

Cochez **Améliorer le classement à partir de mes évaluations explicites** dans *Outils ▸ Options ▸ Recherche*,
puis faites un clic droit sur un résultat de recherche et choisissez **Résultat pertinent** ou **Résultat non
pertinent**. Les types de correspondance à l’origine des résultats que vous indiquez comptent ensuite plus ou
moins. Seuls ces clics sont utilisés. ZettelApp conserve un total cumulé par type de correspondance, sur cet
ordinateur, et rien sur les notes indiquées ni sur ce que vous avez cherché. **Réinitialiser les préférences
apprises** oublie tout.

## Sélectionner plusieurs notes

Dans la liste des notes, Ctrl+clic, Shift+clic ou Shift+flèches sélectionnent plusieurs notes. Faites un clic
droit sur la sélection pour les dupliquer ou les mettre à la corbeille (dans la corbeille, pour les restaurer ou
les supprimer), ou appuyez sur Suppr pour les mettre à la corbeille.

*Édition ▸ Dupliquer la note* (Ctrl+D) copie une note : son texte, ses tags, son lien source, son image, sa carte
mentale, les liens qu’elle établit et les cartes mémoire écrites à la main. Les liens vers elle, son alarme et son
historique de révision ne sont pas copiés.

## Corbeille

*Mettre à la corbeille* (Ctrl+Suppr) masque une note sans la supprimer. Un bouton d’annulation apparaît immédiatement ; le bouton
**Corbeille** sous la liste des notes affiche les notes mises à la corbeille. Faites un clic droit pour **Restaurer** ou
**Supprimer définitivement**. **Vider la corbeille** supprime tout le contenu après confirmation. Les liens vers les notes dans la corbeille sont masqués et réapparaissent lorsque la note est restaurée.

## Historique d’une note

ZettelApp conserve les versions antérieures de vos notes dans le coffre. *Édition ▸ Historique de la note…* ouvre l’historique de la note ouverte : chaque version, de la plus récente à la plus ancienne, avec sa date et son auteur (vous, un assistant IA via MCP, un autre appareil par synchronisation, ou une importation).

Sélectionnez une version pour la comparer à la précédente : les modifications du titre et des tags sont résumées au-dessus, et le texte montre ce qui a été supprimé sous la forme `[-supprimé-]` et ce qui a été ajouté sous la forme `{+ajouté+}`, également en couleur. **Restaurer cette version** rétablit le texte, le titre, le lien source, l’image, la carte mentale et les tags de cette version. Une restauration est elle-même une modification : le texte qu’elle remplace reste donc dans l’historique.

La saisie ne crée pas une version à chaque frappe : une séance d’édition devient une seule version. Chaque version est conservée pendant 30 jours ; ensuite, la première de chaque jour, et au-delà d’un an, la première de chaque semaine. Supprimer définitivement une note depuis la corbeille supprime aussi son historique, et *Options ▸ Sauvegardes ▸ Effacer l’historique…* oublie l’historique de toutes les notes.

Pour l’historique de tout le coffre, et pour annuler d’un coup tout ce qu’une importation ou un assistant a fait, consultez la page **Activité** (Ctrl+6) dans [Bien démarrer](getting-started.md).
