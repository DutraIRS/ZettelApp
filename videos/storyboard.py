"""The presentation video, beat by beat: what the narrator says and what the screen shows.

Plain data with no dependencies, read by narrate.py (in the TTS environment) and by
compose.py (in the app's environment).

Each beat is one narration line. Its length is the voice's length plus `lead` and `tail`,
so every time inside a beat is a FRACTION of that length (0 = start, 1 = end): edit the
words and the actions stretch with them.

Frames are named "shot/mark" (see capture.py): "write/typed" is the frame marked "typed"
in the "write" shot. Targets ("body", "nav_graph", "sugg_link0"...) are widgets whose
rectangles capture.py records on every frame.

  show:    [(t, "shot/mark", fade_seconds)]          cut (or cross-fade) to a still frame
  play:    [(t0, t1, "shot/from", "shot/to")]         play the captured frames between two marks
  cam:     [(t, target or None, zoom)]                ease the camera to a widget (None = whole
  window)
  spots:   [(t, target or None, "label")]             spotlight a widget with a label (None clears)
  cursor:  [(t, target, click)]                       move the pointer there, arriving at t
  chips:   [(t, "text")]                              small badges that pop in over the window
  wipe:    (t0, t1, "shot/mark")                      wipe diagonally to another frame
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

# "en" (the original) or a translation defined below (Spanish and Portuguese so far).
LOCALE = os.environ.get("ZETTELAPP_VIDEO_LOCALE", "en")
LANG = {"en": "en-us", "es": "es", "pt": "pt-br", "fr": "fr-fr"}[LOCALE]  # Kokoro's language code

TITLE = "ZettelApp in a minute"
SUBTITLE = "Connect your ideas."  # the title card, under the app name
VOICE = "af_heart"  # Kokoro-82M voice (Apache-2.0); af_bella is a brighter alternative
SPEED = 1.08
FPS = 30
SIZE = (1920, 1080)
SENTENCE_GAP = 0.22  # seconds of breath between two sentences of one beat

# What the voice reads instead of the written word (the subtitles keep the written one).
PRONOUNCE = {"ZettelApp": "Zettel App"}


@dataclass
class Beat:
    id: str
    say: str = ""
    kind: str = "app"  # "title", "app" or "end"
    show: list = field(default_factory=list)
    play: list = field(default_factory=list)
    cam: list = field(default_factory=list)
    spots: list = field(default_factory=list)
    cursor: list = field(default_factory=list)
    chips: list = field(default_factory=list)
    wipe: tuple | None = None
    lead: float = 0.2
    tail: float = 0.5


BEATS = [
    Beat(
        "intro",
        "Meet ZettelApp: the free note-taking app that helps you connect your ideas.",
        kind="title",
        lead=1.1,
        tail=0.7,
    ),
    Beat(
        "write",
        "Click New, and write small, atomic notes in Markdown, with a live preview as you type.",
        show=[(0.0, "write/list", 0)],
        cursor=[(0.05, "list", False), (0.17, "new_button", True)],
        play=[(0.2, 0.97, "write/new", "write/body")],
        cam=[(0.0, None, 1), (0.2, "editor", 1.25)],
        spots=[
            (0.12, "new_button", "New note"),
            (0.24, "body", "Markdown editor"),
            (0.62, "preview", "Live preview"),
        ],
        lead=0.3,
    ),
    Beat(
        "link",
        "Give every link a meaning, like supports or contradicts, and ZettelApp "
        "completes the titles for you.",
        play=[(0.0, 0.42, "write/body", "write/popup")],
        show=[(0.66, "write/linked", 0)],
        cam=[(0.0, "caret_line", 1.5), (0.68, "links", 1.5)],
        spots=[
            (0.1, "caret_line", "A typed link"),
            (0.4, "popup", "Title completion"),
            (0.7, "links", "Links and backlinks"),
        ],
        cursor=[(0.62, "popup", True)],
    ),
    Beat(
        "suggest",
        "It even suggests related notes, and learns from every link you accept or dismiss.",
        show=[
            (0.0, "suggest/before", 0.35),
            (0.34, "suggest/why", 0),
            (0.74, "suggest/after", 0.2),
        ],
        cam=[(0.0, "suggestions", 1.45)],
        spots=[
            (0.06, "suggestions", "Suggested links"),
            (0.36, "tooltip", "Why it was suggested"),
            (0.76, "links", "Linked, and the model learns"),
        ],
        cursor=[(0.32, "sugg_title0", False), (0.68, "sugg_link0", True)],
    ),
    Beat(
        "graph",
        "Watch your ideas take shape in a knowledge graph, grouped by meaning.",
        show=[(0.12, "graph/tags", 0.3), (0.55, "graph/clusters", 0.45)],
        cursor=[(0.1, "nav_graph", True), (0.5, "color_by", True)],
        cam=[(0.0, None, 1), (0.6, "canvas", 1.08)],
        spots=[
            (0.07, "nav_graph", "Graph"),
            (0.48, "color_by", "Colour by meaning"),
            (0.72, "legend", "Clusters"),
        ],
    ),
    Beat(
        "graph3d",
        "Or explore it in 3D.",
        play=[(0.1, 1.0, "graph/spin0", "graph/spin1")],
        cursor=[(0.06, "dim3d", True)],
        cam=[(0.0, "canvas", 1.08)],
        spots=[(0.04, "dim3d", "3D view"), (0.45, None, "")],
        tail=1.6,
    ),
    Beat(
        "mindmap",
        "Sketch mind maps right inside your notes.",
        show=[(0.14, "mindmap/note", 0.3), (0.42, "mindmap/map", 0.3)],
        cursor=[(0.1, "nav_notes", True), (0.38, "mindmap_tab", True)],
        cam=[(0.0, None, 1), (0.48, "mindmap", 1.2)],
        spots=[(0.36, "mindmap_tab", "Mind map"), (0.6, None, "")],
        tail=0.9,
    ),
    Beat(
        "review",
        "Turn notes into flashcards, review them with spaced repetition, and sync them with Anki.",
        show=[
            (0.07, "review/home", 0.3),
            (0.27, "review/question", 0.25),
            (0.46, "review/answer", 0.15),
            (0.77, "review/home", 0.3),
        ],
        cursor=[
            (0.05, "nav_review", True),
            (0.25, "start_review", True),
            (0.44, "show_answer", True),
            (0.75, "nav_review", True),
        ],
        cam=[(0.0, None, 1), (0.27, "prompt", 1.3), (0.46, "grades", 1.25), (0.77, None, 1)],
        spots=[
            (0.08, "due", "Due today"),
            (0.48, "grades", "Spaced repetition"),
            (0.78, "anki", "Anki sync"),
        ],
    ),
    Beat(
        "ask",
        "Ask your notes a question, and get answers that cite your sources.",
        show=[(0.05, "ask/empty", 0.3)],
        play=[(0.07, 0.3, "ask/empty", "ask/typed"), (0.36, 0.8, "ask/sent", "ask/answered")],
        cursor=[(0.04, "nav_ask", True), (0.34, "ask_button", True)],
        cam=[(0.0, None, 1)],
        spots=[
            (0.08, "question", "Your question"),
            (0.4, "answer", "Answer with citations"),
            (0.72, "sources", "Sources sent"),
        ],
        tail=0.8,
    ),
    Beat(
        "private",
        "Light or dark, it fits right in. It works offline, and keeps your notes private.",
        show=[(0.0, "theme/light", 0.45)],
        wipe=(0.18, 0.42, "theme/dark"),
        cam=[(0.0, None, 0.96)],
        chips=[(0.58, "Works offline"), (0.7, "Private by design"), (0.82, "No account needed")],
        tail=0.7,
    ),
    Beat(
        "outro",
        "ZettelApp is free and open source, for Windows and Linux. Download it today!",
        kind="end",
        lead=0.5,
        tail=3.2,
    ),
]

END_CARD = {
    "title": "ZettelApp",
    "tagline": "Free and open source  ·  Windows and Linux",
    "url": "dutrairs.github.io/ZettelApp",
    "stores": "Microsoft Store  ·  Snap Store  ·  GitHub",
}

# The Spanish pilot: voice picked by ear from the samples in build/samples (em_santa).
SPANISH = {
    "title": "ZettelApp en un minuto",
    "subtitle": "Conecta tus ideas.",
    "voice": "em_santa",
    "say": {
        "intro": "Conoce ZettelApp: la aplicación gratuita de notas que te ayuda a conectar tus "
        "ideas.",
        "write": "Haz clic en Nueva, y escribe notas pequeñas y atómicas en Markdown, con una "
        "vista previa en vivo mientras escribes.",
        "link": "Dale un significado a cada enlace, como apoya o contradice, y ZettelApp "
        "completa los títulos por ti.",
        "suggest": "Hasta sugiere notas relacionadas, y aprende de cada enlace que aceptas o "
        "descartas.",
        "graph": "Mira cómo tus ideas toman forma en un grafo de conocimiento, agrupadas por "
        "significado.",
        "graph3d": "O explóralo en 3D.",
        "mindmap": "Dibuja mapas mentales dentro de tus notas.",
        "review": "Convierte notas en tarjetas de estudio, repásalas con repetición espaciada, y "
        "sincronízalas con Anki.",
        "ask": "Pregunta a tus notas, y recibe respuestas que citan tus fuentes.",
        "private": "Claro u oscuro, encaja a la perfección. Funciona sin conexión, y mantiene tus "
        "notas privadas.",
        "outro": "ZettelApp es libre y de código abierto, para Windows y Linux. ¡Descárgalo hoy!",
    },
    "spots": {  # (beat, target) -> label; targets with no label stay empty
        ("write", "new_button"): "Nueva nota",
        ("write", "body"): "Editor Markdown",
        ("write", "preview"): "Vista previa en vivo",
        ("link", "caret_line"): "Un enlace escrito",
        ("link", "popup"): "Autocompletado de títulos",
        ("link", "links"): "Enlaces y retroenlaces",
        ("suggest", "suggestions"): "Enlaces sugeridos",
        ("suggest", "tooltip"): "Por qué se sugirió",
        ("suggest", "links"): "Enlazadas, y el modelo aprende",
        ("graph", "nav_graph"): "Grafo",
        ("graph", "color_by"): "Colorear por significado",
        ("graph", "legend"): "Grupos",
        ("graph3d", "dim3d"): "Vista 3D",
        ("mindmap", "mindmap_tab"): "Mapa mental",
        ("review", "due"): "Para hoy",
        ("review", "grades"): "Repetición espaciada",
        ("review", "anki"): "Sincronización con Anki",
        ("ask", "question"): "Tu pregunta",
        ("ask", "answer"): "Respuesta con citas",
        ("ask", "sources"): "Fuentes enviadas",
    },
    "chips": {
        "private": ["Funciona sin conexión", "Privado por diseño", "Sin necesidad de cuenta"],
    },
    "end_card": {
        "tagline": "Libre y de código abierto  ·  Windows y Linux",
        "stores": "Microsoft Store  ·  Snap Store  ·  GitHub",
    },
}

if LOCALE == "es":
    TITLE = SPANISH["title"]
    SUBTITLE = SPANISH["subtitle"]
    VOICE = SPANISH["voice"]
    END_CARD.update(SPANISH["end_card"])
    for _beat in BEATS:
        _beat.say = SPANISH["say"].get(_beat.id, _beat.say)
        _beat.spots = [
            (t, target, SPANISH["spots"].get((_beat.id, target), label))
            for t, target, label in _beat.spots
        ]
        if _beat.id in SPANISH["chips"]:
            _beat.chips = [
                (t, text)
                for (t, _), text in zip(_beat.chips, SPANISH["chips"][_beat.id], strict=True)
            ]

# The Portuguese pilot: voice picked by ear from the samples in build/samples (pf_dora).
PORTUGUESE = {
    "title": "ZettelApp em um minuto",
    "subtitle": "Conecte suas ideias.",
    "voice": "pf_dora",
    "say": {
        "intro": "Conheça o ZettelApp: o aplicativo gratuito de notas que ajuda você a conectar "
        "suas ideias.",
        "write": "Clique em Nova, e escreva notas pequenas e atômicas em Markdown, com "
        "pré-visualização ao vivo enquanto escreve.",
        "link": "Dê um significado a cada link, como apoia ou contradiz, e o ZettelApp completa "
        "os títulos para você.",
        "suggest": "Ele até sugere notas relacionadas, e aprende com cada link que você aceita ou "
        "descarta.",
        "graph": "Veja suas ideias tomarem forma em um grafo de conhecimento, agrupadas por "
        "significado.",
        "graph3d": "Ou explore em 3D.",
        "mindmap": "Desenhe mapas mentais dentro das suas notas.",
        "review": "Transforme notas em flashcards, revise com repetição espaçada, e sincronize com "
        "o Anki.",
        "ask": "Pergunte às suas notas, e receba respostas que citam suas fontes.",
        "private": "Claro ou escuro, combina com você. Funciona offline, e mantém suas notas "
        "privadas.",
        "outro": "O ZettelApp é livre e de código aberto, para Windows e Linux. Baixe hoje!",
    },
    "spots": {  # (beat, target) -> label; targets with no label stay empty
        ("write", "new_button"): "Nova nota",
        ("write", "body"): "Editor Markdown",
        ("write", "preview"): "Pré-visualização ao vivo",
        ("link", "caret_line"): "Um link escrito",
        ("link", "popup"): "Preenchimento de títulos",
        ("link", "links"): "Links e backlinks",
        ("suggest", "suggestions"): "Links sugeridos",
        ("suggest", "tooltip"): "Por que foi sugerido",
        ("suggest", "links"): "Ligadas, e o modelo aprende",
        ("graph", "nav_graph"): "Grafo",
        ("graph", "color_by"): "Colorir por significado",
        ("graph", "legend"): "Grupos",
        ("graph3d", "dim3d"): "Visão 3D",
        ("mindmap", "mindmap_tab"): "Mapa mental",
        ("review", "due"): "Para hoje",
        ("review", "grades"): "Repetição espaçada",
        ("review", "anki"): "Sincronização com o Anki",
        ("ask", "question"): "Sua pergunta",
        ("ask", "answer"): "Resposta com citações",
        ("ask", "sources"): "Fontes enviadas",
    },
    "chips": {
        "private": ["Funciona offline", "Privado por design", "Sem necessidade de conta"],
    },
    "end_card": {
        "tagline": "Livre e de código aberto  ·  Windows e Linux",
        "stores": "Microsoft Store  ·  Snap Store  ·  GitHub",
    },
}

if LOCALE == "pt":
    TITLE = PORTUGUESE["title"]
    SUBTITLE = PORTUGUESE["subtitle"]
    VOICE = PORTUGUESE["voice"]
    END_CARD.update(PORTUGUESE["end_card"])
    for _beat in BEATS:
        _beat.say = PORTUGUESE["say"].get(_beat.id, _beat.say)
        _beat.spots = [
            (t, target, PORTUGUESE["spots"].get((_beat.id, target), label))
            for t, target, label in _beat.spots
        ]
        if _beat.id in PORTUGUESE["chips"]:
            _beat.chips = [
                (t, text)
                for (t, _), text in zip(_beat.chips, PORTUGUESE["chips"][_beat.id], strict=True)
            ]

# A/B a voice (or a pace) for one locale without editing the dictionaries; compose tags
# the output file with the voice, so variants don't overwrite each other.
VOICE = os.environ.get("ZETTELAPP_VIDEO_VOICE", VOICE)
SPEED = float(os.environ.get("ZETTELAPP_VIDEO_SPEED", SPEED))
VOICE_TAG = os.environ.get("ZETTELAPP_VIDEO_VOICE", "")

# The French pilot: ff_siwis is Kokoro's only French voice, picked by Iago from the samples.
FRENCH = {
    "title": "ZettelApp en une minute",
    "subtitle": "Connectez vos idées.",
    "voice": "ff_siwis",
    "say": {
        "intro": "Voici ZettelApp : l'application gratuite de prise de notes qui vous aide à "
        "connecter vos idées.",
        "write": "Cliquez sur Nouvelle, et écrivez des notes petites et atomiques en Markdown, "
        "avec un aperçu en direct pendant que vous tapez.",
        "link": "Donnez un sens à chaque lien, comme soutient ou contredit, et ZettelApp "
        "complète les titres pour vous.",
        "suggest": "Il suggère même des notes liées, et apprend de chaque lien que vous "
        "acceptez ou "
        "rejetez.",
        "graph": "Regardez vos idées prendre forme dans un graphe de connaissances, groupées par "
        "sens.",
        "graph3d": "Ou explorez-le en 3D.",
        "mindmap": "Dessinez des cartes mentales dans vos notes.",
        "review": "Transformez vos notes en cartes de révision, révisez avec la répétition "
        "espacée, et synchronisez avec Anki.",
        "ask": "Posez une question à vos notes, et recevez des réponses qui citent vos sources.",
        "private": "Clair ou sombre, il s'intègre parfaitement. Il fonctionne hors ligne, et garde "
        "vos notes privées.",
        "outro": "ZettelApp est libre et open source, pour Windows et Linux. Téléchargez-le dès "
        "aujourd'hui !",
    },
    "spots": {  # (beat, target) -> label; targets with no label stay empty
        ("write", "new_button"): "Nouvelle note",
        ("write", "body"): "Éditeur Markdown",
        ("write", "preview"): "Aperçu en direct",
        ("link", "caret_line"): "Un lien tapé",
        ("link", "popup"): "Complétion des titres",
        ("link", "links"): "Liens et rétroliens",
        ("suggest", "suggestions"): "Liens suggérés",
        ("suggest", "tooltip"): "Pourquoi il a été suggéré",
        ("suggest", "links"): "Lié, et le modèle apprend",
        ("graph", "nav_graph"): "Graphe",
        ("graph", "color_by"): "Colorer par sens",
        ("graph", "legend"): "Groupes",
        ("graph3d", "dim3d"): "Vue 3D",
        ("mindmap", "mindmap_tab"): "Carte mentale",
        ("review", "due"): "À réviser aujourd'hui",
        ("review", "grades"): "Répétition espacée",
        ("review", "anki"): "Synchronisation avec Anki",
        ("ask", "question"): "Votre question",
        ("ask", "answer"): "Réponse avec citations",
        ("ask", "sources"): "Sources envoyées",
    },
    "chips": {
        "private": ["Fonctionne hors ligne", "Privé dès la conception", "Sans compte"],
    },
    "end_card": {
        "tagline": "Libre et open source  ·  Windows et Linux",
        "stores": "Microsoft Store  ·  Snap Store  ·  GitHub",
    },
}

if LOCALE == "fr":
    TITLE = FRENCH["title"]
    SUBTITLE = FRENCH["subtitle"]
    VOICE = FRENCH["voice"]
    END_CARD.update(FRENCH["end_card"])
    for _beat in BEATS:
        _beat.say = FRENCH["say"].get(_beat.id, _beat.say)
        _beat.spots = [
            (t, target, FRENCH["spots"].get((_beat.id, target), label))
            for t, target, label in _beat.spots
        ]
        if _beat.id in FRENCH["chips"]:
            _beat.chips = [
                (t, text)
                for (t, _), text in zip(_beat.chips, FRENCH["chips"][_beat.id], strict=True)
            ]
