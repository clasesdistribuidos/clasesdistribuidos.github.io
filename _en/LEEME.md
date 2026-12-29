# La traducción al inglés

Esta carpeta es la versión en inglés del libro en PDF. Solo el libro: el sitio
sigue en castellano, y Jekyll no publica nada de acá porque la carpeta empieza
con `_`. El castellano de `_clases/` es la fuente; esto es una copia
traducida, versionada y editable a mano, que hay que mantener al día.

```
_en/
  libro.yml              título y subtítulo del libro, y los textos del recuadro de lecturas
  GLOSARIO.md            los términos y las reglas de la traducción
  clases/prefacio.md     el prefacio
  clases/clase-NN/       una página por página de _clases/clase-NN/, con el mismo nombre de archivo
  figuras/clase-NN/      las figuras TikZ con los rótulos traducidos, con el mismo nombre
  assets/clase-NN/       los SVG compilados de esas figuras
```

## Las páginas

Cada página tiene el mismo nombre de archivo que su original, la misma
estructura (las mismas figuras, notas, bloques de código y pies, en el mismo
orden) y el mismo front matter, traducido, más una clave:

```yaml
traducido_de: 44dce1f
```

Es el último commit que tocó la página en castellano cuando se tradujo. Si
`git log 44dce1f..main -- _clases/clase-01/01-sistemas-y-abstracciones.md`
muestra algo, la traducción quedó atrás: se traduce el diff y se actualiza el
hash.

El `parent` de cada página tiene que coincidir con el `title` de la portada
en inglés de su clase, igual que en castellano. Las figuras se dejan con el
`src` de siempre (`/assets/clase-NN/…`): `prep.py` toma la versión de
`_en/assets/` si existe, y si no, deja la de castellano y avisa.

El prefacio va igual, con su `traducido_de`. Los versos de Borges del final
no son una traducción nuestra: son los de Norman Thomas di Giovanni, en *In
Praise of Darkness* (edición bilingüe, New York, E. P. Dutton, 1974, ISBN
0-525-13225-2), con la coma después de "written", y van con ese crédito.

## El recuadro de lecturas

Cada clase abre con el recuadro que `prep.py` arma con `_data/lecturas.yml` y
`_data/papers.yml`, que están en castellano y son los mismos para los dos
idiomas. La traducción de los rótulos, de cada `parte` ("secciones 14.1 a
14.4") y del título que trae algo en castellano ("5.ª ed.") está en la clave
`lecturas` de `libro.yml`. Si falta un rótulo o una `parte`, el build se
corta.

## Las figuras

Una figura TikZ con texto se traduce copiando su `.tex` de
`figuras/clase-NN/` a `_en/figuras/clase-NN/`, con el mismo nombre, y
traduciendo los rótulos. Si un rótulo traducido no entra, se retoca la
geometría de la copia, no la del original. Se compila con

```sh
python3 scripts/render_figuras.py --clase 1 --idioma en              # todas
python3 scripts/render_figuras.py --clase 1 --idioma en --figura rpc-stubs --png
```

y el SVG va a `_en/assets/clase-NN/`. Ojo con los textos que pone
`formas.tex` por defecto: `\tiempo` sin rótulo escribe «tiempo real», así que
en la copia va con el rótulo explícito, `\tiempo[real time]{…}`. Las fotos y las capturas no tienen
texto propio y se usan las de `assets/`, salvo una captura que trae texto en
castellano: esa va recortada, con el mismo nombre, en `_en/assets/clase-NN/`
(hoy, `tweet-jeff-dean.jpg`, sin la traducción que tenía al lado), y `prep.py`
la prefiere a la de `assets/`.

## El libro

```sh
LIBRO_IDIOMA=en scripts/libro/build.sh    # -> scripts/libro/build/apuntes-kaobook-en.pdf
```

Las notas que se pisan en el margen se corrigen con `AJUSTES_EN` y
`PIE_ABAJO_EN` en `libro.lua`, como en castellano (ver el `CLAUDE.md`).
Dos detalles: la nota o el pie llegan a `libro.lua` con las comillas y los
apóstrofos ya tipográficos, así que una clave con apóstrofo lo lleva curvo
(`’`); y `PIE_ABAJO` solo sirve para las figuras de la columna, y una figura
que en castellano va en la columna puede salir a ancho completo en inglés.
`LIBRO_PAPEL=8x10` arma `build/apuntes-kaobook-8x10-en.pdf`, con sus propios
arreglos en `AJUSTES_PAPEL_EN` y `PIE_ABAJO_PAPEL_EN`.
