# Foire aux questions

### ZettelApp est-il gratuit ?

Oui. Il est gratuit et open source, publié dans le domaine public sous licence [The Unlicense](https://github.com/DutraIRS/ZettelApp/blob/main/LICENSE). La fonction d’IA facultative utilise votre propre clé d’API ; le fournisseur vous facture directement.

### Comment soutenir ZettelApp ?

Merci de poser la question ! Vous pouvez soutenir ZettelApp sur [Ko-fi](https://ko-fi.com/dutrairs). Les sponsors sont remerciés dans les notes de version. Signaler des bogues, améliorer la documentation et faire connaître ZettelApp sont également utiles.

### Internet est-il nécessaire ?

Non. Tout fonctionne hors ligne. Internet n’est utilisé que pour une petite vérification des mises à jour au démarrage (désactivable), lorsque vous posez une question dans la page **Demander** et lorsque vous ouvrez un lien. Consultez [Confidentialité et sécurité](privacy-and-security.md).

### ZettelApp recherche-t-il les mises à jour ?

Oui, une fois au démarrage : une seule requête récupère un petit fichier sur le site du projet, sans aucune information vous concernant ou concernant vos notes. Si une nouvelle version existe, une notification apparaît en bas à droite. Sous Windows, elle apparaît une fois que le Microsoft Store propose la nouvelle version, ce qui peut prendre de quelques heures à trois jours ouvrés après sa sortie. Désactivez-la avec *Outils ▸ Options ▸ Général ▸ Rechercher des mises à jour au démarrage de ZettelApp*, ou avec **Ne pas rechercher les mises à jour** dans la notification. Consultez [Bien démarrer](getting-started.md#mises-à-jour).

### À quoi sert l’interrupteur MCP dans la barre d’état ?

Il permet aux assistants d’IA tels que Claude Desktop ou Claude Code d’utiliser vos notes par l’intermédiaire de [MCP](mcp-server.md). Il est **désactivé à chaque démarrage de ZettelApp**. Tant qu’il est désactivé, ou que ZettelApp est fermé, les assistants ne peuvent pas accéder à vos notes. Après l’activation, reconnectez ZettelApp dans votre client MCP (ou redémarrez ce client).

### Puis-je utiliser un modèle sur mon ordinateur ?

Oui. Installez [Ollama](https://ollama.com) et un modèle, puis dans *Outils ▸ Options ▸ Assistant IA* choisissez **Ollama (local)** : aucune clé d’API n’est nécessaire, et la liste des modèles affiche ceux que vous avez installés. Pour un autre serveur local, comme LM Studio, choisissez **OpenAI** et définissez **Point d’accès** sur son adresse, par exemple `http://localhost:1234/v1`. Consultez [Utiliser votre propre LLM](ai-assistant.md#utiliser-votre-propre-llm).

### Où sont mes notes ?

Dans votre dossier de coffre, par défaut **Documents\ZettelApp** : une base de données `zettel.db` et un dossier `assets`. *Fichier ▸ Afficher le coffre dans le gestionnaire de fichiers* l’ouvre.

### Puis-je utiliser OneDrive, Dropbox ou Google Drive ?

Oui. Pour utiliser les mêmes notes sur plusieurs ordinateurs, donnez à chacun sa propre copie du coffre et synchronisez-les via le dossier synchronisé avec *Outils ▸ Synchroniser avec un dossier synchronisé…* : consultez [Synchroniser entre appareils](export-import.md#synchroniser-entre-appareils). Vous pouvez aussi placer le coffre lui-même dans un dossier synchronisé (*Fichier ▸ Nouveau coffre…*), à condition de fermer ZettelApp sur un ordinateur avant d’ouvrir le coffre sur un autre : deux ordinateurs qui écrivent simultanément dans la même base de données risquent de créer des conflits.

### Comment transférer mes données sur un autre ordinateur ?

Copiez le dossier du coffre, ou utilisez *Fichier ▸ Exporter…* ▸ **Archive ZettelApp**, puis importez l’archive sur l’autre ordinateur. Pour continuer à travailler sur les deux, copiez le dossier et [synchronisez-les](export-import.md#synchroniser-entre-appareils) : une archive importée devient un coffre distinct.

### Puis-je utiliser mon coffre Obsidian ?

Oui. *Fichier ▸ Importer un dossier Markdown…* importe les fichiers Markdown avec leur front matter, leurs `#tags`, `[[liens]]` et images. Vos fichiers Obsidian ne sont pas modifiés. Dans l’autre sens, exportez en **Fichiers Markdown** et ouvrez le dossier dans Obsidian.

### Pourquoi les identifiants « Zettel » ressemblent-ils à 20261027153012 ?

Chaque note reçoit un identifiant permanent correspondant à son heure de création (année, mois, jour, heure, minute, seconde). Les titres peuvent changer, pas les identifiants : les liens basés sur un identifiant ne se brisent donc jamais. Vous avez rarement besoin de les consulter.

### Quelle différence entre un lien dans le texte et un lien dans le panneau latéral ?

Les deux sont de vrais liens. Les `[[liens]]` du texte font partie de votre rédaction et sont supprimés si vous les effacez du texte. Les liens ajoutés avec **Ajouter un lien…** ou en acceptant une suggestion ne figurent pas dans le texte. Vous pouvez modifier leur type, inverser leur sens ou les supprimer dans le panneau latéral.

### Pourquoi une suggestion indique-t-elle seulement « 18 % · possible » ?

Il s’agit de l’estimation honnête du modèle concernant la probabilité que vous reliiez les deux notes. Dans un coffre récent ou peu fourni, la plupart des paires de notes ne sont pas liées ; même les bonnes suggestions commencent donc avec un score modeste. Le classement compte davantage, et les estimations s’améliorent à mesure que vous créez des liens et ignorez des suggestions. Consultez [Suggestions de liens](link-suggestions.md).

### L’application fonctionne-t-elle sur macOS ou Linux ?

Linux, oui : les bureaux 64 bits (X11 ou Wayland) disposent d’un `.deb` pour Debian, Ubuntu et Mint et d’un `.tar.gz` portable pour toute autre distribution ; voir [Bien démarrer](getting-started.md). macOS n’est pas pris en charge.

### Existe-t-il une application pour téléphone ?

Oui, pour Android 8.0 ou version ultérieure, sur [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp). Elle se synchronise avec l’ordinateur via un dossier partagé ou en Wi-Fi ; voir [ZettelApp sur Android](android.md). Il n’existe pas d’application pour iPhone.

### L’application est-elle disponible dans d’autres langues ?

Oui. L’installateur et l’application sont traduits en espagnol, portugais (Brésil), français, allemand, italien, russe, chinois simplifié, japonais, coréen et arabe. Par défaut, l’application suit la langue de votre système ; vous pouvez la modifier dans *Options*. Les textes non traduits s’affichent en anglais.

### Comment désinstaller l’application et qu’adviendra-t-il de mes données ?

Sous Windows, utilisez *Paramètres ▸ Applications ▸ Applications installées ▸ ZettelApp ▸ Désinstaller*. Le programme de désinstallation propose l’option **Supprimer aussi mes paramètres et données ZettelApp**, décochée par défaut. Si vous la cochez, elle supprime les préférences, les clés d’API enregistrées, les journaux, le cache et les sauvegardes automatiques, **ainsi que toutes vos notes** (bases de données et pièces jointes des coffres). Si elle reste décochée, vos notes sont conservées. Sous Linux, supprimez le paquet (`sudo apt remove zettelapp`, ou désinstallez-le depuis votre logithèque) ; vos notes et vos paramètres dans `~/.config/ZettelApp` restent en place tant que vous ne les supprimez pas vous-même. Pour la version portable, supprimez son dossier ; les préférences se trouvent dans le registre sous `HKEY_CURRENT_USER\Software\ZettelApp` sous Windows, ou dans `~/.config/ZettelApp/ZettelApp.conf` sous Linux, et les journaux et sauvegardes dans `%LOCALAPPDATA%\ZettelApp` sous Windows, ou `~/.local/share/ZettelApp` sous Linux.

### Un problème est survenu. Où trouver les journaux ?

Dans `%LOCALAPPDATA%\ZettelApp\Logs` sous Windows, ou `~/.local/share/ZettelApp/Logs` sous Linux. Veuillez joindre la partie pertinente lorsque vous [signalez un problème](https://github.com/DutraIRS/ZettelApp/issues). Vérifiez d’abord qu’elle ne contient aucune information privée.
