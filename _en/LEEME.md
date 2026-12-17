# La traducción al inglés

Esta carpeta es la versión en inglés del libro en PDF. Solo el libro: el sitio
sigue en castellano, y Jekyll no publica nada de acá porque la carpeta empieza
con `_`. El castellano de `_clases/` es la fuente; esto es una copia
traducida, versionada y editable a mano, que hay que mantener al día.

```
_en/
  libro.yml              título y subtítulo del libro en inglés
  GLOSARIO.md            los términos y las reglas de la traducción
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

## Las figuras

Una figura TikZ con texto se traduce copiando su `.tex` de
`figuras/clase-NN/` a `_en/figuras/clase-NN/`, con el mismo nombre, y
traduciendo los rótulos. Si un rótulo traducido no entra, se retoca la
geometría de la copia, no la del original. Se compila con

```sh
python3 scripts/render_figuras.py --clase 1 --idioma en              # todas
python3 scripts/render_figuras.py --clase 1 --idioma en --figura rpc-stubs --png
```

y el SVG va a `_en/assets/clase-NN/`. Las fotos y las capturas no tienen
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
