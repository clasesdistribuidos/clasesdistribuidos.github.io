# CLAUDE.md

Apuntes de **TA050 — Sistemas Distribuidos I** (FIUBA), como sitio Jekyll con
el theme [Just the Docs](https://just-the-docs.com).

El contenido son los `.md` de `_clases/` y `_practicas/`. Se editan a mano y son la única
fuente: no hay ningún formato intermedio del que se generen ni ningún paso de
build que los toque. Lo que está en el archivo es lo que se publica.

## Reglas que no hay que romper

**La navegación tiene dos niveles y solo dos: clase → sección.** Una sección es
una página. Las subsecciones dentro de una página son `##` y salen en el índice
interno y en el buscador, pero nunca en el sidebar. La jerarquía sale del front
matter (`parent` / `nav_order`), no de los headings, así que un tercer nivel no
puede colarse solo — pero tampoco hay que agregarlo a mano inventando páginas
con `has_children` adentro de una clase.

**El `parent` de una sección tiene que coincidir carácter por carácter con el
`title` de la portada de su clase.** Así arma el árbol Just the Docs. Si se
renombra una clase, hay que actualizar el `parent` de todas sus secciones.

**No agregar links de anterior/siguiente a mano.** `_includes/footer_custom.html`
los genera solo, ordenando por URL. Funciona porque clases y secciones están
numeradas con cero a la izquierda.

**Los borradores no se versionan.** Ver "Agregar una clase".

## Anatomía

```
_clases/clase-NN/
  index.md            portada de la clase   (has_children: true)
  NN-slug.md          una página por sección (parent: <título de la clase>)
_practicas/practica-NN/
                      igual que una clase, en su propia collection
assets/clase-NN/      las figuras de esa clase: recortes (png, jpg) y redibujos (svg)
figuras/              fuentes TikZ de las figuras redibujadas; excluidas del build
_includes/            navegación secuencial al pie
_sass/custom/         estilos propios (figuras, nav secuencial)
_data/papers.yml      la bibliografía que lista papers.md
scripts/              andamios; excluidos del build
```

## Front matter

Portada de la clase:

```yaml
---
title: "Clase 2 — MapReduce"
nav_order: 2
has_children: true
permalink: /clase-02/
---
```

El `permalink` explícito hace falta porque el `:path` de la collection incluye
el nombre del archivo; sin él la portada caería en `/clase-02/index/`.

Sección:

```yaml
---
title: "3. Organización cliente-servidor"
parent: "Clase 2 — MapReduce"
nav_order: 3
---
```

## Convenciones del cuerpo

**Índice interno.** Después del `# N. Título` de la página, marcado con
`{: .no_toc }` para que no se duplique:

```markdown
# 3. Organización cliente-servidor
{: .no_toc }

<details open markdown="block">
  <summary>En esta sección</summary>
  {: .text-delta }
- TOC
{:toc}
</details>
```

Solo aporta si la página tiene dos o más `##`; con una sola es ruido.

**Nota.** Callout azul, definido en `_config.yml`:

```markdown
{: .nota }
> Texto de la nota.
```

Arrancan en mayúscula, aunque en el borrador vengan en minúscula detrás de
"Nota:". Se dejan como están cuando lo primero no es una palabra —una cita
entrecomillada, un `§3.3`— porque ahí la mayúscula caería adentro de otra cosa.

**Figura pendiente.** Recuadro punteado con la descripción de lo que va a ir
ahí y la referencia a la página de donde va a salir el dibujo:

```html
<figure class="figura">
  <figcaption>
    <span class="figura-label">Figura</span>
    dos nodos unidos por un enlace de comunicación
    <span class="figura-ref">notas pág. 2 / pizarra pág. 4</span>
  </figcaption>
</figure>
```

**Figura con imagen.** El `<img>` va adentro del `<figure>`, antes del pie, y
el `<figure>` suma la clase `figura-con-imagen`. La descripción y la referencia
se quedan: la primera es el pie, la segunda dice de dónde salió el dibujo.

```html
<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/enlace-dos-nodos.png' | relative_url }}" alt="Dos nodos unidos por un enlace de comunicación">
  <figcaption>
    <span class="figura-label">Figura</span>
    dos nodos unidos por un enlace de comunicación
    <span class="figura-ref">notas pág. 2 / pizarra pág. 4</span>
  </figcaption>
</figure>
```

El `alt` va corto: el pie ya describe la figura en detalle y está ahí al lado.

Dos fotos en una misma figura van lado a lado y a la misma altura: los dos
`<img>` adentro de un `<div class="figura-fotos">`, cada uno con
`style="--ar: <ancho/alto>"` (ver `rack-google-1999` en la clase 1).

**Código pendiente.** La misma estructura, con `class="figura figura-codigo"` y
la etiqueta `Código pendiente`.

**Pie de un bloque de código.** Todo bloque de código lleva debajo un pie de
una o dos oraciones que dice qué muestra, en un párrafo chico y gris:

````markdown
```python
...
```

{: .fs-2 .text-grey-dk-000 }
Consumidor de SQS: un bucle que recibe un mensaje, lo procesa y recién después lo borra.
````

Arranca con lo que se muestra, sin artículo ("Consumidor de SQS", no "El
consumidor de SQS"), en mayúscula, y termina en punto. En el libro
va al margen, numerado por clase ("Código 13.4").

**Código.** Los renglones de un bloque de código tienen 66 caracteres o menos,
que es lo que entra en la columna del libro en PDF (kaobook, en
`\small\ttfamily`); uno más largo, listings lo parte por la mitad y la
continuación queda colgando con sangría. Un comentario que no entra al final
del renglón sube a su propio renglón, arriba del código que comenta y con su
misma sangría, y una llamada o una condición larga se parte con la
continuación más adentro que el código que continúa. En el pseudocódigo que
trae sus propios números de renglón, porque el texto los cita, la continuación
va sin número: así no se renumera nada y las citas siguen apuntando adonde
apuntaban.

## Figuras: de la pizarra al sitio

Las figuras se recortan de lo que el profesor usó en clase. Algunas, además,
se redibujan en TikZ (ver "Redibujarlas en TikZ", más abajo), pero el recorte
se hace igual: es la referencia de qué hay que dibujar. Hay dos fuentes, y las dos viven en el repo de trabajo `clases-apuntes`
(`raw/claseN/`). Dónde está clonado es cosa de cada máquina, así que no se
escribe acá: el script lo busca al lado de este repo y si no está se le pasa
con `--apuntes`.

- **La pizarra virtual** (`pizarra.pdf`), que dibujó en vivo. Es la fuente
  preferida: son trazos vectoriales, se rinden nítidos a cualquier resolución.
  Intercala hojas dibujadas a mano con capturas del libro, fotos y recortes.
- **Los scans de las notas** (`notas/pagina-NN.jpg`), que preparó antes de la
  clase. Papel, más sucios y de menos resolución. Se usan solo cuando la
  pizarra no sirve: porque esa página quedó sin dibujo, o porque el dibujo
  quedó apretado contra otra cosa y es ilegible.

Cuando se elige notas sobre pizarra, dejar un comentario en el script diciendo
por qué. En la clase 1 pasó dos veces y las dos están anotadas.

`scripts/recortar_figuras.py` es el registro del recorte: tiene una tabla por
clase con una caja por figura, y `--clase N` regenera `assets/clase-NN/` entero.
Es idempotente, así que corregir una caja es editar un número y volver a
correrlo — y volver a correr una clase vieja tiene que dar los mismos bytes.
Necesita `pdftoppm` (poppler), Pillow y numpy.

**El procedimiento completo está en la skill `recortar-figuras`**
(`.claude/skills/recortar-figuras/SKILL.md`): qué contar antes, cómo sacar las
cajas de un render con grilla, cómo revisarlas todas juntas y cómo insertar las
imágenes en los placeholders.

Dos cosas del script que conviene saber de antemano: la numeración del repo de
apuntes y la del sitio ya no coinciden —la clase 3 del sitio se grabó como la
4—, y eso vive en `FUENTE_POR_CLASE`; y `scripts/hoja_de_contactos.py` arma la
grilla de miniaturas con la que se revisan los recortes de una sola mirada.

### Formatos

El script decide solo, y el criterio es: los trazos de la pizarra se ensucian
en jpeg, así que van en png; las fotos y los scans pesan mucho menos en jpeg y
la diferencia no se ve. Ancho máximo 1400 px, bastante más que la columna del
theme, para que se vean bien en pantallas densas.

### Redibujarlas en TikZ

Una figura se puede redibujar en TikZ para que el sitio se vea más de libro,
sin letra a mano. Las fuentes van en `figuras/clase-NN/*.tex`, comparten
`figuras/estilo.tex` (tipografía, colores, flechas) y la biblioteca de formas
`figuras/formas.tex` (nodos, eventos, cilindros, particiones…, con su catálogo
en `--catalogo`), y `scripts/render_figuras.py --clase N --salida
assets/clase-NN` las compila a SVG al lado de los recortes. En la página, el
`src` del `<img>` pasa de `.png` a `.svg`; el pie y la `figura-ref` se quedan.

La letra imita la de las figuras de las *Feynman Lectures*: Computer Modern
Bright, con los rótulos en mayúsculas y las variables en oblicua minúscula.
Las fuentes están en `figuras/fuentes/`, así que compila sin instalar nada.

En una grilla —un log, una tabla— las líneas salen del mismo grosor en
pantalla solo si caen en coordenadas enteras en bp: en el sitio 1 bp son 2 px,
y una línea que cae entre dos píxeles se ve más gruesa. `estilo.tex` lleva el
borde de la figura a un bp entero; las medidas las pone cada figura (en la
clase 6, con `x=` e `y=` en bp en las opciones del dibujo). Las vistas previas se
miran a 144 dpi, que es como se ve el SVG al 100 %.

Se adopta figura por figura, cuando el usuario elige el redibujo. Hoy usan SVG
la clase 1 (salvo `aws-s3-comunicado`, que es una captura; `rack-google-1999`
y `datacenter-bing-maps`, dos fotos CC BY de Wikimedia Commons, y
`titanic-plano-lateral`, el plano de 1911 en dominio público, que reemplazaron
a imágenes con copyright de la pizarra; y `memoria-dispositivos`,
que pasó a ser una tabla en la página: una figura también puede terminar así
en vez de redibujarse), la clase
2 (salvo `leslie-lamport`, la foto de uso libre de Wikimedia Commons;
`dean-y-ghemawat`, que es una foto, y `tweet-jeff-dean`, que es una captura), la clase 3, la
clase 4 (`coordinador-por-dentro` salió del apunte), la clase 5, la clase 6
(con `eleccion-en-la-mitad-mayor` y las tres del ejemplo extenso, que salen de
la figura 7 del paper, agregadas al apunte), la clase 7
(`algoritmo-del-lock` pasó a ser un bloque de código, `servicio-como-caja-negra`
y `anillo-consistent-hashing` salieron del apunte, y `ejemplo-4`,
`servicio-de-configuracion` y `contador-distribuido` se partieron en dos
figuras cada una), la clase 8 (con `ambas-versiones`, agregada al apunte), la clase 9
(`tecnicas-de-dynamo` pasó a ser una tabla, y `group-membership`,
`genealogia-de-dynamodb` y `disponibilidad-no-uniforme` salieron del apunte), la clase 10, la clase 11, la clase 12 (`algoritmos-read-write` pasó a ser un
bloque de código, `sharding-de-memcache` salió del apunte, y los diagramas de
tiempo de look-aside, look-through y leases se sumaron en la revisión), la clase 13 y la clase 14 (salvo `low-watermark-lag`, un gráfico de
datos medidos del paper). El resto sigue con el recorte, aunque su `.tex`
exista.

El recorte no se borra al redibujar: queda en `assets/` como referencia, y
`--revision` arma un PDF con los dos lado a lado para corregir el redibujo a
mano. Una figura que no viene de la pizarra, agregada para ilustrar el texto,
no tiene recorte, y su `figura-ref` lo dice: `agregada al apunte; no está en
la pizarra`. El procedimiento está en la skill `redibujar-figuras`.

## Prácticas

Las clases prácticas son una collection aparte, `practicas`, con la misma
anatomía que una clase: portada con `has_children` y una página por sección.
El sidebar las muestra en un bloque propio, "Prácticas", debajo de las clases,
y la portada del sitio las lista en su propia sección. Siguen siendo dos
niveles, práctica → sección.

Clases y prácticas son dos secuencias de anterior/siguiente separadas: el
footer ordena por URL dentro de la collection de la página.

Se parten con el mismo `split_clase.py`: si el borrador se llama
`practica-NN.md`, las páginas van a `_practicas/practica-NN/` con permalink
`/practica-NN/`. A diferencia de las teóricas, el apunte de una práctica trae
código real tomado del repo de la práctica, con links a sus branches, en vez
de `[CÓDIGO PENDIENTE]`.

## Agregar una clase

El apunte de cada clase se escribe de corrido, fuera de este repo, y llega como
un único `.md` con marcadores `[FIGURA:]`, `[CÓDIGO PENDIENTE:]` y `*[Nota:]*`.
`scripts/split_clase.py` lo parte en una página por sección y traduce esos
marcadores.

**El procedimiento completo está en la skill `nueva-clase`**
(`.claude/skills/nueva-clase/SKILL.md`): branch propia por clase, qué contar
antes y después, qué revisar, y qué no tocar.

Ese borrador es un andamio: vive fuera del repo, no se versiona, y una vez
partido las páginas son lo único que se mantiene. Por eso `--force` sobre una
clase que ya existe es peligroso, pisa las ediciones hechas a mano.

**Una branch por clase, `clase-NN`, y la clase entera adentro.** Cada clase es
una feature independiente, así que su branch la contiene completa: el texto
partido en páginas y las figuras recortadas. Adentro son dos fases y salen
naturalmente como dos commits —primero las secciones, después las imágenes—,
pero eso es una guía, no una regla: lo que importa es que la branch no se parta
en dos y que la PR se abra recién cuando la clase está terminada.

## La prosa

El apunte está escrito como se da la clase: párrafos largos y corridos, en
primera persona del plural ("vamos a ver", "dijimos"), voseo rioplatense.
Explica los conceptos en el orden en que aparecieron y va enganchando uno con
el siguiente.

Al editar, seguir lo que ya está en la página. En particular, no convertir la
prosa en listas de bullets: las enumeraciones del pizarrón están deliberadamente
escritas como texto seguido. Las negritas son escasas y marcan el término que se
está definiendo; la itálica, énfasis.

## Desarrollo local

```sh
bundle install
bundle exec jekyll serve --livereload    # http://127.0.0.1:4000
```

`.github/workflows/pages.yml` buildea y publica en cada push a `main`.
