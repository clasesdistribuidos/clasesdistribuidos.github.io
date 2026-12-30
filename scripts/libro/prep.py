#!/usr/bin/env python3
"""
Pasada previa: convierte el sitio Jekyll (just-the-docs + kramdown) en UN solo
markdown "pandoc-friendly", sin Liquid, sin HTML y sin IALs de kramdown.
El libro es solo la teoría: las clases, sin las prácticas y sin partes.

    python3 prep.py RUTA_AL_REPO > libro.md
    LIBRO_IDIOMA=en python3 prep.py RUTA_AL_REPO > libro.md   # la traducción

En inglés lee _en/clases/ en vez de _clases/, el título y el subtítulo de
_en/libro.yml, y cada figura de _en/assets/ en vez de assets/ si está ahí: los
SVG traducidos y alguna captura recortada; las fotos son las mismas. Ver
_en/LEEME.md.

Mapeo:
  prefacio.md (title)                   -> "# Título {.prefacio}", en un div
                                           .prefacio (libro.lua lo saca del
                                           cuerpo; va antes de la clase 1)
  portada de clase (index.md, title)   -> "# Título"        (\\chapter)
  lecturas.yml y papers.yml (_data)     -> ::: lecturas      (el recuadro con que
                                           abre cada clase)
  "# N. Sección" de cada página         -> "## N. Sección"   (\\section)
  "## Subsección"                       -> "### Subsección"  (\\subsection)
  <figure> con <img>                    -> ![caption](assets/...)  (figura, caption al margen)
  <figure> sin <img> (pendiente)        -> ::: pendiente
  {: .nota } + > blockquote             -> ::: nota          (\\marginnote)
  {: .fs-2 ... } + párrafo (listings)   -> ::: caption       (\\marginnote)
  {{ '/x/' | relative_url }}            -> URL absoluta del sitio
  TOC de just-the-docs, {: .no_toc }    -> se descartan
"""
import html
import os
import re
import sys
from pathlib import Path

import yaml

IDIOMA = os.environ.get("LIBRO_IDIOMA", "es")
SITE = "https://clasesdistribuidos.github.io"

FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
DETAILS = re.compile(r"<details\b.*?</details>\s*", re.S)
FIGURE = re.compile(r'<figure class="([^"]*)">(.*?)</figure>', re.S)
IMG_TAG = re.compile(r"<img\b[^>]*>")
AR = re.compile(r"--ar:\s*([\d.]+)")
IMG_SRC = re.compile(r"""<img src="\{\{\s*'(/assets/[^']+)'\s*\|\s*relative_url\s*\}\}\"""")
FIGCAPTION = re.compile(r"<figcaption>(.*?)</figcaption>", re.S)
SPAN = re.compile(r'<span class="figura-(label|ref)">.*?</span>', re.S)
VIEWBOX = re.compile(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) [\d.]+"')
ROOT = None  # la raíz del repo; la fija main()
PENDIENTE = {
    "es": {"figura": "Figura pendiente", "codigo": "Código pendiente"},
    "en": {"figura": "Figure to come", "codigo": "Code to come"},
}
LIQUID_URL = re.compile(r"""\{\{\s*'([^']+)'\s*\|\s*relative_url\s*\}\}""")


def split_front_matter(text):
    m = FRONT_MATTER.match(text)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, text[m.end():]


