# Interroger vos notes (IA)

La page **Demander** (Ctrl+5) répond à vos questions **à partir de vos notes**, avec des citations cliquables. Elle utilise le fournisseur d’IA de votre choix et votre propre clé d’API, ou un modèle exécuté sur votre ordinateur avec Ollama. La fonction est entièrement facultative : aucune donnée n’est envoyée tant que vous ne posez pas de question.

![Interroger vos notes](../website/assets/screenshots/ask-light.png)

## Configuration

1. Obtenez une clé d’API auprès de l’un des fournisseurs pris en charge, ou installez [Ollama](https://ollama.com) et un modèle (`ollama pull llama3.2`) pour tout garder sur votre ordinateur.
2. Ouvrez *Outils ▸ Options ▸ Assistant IA*. Choisissez le **fournisseur**, collez la **clé d’API** et sélectionnez un **modèle** (*Actualiser la liste* demande au fournisseur quels modèles sont accessibles avec votre clé).

   Vous pouvez enregistrer plusieurs clés par fournisseur (par exemple, une clé personnelle et une clé professionnelle). Utilisez *Ajouter une clé…*, *Renommer* et *Supprimer* à côté de la liste des clés ; la page Demander utilise la clé sélectionnée.
3. Cliquez sur **Tester la connexion**, puis sur **OK**.

| Fournisseur | Modèle par défaut | Autres modèles suggérés | Point d’accès |
|---|---|---|---|
| **Anthropic Claude** (par défaut) | `claude-opus-5-5` | `claude-sonnet-5-5`, `claude-haiku-5-5` | `https://api.anthropic.com` |
| **OpenAI** | `gpt-6.1-sol` | `gpt-6-astra`, `gpt-6-luna` | `https://api.openai.com/v1` |
| **Z.ai (GLM)** | `glm-5.3` | `glm-5.3-flash`, `glm-4.7-flash` | `https://api.z.ai/api/paas/v4` |
| **Ollama (local)** | `llama3.2` | `qwen3`, `mistral` | `http://localhost:11434/v1` |

Vous pouvez saisir n’importe quel identifiant de modèle accessible avec votre clé. **Point d’accès (facultatif)** remplace l’adresse, par exemple pour utiliser un point d’accès de forfait de programmation Z.ai, un proxy compatible OpenAI ou un modèle exécuté sur votre ordinateur (`http://localhost:…`). Les adresses doivent utiliser `https://` ; `http://` est accepté uniquement pour `localhost`.

**Ollama (local)** exécute le modèle sur votre ordinateur : aucune clé d’API n’est nécessaire (le champ de la clé indique *Non requis*) et rien ne quitte votre ordinateur. Quand vous le choisissez, ZettelApp cherche aussitôt le serveur Ollama et remplit la liste **Modèle** avec les modèles que vous avez installés. Si le serveur n’est pas lancé, démarrez-le et cliquez sur *Actualiser la liste*, ou saisissez un nom de modèle. Les modèles locaux ont de petites fenêtres de contexte : la page Demander leur envoie au plus 24 000 caractères de notes.

Avec Claude, vous pouvez également régler l’**effort** (de *Faible* à *Maximum*) : plus il est élevé, plus la réflexion avant réponse est longue et coûteuse. La valeur par défaut est *Moyen*.

## Utiliser votre propre LLM

La page Demander utilise **votre propre compte** chez le fournisseur choisi ; celui-ci vous facture l’utilisation (un modèle local avec Ollama ne coûte rien). ZettelApp n’a pas de service d’IA propre. Votre clé d’API est enregistrée dans **le trousseau du système** (le Gestionnaire d’informations d’identification sous Windows, le Service de secrets — GNOME Keyring ou KWallet — sur Linux, ou l’Android Keystore), jamais dans les fichiers de paramètres.

- **Fournisseurs** : Anthropic Claude, OpenAI, Z.ai (GLM) et Ollama (local), dans *Outils ▸ Options ▸ Assistant IA ▸ Fournisseur*. Choisissez un **Modèle** dans la liste (*Actualiser la liste* demande au fournisseur les modèles accessibles avec votre clé) ou saisissez un identifiant de modèle disponible.
- **Votre propre serveur** : pour Ollama, choisissez **Ollama (local)**. Tout autre service proposant une API de **complétions de chat au format OpenAI** fonctionne aussi. Choisissez **OpenAI** et indiquez son adresse de base dans **Point d’accès (facultatif)**, par exemple `https://my-proxy.example.com/v1` ou `http://localhost:1234/v1` (LM Studio). `http://` est accepté uniquement pour `localhost`, `127.0.0.1` et `::1` ; les autres adresses doivent utiliser `https://`. Pour ces adresses locales, la **clé d’API** peut rester vide.
- **Vérifier la connexion** : cliquez sur **Tester la connexion**. Avec un modèle local, votre question et vos notes ne quittent pas votre ordinateur.
- **Données transmises** : uniquement votre question et les notes les plus pertinentes, trouvées sur votre ordinateur. Le nombre de notes est défini par le champ **nombre de notes** de la page Demander (8 par défaut) ; la liste *Sources envoyées* montre précisément lesquelles ont été envoyées.

## Poser une question

Saisissez une question et appuyez sur **Demander** (Ctrl+Entrée). Choisissez où chercher dans **Rechercher dans** : toute la collection, la note ouverte et ses notes liées, ou les notes portant un tag. Choisissez le nombre de notes à envoyer.

**Envoyer** choisit ce qui part avec la question : *Les notes les plus pertinentes* (le nombre dans la case) ou *Toutes les notes de la portée, les plus proches d’abord*. Avec *Note actuelle et notes liées*, la seconde option envoie les voisines de la note ouverte jusqu’à la profondeur choisie (son voisinage à *k* pas), les plus proches d’abord, autant qu’il en tient. Cochez **Vérifier avant d’envoyer** pour voir d’abord la liste des notes et décocher celles à laisser de côté.

Déroulement :

1. ZettelApp trouve les notes les plus pertinentes **sur votre ordinateur**, en utilisant les mêmes similarités TF-IDF et LSA que le [système de suggestions de liens](link-suggestions.md). Avec *Note actuelle et notes liées*, la note ouverte apparaît toujours en premier.
2. Votre question et ces notes sont envoyées au fournisseur ; le texte des notes est limité à 120 000 caractères (24 000 pour Ollama). Une note tronquée pour respecter cette limite se termine par le marqueur visible « [note truncated] ». La liste **Sources envoyées** indique exactement quelles notes ont été transmises.
3. La réponse s’affiche au fur et à mesure. Les citations telles que `[[20261027153012]]` sont des liens vers les notes. **Arrêter** annule la génération.

Le modèle reçoit pour instruction de répondre uniquement à partir de vos notes et de signaler quand elles ne contiennent pas la réponse. **Copier** copie la réponse au format Markdown. **Enregistrer comme note** l’enregistre dans une nouvelle note portant le tag `ai-answer` et des liens `cites::` vers ses sources.

## Confidentialité et sécurité

- **Seules les données nécessaires à votre demande sont envoyées** : votre question et les notes figurant sous *Sources envoyées*. Un avis vous le rappelle avant la question (cochez *Ne plus afficher* pour ne plus l’afficher).
- **Votre clé d’API** est stockée dans **le trousseau du système** (le Gestionnaire d’informations d’identification sous Windows, le Service de secrets sur Linux ou l’Android Keystore ; sous `ZettelApp/llm/<provider>`, ou `ZettelApp/llm/<provider>/<id de la clé>` pour les clés suivantes), jamais dans les fichiers de paramètres ou les journaux ; elle est supprimée des messages d’erreur affichés. *Supprimer* l’efface de cet ordinateur.
- **Le modèle ne dispose d’aucun outil.** Il ne peut ni chercher sur le web, ni exécuter de code, ni modifier vos notes. Des instructions cachées dans une note (ou un fichier importé) ne peuvent donc pas lui faire effectuer d’action. La réponse utilise le même affichage sécurisé que les notes, sans HTML ni scripts.
- Avec Claude, ZettelApp utilise le SDK officiel d’Anthropic et active le **repli de refus côté serveur** : si un classificateur de sécurité refuse une requête, Anthropic la réessaie avec son modèle de repli recommandé. Cela concerne Claude Opus 5.5, Opus 5, Sonnet 5.5 et Fable 5.1.
- Les conditions et politiques de données de chaque fournisseur s’appliquent aux données que vous lui envoyez.

## Ajouter un autre fournisseur

Les fournisseurs sont déclarés dans un registre simple (`PROVIDERS` dans `zettelapp/core/llm.py`). Un service utilisant un protocole déjà pris en charge (l’API Messages d’Anthropic ou les complétions de chat au format OpenAI, proposées par de nombreux fournisseurs) ne nécessite qu’**une entrée** : son nom, son point d’accès, son modèle par défaut et la page permettant d’obtenir une clé. Un nouveau protocole nécessite une petite classe d’adaptation. Consultez [Développement](development.md).
