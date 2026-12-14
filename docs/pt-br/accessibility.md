# Acessibilidade

O ZettelApp deve poder ser usado por todos: com um leitor de tela, só com o teclado e com baixa
visão. Esta página reúne o que o app faz e onde configurar.

## Leitores de tela

O ZettelApp funciona com o **Narrador** no Windows e o **Orca** no Linux — os dois leem as mesmas interfaces
de acessibilidade do Qt, então um só app atende aos dois.

Todas as páginas e diálogos foram auditados por meio dessas interfaces. Cada controle tem um nome, inclusive
os botões só com ícone (a descrição deles fica na dica de ferramenta, que o leitor também lê). Os painéis são lidos
na ordem em que aparecem na tela, e uma escolha entre várias opções é lida como o que ela é — a barra de páginas como
abas, os botões de visualização e de 2D/3D como botões de opção — e não como uma fileira de caixas de seleção idênticas.

O que aparece sem tirar o seu foco é anunciado: mensagens na barra de status e na barra de informações,
o aviso de atualização e as dicas no canto da janela, a ideia do mapa mental que você seleciona
e a resposta de uma revisão quando você a revela. Os erros interrompem o leitor; todo o resto espera que ele
fique em silêncio. As mensagens que somem sozinhas ficam pelo menos tanto tempo quanto o Windows mantém as próprias
notificações (*Configurações ▸ Acessibilidade ▸ Efeitos visuais ▸ Ignorar notificações após este período*), então
aumentar esse valor dá a você mais tempo para lê-las.

## O teclado

Toda ação tem um atalho; a lista completa está em [Atalhos de teclado](keyboard-shortcuts.md), e
*Ajuda ▸ Atalhos de teclado* mostra a mesma lista no app. Todos os menus também têm teclas de acesso: pressione
**Alt** e depois a letra sublinhada.

Assim que você se move com o teclado (Tab, F6, uma tecla de acesso), um **anel** mostra onde está o foco: na
cor do texto do tema, com uma linha da cor do fundo por dentro, para que ele se destaque em todos os temas,
inclusive o Alto contraste. Ele acompanha o foco até você clicar, então o mouse nunca o faz aparecer.

**F6** move entre as partes da janela, como em outros apps do Windows: os botões das páginas, a lista de
notas, a nota e o painel de links (nas outras páginas, os botões e a página). A cada vez, ele
para onde você estava por último naquela parte; Shift+F6 vai no sentido contrário.

No texto da nota, o Tab recua o texto e, no mapa mental, adiciona uma ideia, então **Ctrl+Tab** é o jeito de seguir em frente:
ele vai para a próxima aba da nota (*Nota*, *Mapa mental*, *Flashcards*), e Ctrl+Shift+Tab para a
anterior. No mapa mental, as setas do teclado movem entre as ideias e a **tecla de menu** abre o
menu da ideia selecionada, onde você a liga a uma nota.

Se você preferir que o Tab sempre siga em frente, ative **Tab vai para o próximo controle** em
*Opções ▸ Acessibilidade*: Tab e Shift+Tab passam então a sair do texto da nota e do mapa mental como
qualquer outro controle. **Insert** adiciona uma ideia ao mapa de qualquer forma.

## Baixa visão

**Tamanho da interface**, em *Opções ▸ Acessibilidade*, aumenta juntos o texto, os ícones e os botões,
de 100 a 200 %, para que nada fique cortado. Ele vale quando o ZettelApp for aberto
de novo. Em *Usar a configuração do sistema*, ele segue *Configurações ▸ Acessibilidade ▸ Tamanho do
texto* do Windows.

Outras quatro configurações ficam em *Opções ▸ Geral*:

- **Tema do aplicativo ▸ Alto contraste**: cores fortes e simples para o texto, as bordas e a cor de destaque, na
  família escura. Os outros temas (Claro, Escuro, Preto (OLED)) também aceitam cores personalizadas. *Cores de alto
  contraste* em *Opções ▸ Acessibilidade* é o mesmo interruptor. Com o tema em *Usar a configuração do
  sistema*, o ZettelApp segue um tema de contraste do Windows nas cores do próprio tema, então *Deserto*
  continua claro e *Céu noturno* escuro, e muda junto com ele.
- **Tamanho do texto do editor**: de 9 a 20 pt para o editor, a pré-visualização e o modo leitura.
- **Fonte do texto do editor**: qualquer fonte instalada no computador, para os mesmos três; *Padrão do
  tema* volta à fonte do tema. A caixa de fonte na barra de ferramentas acima do título também a muda. No celular, o botão de
  fonte na barra de formatação oferece Com serifa, Monoespaçada e Cursiva.
- **Espaçamento entre linhas** e **Espaço entre parágrafos**: porcentagens que deixam o texto do modo leitura
  mais espaçado sem mudar o tamanho do texto.

A paleta categórica usada para clusters e grupos de tags foi verificada contra as deficiências
de visão de cores mais comuns, nos dois temas, e cada grupo tem nome na legenda do grafo, então
a cor nunca é a única coisa que distingue os grupos.

Com os *Efeitos de animação* do Windows desligados (ou *Reduzir animações* em outros desktops), o contorno
que indica o caminho na aventura fica parado em vez de pulsar. Nada mais se move a menos que
você peça: o grafo 3D gira e a difusão é reproduzida apenas pelos seus próprios botões.
