# ZettelApp no Android

O ZettelApp para Android (8.0 ou posterior) está no [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp). É o mesmo ZettelApp, com
telas feitas para o toque: os mesmos cofres, notas iniciais, links, grafo, flashcards e idiomas do
desktop, e ele sincroniza com o seu computador por uma pasta compartilhada ou pelo Wi-Fi.

## O que ele faz

O celular tem os recursos do desktop, com textos e layout pensados para o toque. O que fica no desktop
está listado mais abaixo.

**Notas**

- A **lista de notas** busca por relevância como o desktop: texto completo, títulos e tags tolerantes a
  erros de digitação, a ontologia de tags e a proximidade de sentido. Ela filtra por tags e ordena por última
  edição, criação, título, mais links, proximidade de sentido ou menor número de links de distância da última
  nota aberta. **Toque e segure** uma nota para escolher várias e depois duplicá-las ou movê-las para a
  Lixeira. A Lixeira restaura notas ou as exclui de vez, também várias de uma só vez.
- O **editor** colore o Markdown enquanto você digita: títulos, listas e checklists, `[[links]]`, tags, linhas
  de flashcard e lacunas (cloze), fórmulas, código, citações, negrito e itálico. Digitar `[[` sugere títulos
  para ligar; digitar `\`, ou o botão **Tipo de link**, lista os tipos de link, e um tipo que não existe aparece em
  vermelho. A barra de ferramentas formata o texto, recua listas e insere imagens, desenhos, links da web e fórmulas
  (com pré-visualização). **Localizar e substituir** funciona na nota aberta. Uma nota também tem um link de
  origem e uma imagem de título.
- O **modo leitura** renderiza a nota como o desktop. As fórmulas (`$…$` e `$$…$$`) aparecem como MathML,
  diagramado pelo WebView com o JavaScript ainda desligado. `zettelapp/core/mathml.py` lê o LaTeX que o
  desktop desenha, e a fonte incluída Noto Sans Math (SIL OFL) permite que colchetes, raízes e operadores
  grandes se estiquem.
- **Links e sugestões** (o botão no topo de uma nota): links e backlinks com seus tipos, que podem ser
  alterados ou invertidos; links sugeridos para aceitar ou dispensar, que aprendem com as duas respostas; e os
  flashcards da nota, que podem ser editados ali.
- **Alarmes**: *Alarme* no menu de uma nota define uma data e uma hora; o Android mostra uma notificação nesse
  momento, mesmo com o app fechado, e tocar nela abre a nota.
- **Mapas mentais**: *Mapa mental* no menu de uma nota edita o mapa dela como estrutura de tópicos ou como mapa
  desenhado, como o do desktop (pince para dar zoom, arraste para mover, toque para escolher uma ideia). As
  ideias podem ser adicionadas, renomeadas, movidas, recuadas, ligadas a notas, desfeitas e refeitas. *A partir
  dos links* monta um mapa com os links da nota, *Transformar ideias em notas* cria uma nota ligada para cada
  ideia, e o mapa é exportado como imagem PNG ou SVG ou como arquivo do FreeMind (FreeMind, Freeplane e XMind o
  abrem). Com um teclado, as teclas do mapa do desktop funcionam: Tab adiciona um filho, Enter um irmão, F2
  renomeia, Delete remove e as setas navegam entre as ideias.
- **Histórico**: *Histórico* no menu de uma nota lista suas versões, cada uma comparada palavra por palavra
  com a anterior, e *Restaurar esta versão* traz uma de volta. **Atividade** (no menu da lista de notas) é o
  histórico do cofre, feito por você, por outros dispositivos ou por importações, com *Desfazer este lote* e os
  conflitos de sincronização a resolver.
- **Tags e conceitos** mostra a ontologia de tags como grafo e como lista editável; **Tipos de link** define a
  cor, o estilo de linha e a dica de cada tipo.

**Vendo o todo**

- O **grafo** dispõe as notas por forças em 2D ou 3D, com grupos e suas fronteiras, rótulos, filtros, um grafo
  local em torno de uma nota na profundidade escolhida, busca, difusão a partir de uma nota e *Salvar como
  imagem*. Uma nota escolhida no grafo abre, centraliza o grafo ou inicia um quiz sobre a vizinhança dela ou
  uma exportação dela com as notas ligadas.
- **Insights** conta notas, links, tags, palavras, flashcards e os cartões pendentes, faz gráficos de notas por
  mês, tags e tipos de link (cada gráfico também como tabela), lista os tópicos encontrados por agrupamento e as
  notas à espera de um link, e descreve a rede: componentes, agrupamento, a distribuição de graus e as notas que
  fazem a ponte ou a mantêm unida.

**Lembrando**

- **Revisão** dos flashcards pendentes, incluindo os de lacuna, e **quizzes**: múltipla escolha, respostas
  digitadas ou nomear notas, sobre a coleção inteira, uma tag, ou uma nota e as notas ao redor dela.
- **Enviar flashcards ao AnkiDroid** adiciona novos cartões ao AnkiDroid e atualiza os enviados antes.

**Perguntando**

- **Pergunte às suas notas** responde perguntas a partir das notas com um provedor de IA à sua escolha e cita
  as notas que usou. As chaves são guardadas criptografadas com uma chave do Android Keystore, fora dos
  backups. Uma opção coloca um botão Perguntar na lista de notas.

**Cofres, sincronização e arquivos**

- **Vários cofres**: *Configurações ▸ Cofre* lista os cofres do celular, abre outro ou cria um novo. Um cofre
  novo começa com as mesmas onze **notas iniciais** do desktop, escritas para o toque.
- **Sincronizar com o desktop** por uma pasta que os dois mantêm sincronizada (Syncthing, Nextcloud, Drive…):
  escolha-a em *Configurações ▸ Sincronização* e, no computador, escolha a mesma pasta em *Ferramentas ▸
  Sincronizar com pasta sincronizada…*. As rodadas acontecem quando o app abre, quando você sai dele e em
  *Sincronizar agora*; as imagens também vão junto. Na primeira vez, o celular entra no cofre do desktop e
  pergunta o que fazer com as notas que já tem: mesclá-las ou substituí-las (uma cópia de backup fica no
  celular). A pasta sincronizada pertence ao cofre em que foi escolhida.
- **Sincronizar por Wi-Fi**, sem precisar de pasta: em *Configurações ▸ Sincronizar por Wi-Fi*, digite o código
  que o computador mostra em *Ferramentas ▸ Sincronizar por Wi-Fi…* (ou digite lá o código do celular). Os dois
  dispositivos se pareiam uma vez e guardam o nome um do outro. Dispositivos pareados sincronizam sozinhos
  quando ficam ao alcance e pouco depois de uma edição, e tocar em um deles na lista sincroniza na hora. As
  imagens ainda não vão pelo Wi-Fi; a pasta sincronizada as leva.
- **Importe** arquivos do ZettelApp, JSON, arquivos Markdown e zips deles, exportações do Evernote e **pastas
  Markdown** inteiras, como um cofre do Obsidian ou uma exportação do Notion. **Exporte** como arquivo do
  ZettelApp, arquivos Markdown, um site, JSON, GraphML, DOT ou um baralho do Anki, da coleção inteira, de uma
  tag, ou de uma nota e suas notas ligadas. Os **backups diários** mantêm o número de cópias escolhido, e *Fazer
  backup agora* cria um na hora.
- **Links diretos**: `zettelapp://note/<id>` abre a nota correspondente, então os links nos cartões do Anki
  funcionam.