def figure_to_md(m):
    body = m.group(2)
    cap = FIGCAPTION.search(body)
    caption = SPAN.sub("", cap.group(1)) if cap else ""
    # El pie es HTML: en el markdown, pandoc descartaría estas etiquetas al
    # escribir LaTeX y se perderían la itálica y los subíndices.
    caption = re.sub(r"</?em>", "*", caption)
    caption = re.sub(r"</?sub>", "~", caption)
    caption = " ".join(html.unescape(caption).split())
    caption = caption[:1].upper() + caption[1:]
    tags = IMG_TAG.findall(body)
    if len(tags) > 1:
        # Varias fotos lado a lado (clase 1, los clústeres): en el sitio van a
        # la misma altura, con la proporción ancho/alto de cada una en --ar.
        # Pasan como una sola imagen con las demás en "otras" y las
        # proporciones en "ar"; libro.lua las pone en un renglón.
        paths = [IMG_SRC.search(t).group(1).lstrip('/') for t in tags]
        ars = [(AR.search(t) or [None, "1"])[1] for t in tags]
        return (f"\n![{caption}]({paths[0]})"
                f"{{otras=\"{','.join(paths[1:])}\" ar=\"{','.join(ars)}\"}}\n")
    src = IMG_SRC.search(body)
    if src:
        path = src.group(1).lstrip('/')
        attrs = ""
        if IDIOMA == "en":
            # La figura con los rótulos traducidos, o la captura recortada sin
            # el texto en castellano. Si un SVG no está, queda el de castellano
            # y se avisa: el libro sale igual, mezclado. Las fotos y las demás
            # capturas no tienen texto en castellano y son las de assets/.
            if (ROOT / "_en" / path).exists():
                path = "_en/" + path
            elif path.endswith('.svg'):
                print(f"prep.py: sin traducir, {path}", file=sys.stderr)
        if path.endswith('.svg'):
            # El ancho del dibujo TikZ en bp, el del viewBox: el width del SVG
            # viene agrandado 1,5x para el sitio. libro.lua elige con él entre
            # margen, columna y ancho completo, y lo muestra a ese tamaño.
            vb = VIEWBOX.search((ROOT / path).read_text(encoding="utf-8")[:2000])
            if vb:
                attrs = f"{{ancho={vb.group(1)}}}"
            path = path[:-4] + '.pdf'  # build.sh lo convirtió a build/svg/
        return f"\n![{caption}]({path}){attrs}\n"
    kind = PENDIENTE[IDIOMA]["codigo" if "figura-codigo" in m.group(1) else "figura"]
    return f"\n::: pendiente\n**{kind}:** {caption}\n:::\n"


def convert_blocks(lines):
    """Pasada línea a línea: headings, notas y captions de listings.
    Respeta los bloques de código (no toca nada adentro de ```)."""
    out, i, in_code = [], 0, False
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            in_code = not in_code
            out.append(line)
            i += 1
            continue
        if in_code:
            out.append(line)
            i += 1
            continue

        if re.match(r"^\{:\s*\.no_toc\s*\}\s*$", line):
            i += 1
            continue

        if re.match(r"^#{1,5} ", line):
            out.append("#" + line)  # baja un nivel: la clase es el capítulo
            i += 1
            continue

        # {: .nota } seguido de un blockquote
        if re.match(r"^\{:\s*\.nota\s*\}\s*$", line):
            i += 1
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(re.sub(r"^> ?", "", lines[i]))
                i += 1
            out += ["", "::: nota", *quote, ":::", ""]
            continue

        # {: .fs-2 ... } seguido de un párrafo: caption de un listing
        if re.match(r"^\{:\s*\.fs-\d", line):
            i += 1
            para = []
            while i < len(lines) and lines[i].strip():
                para.append(lines[i])
                i += 1
            out += ["", "::: caption", *para, ":::", ""]
            continue

        out.append(line)
        i += 1
    return out


def convert_page(body):
    body = DETAILS.sub("", body)
    body = FIGURE.sub(figure_to_md, body)
    body = LIQUID_URL.sub(lambda m: SITE + m.group(1), body)
    return "\n".join(convert_blocks(body.splitlines())).strip() + "\n"


def lecturas(root, textos):
    """El recuadro de lecturas de cada clase, por número de clase: qué se lee
    sale de _data/lecturas.yml, y el autor, el link y la fecha, de papers.yml.
    Esos datos están en castellano: `textos` es la clave `lecturas` de
    _en/libro.yml, con la traducción, y es None en castellano."""
    leer = lambda f: yaml.safe_load((root / "_data" / f).read_text(encoding="utf-8"))
    papers = {p["titulo"]: p for eje in leer("papers.yml") for p in eje["items"]}

    def traducir(texto):
        if textos is None:
            return texto
        if texto not in textos:
            sys.exit(f"_en/libro.yml: en lecturas falta traducir «{texto}»")
        return textos[texto]

    def referencia(lectura):
        p = papers.get(lectura["titulo"])
        if not p or "publicado" not in p:
            sys.exit(f"lecturas.yml: en papers.yml falta «{lectura['titulo']}», "
                     "o su campo publicado")
        titulo, autor = p["titulo"], p["autor"]
        if textos is not None:
            titulo = textos.get(titulo, titulo)
            autor = re.sub(r" [ye] (?=[A-ZÁÉÍÓÚÑ])", " and ", autor)
        titulo = f"*{titulo}*"
        if p.get("url"):
            titulo = f"[{titulo}]({p['url']})"
        parte = f", {traducir(lectura['parte'])}" if lectura.get("parte") else ""
        parte = re.sub(r"(\d) a (\d)", "\\1\u00a0a\u00a0\\2", parte)  # sin cortar "14.1 a 14.4"
        return f"{titulo}, {traducir('de')} {autor} ({p['publicado']}){parte}."

    recuadros = {}
    for c in leer("lecturas.yml"):
        principal, resto = c.get("principal"), c.get("complementarias", [])
        partes = []
        if principal:
            partes += [f"[{traducir('Lectura principal')}]{{.rotulo}}", referencia(principal)]
        if resto:
            rotulo = "Lecturas complementarias" if principal else "Lecturas"
            partes += [f"[{traducir(rotulo)}]{{.rotulo}}", *map(referencia, resto)]
        recuadros[c["clase"]] = "\n\n".join(["::: lecturas", *partes, ":::\n"])
    return recuadros


