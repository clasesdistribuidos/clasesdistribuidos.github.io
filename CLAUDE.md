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
numeradas con cero a la izquierda. La excepción es el prefacio, que lleva
`apertura: true` en el front matter para ir primero.

**Los borradores no se versionan.** Ver "Agregar una clase".

## Anatomía

```
_clases/prefacio.md   el prefacio: una página suelta, antes de la clase 1
_clases/clase-NN/
  index.md            portada de la clase   (has_children: true)
  NN-slug.md          una página por sección (parent: <título de la clase>)
_practicas/practica-NN/
                      igual que una clase, en su propia collection
assets/clase-NN/      las figuras de esa clase: recortes (png, jpg) y redibujos (svg)
figuras/              fuentes TikZ de las figuras redibujadas; excluidas del build
_includes/            navegación secuencial al pie y las citas
_sass/custom/         estilos propios (figuras, nav secuencial)
_data/papers.yml      la bibliografía que lista papers.md
_data/lecturas.yml    qué se lee en cada clase; solo lo usa el libro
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

**Cita.** La referencia a un paper o a un libro sale de `_data/papers.yml`,
por su `id`, y no se escribe a mano:

```markdown
{% include cita.html id="akidau-2013" %}, §1 y §2.
{% include cita.html id="akidau-2013" corta=true %}, §7.1.
{% include cita.html id="akidau-2013" sin_autor=true %}
```

La primera da "Tyler Akidau et al., *MillWheel: …* (VLDB, 2013)"; la segunda,
"Akidau et al., VLDB 2013", y la tercera, "*MillWheel: …* (VLDB, 2013)", para
cuando la frase ya nombra al autor. Las tres llevan link. La completa va la
primera vez que la clase cita el trabajo, y la corta después o entre
paréntesis; la sección o el capítulo se escriben a continuación, a mano.
El trabajo tiene que tener `id`, `corta` y `publicado` en `papers.yml`: un `id`
que no existe corta el build del sitio y el del libro. No funciona adentro de
un `<figcaption>`.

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

El pie arranca con lo que se muestra, sin artículo ("arquitectura de NFS: …",
no "la arquitectura de NFS: …"), igual que el de un bloque de código. Si lo
que iba a ir es una oración, se pasa a un título ("caída del líder: …", no
"el líder cae: …").

Dos fotos en una misma figura van lado a lado y a la misma altura: los dos
`<img>` adentro de un `<div class="figura-fotos">`, cada uno con
`style="--ar: <ancho/alto>"` (ver `rack-google-1999` en la clase 1).

El retrato de una persona suma además la clase `figura-retrato`: en el sitio
sale chico y en el libro va al margen (ver `leslie-lamport` en la clase 2).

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
la clase 1 (salvo `rack-google-1999`
y `datacenter-bing-maps`, dos fotos CC BY de Wikimedia Commons, y
`titanic-plano-lateral`, el plano de 1911 en dominio público, que reemplazaron
a imágenes con copyright de la pizarra; `servidor-de-cotizaciones`, agregada
al apunte en lugar de `servidor-de-tiempo`; y `memoria-dispositivos`,
que pasó a ser una tabla en la página: una figura también puede terminar así
en vez de redibujarse; `nfs-arquitectura` es un dibujo propio, sin recorte), la clase
2 (`esquema-de-ejecucion` también es un dibujo propio, y quedan
`leslie-lamport` y `jeff-dean`, dos fotos libres de Wikimedia
Commons), la clase 3, la
clase 4 (`coordinador-por-dentro` salió del apunte; `arquitectura-gfs` y
`flujo-de-escritura` son dibujos propios, sin recorte), la clase 5, la clase 6
(con `eleccion-en-la-mitad-mayor` y las tres del ejemplo extenso, que salen de
la figura 7 del paper, agregadas al apunte), la clase 7
(`algoritmo-del-lock` pasó a ser un bloque de código, `servicio-como-caja-negra`
y `anillo-consistent-hashing` salieron del apunte, y `ejemplo-4`,
`servicio-de-configuracion` y `contador-distribuido` se partieron en dos
figuras cada una), la clase 8 (con `ambas-versiones`, agregada al
apunte; `happens-before-tres-procesos` y `relojes-logicos-tres-procesos` tienen los
eventos y mensajes de la figura 1 de Lamport en un dibujo propio,
`relojes-vectoriales-tres-procesos` es un ejemplo agregado al apunte, y
`reglas-vector-clocks` pasó a ser una tabla), la clase 9
(`tecnicas-de-dynamo` pasó a ser una tabla, y `group-membership`,
`genealogia-de-dynamodb`, `dynamodb-linea-de-tiempo` y
`disponibilidad-no-uniforme` salieron del apunte;
`dynamodb-storage-node` es un dibujo propio, sin recorte), la clase 10 (también
`dynamodb-transaction-coordinator`), la clase 11, la clase 12 (`algoritmos-read-write` pasó a ser un
bloque de código, `sharding-de-memcache` salió del apunte, y los diagramas de
tiempo de look-aside, look-through y leases se sumaron en la revisión), la clase 13 y la clase 14 (`low-watermark-lag`, un gráfico
del paper, salió del apunte; `grafo-de-computos-zeitgeist` y
`arquitectura-de-millwheel` son dibujos propios). El resto sigue con el recorte, aunque su `.tex`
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

## El libro en PDF

`scripts/libro/build.sh` arma los apuntes como un libro de margen ancho con la
clase [kaobook](https://github.com/fmarotta/kaobook): notas y pies de figura
al margen, Palatino, el código con renglones numerados. Cada clase es un capítulo y
cada página, una sección. El libro es solo la teoría: las prácticas no entran,
y por eso no hay partes, las clases van directo como capítulos. El PDF queda
en `scripts/libro/build/`, que no se versiona.

Son cuatro piezas. `prep.py` junta todas las páginas en un solo markdown limpio:
saca el Liquid, el TOC y las IAL de kramdown, y pasa las figuras y las notas a
una sintaxis que pandoc entiende. Pandoc lo convierte a LaTeX con un template
propio, `kaobook.latex`, y con un filtro Lua, `libro.lua`, que manda las notas
al margen, arma las figuras y escribe el código. `build.sh`
corre todo y compila con `latexmk`. Como `pdflatex` no lee SVG, antes
convierte cada `assets/**/*.svg` a PDF con `rsvg-convert`.

Las figuras TikZ van a su tamaño natural, el del `viewBox` del SVG (el
`width` viene agrandado 1,5x para el sitio), así la letra mide lo mismo en
todas, y el ancho decide adónde van: hasta 160 bp al margen, hasta 340 bp en
la columna y las más anchas a ancho completo. Si no entran, se achican. Las
fotos y las capturas ocupan el ancho de la columna, salvo los retratos, que van
al margen.

La `figura-ref` no sale en el libro, salvo la de una imagen con licencia
libre, o adaptada de una: si linkea a Creative Commons, a Wikimedia Commons o
a la licencia de Apache, `prep.py` la suma al pie, porque la licencia exige el
crédito. Así están las de Raft que salen de la tesis de Ongaro (clases 5 y 6)
y el árbol de znodes (clase 7).

El libro es A4, el tamaño por defecto de kaobook. Con `LIBRO_PAPEL=8x10`,
`build.sh` arma la alternativa en 8 × 10 pulgadas, un tamaño que KDP imprime
en tapa blanda, en `build/apuntes-kaobook-8x10.pdf`. kaobook arma la página en
mm para A4 y la escala; en 8 × 10 la columna y el margen toman la escala
horizontal de Letter (la columna queda en 110 mm), y lo vertical escala a 10
pulgadas. Está en el template, dentro de `$if(papel8x10)$`.

El código va en la columna como `lstlisting`, con el estilo `kaolst` de
kao.sty: renglones numerados, una línea vertical a su izquierda y colores
según el lenguaje del bloque. En la columna entran 66 caracteres: un
renglón más largo se parte en dos, salvo que termine en un comentario, que
entonces sube a su propio renglón (solo en el libro; el sitio no cambia).
El pseudocódigo que ya trae sus números, porque el texto los cita, sale sin
la numeración de `listings`. El pie de cada bloque, el párrafo
`{: .fs-2 }` que lo sigue en el apunte, pasa a ser el `caption` del
`lstlisting`, y kaobook lo pone al margen a la altura del código.

Las figuras, las tablas y los códigos se numeran por clase: "Figura 3.2" es
la segunda figura de la clase 3. Los capítulos no llevan número (el título
ya dice "Clase 3 — …"), así que el filtro suma el contador del capítulo antes
de cada clase y el template arma el número.

El prefacio es `_clases/prefacio.md`, el mismo del sitio. En el libro va
en las páginas preliminares, antes del índice general, y con la firma a la
derecha, como en el ejemplo de kaobook: `prep.py` lo pasa en un div
`prefacio`, `libro.lua` lo saca del cuerpo y el template lo pone antes de
`\tableofcontents`. No suma al contador de capítulos, así que las figuras de
la clase 1 siguen siendo 1.x. Tanto el prefacio como el índice van en la
columna del texto y no a lo ancho (`\pagelayout{margin}`, en el template).

Cada clase abre con un recuadro de lecturas: la principal y las
complementarias. Sale de `_data/lecturas.yml`, que sigue el calendario de la
cátedra; el autor, el link y dónde se publicó salen de `_data/papers.yml`,
buscados por título, y `prep.py` corta si uno no coincide. El sitio no lo
muestra.

El libro cierra con la bibliografía, un capítulo más, sin número ni índice al
margen y sin sumar al contador de clases. La arma `prep.py` con `papers.yml`:
entran todos los trabajos que tienen `clases`, en una sola lista por apellido
del primer autor y, si se repite, por año. Ninguna referencia se escribe a
mano. El apellido sale de `autor`, la última palabra del primer nombre con sus
partículas ("van Renesse"); si el autor no es una persona, el trabajo lleva
`organizacion: true` y va como está. A un trabajo sin `publicado` le falta ese
dato y nada más, el build no corta: hoy son dos videos que ya dicen el evento
y el año en `autor`. El título lleva el link, y la dirección no se imprime:
en papel no va ninguna. La lista es el entorno `trabajos`, que está en los dos
templates.

Cada clase arranca con su índice al margen, el `\margintoc` de kaobook, con
su estilo: una entrada por página de la clase, sin los `##`.

