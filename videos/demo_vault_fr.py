"""The demo vault of the French video: the same Kasten as tools/demo_vault.py, in French.

Used by capture.py when ZETTELAPP_VIDEO_LOCALE=fr. The link-type tokens (supports::,
related::…) stay as the type ids: the app accepts them in every language, and its own
help text lists them that way.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from zettelapp.core.models import Flashcard
from zettelapp.core.storage import Vault

NOTES = [
    # (title, tags, body)
    (
        "Répétition espacée",
        ["apprentissage", "mémoire"],
        "Réviser le matériel à des **intervalles croissants** le transmet à la mémoire à "
        "long terme avec bien "
        "moins d'effort que la pratique massive. Cela marche parce que chaque rappel "
        "arrive juste avant "
        "l'oubli.\n\nsupports:: [[Courbe de l'oubli]]\n\nQ: Pourquoi espacer les "
        "révisions ?\nA: Chaque rappel "
        "efficace juste avant l'oubli renforce la mémoire plus qu'un rappel facile.",
    ),
    (
        "Courbe de l'oubli",
        ["mémoire", "psychologie"],
        "Ebbinghaus a montré que la rétention décroît à peu près exponentiellement sans "
        "révisions. La courbe "
        "s'aplatit après chaque révision réussie.\n\n{{c1::Hermann Ebbinghaus}} l'a "
        "mesurée avec des syllabes "
        "sans sens.",
    ),
    (
        "Rappel actif",
        ["apprentissage", "mémoire"],
        "Se tester (pratique de rappel) produit des souvenirs plus forts que la "
        "relecture. Fermer le livre et "
        "expliquer une idée est un test.\n\nextends:: [[Répétition espacée]]",
    ),
    (
        "Entrelacement",
        ["apprentissage"],
        "Mélanger des problèmes de différents types pendant la pratique semble plus "
        "difficile mais améliore le "
        "transfert, car l'apprenant doit choisir une stratégie à chaque fois.\n\nsupports:: "
        "[[Difficultés désirables]]",
    ),
    (
        "Difficultés désirables",
        ["apprentissage", "psychologie"],
        "Le terme de Bjork pour des conditions qui ralentissent le progrès apparent mais "
        "améliorent la rétention "
        "à long terme : l'espacement, l'entrelacement, le test et la variation des conditions.",
    ),
    (
        "Illusion de compétence",
        ["apprentissage", "psychologie"],
        "La relecture et le surlignage créent une fluidité que nous confondons avec la "
        "maîtrise. contradicts:: "
        "[[Relire ses notes]]",
    ),
    (
        "Relire ses notes",
        ["apprentissage"],
        "Relier semble productif mais construit surtout de la reconnaissance, pas du rappel.",
    ),
    (
        "Interrogation élaborée",
        ["apprentissage"],
        "Se demander *pourquoi* un fait est vrai le relie au savoir antérieur et "
        "améliore la rétention. "
        "example:: [[Technique Feynman]]",
    ),
    (
        "Technique Feynman",
        ["apprentissage", "écriture"],
        "Expliquez l'idée en mots simples comme si vous enseigniez à un débutant ; les "
        "trous de l'explication "
        "révèlent les trous de compréhension.",
    ),
    (
        "Notes atomiques",
        ["zettelkasten", "écriture"],
        "Une idée par note. Les notes atomiques peuvent être liées et réutilisées dans "
        "beaucoup de contextes, et "
        "c'est ce qui rend un Zettelkasten génératif.\n\npart_of:: [[Méthode Zettelkasten]]",
    ),
    (
        "Méthode Zettelkasten",
        ["zettelkasten"],
        "Le fichier de Niklas Luhmann : un réseau de petites notes avec des identifiants "
        "uniques et des liens "
        "explicites. La pensée se fait en suivant et en créant des liens.",
    ),
    (
        "Relier ses notes",
        ["zettelkasten", "écriture"],
        "Un lien devrait dire *pourquoi* deux idées vont ensemble. Les liens typés "
        "(supports, contradicts, "
        "extends) le rendent explicite.\n\npart_of:: [[Méthode Zettelkasten]]",
    ),
    (
        "Notes de lecture",
        ["zettelkasten", "lecture"],
        "De brèves notes, avec vos mots, sur une source, écrites pendant la lecture. "
        "Elles nourrissent les notes "
        "permanentes.\n\npart_of:: [[Méthode Zettelkasten]]",
    ),
    (
        "Notes permanentes",
        ["zettelkasten", "écriture"],
        "Des notes autonomes écrites pour votre futur vous, liées au "
        "réseau.\n\nextends:: [[Notes de lecture]]",
    ),
    (
        "Écrire c'est penser",
        ["écriture"],
        "Écrire extériorise la pensée, ce qui permet de l'examiner et de l'améliorer. "
        "supports:: [[Technique Feynman]]",
    ),
    (
        "Résumé progressif",
        ["écriture", "lecture"],
        "Surlignez par couches : mettez en gras les passages clés, puis surlignez le "
        "meilleur d'entre eux, pour "
        "que les notes restent balayables d'un œil.",
    ),
    (
        "Travail profond",
        ["productivité"],
        "De longues plages de concentration sans distraction produisent plus de résultat "
        "utile que le temps "
        "fragmenté.",
    ),
    (
        "Résidu d'attention",
        ["productivité", "psychologie"],
        "Changer de tâche laisse une partie de l'attention sur la précédente, ce qui "
        "abaisse la performance. "
        "supports:: [[Travail profond]]",
    ),
    (
        "Timeboxing",
        ["productivité"],
        "Attribuez un bloc de temps fixe à chaque tâche ; la limite freine le "
        "perfectionnisme et protège la "
        "concentration.",
    ),
    (
        "Technique Pomodoro",
        ["productivité"],
        "Travaillez 25 minutes puis prenez une courte pause. example:: [[Timeboxing]]",
    ),
    (
        "État de flux",
        ["productivité", "psychologie"],
        "Immersion totale dans une tâche exigeante ajustée à votre niveau. related:: "
        "[[Travail profond]]",
    ),
    (
        "Falsifiabilité",
        ["science", "philosophie"],
        "Popper : une théorie est scientifique si quelque observation pourrait la prouver fausse.",
    ),
    (
        "Biais de confirmation",
        ["psychologie", "science"],
        "Nous favorisons l'évidence qui confirme ce que nous croyons déjà. contradicts:: "
        "[[Falsifiabilité]]",
    ),
    (
        "Rasoir d'Occam",
        ["science", "philosophie"],
        "Préférez l'explication la plus simple qui rend compte de l'évidence.",
    ),
    (
        "Raisonnement bayésien",
        ["science", "statistiques"],
        "Mettez à jour vos croyances en proportion de l'évidence : postérieur ∝ "
        "vraisemblance × a priori. Les "
        "classifieurs Naive Bayes supposent des attributs indépendants sachant la classe.",
    ),
    (
        "Sophisme du taux de base",
        ["statistiques", "psychologie"],
        "Ignorer la fréquence de quelque chose en jugeant des probabilités. extends:: "
        "[[Raisonnement bayésien]]",
    ),
    (
        "Distance de Levenshtein",
        ["statistiques", "informatique"],
        "Le nombre minimal d'insertions, de suppressions et de substitutions qui "
        "transforme une chaîne en une "
        "autre.",
    ),
    (
        "Analyse sémantique latente",
        ["informatique", "statistiques"],
        "SVD tronquée d'une matrice terme-document : les documents qui emploient des "
        "mots liés se retrouvent "
        "proches.",
    ),
]

MINDMAP = {
    "text": "Un apprentissage qui dure",
    "children": [
        {
            "text": "Espacement",
            "children": [
                {"text": "Courbe de l'oubli", "children": []},
                {"text": "Calendriers de révision", "children": []},
            ],
        },
        {
            "text": "Rappel",
            "children": [
                {"text": "Rappel actif", "children": []},
                {"text": "Cartes de révision", "children": []},
            ],
        },
        {
            "text": "Difficulté",
            "children": [
                {"text": "Entrelacement", "children": []},
                {"text": "Pratique variée", "children": []},
            ],
        },
        {
            "text": "Sens",
            "children": [
                {"text": "Élaboration", "children": []},
                {"text": "Expliquez-le simplement", "children": []},
            ],
        },
    ],
}


def build_demo_fr(vault: Vault) -> dict[str, str]:
    """Fill *vault* with the demo notes, in French; returns {title: id}."""
    now = datetime.now()
    ids: dict[str, str] = {}
    for i, (title, tags, _) in enumerate(NOTES):
        when = now - timedelta(days=(len(NOTES) - i) * 11, hours=i)
        note = vault.create_note(
            title=title,
            tags=tags,
            note_id=vault.new_note_id(when),
            created=when.astimezone(UTC).isoformat(timespec="seconds"),
        )
        ids[title] = note.id
    for title, _tags, body in NOTES:
        note = vault.get_note(ids[title])
        note.body = body
        if title == "Répétition espacée":
            note.mindmap = MINDMAP
            note.url = "https://fr.wikipedia.org/wiki/Répétition_espacée"
        vault.save_note(note)
    extra = [
        ("Répétition espacée", "Rappel actif", "related"),
        ("Travail profond", "État de flux", "related"),
        ("Notes atomiques", "Relier ses notes", "supports"),
        ("Entrelacement", "Rappel actif", "related"),
        ("Raisonnement bayésien", "Biais de confirmation", "related"),
        ("Falsifiabilité", "Rasoir d'Occam", "related"),
        ("Analyse sémantique latente", "Distance de Levenshtein", "related"),
        ("Illusion de compétence", "Rappel actif", "supports"),
        ("Timeboxing", "Travail profond", "supports"),
    ]
    for a, b, t in extra:
        vault.add_link(ids[a], ids[b], t)
    vault.save_card(
        Flashcard(
            None,
            ids["Rappel actif"],
            "Qu'est-ce que la pratique de rappel ?",
            "Se remémorer une information depuis la mémoire, par exemple en se testant.",
        )
    )
    vault.save_card(
        Flashcard(
            None,
            ids["Raisonnement bayésien"],
            "La règle de Bayes en mots",
            "La probabilité a posteriori est proportionnelle à la vraisemblance fois la "
            "probabilité a priori.",
        )
    )
    return ids
