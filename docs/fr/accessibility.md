# Accessibilité

ZettelApp doit être utilisable par tout le monde : avec un lecteur d’écran, au clavier seul et en cas de
basse vision. Cette page rassemble ce que fait l’application et où le régler.

## Lecteurs d’écran

ZettelApp fonctionne avec le **Narrateur** sous Windows et **Orca** sous Linux — tous deux lisent les mêmes
interfaces d’accessibilité de Qt, si bien qu’une seule application sert les deux.

Chaque page et chaque boîte de dialogue a été auditée à travers ces interfaces. Chaque contrôle a un nom, y
compris les boutons qui n’ont qu’une icône (leur description se trouve dans l’info-bulle, que le lecteur lit
aussi). Les volets sont lus dans l’ordre où ils apparaissent à l’écran, et un choix entre plusieurs options est
lu pour ce qu’il est — la barre des pages comme des onglets, les boutons de vue et 2D/3D comme des boutons
radio — et non comme une rangée de cases à cocher identiques.

Ce qui apparaît sans prendre le focus est annoncé : les messages de la barre d’état et de la barre
d’informations, l’avis de mise à jour et les astuces qui s’affichent dans le coin de la fenêtre, l’idée de la
carte mentale que vous sélectionnez, et une réponse de révision quand vous l’affichez. Les erreurs
interrompent le lecteur ; tout le reste attend qu’il se taise. Les messages qui disparaissent d’eux-mêmes
restent au moins aussi longtemps que Windows garde ses propres notifications (*Paramètres ▸ Accessibilité ▸
Effets visuels ▸ Ignorer les notifications après ce délai*) : augmenter ce délai vous laisse donc plus de temps
pour les lire.

## Le clavier

Chaque action a un raccourci ; la liste complète se trouve dans [Raccourcis clavier](keyboard-shortcuts.md),
et *Aide ▸ Raccourcis clavier* affiche la même liste dans l’application. Chaque menu possède aussi des touches
d’accès : appuyez sur **Alt**, puis sur la lettre soulignée.

Dès que vous vous déplacez au clavier (Tab, F6, une touche d’accès), un **anneau** montre où se trouve le
focus : dans la couleur du texte du thème, avec un trait de la couleur de fond à l’intérieur, pour qu’il
ressorte dans tous les thèmes, Contraste élevé compris. Il suit le focus jusqu’à ce que vous cliquiez : la
souris ne le fait donc jamais apparaître.

**F6** passe d’une partie de la fenêtre à l’autre, comme dans d’autres applications Windows : les boutons de
page, la liste des notes, la note et le panneau des liens (sur les autres pages, les boutons et la page). À
chaque fois, il revient là où vous étiez dans cette partie ; Shift+F6 va dans l’autre sens.

Dans le texte de la note, Tab met en retrait, et dans la carte mentale il ajoute une idée : **Ctrl+Tab** est
donc le moyen d’avancer. Il passe à l’onglet suivant de la note (*Note*, *Carte mentale*, *Cartes mémoire*),
et Ctrl+Shift+Tab au précédent. Dans la carte mentale, les touches fléchées passent d’une idée à l’autre et la
**touche Menu** ouvre le menu de l’idée sélectionnée, où vous la reliez à une note.

Si vous préférez que Tab avance toujours, activez **Tab passe au contrôle suivant** dans
*Options ▸ Accessibilité* : Tab et Shift+Tab quittent alors le texte de la note et la carte mentale comme
n’importe quel autre contrôle. **Inser** ajoute une idée à la carte dans les deux cas.

## Basse vision

**Taille de l’interface**, dans *Options ▸ Accessibilité*, agrandit ensemble le texte, les icônes et les
boutons, de 100 à 200 %, pour que rien ne soit coupé. Elle s’applique au prochain démarrage de ZettelApp. Sur
*Utiliser le paramètre du système*, elle suit *Paramètres ▸ Accessibilité ▸ Taille du texte* de Windows.

Quatre autres réglages se trouvent dans *Options ▸ Général* :

- **Thème de l’application ▸ Contraste élevé** : des couleurs franches et unies pour le texte, les bordures et
  l’accent, dans la famille sombre. Les autres thèmes (Clair, Sombre, Noir OLED) acceptent aussi des couleurs
  personnalisées. *Couleurs à contraste élevé* dans *Options ▸ Accessibilité* est le même interrupteur. Avec
  le thème sur *Utiliser le paramètre du système*, ZettelApp suit un thème de contraste de Windows dans les
  propres couleurs de ce thème : *Désert* reste clair et *Ciel nocturne* sombre, et l’application change avec
  lui.
- **Taille du texte de l’éditeur** : de 9 à 20 pt pour l’éditeur, l’aperçu et le mode lecture.
- **Police du texte de l’éditeur** : toute police installée sur l’ordinateur, pour les trois mêmes ;
  *Valeur par défaut du thème* revient à celle du thème. La liste des polices dans la barre d’outils au-dessus du titre la change aussi. Sur le téléphone, le
  bouton de police de la barre de mise en forme propose Avec empattements, Chasse fixe et Manuscrite.
- **Interligne** et **Espace entre les paragraphes** : des pourcentages qui aèrent le texte du mode lecture
  sans changer la taille du texte.

La palette catégorielle utilisée pour les clusters et les groupes de tags a été vérifiée pour les déficiences
courantes de la vision des couleurs, dans les deux thèmes, et chaque groupe est nommé dans la légende du
graphe : la couleur n’est donc jamais le seul moyen de distinguer les groupes.

Avec les *Effets d’animation* de Windows désactivés (ou *Réduire les animations* sur d’autres bureaux), le
contour qui indique le chemin dans l’aventure reste fixe au lieu de pulser. Rien d’autre ne bouge sans que
vous le demandiez : le graphe 3D ne tourne et la diffusion ne se joue qu’à partir de leurs propres boutons.