kaobook no está en TeX Live: `kaobook.cls` y `kao.sty` van en
`scripts/libro/kaobook/`, sin modificar, con su origen en el README de esa
carpeta. Lo que haya que corregir de la clase se corrige en el template. Hoy
hay un arreglo: con LaTeX 2025-11 o más nuevo, cualquier figura con pie
entraba en un bucle infinito (issue 316 de kaobook). Además el `\marginnote`
de kaobook no acepta párrafos, así que el filtro los separa con `\notapar`. Y el
template carga `marginfix`, que kao.sty deja comentado: sin él, una nota
larga al pie de la página se corta en vez de pasar a la siguiente.

`marginfix` no ve las figuras flotantes, que también usan el margen: el pie
de una figura de la columna va ahí, y una figura ancha lo ocupa entero. Una
nota puede quedar encima de una figura. Tampoco ve el pie de un código, que
kaobook pone con un `\marginnote` aparte. Las figuras siguen siendo flotantes:
fijarlas en su lugar dejaría un hueco al pie de la página cada vez que una no
entra, y hoy ninguna se va más lejos que la página siguiente. Lo que se hace
es corregir esos casos de a uno. Al final de cada build, `margen.py` lista
las notas que se pisan con algo o le quedan pegadas, sin blanco en el medio: cada nota y cada figura anota en el `.aux` en
qué página y a qué altura quedó (`\marcapos`). Hay tres arreglos, en
`libro.lua`, y cada uno reconoce la nota o la figura por sus primeras
palabras:

