# Notas e links

## Escrevendo notas

As notas são escritas em **Markdown**: `**negrito**`, `*itálico*`, `# títulos`, listas, `> citações`,
`` `código` ``, blocos de código delimitados, tabelas e `~~tachado~~`. A barra de ferramentas acima do editor insere as
mais comuns, e Ctrl+B / Ctrl+I funcionam como de costume. As listas continuam quando você pressiona Enter.

O editor tem três modos (Ctrl+E alterna entre eles): **Editar**, **Dividir** (texto e pré-visualização lado
a lado) e **Modo leitura**: só a pré-visualização, numa coluna de largura confortável, com o título e o link
da fonte travados para nada mudar sem querer. A aba entre o texto e a pré-visualização esconde o texto para
ler e o traz de volta (arraste-a para redimensionar). O modo escolhido é mantido na próxima abertura; uma
nota nova sempre abre com o texto, pronta para escrever.

*Opções ▸ Geral ▸ Pré-visualização e modo leitura* define como a pré-visualização dispõe o texto: se uma única quebra de linha começa uma nova linha (como no editor) ou se as linhas se juntam num só parágrafo até uma linha em branco (Markdown padrão), o alinhamento no início ou justificado, o espaçamento entre linhas e o espaço entre parágrafos.

Por segurança, HTML bruto em uma nota é exibido como texto e nunca renderizado. Os links na pré-visualização abrem apenas páginas
web (`http`, `https`), e-mail (`mailto`), notas, itens do Zotero e arquivos locais (mostrados no seu gerenciador de arquivos,
veja [Links para arquivos locais](#links-para-arquivos-locais)). Veja [Privacidade e segurança](privacy-and-security.md).

### Seguindo links

- **No editor**, **Ctrl+clique** segue um `[[link de nota]]` (criando a nota se ela ainda não existir),
  um link web, de e-mail ou do Zotero, um link de arquivo local ou uma `#tag` (que lista as notas com essa tag).
  Passe o mouse sobre o texto e uma dica diz o que o clique fará. Um clique simples apenas posiciona o cursor, então
  você ainda pode editar o texto do link.
- **Na pré-visualização**, um clique normal segue os links.

### Links para arquivos locais

*Inserir ▸ Link para um arquivo…* (ou o botão de pasta na barra de ferramentas) permite escolher um arquivo e insere um link
como `[report.pdf](file:///C:/Users/me/Documents/report.pdf)`. Arrastar um arquivo que não seja imagem para
o texto da nota faz o mesmo. O arquivo é ligado onde está; nada é copiado para o cofre.

Clicar no link na pré-visualização, ou Ctrl+clicar nele no editor, abre **o seu gerenciador de arquivos com o arquivo
selecionado**. O arquivo em si nunca é aberto nem executado. Somente caminhos em uma unidade local são permitidos: caminhos de rede
(UNC), como `\\server\share\file.pdf`, são recusados, porque consultá-los pode enviar suas credenciais de rede
a esse servidor.

No KDE Plasma, quando o Dolphin é o seu gerenciador de arquivos padrão, é o Dolphin que mostra o arquivo,
mesmo com outro gerenciador instalado.

Toda nota tem:

- um **título** (o campo grande no topo);
- um **ID**, um carimbo de data e hora como `20261027153012`, exibido abaixo do título (*Mais ▸ Copiar ID da nota*);
- opcionalmente **tags**, um **link da fonte**, uma **imagem**, um **mapa mental** e **flashcards**.

## Links entre notas

### Links wiki

Digite `[[` e comece a digitar um título: o ZettelApp o completa a partir das suas notas. Dentro de uma nota, todos estes são links:

```markdown
See [[Forgetting curve]].
See [[20261027153012]].              (by ID)
See [[Forgetting curve|the curve]].  (custom link text)
```

Ctrl+K (*Inserir ▸ Link para nota…*) abre um seletor que busca em títulos e textos e permite escolher o
tipo de link. Um link para um título que ainda não existe aparece em cinza na pré-visualização; clique nele para criar
essa nota. Quando você criar ou renomear uma nota depois, os links que mencionam o título dela são atualizados.

Se várias notas têm o mesmo título, cada uma aparece com uma tag que as outras não têm, como em
*Imperativo (latim)*, ou com a data em que foi criada. Escolher uma escreve um link com o ID da nota,
`[[20261027153012|Imperativo (latim)]]`, que sempre leva a essa nota; o texto depois de `|` você pode mudar.
Um título digitado à mão, `[[Imperativo]]`, leva à mais antiga delas.

### Links tipados

Os links podem dizer **como** duas notas se relacionam. Coloque o tipo de link antes do link, seguido de `::`:

```markdown
supports:: [[Forgetting curve]]
contradicts:: [[Rereading notes]]
part_of:: [[Zettelkasten method]]
```

Os tipos de link integrados são:

| Tipo | Nome | Nome inverso | Direcionado | Linha | Ponta da seta |
|---|---|---|---|---|---|
| `related` | Relacionada a | Relacionada a | não | sólida, cinza | nenhuma |
| `supports` | Apoia | Apoiada por | sim | tracejada, verde | triângulo preenchido |
| `contradicts` | Contradiz | Contradiz | não | pontilhada, vermelha | nenhuma |
| `extends` | Estende | Estendida por | sim | traço-ponto, azul | triângulo preenchido |
| `example` | Exemplo de | Tem exemplo | sim | traço-ponto-ponto, âmbar | círculo |
| `part_of` | Parte de | Contém | sim | traço longo, roxo | losango |
| `cites` | Cita | Citada por | sim | sólida, verde-azulada | seta aberta |

Este é o visual de um cofre novo; você pode alterá-lo (veja abaixo). Um cofre criado com uma versão anterior
mantém as linhas que tinha.

Um `[[link]]` simples é *Relacionada a*. Em vez do id, você pode escrever o nome do tipo, em qualquer idioma
que o cofre use (`apoia::` tanto quanto `supports::`).

Um tipo direcionado também pode ser escrito a partir da outra ponta com o seu **nome inverso**: na nota B,
`supported_by:: [[A]]` é o mesmo link que `supports:: [[B]]` escrito em A. Assim, com um tipo
*Discute* / *Discutida por*, uma nota pode dizer `discussed_by:: [[Gramsci]]`.

### Escolher um tipo enquanto escreve

Digite `\` no começo de uma linha ou depois de um espaço para ver os tipos de link; um tipo direcionado aparece nos dois
sentidos (*Parte de* e *Contém*). Continue digitando para reduzir a lista. Escolher um escreve `part_of::[[` no lugar da `\`, e
a lista de notas se abre para a outra metade do link. Na frente de um link que já está escrito, só `part_of::` é escrito, e
esse link passa a ter o tipo. Quando nenhum tipo corresponde ao que você digitou, a lista oferece criar um com esse nome.

Nada fica escolhido até você digitar uma letra ou pressionar ↓, então `\` e Enter continua sendo uma quebra de linha, e a
lista não aparece em código nem em fórmulas. No Android, o botão **Tipo de link** acima do teclado abre a mesma lista.

### Tipos que não existem

Um link escrito com um nome que nenhum tipo tem, como `equivalent_to::[[B]]`, liga as duas notas mesmo assim, como
*Relacionada a*. O nome fica marcado no texto, com um sublinhado ondulado no desktop e em vermelho no Android, e
o painel lateral diz *tipo desconhecido*. Clique nele com o botão direito para
**criar o tipo de link**, ou para mudá-lo para o tipo parecido se for um erro de digitação (`suports`); no Android, ponha o
cursor nele. O ZettelApp nunca cria um tipo sozinho.

Assim que o tipo existe, todo link já escrito com o nome dele, em qualquer nota, passa a ser desse tipo.

### Links direcionados e não direcionados

Um tipo **direcionado** se lê de forma diferente de cada lado. Se a nota A *apoia* a nota B, os backlinks de B
mostram A como *Apoiada por*. Os links direcionados ganham pontas de seta no grafo e continuam direcionados nas exportações.
Os tipos **não direcionados**, como *Relacionada a* e *Contradiz*, se leem igual nos dois sentidos. Quando as duas notas escrevem um link não direcionado uma para a outra, ele aparece uma só vez.

Para manter o texto das duas notas em sintonia, ajuste *Ferramentas ▸ Opções ▸ Tipos de link ▸ Quando uma nota liga outra no texto* para escrever o link no fim ou no início da nota ligada: escrever `discusses:: [[B]]` em A então acrescenta `discussed_by:: [[A]]` a B (e `related:: [[A]]` para um link simples), e apagar o link do texto de A tira essa linha de B de novo. Vem desligado.

Para inverter um link direcionado criado ao contrário, clique com o botão direito nele no painel lateral e escolha
**Inverter direção**. Os links escritos no texto são invertidos editando-se o texto.

### Links implícitos

Um tipo de link pode ser **transitivo**: então um link de A para B e outro de B para C significam também um de A para C.
Marque **Transitivo** para o tipo em *Ferramentas ▸ Opções ▸ Tipos de link*. Fica desligado em todos os tipos até você marcar.

- Um tipo **não direcionado** é seguido nos dois sentidos. Com um tipo *Equivalente a*, se A equivale a B e B a C, as três são
  equivalentes, seja qual for a nota em que cada link foi escrito.
- Um tipo **direcionado** é seguido só na sua direção. Se uma roda é *parte de* um carro e o carro é *parte de* uma frota, a
  roda é parte da frota; a frota não é parte da roda, e duas partes do mesmo carro não ficam ligadas entre si.

O painel lateral lista esses links em **Links implícitos**, com as notas por onde passam. Eles são deduzidos dos seus links,
nunca escritos nas suas notas, e não contam como links; para remover um, remova um link do qual ele decorre. O grafo os
desenha, mais fracos que os outros, quando você marca **Mostrar links implícitos** no menu **Tipos de link** dele.

Deixe a caixa desmarcada onde a regra não vale: uma nota que contradiz o que contradiz a sua pode muito bem concordar com
você.

### Links no painel lateral

O painel lateral lista os **Links** da nota (saída) e os **Backlinks** (entrada), cada um com seu tipo.

- **Adicionar link…** cria um link sem escrevê-lo no texto.
- Clique com o botão direito em um link para abrir a outra nota, alterar o tipo de link, inverter sua direção ou removê-lo.
  Os links escritos no texto são removidos editando-se o texto.
- Na lista de notas, clique com o botão direito em outra nota e escolha **Ligar a partir da nota aberta como**.

### Seus próprios tipos de link

Adicione, renomeie, altere o estilo ou remova tipos de link em *Ferramentas ▸ Opções ▸ Tipos de link*. Escolha um tipo na lista e
altere-o ao lado dela:

- **Nome** e **Nome inverso**: como o link se lê a partir da origem e a partir do destino. O nome
  inverso (e a ponta da seta) só aparecem em tipos direcionados; até você dar um, ele segue o nome ("Nomeon" se lê
  "Nomeon (inverso)"). No texto, `reverse_nomeon::` sempre funciona para a direção inversa, seja qual for o
  nome inverso.
- **Direcionado**: se o tipo se lê de forma diferente de cada lado e ganha uma ponta de seta.
- **Transitivo**: se de A para B e de B para C significa também de A para C (veja [Links implícitos](#links-implícitos)).
- **Cor**: clique no botão de cor para escolher qualquer cor.
- **Linha**: sólida, tracejada, pontilhada, traço-ponto, traço-ponto-ponto ou traço longo.
- **Ponta da seta**: a ponta desenhada onde um link direcionado chega: um triângulo preenchido, uma seta aberta, um
  losango, um círculo ou uma barra.

A pré-visualização mostra duas notas unidas pelo link, com seu nome e como ele se lê do outro lado.
O estilo é usado onde quer que os links apareçam: o grafo, sua legenda, o painel lateral, o seletor de links e
as exportações de site, GraphML e Graphviz. Dê a cada tipo sua própria linha, além de sua própria cor, para que
os tipos continuem fáceis de distinguir para leitores daltônicos e no papel. Um novo tipo começa com uma
cor e uma linha que poucos outros tipos usam.

No texto, use o id do tipo, mostrado abaixo da pré-visualização (por exemplo, um tipo chamado "Inspirada por" vira
`inspired_by::`). O id é definido quando o tipo é criado, então renomear um tipo não quebra os links
escritos nas suas notas. Remover um dos seus próprios tipos transforma seus links em links *Relacionada a*, de modo que
nada se perde. Os tipos integrados podem ser renomeados e ter o estilo alterado, mas não removidos.

## Tags

Adicione tags no campo de tags abaixo do título (pressione Enter após cada uma) ou escreva-as **no texto** com um
sinal de cerquilha, como `#welcome` ou `#math/algebra`. As tags são em minúsculas e podem ser aninhadas com uma barra, como
`math/algebra`. Filtrar por `math` também encontra as notas com a tag `math/algebra`.
Use o filtro de tags acima da lista de notas ou digite `tag:nome` na caixa de busca. O número ao lado de cada tag conta as notas que esse filtro mostra.

As tags escritas no texto são tags de verdade, exibidas como **chips com contorno** ao lado da caixa *Adicionar tag*. Elas
desaparecem quando você apaga a `#tag` do texto. Uma `#tag` é ignorada dentro de código, dentro de destinos de link
e em `[[#headings]]`. As tags digitadas na caixa *Adicionar tag* são independentes: permanecem até você removê-las com
o ✕ delas. Ctrl+clique em uma `#tag` no editor para listar as notas que a têm.

### Ontologia de tags

Você também pode dizer como as tags se relacionam entre si, sem renomeá-las. Abra *Ferramentas ▸ Ontologia de
tags…*, ou o pequeno botão ao lado do filtro de tags, e adicione relações:

| Relação | Exemplo | Um filtro pela primeira tag também encontra… |
|---|---|---|
| **Pai → filho** | `estatística` é a tag pai de `bayes` | notas com a tag `bayes` e, por sua vez, as das filhas dela. Uma tag pode ter vários pais. |
| **Sinônimo / alias** | `ml` é sinônimo de `aprendizado-de-máquina` | notas com qualquer uma das duas, seja qual for a do filtro. |
| **Conceito relacionado** | `memória` está relacionada a `sono` | nada mais, até você marcar *Encontrar também notas com tags relacionadas* no menu do pequeno botão. |

Uma tag em uma relação não precisa estar em nenhuma nota, então `estatística` pode existir só para reunir
outras tags. As relações só mudam o que os filtros e as buscas encontram: suas notas e as tags delas continuam
como estão. Os arquivos do ZettelApp levam a ontologia, e os clientes MCP podem lê-la.

A janela abre no seu **Grafo**, que desenha a ontologia inteira: as setas vão dos pais às
filhas, linhas tracejadas ligam sinônimos e pontilhadas, tags relacionadas. Clique duas vezes em uma tag para ver as
notas dela. A aba **Lista** lista as relações, para remover uma; clique duas vezes em uma relação para ver
as notas da primeira tag.

## Link da fonte

O campo com o ícone de globo guarda a **fonte** da nota: uma página web (`https://…`), um endereço de e-mail
ou um item do Zotero (`zotero://select/library/items/…`). O botão ao lado dele abre o link. Outros tipos de
link são recusados. Veja [Zotero](zotero.md) para criar notas diretamente da sua biblioteca do Zotero.

## Imagens

Insira imagens com *Inserir ▸ Imagem…* (Ctrl+Shift+I), **colando** da área de transferência ou
**arrastando** arquivos de imagem para o editor. Formatos aceitos: PNG, JPEG, GIF, WebP e BMP, até 25 MB.
O SVG é recusado de propósito, porque arquivos SVG podem conter scripts.

As imagens são verificadas pelo conteúdo (não pelo nome do arquivo), armazenadas uma única vez na pasta `assets` do cofre
com um nome derivado do conteúdo, e referenciadas assim:

```markdown
![Diagram](asset:3f2a9c0b1d4e5f6a7b8c.png)
```

A primeira imagem que você adiciona a uma nota vira a sua **imagem do título**. Ela é exibida como uma pequena miniatura arredondada na
lista de notas e dentro do círculo da nota no grafo. Clique com o botão direito em qualquer imagem no editor ou na pré-visualização
e escolha *Usar como imagem do título* para escolher outra, ou *Remover imagem do título* para ficar sem nenhuma.
Apagar a imagem do título do texto da nota também a remove como imagem do título.

### Desenhos

*Inserir ▸ Desenho…*, ou o botão da barra de ferramentas com uma caneta e um rabisco, abre um bloco de
desenho. Desenhe com o mouse, o dedo ou uma mesa digitalizadora: escolha a caneta, o marca-texto ou a
borracha, uma de seis cores (ou qualquer outra, com o botão da paleta) e um traço fino, médio ou grosso. A
caneta da mesa desenha mais grosso quanto mais você pressiona, e a ponta de borracha apaga. Desfazer
(Ctrl+Z), Refazer (Ctrl+Y) e a lixeira, que limpa a página, ficam à direita.

*Inserir* coloca o desenho na nota como uma imagem PNG, recortada ao que você desenhou e sobre papel
branco, para que fique igual nos temas claro e escuro. A partir daí é uma imagem como qualquer outra:
guardada em `assets`, e a imagem de título da nota se ela ainda não tinha uma. Para mudar um desenho,
desenhe-o de novo. A caneta, a cor e a espessura escolhidas ficam para o próximo. No celular, o mesmo botão
na barra de formatação abre o mesmo bloco, com as seis cores.

## Checklists

Comece uma linha com `- [ ]` (ou pressione o botão de checklist na barra de ferramentas) para criar uma tarefa. `- [x]` é uma
tarefa concluída. Na pré-visualização, clique na caixa para marcá-la; pressionar Enter no fim de uma tarefa inicia a
próxima, e Enter em uma tarefa vazia encerra a lista.

## Alarmes

Pressione o botão de alarme (ou *Inserir ▸ Alarme…*) para definir uma data e, opcionalmente, um horário para uma nota. Quando chegar
a hora, o ZettelApp mostra uma notificação; clique nela para abrir a nota. O ZettelApp precisa estar em execução para avisar você,
e os alarmes que venceram enquanto ele estava fechado disparam logo depois que você abre o cofre. As notas com alarme mostram um
sino na lista de notas. Use *Remover alarme* na mesma caixa de diálogo para limpá-lo.

## Fórmulas

Escreva LaTeX entre cifrões: `$E = mc^2$` é em linha e `$$\int_0^1 x^2\,dx$$` é uma fórmula em destaque.
O botão de fórmula (*Inserir ▸ Fórmula…*) abre uma caixa de diálogo com pré-visualização ao vivo. As fórmulas são desenhadas na
pré-visualização; as exportações mantêm o código-fonte LaTeX.

## Mapas mentais

Cada nota pode ter um mapa mental (a aba **Mapa mental**, ou *Inserir ▸ Mapa mental*). Os ramos são coloridos
automaticamente.

| Tecla | Ação |
|---|---|
| Tab | Adicionar uma ideia filha |
| Enter | Adicionar uma ideia irmã |
| F2 ou clique duplo | Renomear |
| Del | Excluir a ideia selecionada |
| Setas do teclado | Mover a seleção |
| Roda do mouse / arrastar | Zoom / deslocar |

Clique com o botão direito em uma ideia para **ligá-la a uma nota**; uma ideia ligada mostra um ícone de link e abre essa nota.
Enquanto essa nota está na lixeira, a ideia não mostra link, e **Para notas** cria uma nova para ela.
**Para notas** cria uma nota para cada ideia que não tem uma, ligada à nota da ideia pai. Para desfazer uma dessas
execuções, escolha uma das linhas dela em *Atividade ▸ Histórico* e use **Desfazer este lote…**: as notas vão para a
lixeira e o mapa volta a ser como era.
**A partir dos links** constrói um mapa mental a partir dos links da nota, agrupados por tipo de link, com os
próprios links das notas ligadas um nível abaixo. **Exportar** salva o mapa como uma imagem PNG ou SVG, ou como um arquivo FreeMind
(`.mm`), que o FreeMind, o Freeplane e o XMind conseguem abrir.

## Flashcards

Os flashcards transformam notas em material de revisão (veja [Revisão, quizzes e Anki](review-and-anki.md)). Há
duas maneiras de criá-los:

**No texto da nota.** Eles viram cartões automaticamente e são atualizados conforme você edita:

```markdown
Q: Who described the forgetting curve?
A: Hermann Ebbinghaus

{{c1::Retrieval practice}} is also called active recall.
```

Uma pergunta pode ocupar várias linhas até a linha `A:`. Qualquer parágrafo com `{{c1::…}}` vira um cartão de
**lacuna (cloze)**, que oculta cada omissão em sequência. `{{c1::texto::dica}}` mostra uma dica em vez de `[…]`. Na revisão, a lacuna fica em negrito
e, ao revelar, é preenchida onde está, o que também funciona para lacunas dentro de uma tabela.

**Na aba Flashcards.** Use *Inserir ▸ Flashcard…* (Ctrl+Shift+F) para cartões que não devem aparecer na
nota. Os cartões do texto são marcados como *do texto da nota* e são editados no texto.

## Busca

A caixa de busca (Ctrl+F) procura em títulos, textos e tags, ignora acentos e corresponde a prefixos de
palavras, então `esquec` encontra *esquecimento*. Adicione `tag:nome` para manter só as notas com uma tag, por
exemplo `memory tag:psychology`. As melhores correspondências vêm primeiro e cada uma mostra o trecho da nota em
torno da sua palavra; sem uma consulta, as notas seguem a ordenação escolhida no botão de ordenar, ao lado do filtro de tags (*Última edição*, *Criada*,
*Título*, *Mais ligadas*, *Mais próximas em significado da nota aberta* ou *Mais próximas em links da nota aberta*).
As duas últimas põem a nota aberta em primeiro lugar e a acompanham conforme você passa de uma nota a outra; *Mais próximas em
significado*, o padrão, compara as palavras das notas (LSA) e se atualiza um instante depois de você editar.

Vários tipos de correspondência trabalham juntos, e *Ferramentas ▸ Opções ▸ Busca* define quanto cada um conta:

- **Texto completo**: suas palavras em qualquer parte da nota.
- **Difusa**: pequenos erros de digitação em títulos e tags, então `quantom` encontra *Quantum*.
- **Tags e ontologia**: uma palavra que nomeia uma tag encontra as notas dessa tag e as das filhas e sinônimos dela.
- **Semântica** (opcional): notas que significam algo parecido, como explicado abaixo.

### Busca semântica

A busca semântica encontra notas pelo que significam, mesmo que não tenham nenhuma palavra em comum com a sua
busca: *como as plantas se alimentam* pode encontrar uma nota sobre fotossíntese, e funciona entre idiomas. Ela
fica desligada até você configurá-la:

1. Em *Ferramentas ▸ Opções ▸ Busca*, clique em **Baixar o modelo** (135 MB, uma única vez, do Hugging Face).
2. Marque **Usar a busca semântica** e clique em **OK**.

Você também pode marcar *Configurar a busca semântica* no instalador: o ZettelApp baixa o modelo na primeira vez que abrir e a ativa.

O ZettelApp então indexa suas notas em segundo plano e acompanha as edições. Os resultados das palavras que você
digitou aparecem na hora; as notas encontradas pelo significado se juntam a eles um instante depois, marcadas com *≈ significado parecido*. O modelo
roda no seu computador e suas notas nunca saem dele. Em uso, ocupa cerca de 500 MB de memória, liberados dois
minutos depois da sua última busca. **Remover modelo e índice**, na mesma página, apaga tudo isso.

### Resultados melhores com o seu feedback

Marque **Melhorar o ranking com meu feedback explícito** em *Ferramentas ▸ Opções ▸ Busca*; depois clique com o
botão direito em um resultado de busca e escolha **Resultado relevante** ou **Resultado não relevante**. Os
tipos de correspondência por trás dos resultados que você marca passam a contar mais ou menos. Só esses cliques
são usados. O ZettelApp guarda um total acumulado por tipo de correspondência, neste computador, e nada sobre
quais notas você marcou ou o que buscou. **Redefinir preferências aprendidas** esquece tudo.

## Selecionar várias notas

Na lista de notas, Ctrl+clique, Shift+clique ou Shift+setas selecionam várias notas. Clique com o botão direito
na seleção para duplicá-las ou movê-las para a lixeira (na lixeira, para restaurá-las ou excluí-las), ou
pressione Del para movê-las para a lixeira.

*Editar ▸ Duplicar nota* (Ctrl+D) copia uma nota: texto, tags, link da fonte, imagem, mapa mental, os links que
ela faz e os flashcards que você escreveu à mão. Os links para ela, o alarme e o histórico de revisão não são
copiados.

## Lixeira

*Mover para a lixeira* (Ctrl+Delete) oculta uma nota sem excluí-la. Um botão de desfazer aparece imediatamente, e
o botão **Lixeira** abaixo da lista de notas mostra as notas na lixeira: clique com o botão direito para **Restaurar** ou **Excluir
permanentemente**. **Esvaziar lixeira** exclui tudo o que há nela após pedir confirmação. Os links para notas na lixeira ficam ocultos
e voltam quando a nota é restaurada.

## Histórico de uma nota

O ZettelApp guarda as versões anteriores das suas notas dentro do cofre. *Editar ▸ Histórico da nota…* abre o
histórico da nota aberta: todas as versões, da mais recente para a mais antiga, com quando cada uma foi feita e por quem (você, um
assistente de IA via MCP, outro dispositivo pela sincronização ou uma importação).

Selecione uma versão para compará-la com a anterior: as alterações no título e nas tags são resumidas
acima, e o texto mostra o que foi removido como `[-removido-]` e o que foi adicionado como `{+adicionado+}`, também
em cores. **Restaurar esta versão** traz de volta o texto, o título, o link da fonte, a imagem, o mapa mental e as tags
dessa versão. Restaurar é uma edição como qualquer outra, então o texto que ela substitui continua no histórico.

Digitar não cria uma versão a cada tecla: uma sessão de edição vira uma única versão. Todas as versões são
guardadas por 30 dias; depois disso, a primeira de cada dia e, passado um ano, a primeira de cada semana. Excluir uma
nota de vez, pela lixeira, exclui também o histórico dela, e *Opções ▸ Backups ▸ Limpar histórico…* esquece
o histórico de todas as notas.

Para o histórico do cofre inteiro, e para desfazer de uma vez tudo o que uma importação ou um assistente fez, veja a
página **Atividade** (Ctrl+6) em [Primeiros passos](getting-started.md).
