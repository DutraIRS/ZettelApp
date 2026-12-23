# Grafo y Estadísticas

## El grafo

La página **Grafo** (Ctrl+2) dibuja tus notas como una red: cada círculo es una nota, con un tamaño según cuántos enlaces
tiene, y cada línea es un enlace.

![El grafo, coloreado por etiqueta](../website/assets/screenshots/graph-light.png)

### Controles

| Control | Qué hace |
|---|---|
| **Todas las notas / Local** | Muestra toda la colección, o solo la nota abierta en el editor y las notas a una distancia de hasta **Profundidad** enlaces (siguiendo los enlaces en ambos sentidos). Junto a la profundidad, *En torno a «…»* nombra esa nota (haz clic en ella para encontrarla en el grafo). Para centrarlo en otra nota, haz clic derecho en ella y elige *Mostrar grafo local*, o usa *Mostrar en el grafo* en el menú ⋯ de una nota. |
| **2D / 3D** | Cambia entre una disposición plana que se puede arrastrar y una vista 3D que puedes orbitar. |
| **Colorear por** | Etiquetas, *Grupos: k-means*, *Grupos: jerárquico*, o nada. |
| **k** | Número de grupos. *k automático* lo elige por ti (ver más abajo). |
| **Agrupar** | Junta las notas del mismo grupo y sombrea el área de cada grupo. En 2D, haz clic en un área para seleccionarla y arrástrala para mover todas sus notas. |
| **Etiquetas de texto** | Muestra los títulos de las notas. En grafos grandes, solo se rotulan las notas mejor conectadas hasta que pasas el cursor. |
| **Tipos de enlace** | Marca los tipos de enlace que quieres mostrar. Cuando un tipo es transitivo, **Mostrar enlaces implícitos** dibuja también los [enlaces que se deducen](notes-and-links.md#enlaces-implícitos) de él, más tenues que el resto. |
| **Etiquetas** | Dos casillas por etiqueta. **Mostrar**: desmárcala para ocultar las notas con esa etiqueta. **Agrupar**: desmárcala para que la etiqueta no forme grupo al colorear por etiquetas ni cuente para los clústeres (útil para etiquetas como `#todo`). |
| **Buscar en el grafo** | Escribe parte de un título y pulsa Enter para saltar a la nota. |

En la parte inferior derecha están el zoom, ajustar, **recalcular la disposición**, **guardar como imagen** (PNG) y **exportar estas
notas** (abre el cuadro de [exportación](export-import.md) con las notas que hay en pantalla).

**En 2D**, arrastra una nota para moverla, arrastra el fondo para desplazar la vista, haz clic en él para deseleccionar la nota y usa la rueda del ratón para hacer zoom. Haz doble clic en
una nota para abrirla; haz clic derecho en ella para ver más opciones (abrir, grafo local, cuestionario sobre sus notas vecinas, exportar con
notas enlazadas). La imagen del título de una nota se muestra dentro de su círculo.

Varios enlaces entre las mismas dos notas se dibujan como **curvas separadas**, cada una con su propia punta de flecha
siguiendo la curva, para que ninguna oculte a otra. Al pasar el cursor o seleccionar una nota se **atenúan los demás enlaces**, se mantienen los enlaces de la propia nota en los
colores de su tipo de enlace y se rotula cada vecina con los tipos de enlace **tal como se leen desde esa nota**, por ejemplo
*Apoya a · Ampliada por*. Funciona igual en 2D y en 3D.

**En 3D**, arrastra para orbitar, usa la rueda para hacer zoom y haz doble clic en una nota para abrirla. Ctrl+arrastrar mueve una nota. **Girar
automáticamente** hace girar la vista. Las notas más cercanas son más grandes y brillantes, así que la profundidad se lee con facilidad, y cada
grupo aparece como un halo de color suave.

La disposición es dirigida por fuerzas (Fruchterman–Reingold): los enlaces juntan las notas, todas las notas se repelen
entre sí y una gravedad suave mantiene en pantalla los componentes separados. Se ejecuta en segundo plano y se
guarda en caché por vista.

### Colorear por etiqueta

Cada nota toma el color de su **etiqueta más común**, la que usan más notas a la vista, de modo que los
grandes temas de tu bóveda obtienen colores distintos.

### Colorear por grupo

El agrupamiento reúne las notas **por significado**, estén enlazadas o no. Cada nota se convierte en un vector en un
espacio semántico mediante el análisis semántico latente (LSA) de su título, texto y etiquetas. Luego uno de dos métodos
agrupa los vectores:

- **k-means**: algoritmo de Lloyd con inicialización k-means++, la mejor de varias ejecuciones. Es rápido y da
  grupos redondeados y de tamaño parejo.
- **Jerárquico**: agrupamiento aglomerativo con enlace promedio sobre la distancia del coseno, calculado con el
  algoritmo de cadena de vecinos más cercanos (O(n²)). Funciona mejor con temas desiguales y anidados. Las bóvedas de más de
  4000 notas recurren a k-means.

Con **k automático**, ZettelApp prueba k desde 2 hasta aproximadamente √(n/2) + 2 (como máximo 12) y se queda con el k de
mejor **puntuación de silueta**. La puntuación, que se muestra bajo la leyenda, mide lo bien separados que están los grupos:
1 es perfecto y alrededor de 0 significa grupos solapados. Cada grupo recibe el nombre de sus palabras más distintivas,
los términos más frecuentes dentro de él que en el resto de la bóveda.

### Grupos y colores

Con **Agrupar** activado, las notas de la misma etiqueta o grupo se atraen entre sí, y cada grupo obtiene una
región ligeramente sombreada con su nombre. La leyenda enumera los grupos con sus tamaños. Haz clic en uno para
resaltar sus notas. Haz clic derecho en el área de un grupo, o en su nombre en la leyenda, para abrir su menú:
*Ocultar este grupo*, *Mostrar solo este grupo*, *Cuestionario sobre este grupo* y *Exportar este grupo…*

Los colores de grupos y gráficos provienen de una paleta **validada para deficiencias de visión del color** tanto en modo claro
como oscuro. Los colores se asignan en un orden fijo y nunca se reutilizan: los grupos más allá del octavo comparten un
color gris neutro «Otros». Los **tipos de enlace** usan una segunda pista además del color: cada uno tiene su propia línea
(continua, de guiones, punteada, etc.), y los tipos dirigidos dibujan una punta de flecha como un triángulo o un rombo.
Elígelos en *Herramientas ▸ Opciones ▸ Tipos de enlace* (consulta [Tus propios tipos de enlace](notes-and-links.md#tus-propios-tipos-de-enlace)).
La leyenda siempre nombra todo, así que nada depende solo del color.

### Difusión

Selecciona una nota (o abre una en el editor) y haz clic en **Difusión** para ver cómo su influencia se
extiende por la red en un bucle corto de cinco pasos. Elige cómo se extiende:

- **Por distancia en enlaces**: un enlace más en cada paso, debilitándose de forma uniforme con la
  distancia.
- **Por enlaces ponderados por similitud**: un paseo aleatorio con reinicio. La influencia fluye por los
  enlaces en proporción a lo parecidas que son las notas enlazadas (similitud del coseno de sus
  embeddings LSA), y una parte vuelve a la nota de partida, así que las notas cercanas *y* parecidas
  acaban con más (el PageRank personalizado de la nota).

Las notas van del rojo oscuro (la mayor influencia) al amarillo pasando por el naranja (un poco; en modo
oscuro, del naranja brillante al marrón); las notas aún no alcanzadas se vuelven grises y las áreas de
los grupos se atenúan. La leyenda explica los colores. Haz clic en **Detener**, cambia el grafo o sal de
la página para volver a los colores habituales.

## Estadísticas

La página **Estadísticas** (Ctrl+3) resume tu bóveda:

- **Paneles**: notas (y cuántas hay en la papelera), enlaces (y enlaces por nota), etiquetas, *notas sin enlazar*
  (buenas candidatas para enlazar), tarjetas y tarjetas para hoy.
- **Notas añadidas por mes** durante los últimos 12 meses.
- **Etiquetas principales**, **Enlaces por tipo** y las **Notas más conectadas** (haz clic en una barra para abrir la nota).
- **Temas**: grupos k-means de tus notas con sus palabras clave y tamaños.
- **Red**: cómo se reparten los enlaces y qué notas mantienen unida la red. *Partes conectadas* (y la proporción de notas en la mayor), el coeficiente de *agrupamiento* (con qué frecuencia las vecinas de una nota se enlazan entre sí) y la transitividad, un exponente α de *ley de potencia* para la distribución de grado (ajustado por máxima verosimilitud cuando al menos 50 notas forman su cola; la distancia indica lo bueno que es el ajuste, siendo 0 perfecto), la propia *distribución de grado*, los *puentes* (intermediación: la proporción de caminos más cortos entre otras notas que pasa por cada nota) y las *notas centrales* (PageRank). Haz clic en una barra para abrir la nota.

Cada gráfico tiene un botón **Mostrar como tabla** (el icono de lista) con los mismos números en una tabla, y las barras
muestran su valor al pasar el cursor.