**O resto**

- As **configurações** cobrem o tema (claro, escuro, preto, alto contraste, cores do papel de parede, cores
  personalizadas), o idioma, o tamanho e o espaçamento do texto, onde as notas abrem, o atraso do salvamento
  automático, o espelhamento de links, o ajuste das sugestões, a classificação da busca com aprendizado a partir
  das marcações de *Resultado relevante*, e mais.
- **O Príncipe Perdido do Arquivo**, a pequena aventura do desktop pelos recursos, é oferecida uma vez em uma
  instalação nova e pode ser jogada de novo em *⋮ ▸ Sobre o ZettelApp*. Ela percebe o que você faz, então nunca
  há um botão de "Já fiz".
- *⋮ ▸ Sobre o ZettelApp* também tem links para a documentação, as atualizações e o rastreador de problemas.
- **Armazenamento**: os cofres ficam no armazenamento privado do app. (O armazenamento com escopo monta a pasta
  compartilhada `Documents`, mas não deixa o SQLite bloquear um banco de dados ali, por isso ela não é usada.)
  Logs, backups e as configurações do app seguem a mesma organização que o desktop usa, dentro dos diretórios
  privados do app.

### O que fica no desktop

- O **servidor MCP**, e a aprovação das alterações que agentes de IA fazem por meio dele.
- As citações do **Zotero**. Links `zotero://` ainda abrem o app do Zotero por um intent do Android.
- O **modelo de busca semântica** (onnxruntime). No celular, a proximidade de sentido vem, em vez disso, da
  análise semântica latente (LSA) das notas.
