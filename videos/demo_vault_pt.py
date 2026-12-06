"""The demo vault of the Portuguese video: the same Kasten as tools/demo_vault.py, in Brazilian Portuguese.

Used by capture.py when ZETTELAPP_VIDEO_LOCALE=pt. The link-type tokens (supports::,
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
        "Repetição espaçada",
        ["aprendizado", "memória"],
        "Revisar o material em **intervalos crescentes** o leva à memória de longo prazo "
        "com muito menos "
        "esforço do que a prática maciça. Funciona porque cada recuperação acontece pouco antes do "
        "esquecimento.\n\nsupports:: [[Curva do esquecimento]]\n\nQ: Por que espaçar as "
        "revisões?\nA: Cada "
        "recuperação com esforço pouco antes do esquecimento fortalece a memória mais do "
        "que uma fácil.",
    ),
    (
        "Curva do esquecimento",
        ["memória", "psicologia"],
        "Ebbinghaus mostrou que a retenção decai aproximadamente de forma exponencial se "
        "a informação não é "
        "revisada. A curva se achata após cada revisão bem-sucedida.\n\n{{c1::Hermann "
        "Ebbinghaus}} a mediu com "
        "sílabas sem sentido.",
    ),
    (
        "Recuperação ativa",
        ["aprendizado", "memória"],
        "Se testar (prática de recuperação) produz memórias mais fortes do que reler. "
        "Fechar o livro e explicar "
        "uma ideia é um teste.\n\nextends:: [[Repetição espaçada]]",
    ),
    (
        "Intercalação",
        ["aprendizado"],
        "Misturar tipos diferentes de problemas durante a prática parece mais difícil "
        "mas melhora a "
        "transferência, porque quem aprende precisa escolher uma estratégia a cada "
        "vez.\n\nsupports:: "
        "[[Dificuldades desejáveis]]",
    ),
    (
        "Dificuldades desejáveis",
        ["aprendizado", "psicologia"],
        "O termo de Bjork para condições que tornam o progresso aparente mais lento mas "
        "melhoram a retenção a "
        "longo prazo: espaçamento, intercalação, teste e variar as condições.",
    ),
    (
        "Ilusão de competência",
        ["aprendizado", "psicologia"],
        "Reler e destacar criam fluência que confundimos com domínio. contradicts:: "
        "[[Reler notas]]",
    ),
    (
        "Reler notas",
        ["aprendizado"],
        "Reler parece produtivo mas sobretudo constrói reconhecimento, não recordação.",
    ),
    (
        "Interrogação elaborativa",
        ["aprendizado"],
        "Perguntar *por que* um fato é verdadeiro o conecta ao conhecimento prévio e "
        "melhora a retenção. "
        "example:: [[Técnica Feynman]]",
    ),
    (
        "Técnica Feynman",
        ["aprendizado", "escrita"],
        "Explique a ideia com palavras simples como se ensinasse a um iniciante; lacunas "
        "na explicação revelam "
        "lacunas de compreensão.",
    ),
    (
        "Notas atômicas",
        ["zettelkasten", "escrita"],
        "Uma ideia por nota. Notas atômicas podem ser conectadas e reutilizadas em "
        "muitos contextos, e é isso "
        "que torna um Zettelkasten generativo.\n\npart_of:: [[Método Zettelkasten]]",
    ),
    (
        "Método Zettelkasten",
        ["zettelkasten"],
        "O fichário de Niklas Luhmann: uma rede de notas pequenas com identificadores "
        "únicos e links "
        "explícitos. O pensamento acontece seguindo e criando links.",
    ),
    (
        "Conectar notas",
        ["zettelkasten", "escrita"],
        "Um link deve dizer *por que* duas ideias pertencem uma à outra. Links com tipo "
        "(supports, contradicts, "
        "extends) tornam isso explícito.\n\npart_of:: [[Método Zettelkasten]]",
    ),
    (
        "Notas de leitura",
        ["zettelkasten", "leitura"],
        "Notas breves, com suas palavras, sobre uma fonte, escritas enquanto se lê. Elas "
        "alimentam as notas "
        "permanentes.\n\npart_of:: [[Método Zettelkasten]]",
    ),
    (
        "Notas permanentes",
        ["zettelkasten", "escrita"],
        "Notas autocontidas escritas para o seu eu futuro, conectadas à "
        "rede.\n\nextends:: [[Notas de leitura]]",
    ),
    (
        "Escrever é pensar",
        ["escrita"],
        "Escrever exterioriza o pensamento, o que nos permite examiná-lo e melhorá-lo. "
        "supports:: [[Técnica Feynman]]",
    ),
    (
        "Sumarização progressiva",
        ["escrita", "leitura"],
        "Destaque em camadas: ponha em negrito as passagens-chave e depois destaque o "
        "melhor delas, para que as "
        "notas continuem ojeáveis.",
    ),
    (
        "Trabalho profundo",
        ["produtividade"],
        "Longos períodos de concentração sem distrações produzem mais resultado valioso "
        "do que o tempo fragmentado.",
    ),
    (
        "Resíduo de atenção",
        ["produtividade", "psicologia"],
        "Trocar de tarefa deixa parte da atenção na tarefa anterior, o que reduz o "
        "desempenho. supports:: "
        "[[Trabalho profundo]]",
    ),
    (
        "Blocos de tempo",
        ["produtividade"],
        "Atribua um bloco fixo de tempo a cada tarefa; o limite freia o perfeccionismo e "
        "protege o foco.",
    ),
    (
        "Técnica Pomodoro",
        ["produtividade"],
        "Trabalhe 25 minutos e faça uma pausa curta. example:: [[Blocos de tempo]]",
    ),
    (
        "Estado de fluxo",
        ["produtividade", "psicologia"],
        "Imersão total em uma tarefa desafiadora ajustada à sua habilidade. related:: "
        "[[Trabalho profundo]]",
    ),
    (
        "Falseabilidade",
        ["ciência", "filosofia"],
        "Popper: uma teoria é científica se alguma observação poderia prová-la errada.",
    ),
    (
        "Viés de confirmação",
        ["psicologia", "ciência"],
        "Favorecemos a evidência que confirma o que já acreditamos. contradicts:: "
        "[[Falseabilidade]]",
    ),
    (
        "Navalha de Occam",
        ["ciência", "filosofia"],
        "Prefira a explicação mais simples que dá conta da evidência.",
    ),
    (
        "Raciocínio bayesiano",
        ["ciência", "estatística"],
        "Atualize suas crenças na proporção da evidência: posterior ∝ verossimilhança × "
        "priori. Classificadores "
        "Naive Bayes assumem atributos independentes dada a classe.",
    ),
    (
        "Falácia da taxa base",
        ["estatística", "psicologia"],
        "Ignorar quão comum algo é ao julgar probabilidades. extends:: [[Raciocínio bayesiano]]",
    ),
    (
        "Distância de Levenshtein",
        ["estatística", "computação"],
        "O número mínimo de inserções, exclusões e substituições que transforma uma "
        "cadeia em outra.",
    ),
    (
        "Análise semântica latente",
        ["computação", "estatística"],
        "SVD truncada de uma matriz termo-documento: documentos que usam palavras "
        "relacionadas ficam próximos.",
    ),
]

MINDMAP = {
    "text": "Aprendizado que dura",
    "children": [
        {
            "text": "Espaçamento",
            "children": [
                {"text": "Curva do esquecimento", "children": []},
                {"text": "Cronogramas de revisão", "children": []},
            ],
        },
        {
            "text": "Recuperação",
            "children": [
                {"text": "Recuperação ativa", "children": []},
                {"text": "Flashcards", "children": []},
            ],
        },
        {
            "text": "Dificuldade",
            "children": [
                {"text": "Intercalação", "children": []},
                {"text": "Prática variada", "children": []},
            ],
        },
        {
            "text": "Significado",
            "children": [
                {"text": "Elaboração", "children": []},
                {"text": "Explique de forma simples", "children": []},
            ],
        },
    ],
}


def build_demo_pt(vault: Vault) -> dict[str, str]:
    """Fill *vault* with the demo notes, in Brazilian Portuguese; returns {title: id}."""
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
        if title == "Repetição espaçada":
            note.mindmap = MINDMAP
            note.url = "https://pt.wikipedia.org/wiki/Repetição_espaçada"
        vault.save_note(note)
    extra = [
        ("Repetição espaçada", "Recuperação ativa", "related"),
        ("Trabalho profundo", "Estado de fluxo", "related"),
        ("Notas atômicas", "Conectar notas", "supports"),
        ("Intercalação", "Recuperação ativa", "related"),
        ("Raciocínio bayesiano", "Viés de confirmação", "related"),
        ("Falseabilidade", "Navalha de Occam", "related"),
        ("Análise semântica latente", "Distância de Levenshtein", "related"),
        ("Ilusão de competência", "Recuperação ativa", "supports"),
        ("Blocos de tempo", "Trabalho profundo", "supports"),
    ]
    for a, b, t in extra:
        vault.add_link(ids[a], ids[b], t)
    vault.save_card(
        Flashcard(
            None,
            ids["Recuperação ativa"],
            "O que é prática de recuperação?",
            "Recordar informações da memória, por exemplo se autotestando.",
        )
    )
    vault.save_card(
        Flashcard(
            None,
            ids["Raciocínio bayesiano"],
            "A regra de Bayes em palavras",
            "A posterior é proporcional à verossimilhança vezes a priori.",
        )
    )
    return ids
