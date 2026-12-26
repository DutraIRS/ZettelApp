# Exportar e importar

## Exportar

*Arquivo ▸ Exportar…* (Ctrl+Shift+E) exporta **a coleção inteira ou qualquer parte dela**:

| Escopo | O que é exportado |
|---|---|
| **Coleção inteira** | Todas as notas (exceto a Lixeira). |
| **Nota atual e notas ligadas** | A nota aberta e as notas a até **Profundidade** links dela, seguindo links nos dois sentidos: um *subgrafo*. |
| **Notas com a tag** | Notas com a tag, incluindo tags aninhadas (`math` inclui `math/algebra`). |

A caixa de diálogo mostra quantas notas, links e flashcards o escopo contém. Você também pode exportar pela
lista de notas (clique com o botão direito ▸ *Exportar com notas ligadas…*), pelo menu ⋯ de uma nota, pelo grafo (o botão de exportação
exporta as notas na tela) e pelo menu de um nó do grafo.

### Formatos

| Formato | Arquivo | Conteúdo |
|---|---|---|
| **Arquivo do ZettelApp** | `.zip` | Tudo, incluindo imagens: notas, links tipados, tipos de link (com suas cores, estilos de linha e pontas de seta), flashcards, mapas mentais, a ontologia de tags. Reimporte-o no ZettelApp em qualquer computador. Ideal para backups e para mover cofres. |
| **Arquivos Markdown** | `.zip` | Um arquivo `.md` por nota com front matter YAML (id, título, tags, link da fonte, datas, links tipados, mapa mental) e `[[links wiki]]` entre os arquivos. Os links não escritos no texto são listados em *Links* como `type:: [[Nota]]`, e os flashcards manuais em *Flashcards* como `Q:`/`A:`. As imagens ficam em `assets/`. Abre no Obsidian e em outros editores Markdown. |
| **Site** | `.zip` | Um site estático autocontido: um índice com uma visão geral do grafo, um índice de tags e uma página por nota, com os links desenhados nas cores e estilos de linha de seus tipos de link, mapas mentais e flashcards (respostas reveladas ao clicar). Sem scripts; funciona offline abrindo o `index.html`. Temas claro e escuro. |
| **JSON** | `.json` | Dados estruturados para scripts e outras ferramentas (imagens referenciadas, não incluídas). |
| **GraphML** | `.graphml` | O grafo de links para Gephi, yEd, Cytoscape ou NetworkX, com títulos, tags e datas nos nós e tipos de link nas arestas (direcionadas ou não), com a cor, o estilo de linha e a ponta de seta de cada tipo. |
| **Graphviz DOT** | `.dot` | O grafo como um diagrama Graphviz, com os tipos de link coloridos, rotulados e estilizados: linhas sólidas, tracejadas ou pontilhadas (o Graphviz desenha as linhas traço-ponto e traço longo como tracejadas) e a ponta de seta de cada tipo; os tipos não direcionados não têm setas. |
| **Baralho do Anki** | `.apkg` | Os flashcards das notas exportadas. Veja [Anki](review-and-anki.md#anki). |

As exportações são gravadas em um arquivo temporário e movidas para o lugar somente quando completas, então uma
exportação interrompida nunca deixa um arquivo pela metade. Elas rodam em segundo plano, e **Mostrar na pasta** revela o
resultado no gerenciador de arquivos.

Os mapas mentais também têm sua própria exportação (PNG, SVG ou FreeMind `.mm`) na aba **Mapa mental**, e o grafo
pode ser salvo como uma imagem PNG.

## Importar

*Arquivo ▸ Importar…* aceita:

- **Arquivos do ZettelApp** (`.zip`) e exportações **JSON**;
- **Arquivos Markdown** (`.md`) ou um **`.zip` de arquivos Markdown**;
- **Exportações do Evernote** (`.enex`);
- **Baralhos e coleções do Anki** (`.apkg`, `.colpkg`), com seus cartões: veja [Do Anki](#do-anki);
- *Arquivo ▸ Importar pasta Markdown…* para uma pasta de arquivos Markdown, como um **cofre do Obsidian**.
- Outros apps que exportam Markdown, como **Notion**, Joplin, Bear ou Logseq, são importados do mesmo jeito.

O que é mantido:

- **De arquivos do ZettelApp e JSON:** as notas mantêm seus IDs, links tipados, flashcards, mapas mentais e
  imagens. Os tipos de link que o cofre ainda não tem são adicionados com suas cores e estilos; os que ele tem
  mantêm os seus. Importar o mesmo arquivo duas vezes ignora as notas que não mudaram. Se um ID já está
  em uso por outra nota, a nota importada recebe um novo ID e os links são atualizados.
- **De Markdown:**
  - o título vem do `title` do front matter, do primeiro `# título` ou do nome do arquivo;
  - as tags vêm de `tags` do front matter e de `#hashtags` em linha;
  - o link da fonte vem de `url` ou `source`, e a data de criação de `created`;
  - `[[links wiki]]` (incluindo os links por nome de arquivo do Obsidian) e `type:: [[links]]` viram links;
  - as imagens referenciadas com `![](path)` ou `![[image.png]]` do Obsidian são copiadas para o cofre;
  - links para outros arquivos Markdown (`[texto](Nota.md)`, como o Notion os escreve), nomes em
    `aliases` no front matter e notas incorporadas (`![[Nota]]`) viram links; os longos IDs do Notion
    ficam fora dos títulos;
  - pastas ocultas como `.obsidian` e `.trash` são ignoradas;
  - a própria exportação Markdown do ZettelApp é importada de volta com seus links tipados, flashcards e mapas mentais.
- **Do Evernote:** cada nota mantém título, texto (títulos, listas, checklists, negrito, itálico, links e
  tabelas como linhas de texto), tags, link da fonte e data de criação. As imagens são copiadas para o
  cofre; os demais anexos não, e os nomes deles ficam no texto. Texto criptografado é omitido.

### Do Anki

Escolha um baralho (`.apkg`) ou uma coleção inteira (`.colpkg`) exportados do Anki ou do AnkiDroid.
Antes de importar qualquer coisa, uma janela pergunta no que eles se transformam e mostra uma nota como
ela vai chegar (passe pelas notas com **Anterior** e **Próxima**):

- **Baralhos**: desmarque os baralhos que devem ficar de fora. Um baralho dentro de outro aparece como *Pai ▸ Filho*.
- **Cada nota**, escolhida para cada tipo de nota (*Basic*, *Basic (and reversed card)*, *Cloze*, os seus):
  - **Título**: qualquer um dos campos, ou **A pergunta do primeiro cartão**. O padrão é o campo de
    ordenação do Anki (*Front* no Basic). Se o campo estiver vazio, vale o primeiro campo com texto.
  - **Texto**: os campos que formam o texto da nota, na ordem que você quiser (arraste-os no computador;
    no Android, use as setas). **Cada campo sob o seu nome, como título** coloca cada um sob um título
    `### Nome do campo`.
  - **Tipos de cartão**: quais cartões do tipo de nota viram flashcards, mostrados pelo que perguntam:
    *Card 1 · Front → Back*, *Card 2 · Back → Front*. Assim, uma nota *Basic (and reversed card)* dá dois
    flashcards, ou só o que você mantiver.
- **Flashcards**: sem **Criar flashcards**, só as notas chegam. **Manter o agendamento do Anki** traz a
  data de revisão, o intervalo, a facilidade e os lapsos de cada cartão; **Começá-los como cartões novos**
  deixa todos para uma primeira revisão. Cartões suspensos ficam de fora, a menos que você os inclua.
- **Tags**: as tags do Anki vêm junto (`lang::spanish` vira `lang/spanish`), e **Marcar cada nota com a
  tag do seu baralho** acrescenta o nome do baralho como tag.

Cada cartão vira o flashcard que o Anki mostra: a pergunta e a resposta tiradas do modelo do cartão, com
negrito, itálico, listas e imagens. Uma nota **cloze** dá um flashcard para cada lacuna, com a parte
escondida como **[…]** (ou **[dica]**) na pergunta e em negrito na resposta; no texto da nota, as lacunas
aparecem como texto comum. Nos cartões de resposta digitada aparece a resposta esperada. Fórmulas MathJax e LaTeX viram fórmulas do ZettelApp.

As imagens são copiadas para o cofre. Os sons ficam de fora, já que um cofre guarda imagens e não sons,
assim como os cartões de oclusão de imagem, que só o Anki consegue desenhar (as notas deles chegam mesmo
assim); a importação diz quantos. Importar o mesmo pacote de novo pula as notas que já vieram.

O Anki 2.1.50 e posteriores compactam os pacotes com Zstandard, que o ZettelApp lê. Se mesmo assim um pacote não
puder ser lido, exporte-o de novo no Anki com **Suporte a versões antigas do Anki** marcado.

No Android, abra **Configurações ▸ Importar notas** e escolha o arquivo: as mesmas opções aparecem em
uma só tela.

### Segurança

Os arquivos importados são tratados como não confiáveis:

- os caminhos dentro dos arquivos compactados são verificados, então nada pode ser gravado fora da importação (sem "zip-slip");
- arquivos compactados com arquivos demais, dados demais ou taxas de compressão suspeitas ("bombas" de descompressão)
  são recusados;
- cada campo tem o tipo verificado e o tamanho limitado;
- as imagens são reverificadas pelo conteúdo;
- imagens remotas e links para outros lugares do disco não são importados.

Um backup diário é feito quando um cofre é aberto, e você pode fazer um a qualquer momento com *Arquivo ▸ Fazer backup do cofre
agora*. Veja [Privacidade e segurança](privacy-and-security.md).

## Sincronizar entre dispositivos

*Ferramentas ▸ Sincronizar com pasta sincronizada…* mantém um cofre igual em vários computadores por meio de qualquer pasta
que todos eles mantenham sincronizada: OneDrive, Dropbox, Google Drive, Nextcloud, Syncthing, uma unidade de rede ou
um pendrive. Não há conta nem servidor: o ZettelApp grava arquivos nessa pasta, e o seu serviço de sincronização
os leva.

1. **Comece todos os dispositivos a partir de uma cópia do mesmo cofre.** Feche o ZettelApp, copie a pasta do cofre para
   o outro computador e abra-a lá com *Arquivo ▸ Abrir cofre…*. Mantenha cada cópia fora da pasta
   sincronizada, para que o serviço de sincronização não copie o próprio banco de dados. Um cofre reconstruído a partir de um arquivo com
   *Arquivo ▸ Importar…* é um cofre diferente e não sincroniza com o original.
2. **Sincronize em cada dispositivo**: escolha *Ferramentas ▸ Sincronizar com pasta sincronizada…* e selecione a pasta sincronizada,
   a mesma em todos os dispositivos, todas as vezes. Uma rodada envia o que mudou neste dispositivo desde a sua
   última rodada e depois traz o que os outros dispositivos enviaram. A barra de status diz quantas notas foram
   em cada sentido.
   O ZettelApp se lembra da pasta: *Ferramentas ▸ Opções ▸ Sincronização* a mostra, sincroniza com ela em um clique
   (*Sincronizar agora*), troca ou esquece a pasta, e tem logo abaixo a chave da sincronização por Wi-Fi.
3. **Cuide da ordem.** As alterações de um dispositivo chegam aos outros quando o serviço de sincronização as copia:
   sincronize no computador em que você trabalhou, deixe a pasta se atualizar e depois sincronize no próximo.

Na pasta sincronizada, o ZettelApp grava em uma pasta oculta `.zettelapp-sync`, um log por dispositivo e
cofre. Cada dispositivo grava apenas o seu próprio log, então o serviço de sincronização nunca tem dois dispositivos editando o mesmo
arquivo. As imagens que as suas notas mostram vão para a pasta `assets` dela, e cada dispositivo copia as que
lhe faltam; as imagens recebem o nome do seu conteúdo, então uma cópia nunca substitui uma imagem diferente.

### Sincronizar por Wi-Fi

*Ferramentas ▸ Sincronizar por Wi-Fi…* move os mesmos logs sem nenhuma pasta: os dispositivos de uma mesma rede local
os entregam uns aos outros. Um cofre com a sincronização por Wi-Fi ligada se anuncia na rede sob um
hash do id do cofre (a rede não fica sabendo nenhum nome) e encontra os dispositivos que anunciam o mesmo hash.

O emparelhamento acontece uma vez para cada par de dispositivos: com o diálogo aberto nos dois, um mostra um
código de nove dígitos e o outro o digita. O código nunca trafega: ele serve para os dois dispositivos se
reconhecerem enquanto combinam uma chave aleatória, que ninguém que escute a rede consegue descobrir. Os dois guardam
essa chave, e a partir daí eles só conversam por uma conexão criptografada que exige essa chave — um dispositivo não emparelhado
não recebe resposta nenhuma. *Esquecer* encerra um emparelhamento.

Depois de cinco tentativas erradas, o código muda. Se um dos dois dispositivos tiver um ZettelApp mais antigo, atualize-o
antes de emparelhar. Os dispositivos marcados com *emparelhar de novo* foram emparelhados por uma versão anterior, com uma
chave que alguém que estivesse na rede naquele momento poderia ter descoberto: emparelhe-os mais uma vez.

Quando o outro dispositivo guarda outro cofre, um dos dois pergunta se deve entrar nele: o celular ou, entre dois
computadores ou dois celulares, aquele que digitou o código. **Mesclar** traz as notas dele para o outro cofre,
**Substituir** abre mão delas em favor das do outro (uma cópia de backup fica), e nos dois casos ele passa a sincronizar
com aquele cofre. *Agora não* deixa os dois cofres como estavam.

Uma rodada acontece quando o cofre é aberto, de novo pouco depois de cada edição e em *Ferramentas ▸ Sincronizar agora por
Wi-Fi*: cada lado diz até onde já leu os logs do outro e recebe apenas o que lhe falta; depois, a
mesma mesclagem da pasta sincronizada o aplica. Os dispositivos repassam: uma nota pode chegar ao terceiro dispositivo
pelo segundo. A mesma regra de *Quando uma nota mudou em dois dispositivos* decide quem vence, e as
mesmas coisas trafegam ou não. Os dois jeitos ao mesmo tempo funcionam bem: se a própria pasta do cofre estiver em uma pasta
sincronizada, a sincronização da pasta e a sincronização por Wi-Fi movem os mesmos logs.

### Quando uma nota mudou em dois dispositivos

A edição mais recente de uma nota vence, em todos os dispositivos. Se a edição que perdeu foi feita neste computador, ela
não é jogada fora: ela espera na página **Atividade** (Ctrl+6), em *Conflitos*, com uma comparação
da sua edição com a do outro dispositivo. *Manter a outra* resolve o conflito; *Manter a minha* traz a sua edição de volta, e a próxima
rodada a envia aos outros dispositivos.

### O que trafega

- **Sincronizado:** o título, o texto, as tags, o link da fonte, a imagem, o mapa mental e o alarme de cada nota; notas novas;
  notas movidas para a lixeira ou restauradas dela. Links e flashcards escritos no texto de uma nota vão
  junto com ela.
- **Imagens:** pela pasta sincronizada, as imagens que as notas mostram viajam com elas. Por Wi-Fi, não:
  copie-as para as pastas `assets` dos cofres dos outros dispositivos, ou sincronize também por uma pasta.
- **Não sincronizado:** links adicionados apenas no painel *Links* e flashcards adicionados apenas na aba *Flashcards*;
  o esvaziamento da lixeira; os tipos de link, a ontologia de tags e o histórico de revisão; as suas opções.
