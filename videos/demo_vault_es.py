"""The demo vault of the Spanish video: the same Kasten as tools/demo_vault.py, in Spanish.

Used by capture.py when ZETTELAPP_VIDEO_LOCALE=es. The link-type tokens (supports::,
related::…) stay as the type ids: the app accepts them in every language, and its own
Spanish help text lists them that way.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from zettelapp.core.models import Flashcard
from zettelapp.core.storage import Vault

NOTES = [
    # (title, tags, body)
    (
        "Repetición espaciada",
        ["aprendizaje", "memoria"],
        "Repasar el material en **intervalos crecientes** lo lleva a la memoria a largo "
        "plazo con mucho menos "
        "esfuerzo que la práctica masiva. Funciona porque cada recuperación ocurre justo "
        "antes del olvido.\n\n"
        "supports:: [[Curva del olvido]]\n\nQ: ¿Por qué espaciar los repasos?\nA: Cada "
        "recuperación esfuerzo "
        "justo antes del olvido fortalece la memoria más que una fácil.",
    ),
    (
        "Curva del olvido",
        ["memoria", "psicología"],
        "Ebbinghaus mostró que la retención decae aproximadamente de forma exponencial "
        "si la información no se "
        "repasa. La curva se aplana tras cada repaso logrado.\n\n{{c1::Hermann "
        "Ebbinghaus}} la midió con "
        "sílabas sin sentido.",
    ),
    (
        "Recuerdo activo",
        ["aprendizaje", "memoria"],
        "Examinarte (práctica de recuperación) produce recuerdos más fuertes que la "
        "relectura. Cerrar el libro y "
        "explicar una idea es un examen.\n\nextends:: [[Repetición espaciada]]",
    ),
    (
        "Intercalado",
        ["aprendizaje"],
        "Mezclar distintos tipos de problemas durante la práctica se siente más difícil "
        "pero mejora la "
        "transferencia, porque quien aprende debe elegir una estrategia cada vez.\n\nsupports:: "
        "[[Dificultades deseables]]",
    ),
    (
        "Dificultades deseables",
        ["aprendizaje", "psicología"],
        "El término de Bjork para condiciones que ralentizan el progreso aparente pero "
        "mejoran la retención a "
        "largo plazo: espaciado, intercalado, examen y variar las condiciones.",
    ),
    (
        "Ilusión de competencia",
        ["aprendizaje", "psicología"],
        "La relectura y el resaltado crean fluidez que confundimos con dominio. "
        "contradicts:: [[Releer notas]]",
    ),
    (
        "Releer notas",
        ["aprendizaje"],
        "Releer se siente productivo pero sobre todo construye reconocimiento, no recuerdo.",
    ),
    (
        "Interrogación elaborativa",
        ["aprendizaje"],
        "Preguntarse *por qué* un dato es verdad lo conecta con el conocimiento previo y "
        "mejora la retención. "
        "example:: [[Técnica Feynman]]",
    ),
    (
        "Técnica Feynman",
        ["aprendizaje", "escritura"],
        "Explica la idea con palabras sencillas como si enseñaras a un principiante; los "
        "huecos de la "
        "explicación revelan huecos de comprensión.",
    ),
    (
        "Notas atómicas",
        ["zettelkasten", "escritura"],
        "Una idea por nota. Las notas atómicas se pueden enlazar y reutilizar en muchos "
        "contextos, y eso es lo "
        "que hace generativo a un Zettelkasten.\n\npart_of:: [[Método Zettelkasten]]",
    ),
    (
        "Método Zettelkasten",
        ["zettelkasten"],
        "El fichero de Niklas Luhmann: una red de notas pequeñas con identificadores "
        "únicos y enlaces "
        "explícitos. El pensamiento ocurre siguiendo y creando enlaces.",
    ),
    (
        "Enlazar notas",
        ["zettelkasten", "escritura"],
        "Un enlace debería decir *por qué* dos ideas van juntas. Los enlaces con tipo "
        "(supports, contradicts, "
        "extends) lo hacen explícito.\n\npart_of:: [[Método Zettelkasten]]",
    ),
    (
        "Notas de lectura",
        ["zettelkasten", "lectura"],
        "Notas breves, con tus palabras, sobre una fuente, escritas mientras lees. "
        "Alimentan las notas "
        "permanentes.\n\npart_of:: [[Método Zettelkasten]]",
    ),
    (
        "Notas permanentes",
        ["zettelkasten", "escritura"],
        "Notas autocontenidas escritas para tu yo futuro, enlazadas en la "
        "red.\n\nextends:: [[Notas de lectura]]",
    ),
    (
        "Escribir es pensar",
        ["escritura"],
        "Escribir exterioriza el pensamiento, y eso permite examinarlo y mejorarlo. "
        "supports:: [[Técnica Feynman]]",
    ),
    (
        "Resumen progresivo",
        ["escritura", "lectura"],
        "Resalta por capas: pon en negrita los pasajes clave y luego resalta lo mejor de "
        "ellos, para que las "
        "notas sigan siendo ojeables.",
    ),
    (
        "Trabajo profundo",
        ["productividad"],
        "Largos tramos de concentración sin distracciones producen más resultado valioso "
        "que el tiempo fragmentado.",
    ),
    (
        "Residuo de atención",
        ["productividad", "psicología"],
        "Cambiar de tarea deja parte de la atención en la anterior, lo que baja el "
        "rendimiento. supports:: "
        "[[Trabajo profundo]]",
    ),
    (
        "Bloques de tiempo",
        ["productividad"],
        "Asigna un bloque fijo de tiempo a cada tarea; el límite frena el perfeccionismo "
        "y protege la "
        "concentración.",
    ),
    (
        "Técnica Pomodoro",
        ["productividad"],
        "Trabaja 25 minutos y toma un descanso breve. example:: [[Bloques de tiempo]]",
    ),
    (
        "Estado de flujo",
        ["productividad", "psicología"],
        "Inmersión total en una tarea exigente ajustada a tu nivel. related:: [[Trabajo profundo]]",
    ),
    (
        "Falsabilidad",
        ["ciencia", "filosofía"],
        "Popper: una teoría es científica si alguna observación podría demostrar que "
        "está equivocada.",
    ),
    (
        "Sesgo de confirmación",
        ["psicología", "ciencia"],
        "Favorecemos la evidencia que confirma lo que ya creemos. contradicts:: [[Falsabilidad]]",
    ),
    (
        "Navaja de Occam",
        ["ciencia", "filosofía"],
        "Prefiere la explicación más simple que da cuenta de la evidencia.",
    ),
    (
        "Razonamiento bayesiano",
        ["ciencia", "estadística"],
        "Actualiza tus creencias en proporción a la evidencia: posterior ∝ verosimilitud "
        "× previa. Los "
        "clasificadores Naive Bayes suponen rasgos independientes dada la clase.",
    ),
    (
        "Falacia de la tasa base",
        ["estadística", "psicología"],
        "Ignorar lo frecuente que es algo al juzgar probabilidades. extends:: "
        "[[Razonamiento bayesiano]]",
    ),
    (
        "Distancia de Levenshtein",
        ["estadística", "informática"],
        "El número mínimo de inserciones, borrados y sustituciones que convierte una "
        "cadena en otra.",
    ),
    (
        "Análisis semántico latente",
        ["informática", "estadística"],
        "SVD truncada de una matriz término-documento: los documentos que usan palabras "
        "relacionadas acercan "
        "sus posiciones.",
    ),
]

MINDMAP = {
    "text": "Aprendizaje que perdura",
    "children": [
        {
            "text": "Espaciado",
            "children": [
                {"text": "Curva del olvido", "children": []},
                {"text": "Calendarios de repaso", "children": []},
            ],
        },
        {
            "text": "Recuperación",
            "children": [
                {"text": "Recuerdo activo", "children": []},
                {"text": "Tarjetas de estudio", "children": []},
            ],
        },
        {
            "text": "Dificultad",
            "children": [
                {"text": "Intercalado", "children": []},
                {"text": "Práctica variada", "children": []},
            ],
        },
        {
            "text": "Significado",
            "children": [
                {"text": "Elaboración", "children": []},
                {"text": "Explícalo de forma simple", "children": []},
            ],
        },
    ],
}


def build_demo_es(vault: Vault) -> dict[str, str]:
    """Fill *vault* with the demo notes, in Spanish; returns {title: id}."""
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
        if title == "Repetición espaciada":
            note.mindmap = MINDMAP
            note.url = "https://es.wikipedia.org/wiki/Repetición_espaciada"
        vault.save_note(note)
    extra = [
        ("Repetición espaciada", "Recuerdo activo", "related"),
        ("Trabajo profundo", "Estado de flujo", "related"),
        ("Notas atómicas", "Enlazar notas", "supports"),
        ("Intercalado", "Recuerdo activo", "related"),
        ("Razonamiento bayesiano", "Sesgo de confirmación", "related"),
        ("Falsabilidad", "Navaja de Occam", "related"),
        ("Análisis semántico latente", "Distancia de Levenshtein", "related"),
        ("Ilusión de competencia", "Recuerdo activo", "supports"),
        ("Bloques de tiempo", "Trabajo profundo", "supports"),
    ]
    for a, b, t in extra:
        vault.add_link(ids[a], ids[b], t)
    vault.save_card(
        Flashcard(
            None,
            ids["Recuerdo activo"],
            "¿Qué es la práctica de recuperación?",
            "Recordar información desde la memoria, por ejemplo autoexaminándose.",
        )
    )
    vault.save_card(
        Flashcard(
            None,
            ids["Razonamiento bayesiano"],
            "La regla de Bayes en palabras",
            "La probabilidad posterior es proporcional a la verosimilitud por la "
            "probabilidad previa.",
        )
    )
    return ids