def collection(carpeta, recuadros):
    chapters = []
    for d in sorted(carpeta.iterdir()):
        if not d.is_dir():
            continue
        meta, _ = split_front_matter((d / "index.md").read_text(encoding="utf-8"))
        parts = [f"# {meta['title']}\n"]
        numero = int(d.name.split("-")[-1])
        if numero in recuadros:
            parts.append(recuadros[numero])
        for page in sorted(p for p in d.glob("*.md") if p.name != "index.md"):
            _, body = split_front_matter(page.read_text(encoding="utf-8"))
            parts.append(convert_page(body))
        chapters.append("\n".join(parts))
    return chapters


def prefacio(carpeta):
    """El prefacio, si hay: un capítulo aparte, que libro.lua manda a las
    páginas preliminares. El título sale del front matter y no del # de la
    página, que convert_page bajaría un nivel."""
    archivo = carpeta / "prefacio.md"
    if not archivo.exists():
        return []
    meta, body = split_front_matter(archivo.read_text(encoding="utf-8"))
    body = re.sub(r"\A\s*# .*\n", "", body)
    # La firma: el último párrafo, el nombre y abajo el lugar y la fecha.
    body = re.sub(r"\n([^\n]+)<br>\n([^\n]+)\s*\Z",
                  r"\n::: firma\n*\1*\\\n\2\n:::\n", body)
    return [f"::: prefacio\n# {meta['title']} {{.prefacio}}\n\n{convert_page(body)}\n:::"]


def tapa(title):
    """El título para la tapa, en LaTeX crudo. La tapa de tufte-book lo pone en
    versalitas espaciadas y enormes, y "Sistemas Distribuidos I" no entra en
    un renglón: el "I" quedaba solo abajo. Una palabra de una o dos letras al
    final va pegada a la anterior, y ese par baja al segundo renglón."""
    words = title.split()
    if len(words) > 2 and len(words[-1]) <= 2:
        words[-2:] = [words[-2] + "~" + words[-1]]
    if len(words) > 1:
        title = " ".join(words[:-1]) + r"\\" + words[-1]
    return f"`{title}`{{=latex}}"


def main():
    global ROOT
    root = ROOT = Path(sys.argv[1])
    if IDIOMA == "en":
        cfg = yaml.safe_load((root / "_en" / "libro.yml").read_text(encoding="utf-8"))
        clases = root / "_en" / "clases"
    else:
        cfg = yaml.safe_load((root / "_config.yml").read_text(encoding="utf-8"))
        clases = root / "_clases"
    # El bloque YAML va en un solo string: el join de abajo mete líneas en
    # blanco, y pandoc no lo reconoce si al --- de apertura le sigue una.
    header = "\n".join([
        "---",
        f"title: {cfg['title']!r}",
        f"subtitle: {cfg['description']!r}",
        # sin !r: repr duplicaría las barras, y en YAML con comillas simples
        # no hay escapes
        f"tapa: '{tapa(cfg['title'])}'",
        f"lang: {IDIOMA}",
        "---",
    ])
    recuadros = lecturas(root, cfg.get("lecturas"))
    doc = [header, *prefacio(clases), *collection(clases, recuadros)]
    sys.stdout.write("\n\n".join(doc))


if __name__ == "__main__":
    main()
