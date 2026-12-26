# Notas y enlaces

## Escribir notas

Las notas se escriben en **Markdown**: `**negrita**`, `*cursiva*`, `# encabezados`, listas, `> citas`,
`` `código` ``, bloques de código delimitados, tablas y `~~tachado~~`. La barra de herramientas sobre el editor inserta los
más comunes, y Ctrl+B / Ctrl+I funcionan como siempre. Las listas continúan al pulsar Enter.

El editor tiene tres modos (Ctrl+E alterna entre ellos): **Editar**, **Vista dividida** (texto y vista previa uno
junto al otro) y **Vista de lectura**: solo la vista previa, en una columna de ancho cómodo, con el título y
el enlace de la fuente bloqueados para que nada cambie por accidente. La pestaña entre el texto y la vista
previa oculta el texto para leer y lo vuelve a mostrar (arrástrala para cambiar el tamaño). El modo que
elijas se recuerda en el próximo inicio; una nota nueva siempre se abre con su texto, lista para escribir.

*Opciones ▸ General ▸ Vista previa y vista de lectura* define cómo la vista previa dispone el texto: si un solo salto de línea empieza una línea nueva (como en el editor) o las líneas se unen en un solo párrafo hasta una línea en blanco (Markdown estándar), la alineación al inicio o justificada, el interlineado y el espacio entre párrafos.

