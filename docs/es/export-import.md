# Exportar e importar

## Exportar

*Archivo ▸ Exportar…* (Ctrl+Shift+E) exporta **toda la colección o cualquier parte de ella**:

| Alcance | Qué se exporta |
|---|---|
| **Toda la colección** | Todas las notas (excepto la papelera). |
| **Nota actual y notas enlazadas** | La nota abierta y las notas a una distancia de hasta **Profundidad** enlaces, siguiendo los enlaces en ambos sentidos: un *subgrafo*. |
| **Notas con la etiqueta** | Las notas con la etiqueta, incluidas las etiquetas anidadas (`math` incluye `math/algebra`). |

El cuadro de diálogo muestra cuántas notas, enlaces y tarjetas contiene el alcance. También puedes exportar desde la
lista de notas (clic derecho ▸ *Exportar con notas enlazadas…*), desde el menú ⋯ de una nota, desde el grafo (el botón de exportar
exporta las notas en pantalla) y desde el menú de un nodo del grafo.

### Formatos

| Formato | Archivo | Contenido |
|---|---|---|
| **Archivo de ZettelApp** | `.zip` | Todo, incluidas las imágenes: notas, enlaces con tipo, tipos de enlace (con sus colores, estilos de línea y puntas de flecha), tarjetas, mapas mentales, la ontología de etiquetas. Vuelve a importarlo en ZettelApp en cualquier equipo. Lo mejor para copias de seguridad y para mover bóvedas. |
| **Archivos Markdown** | `.zip` | Un archivo `.md` por nota con front matter YAML (id, título, etiquetas, enlace de la fuente, fechas, enlaces con tipo, mapa mental) y `[[enlaces wiki]]` entre archivos. Los enlaces no escritos en el texto se listan bajo *Links* como `type:: [[Nota]]`, y las tarjetas manuales bajo *Flashcards* como `Q:`/`A:`. Las imágenes están en `assets/`. Se abre en Obsidian y otros editores Markdown. |
| **Sitio web** | `.zip` | Un sitio web estático autónomo: un índice con una vista general del grafo, un índice de etiquetas y una página por nota, con enlaces dibujados con los colores y estilos de línea de sus tipos de enlace, mapas mentales y tarjetas (respuestas reveladas al hacer clic). Sin scripts; funciona sin conexión abriendo `index.html`. Temas claro y oscuro. |
| **JSON** | `.json` | Datos estructurados para scripts y otras herramientas (las imágenes se referencian, no se incluyen). |
| **GraphML** | `.graphml` | El grafo de enlaces para Gephi, yEd, Cytoscape o NetworkX, con títulos, etiquetas y fechas en los nodos y tipos de enlace en las aristas (dirigidas o no), con el color, el estilo de línea y la punta de flecha de cada tipo. |
| **Graphviz DOT** | `.dot` | El grafo como diagrama de Graphviz, con los tipos de enlace coloreados, rotulados y con estilo: líneas continuas, de guiones o punteadas (Graphviz dibuja las líneas guion-punto y guion largo como de guiones) y la punta de flecha de cada tipo; los tipos no dirigidos no tienen flechas. |
| **Mazo de Anki** | `.apkg` | Las tarjetas de las notas exportadas. Consulta [Anki](review-and-anki.md#anki). |

Las exportaciones se escriben en un archivo temporal y solo se mueven a su lugar cuando están completas, así que una
exportación interrumpida nunca deja un archivo a medio escribir. Se ejecutan en segundo plano y **Mostrar en la carpeta** revela el
resultado en el administrador de archivos.

Los mapas mentales también tienen su propia exportación (PNG, SVG o FreeMind `.mm`) en la pestaña **Mapa mental**, y el grafo
puede guardarse como imagen PNG.

## Importar

*Archivo ▸ Importar…* acepta:

- **archivos de ZettelApp** (`.zip`) y exportaciones **JSON**;
- **archivos Markdown** (`.md`) o un **`.zip` de archivos Markdown**;
- **exportaciones de Evernote** (`.enex`);
- **mazos y colecciones de Anki** (`.apkg`, `.colpkg`) con sus tarjetas: consulta [Desde Anki](#desde-anki);
- *Archivo ▸ Importar carpeta de Markdown…* para una carpeta de archivos Markdown, como una **bóveda de Obsidian**.
- Otras aplicaciones que exportan Markdown, como **Notion**, Joplin, Bear o Logseq, se importan igual.

Qué se conserva:

- **De archivos de ZettelApp y JSON:** las notas conservan sus IDs, enlaces con tipo, tarjetas, mapas mentales e
  imágenes. Los tipos de enlace que la bóveda aún no tiene se añaden con sus colores y estilos; los tipos que ya tiene
  conservan los suyos. Importar dos veces el mismo archivo omite las notas que no han cambiado. Si un ID ya lo
  usa una nota distinta, la importación recibe un ID nuevo y se actualizan los enlaces.
- **De Markdown:**
  - el título proviene del `title` del front matter, del primer `# encabezado` o del nombre del archivo;
  - las etiquetas provienen de `tags` del front matter y de los `#hashtags` en línea;
  - el enlace de la fuente proviene de `url` o `source`, y la fecha de creación de `created`;
  - los `[[enlaces wiki]]` (incluidos los enlaces por nombre de archivo de Obsidian) y los `type:: [[enlaces]]` se convierten en enlaces;
  - las imágenes referenciadas con `![](path)` o con `![[image.png]]` de Obsidian se copian a la bóveda;
  - los enlaces a otros archivos Markdown (`[texto](Nota.md)`, como los escribe Notion), los nombres de
    `aliases` en el front matter y las notas incrustadas (`![[Nota]]`) se convierten en enlaces; los
    largos IDs de Notion no pasan a los títulos;
  - las carpetas ocultas como `.obsidian` y `.trash` se omiten;
  - la propia exportación Markdown de ZettelApp se importa de vuelta con sus enlaces con tipo, tarjetas y mapas mentales.
- **De Evernote:** cada nota conserva su título, su texto (encabezados, listas, listas de tareas, negritas,
  cursivas, enlaces y tablas como filas de texto), sus etiquetas, su enlace de la fuente y su fecha de
  creación. Las imágenes se copian a la bóveda; los demás adjuntos no, y sus nombres quedan en el texto.
  El texto cifrado se omite.

### Desde Anki

Elige un mazo (`.apkg`) o una colección entera (`.colpkg`) exportados desde Anki o AnkiDroid. Antes de
importar nada, un diálogo pregunta en qué se convierte y muestra una nota tal como llegará (recorre las
notas con **Anterior** y **Siguiente**):

- **Mazos**: desmarca los mazos que quieras dejar fuera. Un mazo dentro de otro aparece como *Padre ▸ Hijo*.
- **Cada nota**, elegida para cada tipo de nota (*Basic*, *Basic (and reversed card)*, *Cloze*, los tuyos):
  - **Título**: cualquiera de sus campos, o **La pregunta de la primera tarjeta**. Por defecto, el campo
    de ordenación de Anki (*Front* en Basic). Si el campo está vacío, se usa el primero que tenga texto.
  - **Texto**: los campos que forman el texto de la nota, en el orden que elijas (arrástralos en el
    ordenador; en Android, usa las flechas). **Cada campo bajo su nombre, como encabezado** pone cada uno
    bajo un encabezado `### Nombre del campo`.
  - **Tipos de tarjeta**: qué tarjetas del tipo de nota se convierten en tarjetas de ZettelApp, nombradas
    por lo que preguntan: *Card 1 · Front → Back*, *Card 2 · Back → Front*. Así, una nota *Basic (and
    reversed card)* da dos tarjetas, o solo la que conserves.
- **Tarjetas**: sin **Crear tarjetas** se importan solo las notas. **Mantener la programación de Anki**
  conserva la fecha de repaso, el intervalo, la facilidad y los fallos de cada tarjeta; **Empezarlas como
  tarjetas nuevas** las deja todas para un primer repaso. Las tarjetas suspendidas quedan fuera salvo que
  las incluyas.
- **Etiquetas**: las etiquetas de Anki se conservan (`lang::spanish` pasa a `lang/spanish`), y
  **Etiquetar cada nota con su mazo** añade el nombre del mazo como etiqueta.

Cada tarjeta se convierte en la que muestra Anki: su pregunta y su respuesta sacadas de la plantilla, con
negritas, cursivas, listas e imágenes. Una nota **cloze** da una tarjeta por cada hueco, con la parte
oculta como **[…]** (o **[pista]**) en la pregunta y en negrita en la respuesta; en el texto de la nota,
los huecos se leen como texto normal. En las tarjetas de respuesta escrita se muestra la respuesta esperada. Las fórmulas MathJax y LaTeX pasan a ser fórmulas de ZettelApp.

Las imágenes se copian a la bóveda. Los sonidos se omiten, porque una bóveda guarda imágenes y no
sonidos, igual que las tarjetas de oclusión de imagen, que solo Anki sabe dibujar (sus notas sí llegan);
la importación dice cuántos. Si importas el mismo paquete otra vez, se omiten las notas ya importadas.

Anki 2.1.50 y posteriores comprimen sus paquetes con Zstandard, que ZettelApp lee. Si aun así un paquete no se puede
leer, vuelve a exportarlo en Anki con **Compatibilidad con versiones antiguas de Anki** marcado.

En Android, abre **Ajustes ▸ Importar notas** y elige el archivo: las mismas opciones aparecen en una
sola pantalla.

### Seguridad

Los archivos importados se tratan como no confiables:

- se comprueban las rutas del archivo, de modo que no se puedan escribir archivos fuera de la importación (sin «zip-slip»);
- se rechazan los archivos con demasiados ficheros, demasiados datos o relaciones de compresión sospechosas («bombas» de descompresión);
- cada campo se comprueba por tipo y tiene un tamaño limitado;
- las imágenes se vuelven a verificar por su contenido;
- no se importan las imágenes remotas ni los enlaces a otros lugares del disco.

Se hace una copia de seguridad diaria cuando se abre una bóveda, y puedes hacer una en cualquier momento con *Archivo ▸ Hacer copia de seguridad
ahora*. Consulta [Privacidad y seguridad](privacy-and-security.md).

## Sincronizar entre dispositivos

*Herramientas ▸ Sincronizar con una carpeta sincronizada…* mantiene igual una bóveda en varios equipos a través de
cualquier carpeta que todos mantengan sincronizada: OneDrive, Dropbox, Google Drive, Nextcloud, Syncthing, una unidad
de red o una memoria USB. No hay cuenta ni servidor: ZettelApp escribe archivos en esa carpeta y tu servicio de
sincronización los transporta.

1. **Empieza cada dispositivo desde una copia de la misma bóveda.** Cierra ZettelApp, copia la carpeta de la bóveda
   al otro equipo y ábrela allí con *Archivo ▸ Abrir bóveda…*. Guarda cada copia fuera de la carpeta sincronizada,
   para que el servicio de sincronización no copie la propia base de datos. Una bóveda reconstruida desde un archivo
   con *Archivo ▸ Importar…* es una bóveda distinta y no se sincroniza con la original.
2. **Sincroniza en cada dispositivo**: elige *Herramientas ▸ Sincronizar con una carpeta sincronizada…* y escoge la
   carpeta sincronizada, la misma en cada dispositivo y cada vez. Una ronda envía lo que cambió en este dispositivo
   desde su última ronda y luego incorpora lo que enviaron los demás dispositivos. La barra de estado indica cuántas
   notas fueron en cada sentido.
   ZettelApp recuerda la carpeta: *Herramientas ▸ Opciones ▸ Sincronización* la muestra, sincroniza con ella en un clic
   (*Sincronizar ahora*), la cambia o la olvida, y debajo tiene el interruptor de la sincronización por Wi-Fi.
3. **Cuida el orden.** Los cambios de un dispositivo llegan a los demás una vez que el servicio de sincronización
   los ha copiado: sincroniza en el equipo en el que trabajaste, deja que la carpeta se ponga al día y luego
   sincroniza en el siguiente.

En la carpeta sincronizada, ZettelApp escribe en una carpeta oculta `.zettelapp-sync`, un registro por dispositivo y
bóveda. Cada dispositivo escribe solo su propio registro, así que el servicio de sincronización nunca tiene a dos
dispositivos editando el mismo archivo. Las imágenes que muestran tus notas van en su carpeta `assets`, y cada
dispositivo copia las que le faltan; las imágenes se nombran según su contenido, así que una copia nunca reemplaza
una imagen distinta.

### Sincronizar por Wi-Fi

*Herramientas ▸ Sincronizar por Wi-Fi…* mueve los mismos registros sin ninguna carpeta: los dispositivos de una misma
red local se los entregan entre sí. Una bóveda con la sincronización por Wi-Fi activada se anuncia en la red con un
hash del identificador de su bóveda (la red no conoce ningún nombre) y encuentra los dispositivos que anuncian el
mismo hash.

El emparejamiento se hace una sola vez por cada par de dispositivos: con el diálogo abierto en ambos, uno muestra un
código de nueve cifras y el otro lo escribe. El código nunca viaja: sirve para que los dos dispositivos se
reconozcan mientras acuerdan una clave aleatoria, que nadie que escuche en la red puede averiguar. Ambos conservan
esa clave, y a partir de entonces solo se comunican por una conexión cifrada que exige esa clave: a un dispositivo
no emparejado no se le responde nada. *Olvidar* pone fin a un emparejamiento.

Tras cinco intentos fallidos, el código cambia. Si uno de los dos dispositivos tiene un ZettelApp más antiguo, actualízalo
antes de emparejarlos. Los dispositivos marcados con *volver a emparejar* se emparejaron con una versión anterior, con una
clave que alguien que estuviera en la red en ese momento podría haber averiguado: emparéjalos una vez más.

Cuando el otro dispositivo guarda otra bóveda, a uno de los dos se le pregunta si quiere unirse a ella: el teléfono o,
entre dos equipos o dos teléfonos, el que escribió el código. **Combinar** lleva sus notas a la otra bóveda,
**Reemplazar** renuncia a ellas por las de la otra (queda una copia de seguridad), y en ambos casos sincroniza con esa
bóveda a partir de entonces. *Ahora no* deja las dos bóvedas como estaban.

Una ronda se ejecuta al abrir la bóveda, de nuevo poco después de cada edición y desde *Herramientas ▸ Sincronizar
ahora por Wi-Fi*: cada lado dice hasta dónde ha leído los registros del otro y recibe solo lo que le falta; luego la
misma fusión que la de la carpeta sincronizada lo aplica. Los dispositivos hacen de relevo: una nota puede llegar al
tercer dispositivo a través del segundo. La misma regla de *Cuando una nota cambió en dos dispositivos* decide quién
gana, y viajan y no viajan las mismas cosas. Usar ambas vías a la vez no es problema: si la propia carpeta de la
bóveda está en una carpeta sincronizada, la sincronización de la carpeta y la de Wi-Fi mueven los mismos registros.

### Cuando una nota cambió en dos dispositivos

La edición más reciente de una nota gana, en todos los dispositivos. Si la edición que perdió se hizo en este equipo,
no se tira: espera en la página **Actividad** (Ctrl+6), en *Conflictos*, con una comparación que va de tu edición a
la otra. *Conservar la otra* lo resuelve; *Conservar la mía* vuelve a poner tu edición, y la siguiente ronda la envía
a los demás dispositivos.

### Qué viaja

- **Se sincroniza:** el título, el texto, las etiquetas, el enlace de la fuente, la imagen, el mapa mental y la
  alarma de cada nota; las notas nuevas; las notas movidas a la papelera o restauradas desde ella. Los enlaces y las
  tarjetas escritos en el texto de una nota viajan con ella.
- **Imágenes:** a través de la carpeta sincronizada, las imágenes que muestran las notas viajan con ellas. Por Wi-Fi
  no: cópialas a las carpetas `assets` de las bóvedas de los otros dispositivos, o sincroniza también mediante una
  carpeta.
- **No se sincroniza:** los enlaces añadidos solo en el panel *Enlaces* y las tarjetas añadidas solo en la pestaña
  *Tarjetas*; vaciar la papelera; los tipos de enlace, la ontología de etiquetas y el historial de repaso; tus
  opciones.
