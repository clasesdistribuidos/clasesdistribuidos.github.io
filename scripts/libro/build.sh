#!/usr/bin/env bash
# Arma los apuntes como libro en PDF, con la clase kaobook.
#
#   scripts/libro/build.sh [RUTA_AL_REPO]   ->  scripts/libro/build/apuntes-kaobook.pdf
#
# kaobook no está en TeX Live: va en scripts/libro/kaobook/ (ver su README).
# Con LIBRO_CLASE=tufte-book arma la versión anterior, con tufte-book, en
# build/apuntes-tufte.pdf. Con LIBRO_PAPEL=8x10 arma la alternativa en 8 x 10
# pulgadas, en build/apuntes-kaobook-8x10.pdf (solo kaobook; ver el template).
# Con LIBRO_IDIOMA=en arma la traducción al inglés, de _en/ (ver _en/LEEME.md),
# en build/apuntes-kaobook-en.pdf (o -8x10-en.pdf); también solo kaobook.
#
# Sin argumento usa el repo en el que está. Conviene correrlo sobre un checkout
# limpio de main (git worktree add --detach ... origin/main), no sobre una branch
# con cambios a medias. Necesita pandoc >= 3, rsvg-convert (librsvg), python3
# con PyYAML y TeX Live con latexmk; la lista completa de paquetes está en el
# CLAUDE.md.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "${1:-$HERE/../..}" && pwd)
OUT="$HERE/build"
mkdir -p "$OUT"
export LIBRO_CLASE="${LIBRO_CLASE:-kaobook}"
export LIBRO_PAPEL="${LIBRO_PAPEL:-a4}"
export LIBRO_IDIOMA="${LIBRO_IDIOMA:-es}"
PAPEL=()
IDIOMA=()
case "$LIBRO_CLASE" in
  kaobook)    NOMBRE=apuntes-kaobook
              export TEXINPUTS="$HERE/kaobook:${TEXINPUTS:-}" ;;
  tufte-book) NOMBRE=apuntes-tufte ;;
  *) echo "LIBRO_CLASE: kaobook o tufte-book" >&2; exit 2 ;;
esac
case "$LIBRO_CLASE/$LIBRO_PAPEL" in
  */a4) ;;
  kaobook/8x10) NOMBRE=apuntes-kaobook-8x10; PAPEL=(-V papel8x10=true) ;;
  *) echo "LIBRO_PAPEL: a4, u 8x10 con kaobook" >&2; exit 2 ;;
esac
case "$LIBRO_CLASE/$LIBRO_IDIOMA" in
  */es) ;;
  kaobook/en) NOMBRE=$NOMBRE-en; IDIOMA=(-V english=true) ;;
  *) echo "LIBRO_IDIOMA: es, o en con kaobook" >&2; exit 2 ;;
esac

# pdflatex no lee SVG: cada assets/**/*.svg pasa a PDF en build/svg/, con la
# misma ruta, y prep.py cambia la extensión en el markdown. Las figuras en
# inglés, de _en/assets/, van a build/svg/_en/assets/.
SVGS=("$REPO/assets")
[ "$LIBRO_IDIOMA" = en ] && SVGS+=("$REPO/_en/assets")
find "${SVGS[@]}" -name "*.svg" | while read -r svg; do
  pdf="$OUT/svg/${svg#"$REPO"/}"; pdf="${pdf%.svg}.pdf"
  mkdir -p "$(dirname "$pdf")"
  rsvg-convert -f pdf -o "$pdf" "$svg"
done

python3 "$HERE/prep.py" "$REPO" > "$OUT/libro.md"

pandoc "$OUT/libro.md" \
  --from markdown \
  --to latex \
  --standalone \
  --template "$HERE/$LIBRO_CLASE.latex" \
  --lua-filter "$HERE/libro.lua" \
  --top-level-division=chapter \
  -V repo="$REPO" \
  -V svgdir="$OUT/svg" \
  ${PAPEL[@]+"${PAPEL[@]}"} \
  ${IDIOMA[@]+"${IDIOMA[@]}"} \
  -o "$OUT/$NOMBRE.tex"

cd "$OUT"
latexmk -pdf -interaction=nonstopmode -halt-on-error "$NOMBRE.tex" >/dev/null \
  || { tail -40 "$NOMBRE.log"; exit 1; }
echo "$OUT/$NOMBRE.pdf"

# Las notas del margen que quedaron encima de una figura (ver margen.py y
# AJUSTES en libro.lua). Avisa, pero no corta el build.
if [ "$LIBRO_CLASE" = kaobook ]; then
  python3 "$HERE/margen.py" "$OUT/$NOMBRE" || true
fi