Por seguridad, el HTML sin procesar de una nota se muestra como texto y nunca se renderiza. Los enlaces de la vista previa solo abren páginas
web (`http`, `https`), correo electrónico (`mailto`), notas, elementos de Zotero y archivos locales (se muestran en tu administrador de archivos,
consulta [Enlaces a archivos locales](#enlaces-a-archivos-locales)). Consulta [Privacidad y seguridad](privacy-and-security.md).

### Seguir enlaces

- **En el editor**, **Ctrl+clic** sigue un `[[enlace a nota]]` (creando la nota si aún no existe),
  un enlace web, de correo o de Zotero, un enlace a un archivo local o una `#etiqueta` (que lista las notas con esa etiqueta).
  Pasa el cursor sobre el texto y un cuadro de ayuda indica qué hará el clic. Un clic normal solo coloca el cursor de texto, así
  que aún puedes editar el texto del enlace.
- **En la vista previa**, un clic normal sigue los enlaces.

### Enlaces a archivos locales

*Insertar ▸ Enlazar a un archivo…* (o el botón de carpeta de la barra de herramientas) te permite elegir un archivo e inserta un enlace
como `[informe.pdf](file:///C:/Users/me/Documents/report.pdf)`. Arrastrar al texto de la nota un archivo que no sea una imagen
hace lo mismo. El archivo se enlaza donde está; no se copia nada a la bóveda.

Al hacer clic en el enlace en la vista previa, o Ctrl+clic en el editor, se abre **tu administrador de archivos con el archivo
seleccionado**. El archivo en sí nunca se abre ni se ejecuta. Solo se permiten rutas de una unidad local: las rutas de red
(UNC) como `\\servidor\recurso\archivo.pdf` se rechazan, porque consultarlas puede enviar tus credenciales de red
a ese servidor.

En KDE Plasma, cuando Dolphin es tu administrador de archivos predeterminado, Dolphin muestra el archivo aunque
haya otro administrador de archivos instalado.

Cada nota tiene:

- un **título** (el campo grande de la parte superior);
- un **ID**, una marca de tiempo como `20261027153012`, que se muestra bajo el título (*Más ▸ Copiar ID de la nota*);
- opcionalmente **etiquetas**, un **enlace de la fuente**, una **imagen**, un **mapa mental** y **tarjetas**.

## Enlaces entre notas

### Enlaces wiki

Escribe `[[` y empieza a escribir un título: ZettelApp lo completa a partir de tus notas. Dentro de una nota, todos estos enlazan:

```markdown
Ver [[Curva del olvido]].
Ver [[20261027153012]].              (por ID)
Ver [[Curva del olvido|la curva]].   (texto de enlace personalizado)
```

Ctrl+K (*Insertar ▸ Enlazar a nota…*) abre un selector que busca en títulos y texto y te permite elegir el
tipo de enlace. Un enlace a un título que aún no existe se muestra en gris en la vista previa; haz clic en él para crear
esa nota. Cuando más tarde creas o renombras una nota, se actualizan los enlaces que mencionan su título.

Si varias notas tienen el mismo título, cada una aparece con una etiqueta que las demás no tienen, como en
*Imperativo (latín)*, o con la fecha en que se creó. Al elegir una se escribe un enlace con el ID de la nota,
`[[20261027153012|Imperativo (latín)]]`, que siempre lleva a esa nota; el texto después de `|` puedes cambiarlo.
Un título escrito a mano, `[[Imperativo]]`, lleva a la más antigua de ellas.

### Enlaces con tipo

Los enlaces pueden decir **cómo** se relacionan dos notas. Pon el tipo de enlace delante del enlace, seguido de `::`:

```markdown
supports:: [[Curva del olvido]]
contradicts:: [[Releer apuntes]]
part_of:: [[Método Zettelkasten]]
```

Los tipos de enlace integrados son:

| Tipo | Nombre | Nombre inverso | Dirigido | Línea | Punta de flecha |
|---|---|---|---|---|---|
| `related` | Relacionada con | Relacionada con | no | continua, gris | ninguna |
| `supports` | Apoya a | Apoyada por | sí | guiones, verde | triángulo relleno |
| `contradicts` | Contradice a | Contradice a | no | punteada, roja | ninguna |
| `extends` | Amplía a | Ampliada por | sí | guion-punto, azul | triángulo relleno |
| `example` | Ejemplo de | Tiene ejemplo | sí | guion-punto-punto, ámbar | círculo |
| `part_of` | Parte de | Contiene | sí | guion largo, morada | rombo |
| `cites` | Cita a | Citada por | sí | continua, turquesa | flecha abierta |

Estos son los estilos de una bóveda nueva; puedes cambiarlos (ver más abajo). Una bóveda creada con una versión anterior
conserva las líneas que tenía.

Un `[[enlace]]` simple es *Relacionada con*. En lugar del id puedes escribir el nombre del tipo, en cualquier idioma
que use la bóveda (`apoia::` además de `supports::`).

Un tipo dirigido también puede escribirse desde el otro extremo con su **nombre inverso**: en la nota B,
`supported_by:: [[A]]` es el mismo enlace que `supports:: [[B]]` escrito en A. Así, con un tipo
*Discusses* / *Discussed by*, una nota puede decir `discussed_by:: [[Gramsci]]`.

### Elegir un tipo al escribir

Escribe `\` al principio de una línea o después de un espacio para ver los tipos de enlace; un tipo dirigido aparece en los
dos sentidos (*Parte de* y *Contiene*). Sigue escribiendo para acotar la lista. Al elegir uno se escribe `part_of::[[` en lugar
de la `\`, y se abre la lista de notas para la otra mitad del enlace. Delante de un enlace que ya está escrito solo se escribe
`part_of::`, y ese enlace pasa a tener el tipo. Si ningún tipo coincide con lo que has escrito, la lista ofrece crear uno con
ese nombre.

No hay nada elegido hasta que escribes una letra o pulsas ↓, así que `\` y Enter sigue siendo un salto de línea, y la lista no
aparece en código ni en fórmulas. En Android, el botón **Tipo de enlace** sobre el teclado abre la misma lista.

### Tipos que no existen

Un enlace escrito con un nombre que ningún tipo tiene, como `equivalent_to::[[B]]`, enlaza las dos notas igualmente, como
*Relacionada con*. El nombre aparece marcado en el texto, con un subrayado ondulado en el escritorio y en rojo en Android, y
el panel lateral dice *tipo desconocido*. Haz clic derecho en él para
**crear el tipo de enlace**, o para cambiarlo por el que se le parece si es una errata (`suports`); en Android, pon el cursor
en él. ZettelApp nunca crea un tipo por su cuenta.

En cuanto el tipo existe, todos los enlaces ya escritos con su nombre, en cualquier nota, pasan a ser de ese tipo.

### Enlaces dirigidos y no dirigidos

Un tipo **dirigido** se lee distinto desde cada lado. Si la nota A *apoya a* la nota B, los retroenlaces de B
muestran A como *Apoyada por*. Los enlaces dirigidos tienen puntas de flecha en el grafo y siguen siendo dirigidos en las exportaciones.
Los tipos **no dirigidos**, como *Relacionada con* y *Contradice a*, se leen igual en ambos sentidos. Cuando ambas notas se escriben un enlace no dirigido entre sí, se muestra una sola vez.

Para que el texto de ambas notas vaya a la par, ajusta *Herramientas ▸ Opciones ▸ Tipos de enlace ▸ Cuando una nota enlaza otra en su texto* para escribir el enlace al final o al principio de la nota enlazada: al escribir `discusses:: [[B]]` en A se añade `discussed_by:: [[A]]` a B (y `related:: [[A]]` para un enlace simple), y al borrar el enlace del texto de A esa línea desaparece de B. Viene desactivado.

Para invertir un enlace dirigido creado al revés, haz clic derecho en él en el panel lateral y elige
**Invertir dirección**. Los enlaces escritos en el texto se invierten editando el texto.

### Enlaces implícitos

Un tipo de enlace puede ser **transitivo**: entonces un enlace de A a B y otro de B a C significan también uno de A a C.
Marca **Transitivo** para ese tipo en *Herramientas ▸ Opciones ▸ Tipos de enlace*. Está desactivado en todos hasta que lo hagas.

- Un tipo **no dirigido** se sigue en ambos sentidos. Con un tipo *Equivale a*, si A equivale a B y B a C, las tres son
  equivalentes, sea cual sea la nota en la que se escribió cada enlace.
- Un tipo **dirigido** se sigue solo en su dirección. Si una rueda es *parte de* un coche y el coche es *parte de* una flota,
  la rueda es parte de la flota; la flota no es parte de la rueda, y dos partes del mismo coche no quedan enlazadas entre sí.

El panel lateral muestra estos enlaces en **Enlaces implícitos**, con las notas por las que pasan. Se deducen de tus
enlaces, nunca se escriben en tus notas y no cuentan como enlaces; para quitar uno, quita un enlace del que se deduce. El
grafo los dibuja, más tenues que el resto, cuando marcas **Mostrar enlaces implícitos** en su menú **Tipos de enlace**.

Deja la casilla sin marcar donde la regla no se cumple: una nota que contradice a la que contradice la tuya bien puede
estar de acuerdo contigo.

### Enlaces en el panel lateral

El panel lateral enumera los **Enlaces** (salientes) de la nota y sus **Retroenlaces** (entrantes), cada uno con su tipo.

- **Añadir enlace…** crea un enlace sin escribirlo en el texto.
- Haz clic derecho en un enlace para abrir la otra nota, cambiar el tipo de enlace, invertir su dirección o quitarlo.
  Los enlaces escritos en el texto se quitan editando el texto.
- Desde la lista de notas, haz clic derecho en otra nota y elige **Enlazar desde la nota abierta como**.

### Tus propios tipos de enlace

Añade, renombra, cambia el estilo o elimina tipos de enlace en *Herramientas ▸ Opciones ▸ Tipos de enlace*. Elige un tipo en la lista y
cámbialo junto a la lista:

- **Nombre** y **Nombre inverso**: cómo se lee el enlace desde su origen y desde su destino. El nombre
  inverso (y la punta de flecha) solo aparecen en los tipos dirigidos; mientras no le des uno, sigue al nombre («Nameon» se lee
  «Nameon (inverso)»). En el texto, `reverse_nameon::` siempre sirve para la dirección inversa, sea cual sea el
  nombre inverso.
- **Dirigido**: si el tipo se lee distinto desde cada lado y tiene punta de flecha.
- **Transitivo**: si de A a B y de B a C significa también de A a C (consulta [Enlaces implícitos](#enlaces-implícitos)).
- **Color**: haz clic en el botón de color para elegir cualquier color.
- **Línea**: continua, guiones, punteada, guion-punto, guion-punto-punto o guion largo.
- **Punta de flecha**: la punta que se dibuja donde llega un enlace dirigido: un triángulo relleno, una flecha abierta, un
  rombo, un círculo o una barra.

La vista previa muestra dos notas unidas por el enlace, con su nombre y cómo se lee desde el otro lado.
El estilo se usa dondequiera que aparezcan enlaces: el grafo, su leyenda, el panel lateral, el selector de enlaces y
las exportaciones a sitio web, GraphML y Graphviz. Da a cada tipo su propia línea además de su propio color, para que
los tipos sigan siendo fáciles de distinguir para personas daltónicas y en papel. Un tipo nuevo empieza con un
color y una línea que pocos otros tipos usan.

En el texto, usa el id del tipo, que se muestra bajo la vista previa (p. ej., un tipo llamado «Inspirada por» se convierte en
`inspired_by::`). El id se fija al crear el tipo, así que renombrar un tipo no rompe los enlaces
escritos en tus notas. Eliminar uno de tus propios tipos convierte sus enlaces en enlaces *Relacionada con*, de modo que
no se pierde nada. Los tipos integrados se pueden renombrar y cambiar de estilo, pero no eliminar.

## Etiquetas

Añade etiquetas en el campo de etiquetas bajo el título (pulsa Enter tras cada una) o escríbelas **en el texto** con una
almohadilla, como `#welcome` o `#math/algebra`. Las etiquetas van en minúsculas y pueden anidarse con una barra, como
`math/algebra`. Filtrar por `math` también encuentra las notas con la etiqueta `math/algebra`.
Usa el filtro de etiquetas sobre la lista de notas o escribe `tag:name` en el cuadro de búsqueda. El número junto a cada etiqueta cuenta las notas que muestra ese filtro.

Las etiquetas escritas en el texto son etiquetas reales, que se muestran como **pastillas con contorno** junto al cuadro *Añadir etiqueta*. Desaparecen
cuando borras la `#etiqueta` del texto. Una `#etiqueta` se ignora dentro de código, dentro de destinos de enlace
y en `[[#encabezados]]`. Las etiquetas escritas en el cuadro *Añadir etiqueta* son independientes: permanecen hasta que las quitas con
su ✕. Ctrl+clic en una `#etiqueta` del editor para listar las notas que la tienen.

### Ontología de etiquetas

También puedes indicar cómo se relacionan las etiquetas entre sí, sin cambiarles el nombre. Abre
*Herramientas ▸ Ontología de etiquetas…*, o el pequeño botón junto al filtro de etiquetas, y añade relaciones:

| Relación | Ejemplo | Un filtro por la primera etiqueta también encuentra… |
|---|---|---|
| **Padre → hijo** | `estadística` es la etiqueta padre de `bayes` | las notas con la etiqueta `bayes`, y a su vez las de sus hijas. Una etiqueta puede tener varios padres. |
| **Sinónimo / alias** | `ml` es sinónimo de `aprendizaje-automático` | las notas con cualquiera de las dos, filtres por la que filtres. |
| **Concepto relacionado** | `memoria` está relacionada con `sueño` | nada más, hasta que marques *Buscar también notas con etiquetas relacionadas* en el menú del pequeño botón. |

Una etiqueta de una relación no tiene por qué estar en ninguna nota, así que `estadística` puede existir solo
para reunir otras etiquetas. Las relaciones solo cambian lo que encuentran los filtros y las búsquedas: tus
notas y sus etiquetas siguen como están. Los archivos de ZettelApp incluyen la ontología y los clientes MCP
pueden leerla.

El cuadro se abre en su **Grafo**, que dibuja toda la ontología: las flechas van de padres a hijas, las líneas
discontinuas unen sinónimos y las punteadas, etiquetas relacionadas. Haz doble clic en una etiqueta para ver sus
notas. La pestaña **Lista** enumera las relaciones, para quitar una; haz doble clic en una relación para ver las
notas de su primera etiqueta.

## Enlace de la fuente

El campo con el icono de globo contiene la **fuente** de la nota: una página web (`https://…`), una dirección de correo
o un elemento de Zotero (`zotero://select/library/items/…`). El botón junto a él abre el enlace. Otros tipos de
enlaces se rechazan. Consulta [Zotero](zotero.md) para crear notas directamente desde tu biblioteca de Zotero.

## Imágenes

Inserta imágenes con *Insertar ▸ Imagen…* (Ctrl+Shift+I), **pegándolas** desde el portapapeles o
**arrastrando** archivos de imagen al editor. Formatos admitidos: PNG, JPEG, GIF, WebP y BMP, de hasta 25 MB.
SVG se rechaza a propósito, porque los archivos SVG pueden contener scripts.

Las imágenes se comprueban por su contenido (no por el nombre del archivo), se almacenan una sola vez en la carpeta `assets` de la bóveda
con un nombre derivado de su contenido, y se referencian así:

```markdown
![Diagrama](asset:3f2a9c0b1d4e5f6a7b8c.png)
```

La primera imagen que añades a una nota se convierte en su **imagen del título**. Se muestra como una pequeña miniatura redondeada en
la lista de notas y dentro del círculo de la nota en el grafo. Haz clic derecho en cualquier imagen del editor o de la vista previa
y elige *Usar como imagen del título* para escoger otra, o *Quitar imagen del título* para no tener ninguna.
Borrar la imagen del título del texto de la nota también la quita como imagen del título.

### Dibujos

*Insertar ▸ Dibujo…*, o el botón de la barra de herramientas con un bolígrafo y un garabato, abre un bloc
de dibujo. Dibuja con el ratón, un dedo o una tableta gráfica: elige el bolígrafo, el resaltador o el
borrador, uno de seis colores (o cualquier otro con el botón de la paleta) y un trazo fino, medio o grueso.
El lápiz de la tableta dibuja más grueso cuanto más presionas, y su extremo de borrador borra. Deshacer
(Ctrl+Z), Rehacer (Ctrl+Y) y la papelera, que borra la página, están a la derecha.

*Insertar* pone el dibujo en la nota como una imagen PNG, recortada a lo que dibujaste y sobre papel
blanco, para que se vea igual en los temas claro y oscuro. Desde entonces es una imagen como cualquier otra:
se guarda en `assets` y es la imagen de título de la nota si no tenía ninguna. Para cambiar un dibujo,
dibújalo de nuevo. El bolígrafo, el color y el grosor que elegiste se guardan para el siguiente. En el
teléfono, el mismo botón de la barra de formato abre el mismo bloc, con los seis colores.

## Listas de tareas

Empieza una línea con `- [ ]` (o pulsa el botón de lista de tareas de la barra de herramientas) para crear una tarea. `- [x]` es una
tarea completada. En la vista previa, haz clic en la casilla para marcarla; al pulsar Enter al final de una tarea se inicia la
siguiente, y Enter en una tarea vacía termina la lista.

## Alarmas

Pulsa el botón de alarma (o *Insertar ▸ Alarma…*) para fijar una fecha y, opcionalmente, una hora para una nota. Cuando llega el momento, ZettelApp muestra una notificación; haz clic en ella para abrir la nota. ZettelApp tiene que estar en ejecución para avisarte,
y las alarmas que vencieron mientras estaba cerrado suenan poco después de que abras la bóveda. Las notas con alarma muestran una
campana en la lista de notas. Usa *Quitar alarma* en el mismo cuadro de diálogo para borrarla.

## Fórmulas

Escribe LaTeX entre signos de dólar: `$E = mc^2$` es en línea y `$$\int_0^1 x^2\,dx$$` es una fórmula en bloque.
El botón de fórmula (*Insertar ▸ Fórmula…*) abre un cuadro de diálogo con vista previa en vivo. Las fórmulas se dibujan en la
vista previa; las exportaciones conservan el código fuente LaTeX.

## Mapas mentales

Cada nota puede llevar un mapa mental (la pestaña **Mapa mental** o *Insertar ▸ Mapa mental*). Las ramas se colorean
automáticamente.

| Tecla | Acción |
|---|---|
| Tab | Añadir una idea hija |
| Enter | Añadir una idea hermana |
| F2 o doble clic | Renombrar |
| Supr | Eliminar la idea seleccionada |
| Teclas de flecha | Mover la selección |
| Rueda del ratón / arrastrar | Zoom / desplazar |

Haz clic derecho en una idea para **enlazarla con una nota**; una idea enlazada muestra un icono de enlace y abre esa nota.
Mientras esa nota está en la papelera, la idea no muestra enlace, y **A notas** le crea una nueva.
**A notas** crea una nota para cada idea que no tiene una, enlazada a la nota de su idea padre. Para deshacer una de
esas tandas, elige una de sus filas en *Actividad ▸ Historial* y usa **Deshacer este lote…**: las notas van a la
papelera y el mapa queda como estaba.
**Desde enlaces** crea un mapa mental a partir de los enlaces de la nota, agrupados por tipo de enlace, con los
enlaces propios de las notas enlazadas un nivel más abajo. **Exportar** guarda el mapa como imagen PNG o SVG, o como archivo FreeMind
(`.mm`), que FreeMind, Freeplane y XMind pueden abrir.

## Tarjetas

Las tarjetas convierten las notas en material de repaso (consulta [Repaso, cuestionarios y Anki](review-and-anki.md)). Hay
dos formas de crearlas:

**En el texto de la nota.** Estas se convierten en tarjetas automáticamente y se actualizan al editar:

```markdown
Q: ¿Quién describió la curva del olvido?
A: Hermann Ebbinghaus

{{c1::La práctica de recuperación}} también se llama recuperación activa.
```

Una pregunta puede ocupar varias líneas hasta la línea `A:`. Cualquier párrafo con `{{c1::…}}` se convierte en una
tarjeta **cloze**, que oculta cada omisión por turno. `{{c1::texto::pista}}` muestra una pista en lugar de `[…]`. En el repaso, el hueco va en negrita
y al revelarlo se rellena en su sitio, lo que también funciona con los cloze dentro de una tabla.

**En la pestaña Tarjetas.** Usa *Insertar ▸ Tarjeta de estudio…* (Ctrl+Shift+F) para tarjetas que no deban aparecer en
la nota. Las tarjetas del texto se marcan como *del texto de la nota* y se editan en el texto.

## Búsqueda

El cuadro de búsqueda (Ctrl+F) busca en títulos, texto y etiquetas, ignora los acentos y coincide con
prefijos de palabra, así que `olvid` encuentra *olvidando*. Añade `tag:name` para quedarte solo con las notas
que tengan una etiqueta, por ejemplo `memoria tag:psicologia`. Las mejores coincidencias aparecen primero y
cada una muestra la parte de la nota que rodea tu palabra; sin consulta, las notas siguen el orden elegido con el botón de ordenar, junto al filtro de etiquetas
(*Última edición*, *Creada*, *Título*, *Más enlazadas*, *Más cercanas en significado a la nota abierta* o *Más cercanas en enlaces a la nota abierta*). Las dos últimas ponen
la nota abierta en primer lugar y la siguen mientras pasas de una nota a otra; *Más cercanas en significado*, el orden predeterminado, compara
las palabras de las notas (LSA) y se pone al día un momento después de que edites.

Varios tipos de coincidencia trabajan juntos, y *Herramientas ▸ Opciones ▸ Búsqueda* define cuánto cuenta cada uno:

- **Texto completo**: tus palabras en cualquier parte de la nota.
- **Difusa**: pequeñas erratas en títulos y etiquetas, así que `quantom` encuentra *Quantum*.
- **Etiquetas y ontología**: una palabra que nombra una etiqueta encuentra las notas de esa etiqueta y las de
  sus hijas y sinónimos.
- **Semántica** (opcional): notas que significan algo parecido, como se explica a continuación.

### Búsqueda semántica

La búsqueda semántica encuentra notas por lo que significan, aunque no compartan ninguna palabra con tu
búsqueda: *cómo se alimentan las plantas* puede encontrar una nota sobre la fotosíntesis, y funciona entre
idiomas. Está desactivada hasta que la configures, ya sea marcando *Configurar la búsqueda semántica* en el instalador (ZettelApp
descarga entonces el modelo la primera vez que se abre) o aquí:

1. En *Herramientas ▸ Opciones ▸ Búsqueda*, haz clic en **Descargar el modelo** (135 MB, una sola vez, desde Hugging Face).
2. Marca **Usar la búsqueda semántica** y haz clic en **Aceptar**.

ZettelApp indexa entonces tus notas en segundo plano y se mantiene al día mientras las editas. Los resultados
de las palabras que escribiste aparecen al instante; las notas encontradas por su significado se añaden un
momento después, marcadas con *≈ significado parecido*. El modelo se ejecuta en tu equipo y tus notas nunca salen de él. Mientras se usa ocupa unos
500 MB de memoria, que se liberan dos minutos después de tu última búsqueda. **Eliminar modelo e índice**, en
la misma página, lo borra todo.

### Mejores resultados con tus comentarios

Marca **Mejorar el ranking con mis comentarios explícitos** en *Herramientas ▸ Opciones ▸ Búsqueda*; después
haz clic derecho en un resultado de búsqueda y elige **Resultado relevante** o **Resultado no relevante**. Los
tipos de coincidencia que hay detrás de los resultados que marcas cuentan más o menos a partir de entonces.
Solo se usan esos clics. ZettelApp guarda un total acumulado por tipo de coincidencia, en este equipo, y nada
sobre qué notas marcaste ni qué buscaste. **Restablecer preferencias aprendidas** lo olvida todo.

## Seleccionar varias notas

En la lista de notas, Ctrl+clic, Shift+clic o Shift+flechas seleccionan varias notas. Haz clic derecho en la
selección para duplicarlas o moverlas a la papelera (en la papelera, para restaurarlas o eliminarlas), o pulsa
Supr para moverlas a la papelera.

*Editar ▸ Duplicar nota* (Ctrl+D) copia una nota: su texto, etiquetas, enlace de la fuente, imagen, mapa mental,
los enlaces que hace y las tarjetas que escribiste a mano. No se copian los enlaces hacia ella, su alarma ni su
historial de repaso.

## Papelera

*Mover a la papelera* (Ctrl+Supr) oculta una nota sin eliminarla. Aparece de inmediato un botón de deshacer, y
el botón **Papelera** bajo la lista de notas muestra las notas que están en ella: haz clic derecho para **Restaurar** o **Eliminar
definitivamente**. **Vaciar papelera** elimina todo lo que contiene tras pedir confirmación. Los enlaces a notas en la papelera se ocultan
y vuelven cuando se restaura la nota.

## Historial de una nota

ZettelApp conserva las versiones anteriores de tus notas dentro de la bóveda. *Editar ▸ Historial de la nota…* abre el
historial de la nota abierta: todas sus versiones, de la más reciente a la más antigua, con cuándo se hizo cada una y quién la hizo (tú, un
asistente de IA mediante MCP, otro dispositivo por sincronización o una importación).

Selecciona una versión para compararla con la anterior: los cambios del título y de las etiquetas se resumen
arriba, y el texto muestra lo quitado como `[-quitado-]` y lo añadido como `{+añadido+}`, también en
color. **Restaurar esta versión** recupera el texto, el título, el enlace de la fuente, la imagen, el mapa mental y las
etiquetas de esa versión. Restaurar es una edición más, así que el texto que reemplaza queda en el historial.

Escribir no crea una versión por cada pulsación de tecla: una sesión de edición se convierte en una sola versión. Todas las
versiones se conservan durante 30 días; después, la primera de cada día y, pasado un año, la primera de cada semana. Al eliminar
una nota definitivamente desde la papelera, también se elimina su historial, y *Opciones ▸ Copias de seguridad ▸ Borrar historial…*
olvida el historial de todas las notas.

Para el historial de toda la bóveda, y para deshacer de una vez todo lo que hizo una importación o un asistente, consulta la
página **Actividad** (Ctrl+6) en [Primeros pasos](getting-started.md).