- `AJUSTES`, con un número: mueve la nota esa cantidad de renglones. La
  cuenta es desde el párrafo del que cuelga, no desde donde la había dejado
  `marginfix`. Una nota movida queda fuera de la cuenta de `marginfix`, y
  `margen.py` avisa también si se sale de la caja de texto.
- `AJUSTES`, con `{ parrafos = k }`: la cuelga de otro párrafo, para cuando
  en su página no hay lugar y conviene que pase a la de al lado.
- `PIE_ABAJO`: el pie de una figura de la columna va debajo, en la columna, y
  deja libre el margen.

En 8 × 10 el texto corre distinto y no todos los arreglos de A4 sirven:
`AJUSTES_PAPEL` y `PIE_ABAJO_PAPEL` tienen, por tamaño, los que reemplazan a
los de A4 (`false` saca uno). Un cambio en los apuntes o en los arreglos se
revisa en los dos tamaños.

Hay que mirar las páginas después de cada cambio: un arreglo corre el texto
y puede dejar sin sentido otro. Como cualquier cambio en los apuntes también
corre las páginas del capítulo, conviene hacerlo al final, con los apuntes ya
estables.

Necesita pandoc 3 o más nuevo, `rsvg-convert` y PyYAML. Con TeX Live basic,
además, estos paquetes, con `sudo` y desde una terminal en la que se pueda
escribir la contraseña:

