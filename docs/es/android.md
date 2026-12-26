# ZettelApp en Android

ZettelApp para Android (8.0 o posterior) está en [Google Play](https://play.google.com/store/apps/details?id=com.dutrairs.zettelapp). Es el mismo ZettelApp, con
pantallas pensadas para el tacto: las mismas bóvedas, notas iniciales, enlaces, grafo, tarjetas e idiomas que
en el escritorio, y se sincroniza con tu ordenador a través de una carpeta compartida o por Wi-Fi.

## Qué hace

El teléfono tiene las funciones del escritorio, redactadas y dispuestas para el tacto. Lo que se queda en el
escritorio se indica más abajo.

**Notas**

- La **lista de notas** busca por relevancia como el escritorio: texto completo, títulos y etiquetas
  tolerantes a erratas, la ontología de etiquetas y la cercanía de significado. Filtra por etiquetas y ordena
  por última edición, creación, título, más enlaces, cercanía de significado o menos enlaces de distancia
  desde la última nota abierta. **Mantén pulsada** una nota para elegir varias y luego duplicarlas o moverlas
  a la Papelera. La Papelera restaura notas o las elimina definitivamente, también varias a la vez.
- El **editor** colorea el Markdown mientras escribes: encabezados, listas y listas de tareas, `[[enlaces]]`,
  etiquetas, líneas de tarjetas y huecos (cloze), fórmulas, código, citas, negrita y cursiva. Al escribir `[[`
  ofrece títulos para enlazar; al escribir `\`, o con el botón **Tipo de enlace**, lista los tipos de enlace, y un tipo
  que no existe aparece en rojo. La barra de herramientas da formato al texto, sangra listas e inserta imágenes, dibujos,
  enlaces web y fórmulas (con vista previa). **Buscar y reemplazar** funciona en la nota abierta. Una nota
  también tiene un enlace de origen y una imagen de título.
- La **vista de lectura** representa la nota como el escritorio. Las fórmulas (`$…$` y `$$…$$`) se muestran
  como MathML, que el WebView compone con JavaScript todavía desactivado. `zettelapp/core/mathml.py` lee el
  LaTeX que dibuja el escritorio, y la fuente incluida Noto Sans Math (SIL OFL) permite que los corchetes, las
  raíces y los operadores grandes se estiren.
- **Enlaces y sugerencias** (el botón de la parte superior de una nota): enlaces y retroenlaces con sus tipos,
  que se pueden cambiar o invertir; enlaces sugeridos que aceptar o descartar, que aprenden de ambas
  respuestas; y las tarjetas de la nota, que se pueden editar ahí.
- **Alarmas**: *Alarma* en el menú de una nota fija una fecha y una hora; Android muestra entonces una
  notificación, incluso con la aplicación cerrada, y al tocarla se abre la nota.
- **Mapas mentales**: *Mapa mental* en el menú de una nota edita su mapa como esquema o como mapa dibujado,
  igual que el del escritorio (pellizca para hacer zoom, arrastra para moverte, toca para elegir una idea). Las
  ideas se pueden añadir, renombrar, mover, sangrar, enlazar a notas, deshacer y rehacer. *Desde enlaces*
  construye un mapa a partir de los enlaces de la nota, *Convertir las ideas en notas* crea una nota enlazada
  por cada idea, y el mapa se exporta como imagen PNG o SVG o como archivo de FreeMind (lo abren FreeMind,
  Freeplane y XMind). Con un teclado funcionan las teclas del mapa del escritorio: Tab añade un hijo, Intro un
  hermano, F2 renombra, Supr elimina y las flechas se mueven entre ideas.
- **Historial**: *Historial* en el menú de una nota lista sus versiones, cada una comparada palabra por
  palabra con la anterior, y *Restaurar esta versión* recupera una. **Actividad** (en el menú de la lista de
  notas) es el historial de la bóveda, por ti, por otros dispositivos o por importaciones, con *Deshacer este
  lote* y los conflictos de sincronización por resolver.
- **Etiquetas y conceptos** muestra la ontología de etiquetas como grafo y como lista editable; **Tipos de
  enlace** define el color, el estilo de línea y la descripción de cada tipo.

**Ver el conjunto**

- El **grafo** distribuye las notas por fuerzas en 2D o 3D, con grupos y sus fronteras, etiquetas, filtros,
  un grafo local alrededor de una nota a la profundidad elegida, búsqueda, difusión desde una nota y
  *Guardar como imagen*. Una nota elegida en el grafo se abre, centra el grafo o inicia un cuestionario sobre
  su vecindario o una exportación de ella con sus notas enlazadas.
- **Estadísticas** cuenta notas, enlaces, etiquetas, palabras, tarjetas y tarjetas pendientes, traza gráficos
  de notas por mes, etiquetas y tipos de enlace (cada gráfico también como tabla), lista los temas hallados por
  agrupamiento y las notas que esperan un enlace, y describe la red: componentes, agrupamiento, la distribución
  de grados y las notas que hacen de puente o la mantienen unida.

**Recordar**

- **Repaso** de las tarjetas pendientes, incluidas las de huecos, y **cuestionarios**: opción múltiple,
  respuestas escritas o nombrar notas, sobre toda la colección, una etiqueta o una nota y las notas que la
  rodean.
- **Enviar tarjetas a AnkiDroid** añade tarjetas nuevas a AnkiDroid y actualiza las enviadas antes.

**Preguntar**

- **Pregunta a tus notas** responde preguntas a partir de las notas con el proveedor de IA que elijas y cita
  las notas que ha usado. Las claves se guardan cifradas con una clave del Android Keystore, fuera de las
  copias de seguridad. Una opción pone un botón Preguntar en la lista de notas.

**Bóvedas, sincronización y archivos**

- **Varias bóvedas**: *Ajustes ▸ Bóveda* lista las bóvedas del teléfono, abre otra o crea una nueva. Una
  bóveda nueva empieza con las mismas once **notas iniciales** que en el escritorio, redactadas para el tacto.
- **Sincronizar con el escritorio** a través de una carpeta que ambos mantienen sincronizada (Syncthing,
  Nextcloud, Drive…): elígela en *Ajustes ▸ Sincronización* y, en el ordenador, elige la misma carpeta en
  *Herramientas ▸ Sincronizar con una carpeta sincronizada…*. Las rondas se ejecutan al iniciar la aplicación,
  al salir de ella y desde *Sincronizar ahora*; las imágenes también viajan. La primera vez, el teléfono se une
  a la bóveda del escritorio y pregunta qué hacer con las notas que ya tiene: fusionarlas o reemplazarlas (una
  copia de seguridad se queda en el teléfono). La carpeta sincronizada pertenece a la bóveda en la que se eligió.
- **Sincronizar por Wi-Fi**, sin necesidad de carpeta: en *Ajustes ▸ Sincronizar por Wi-Fi*, escribe el código
  que muestra el ordenador en *Herramientas ▸ Sincronizar por Wi-Fi…* (o escribe allí el código del teléfono).
  Los dos dispositivos se emparejan una vez y recuerdan el nombre del otro. Los dispositivos emparejados se
  sincronizan solos cuando están al alcance y poco después de una edición, y al tocar uno en la lista se
  sincroniza con él en ese momento. Las imágenes aún no viajan por Wi-Fi; las lleva la carpeta sincronizada.
- **Importa** archivos de ZettelApp, JSON, archivos Markdown y zips de ellos, exportaciones de Evernote y
  **carpetas de Markdown** completas, como una bóveda de Obsidian o una exportación de Notion. **Exporta** como
  archivo de ZettelApp, archivos Markdown, un sitio web, JSON, GraphML, DOT o un mazo de Anki, de toda la
  colección, una etiqueta o una nota y sus notas enlazadas. Las **copias de seguridad diarias** conservan el
  número de copias elegido, y *Hacer copia ahora* crea una al instante.
- **Enlaces profundos**: `zettelapp://note/<id>` abre la nota correspondiente, así que los enlaces de las
  tarjetas de Anki funcionan.

**Lo demás**

- Los **ajustes** abarcan el tema (claro, oscuro, negro, alto contraste, colores del fondo de pantalla, colores
  personalizados), el idioma, el tamaño y el espaciado del texto, dónde se abren las notas, el retardo del
  guardado automático, el reflejo de enlaces, el ajuste de las sugerencias, la clasificación de la búsqueda con
  aprendizaje a partir de las marcas de *Resultado relevante*, y más.
- **El príncipe perdido del Archivo**, la breve aventura del escritorio por las funciones, se ofrece una vez en
  una instalación nueva y se puede volver a jugar desde *⋮ ▸ Acerca de ZettelApp*. Se da cuenta de lo que haces,
  así que nunca hay un botón de «Ya lo hice».
- *⋮ ▸ Acerca de ZettelApp* también enlaza a la documentación, las actualizaciones y el gestor de incidencias.
- **Almacenamiento**: las bóvedas viven en el almacenamiento privado de la aplicación. (El almacenamiento con
  ámbito monta la carpeta compartida `Documents`, pero no permite que SQLite bloquee una base de datos allí, así
  que no se usa.) Los registros, las copias de seguridad y los ajustes de la aplicación siguen la misma
  organización que usa el escritorio, dentro de los directorios privados de la aplicación.

### Lo que se queda en el escritorio

- El **servidor MCP**, y la aprobación de los cambios que hacen a través de él los agentes de IA.
- Las citas de **Zotero**. Los enlaces `zotero://` siguen abriendo la aplicación de Zotero mediante un intent de
  Android.
- El **modelo de búsqueda semántica** (onnxruntime). En el teléfono, la cercanía de significado procede en su
  lugar del análisis semántico latente (LSA) de las notas.
