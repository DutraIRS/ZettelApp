# Perguntas frequentes

### O ZettelApp é gratuito?

Sim. É gratuito e de código aberto, lançado em domínio público sob
[The Unlicense](https://github.com/DutraIRS/ZettelApp/blob/main/LICENSE). O recurso opcional de IA usa
a sua própria chave de API, então o provedor cobra diretamente de você.

### Como posso apoiar o ZettelApp?

Obrigado por perguntar! Você pode apoiar o ZettelApp no [Ko-fi](https://ko-fi.com/dutrairs). Os patrocinadores são
agradecidos nas notas de versão.
Relatar bugs, melhorar a documentação e divulgar o ZettelApp também ajudam.

### Precisa de internet?

Não. Tudo funciona offline. A internet é usada apenas para uma pequena verificação de atualização na inicialização (que você pode
desativar), quando você faz uma pergunta na página **Perguntar** e quando você abre um link. Veja
[Privacidade e segurança](privacy-and-security.md).

### O ZettelApp verifica atualizações?

Sim, uma vez na inicialização: uma requisição para um pequeno arquivo no site do projeto, sem nada sobre você ou
suas notas. Se existir uma versão mais nova, um aviso aparece no canto inferior direito. No Windows,
ele aparece quando a Microsoft Store já oferece a versão nova, o que pode levar de algumas horas a três dias
úteis depois do lançamento. Desative-o em
*Ferramentas ▸ Opções ▸ Geral ▸ Verificar atualizações ao iniciar o ZettelApp*, ou com **Não verificar atualizações**
no aviso. Veja [Primeiros passos](getting-started.md#atualizações).

### O que é o interruptor MCP na barra de status?

Ele permite que assistentes de IA como o Claude Desktop ou o Claude Code usem suas notas por meio do
[MCP](mcp-server.md). Fica **desligado toda vez que o ZettelApp inicia**. Enquanto estiver desligado, ou com o ZettelApp fechado,
os assistentes não conseguem alcançar suas notas. Depois de ligá-lo, reconecte o ZettelApp no seu cliente MCP (ou
reinicie o cliente).

### Posso usar um modelo no meu próprio computador?

Sim. Instale o [Ollama](https://ollama.com) e um modelo e, em *Ferramentas ▸ Opções ▸ Assistente de IA*, escolha
**Ollama (local)**: nenhuma chave de API é necessária, e a lista de modelos mostra os modelos que você tem instalados. Para
outro servidor local, como o LM Studio, escolha **OpenAI** e defina o **Endpoint** com o endereço dele, por exemplo
`http://localhost:1234/v1`. Veja [Traga seu próprio LLM](ai-assistant.md#traga-seu-próprio-llm).

### Onde estão minhas notas?

Na pasta do seu cofre, por padrão **Documentos\ZettelApp**: um banco de dados `zettel.db` e uma pasta `assets`.
*Arquivo ▸ Mostrar cofre no gerenciador de arquivos* a abre.

### Posso usar com OneDrive, Dropbox ou Google Drive?

Sim. Para usar as mesmas notas em vários computadores, dê a cada um a sua própria cópia do cofre e sincronize-as
pela pasta sincronizada com *Ferramentas ▸ Sincronizar com pasta sincronizada…*: veja
[Sincronizar entre dispositivos](export-import.md#sincronizar-entre-dispositivos). Você também pode manter o próprio cofre em uma pasta sincronizada
(*Arquivo ▸ Novo cofre…*), desde que o ZettelApp esteja fechado em um computador antes de o cofre ser aberto em
outro: dois computadores gravando o mesmo banco de dados ao mesmo tempo podem causar conflitos.

### Como mudo para outro computador?

Copie a pasta do cofre, ou use *Arquivo ▸ Exportar…* ▸ **Arquivo do ZettelApp** e importe-o no outro
computador. Para continuar trabalhando nos dois, copie a pasta e [sincronize-os](export-import.md#sincronizar-entre-dispositivos): um arquivo
importado vira um cofre separado.

### Posso usar meu cofre do Obsidian?

Sim. *Arquivo ▸ Importar pasta Markdown…* importa arquivos Markdown com seu front matter, `#tags`,
`[[links]]` e imagens. Seus arquivos do Obsidian não são alterados. No sentido contrário, exporte para **arquivos
Markdown** e abra a pasta no Obsidian.

### Por que IDs "Zettel" como 20261027153012?

Cada nota recebe um ID permanente a partir do momento em que foi criada (ano, mês, dia, hora, minuto, segundo).
Os títulos podem mudar; os IDs não, então os links por ID nunca quebram. Você raramente precisa vê-los.

### Qual é a diferença entre um link no texto e um link no painel lateral?

Ambos são links de verdade. Os `[[Links]]` no texto fazem parte da sua escrita e são removidos apagando-os
do texto. Os links adicionados com **Adicionar link…** ou aceitando uma sugestão não estão no texto. Você pode
alterar o tipo deles, inverter a direção ou removê-los no painel lateral.

### Por que uma sugestão diz apenas "18% · possível"?

O número é a estimativa honesta do modelo de que você ligaria as duas notas. Em um cofre jovem ou esparso,
a maioria dos pares de notas não tem relação, então até boas sugestões começam modestas. A ordem das sugestões
é o que mais importa, e as estimativas melhoram conforme você liga e dispensa. Veja
[Sugestões de links](link-suggestions.md).

### Funciona no macOS ou no Linux?

Linux, sim: desktops de 64 bits (X11 ou Wayland) têm um `.deb` para Debian, Ubuntu e Mint e um `.tar.gz`
portátil para qualquer outra distribuição; veja [Primeiros passos](getting-started.md). O macOS não é suportado.

### Existe um aplicativo para celular?

Sim, para Android 8.0 ou posterior, no [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp). Ele sincroniza com o desktop por uma pasta
compartilhada ou pelo Wi-Fi; veja [ZettelApp no Android](android.md). Não há aplicativo para iPhone.

### O aplicativo está disponível em outros idiomas?

Sim. O instalador e o aplicativo são traduzidos para espanhol, português (Brasil), francês, alemão, italiano,
russo, chinês simplificado, japonês, coreano e árabe. Por padrão, o aplicativo segue o idioma do seu sistema;
altere-o em *Opções*. Textos ausentes recorrem ao inglês.

### Como desinstalo, e o que acontece com meus dados?

No Windows, use *Configurações ▸ Aplicativos ▸ Aplicativos instalados ▸ ZettelApp ▸ Desinstalar*. O desinstalador oferece uma opção desmarcada **Apagar
também minhas configurações e dados do ZettelApp** que remove preferências, chaves de API salvas, logs, cache e
backups automáticos, **e todas as suas notas** (bancos de dados e anexos dos cofres). Desmarcada, suas notas são mantidas. No Linux, remova o pacote (`sudo apt remove zettelapp`, ou desinstale
pelo seu centro de aplicativos); suas notas e suas configurações em `~/.config/ZettelApp` permanecem, a menos que você
as exclua. Na versão portátil, exclua a pasta dela; as preferências ficam no registro em
`HKEY_CURRENT_USER\Software\ZettelApp` no Windows, ou em `~/.config/ZettelApp/ZettelApp.conf` no Linux; os
logs e backups em `%LOCALAPPDATA%\ZettelApp` no Windows, ou `~/.local/share/ZettelApp` no Linux.

### Algo deu errado. Onde estão os logs?

Em `%LOCALAPPDATA%\ZettelApp\Logs` no Windows, ou `~/.local/share/ZettelApp/Logs` no Linux. Inclua a parte relevante quando
[relatar um problema](https://github.com/DutraIRS/ZettelApp/issues). Verifique antes que ela não contém nada
privado.