```sh
sudo tlmgr update --self
sudo tlmgr install latexmk xurl bera options xstring imakeidx hyphenat \
  needspace marginnote sidenotes chngcntr footmisc footnotebackref \
  tikzpagenodes ifoddpage floatrow floatrowbytocbasic multirow etoc newpx \
  newtx fontaxes kastrup tex-gyre mathalpha rsfso rsfs boondox morewrites \
  enumitem tcolorbox pdfcol tikzfill listingsutf8 environ trimspaces \
  subfiles import todonotes algorithm2e relsize ccicons glossaries mfirstuc \
  xfor datatool tracklang nomencl scrhack setspaceenhanced lscapeenhanced \
  marginfix
```

Si la compilación se corta en la primera página con «auto expansion is only
possible with scalable fonts» y está todo instalado, puede ser un `pdftex.map`
de usuario que tapa al del sistema (`kpsewhich pdftex.map` muestra cuál se
lee): queda de haber instalado fuentes con `tlmgr --usermode`, y no se entera
de lo que se instala después con `sudo`. Se regenera con `updmap-user`, y hay
que volver a correrlo cada vez que se instalan fuentes en el sistema.

`cm-super` es opcional (`sudo tlmgr install cm-super`): sin él, unos pocos
símbolos, como `×` y `²`, salen en mapa de bits en vez de vectoriales. Conviene
tenerlo si el libro se va a imprimir.

Si `latexmk` repite un error que ya se arregló, hay que borrar
`build/*.fdb_latexmk`: a veces reusa el log de la corrida anterior.

La versión anterior, con `tufte-book`, sigue disponible con
`LIBRO_CLASE=tufte-book` (template `tufte-book.latex`, PDF
`build/apuntes-tufte.pdf`). Además de los paquetes de arriba, necesita
`tufte-latex changepage paralist placeins titlesec xifthen ifmtarg soul
sauerj hardwrap bidi catchfile palatino mathpazo helvetic`.

Conviene correrlo sobre un checkout limpio de `main`, no sobre una branch con
cambios a medias. Si la compilación se corta por un carácter Unicode que
`pdflatex` no conoce (`✓`, `→`, `₁`…), se agrega con `\DeclareUnicodeCharacter`
en `unicode.latex`, que comparten los dos templates. Adentro de un bloque de
código no alcanza: `listings` no lee UTF-8, y cada carácter que no es ASCII
va en el `literate` de `kaobook.latex`.
