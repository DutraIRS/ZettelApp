# Accesibilidad

ZettelApp debería poder usarlo todo el mundo: con un lector de pantalla, solo con el teclado y con baja
visión. Esta página reúne lo que hace la aplicación y dónde se configura.

## Lectores de pantalla

ZettelApp funciona con **Narrador** en Windows y **Orca** en Linux: ambos leen las mismas interfaces de
accesibilidad de Qt, así que una sola aplicación sirve para los dos.

Cada página y cada diálogo se han revisado a través de esas interfaces. Cada control tiene un nombre, incluidos
los botones que solo tienen icono (su descripción está en la información sobre herramientas, que el lector
también lee). Los paneles se leen en el orden en que aparecen en pantalla, y una elección entre varias opciones
se lee como lo que es —la barra de páginas como pestañas, los botones de vista y de 2D/3D como botones de
opción—, no como una fila de casillas idénticas.

Lo que aparece sin quitarte el foco se anuncia: los mensajes de la barra de estado y de la barra de información,
el aviso de actualización y los consejos de la esquina de la ventana, la idea del mapa mental que eliges y la
respuesta de un repaso cuando la muestras. Los errores interrumpen al lector; todo lo demás espera a que se
quede en silencio. Los mensajes que desaparecen solos permanecen al menos tanto como Windows mantiene sus propias
notificaciones (*Configuración ▸ Accesibilidad ▸ Efectos visuales ▸ Descartar notificaciones después de*), así
que si aumentas ese valor tendrás más tiempo para leerlos.

## El teclado

Cada acción tiene un atajo; la lista completa está en [Atajos de teclado](keyboard-shortcuts.md), y
*Ayuda ▸ Atajos de teclado* muestra la misma lista en la aplicación. Cada menú tiene además teclas de acceso:
pulsa **Alt** y luego la letra subrayada.

En cuanto te mueves con el teclado (Tab, F6, una tecla de acceso), un **anillo** muestra dónde está el foco: en
el color del texto del tema, con una línea del color de fondo por dentro, para que destaque en todos los temas,
Alto contraste incluido. Sigue al foco hasta que haces clic, así que el ratón nunca lo hace aparecer.

**F6** se mueve entre las partes de la ventana, como en otras aplicaciones de Windows: los botones de página, la
lista de notas, la nota y el panel de enlaces (en las demás páginas, los botones y la página). Cada vez llega
adonde estabas la última vez en esa parte; Shift+F6 va en sentido contrario.

En el texto de la nota, Tab sangra, y en el mapa mental añade una idea, así que **Ctrl+Tab** es la forma de
seguir: pasa a la siguiente pestaña de la nota (*Nota*, *Mapa mental*, *Tarjetas*), y Ctrl+Shift+Tab a la
anterior. En el mapa mental, las teclas de flecha se mueven entre las ideas y la **tecla de menú** abre el menú
de la idea seleccionada, donde la enlazas a una nota.

Si prefieres que Tab siempre pase al siguiente control, activa **Tab pasa al siguiente control** en
*Opciones ▸ Accesibilidad*: Tab y Shift+Tab salen entonces del texto de la nota y del mapa mental como de
cualquier otro control. **Insert** añade una idea al mapa en ambos casos.

## Baja visión

**Tamaño de la interfaz**, en *Opciones ▸ Accesibilidad*, agranda a la vez el texto, los iconos y los botones,
del 100 al 200 %, para que nada quede cortado. Se aplica cuando ZettelApp vuelve a iniciarse. Con *Usar la
configuración del sistema* sigue el ajuste de Windows *Configuración ▸ Accesibilidad ▸ Tamaño del texto*.

Hay cuatro ajustes más en *Opciones ▸ General*:

- **Tema de la aplicación ▸ Alto contraste**: colores fuertes y lisos para el texto, los bordes y el color de
  acento, en la familia oscura. Los demás temas (Claro, Oscuro, Negro (OLED)) también admiten colores
  personalizados. *Colores de alto contraste*, en *Opciones ▸ Accesibilidad*, es el mismo interruptor. Con el
  tema en *Usar la configuración del sistema*, ZettelApp sigue un tema de contraste de Windows con los colores de
  ese tema, así que *Desierto* sigue claro y *Cielo nocturno* oscuro, y cambia con él.
- **Tamaño del texto del editor**: de 9 a 20 pt para el editor, la vista previa y la vista de lectura.
- **Fuente del texto del editor**: cualquier fuente instalada en el equipo, para los mismos tres;
  *Predeterminado del tema* vuelve a la del tema. El cuadro de fuente de la barra de herramientas sobre el título también la cambia. En el teléfono, el
  botón de fuente de la barra de formato ofrece Con serifa, Monoespaciada y Cursiva.
- **Interlineado** y **Espacio entre párrafos**: porcentajes que esponjan el texto de la vista de lectura sin
  cambiar el tamaño del texto.

La paleta categórica que se usa para los clústeres y los grupos de etiquetas se comprobó frente a las deficiencias
de visión del color más comunes, en ambos temas, y cada grupo tiene su nombre en la leyenda del grafo, así que el
color nunca es lo único que distingue los grupos.

Con los *Efectos de animación* de Windows desactivados (o *Reducir animación* en otros escritorios), el contorno
que señala el camino en la aventura se queda quieto en lugar de latir. Nada más se mueve a menos que lo pidas:
el grafo 3D gira y la difusión se reproduce solo desde sus propios botones.
