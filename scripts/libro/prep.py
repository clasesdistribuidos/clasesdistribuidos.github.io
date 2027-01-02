#!/usr/bin/env python3
"""
Pasada previa: convierte el sitio Jekyll (just-the-docs + kramdown) en UN solo
markdown "pandoc-friendly", sin Liquid, sin HTML y sin IALs de kramdown.
El libro es solo la teoría: las clases, sin las prácticas y sin partes.

    python3 prep.py RUTA_AL_REPO > libro.md

Mapeo:
  prefacio.md (title)                   -> "# Título {.prefacio}", en un div
                                           .prefacio (libro.lua lo saca del
                                           cuerpo; va antes de la clase 1)
  portada de clase (index.md, title)   -> "# Título"        (\\chapter)
  lecturas.yml y papers.yml (_data)     -> ::: lecturas      (el recuadro con que
                                           abre cada clase)
  papers.yml (_data)                    -> ::: bibliografia  (el último capítulo)
  "# N. Sección" de cada página         -> "## N. Sección"   (\\section)
  "## Subsección"                       -> "### Subsección"  (\\subsection)
  <figure> con <img>                    -> ![caption](assets/...)  (figura, caption al margen)
  <figure> sin <img> (pendiente)        -> ::: pendiente
  {: .nota } + > blockquote             -> ::: nota          (\\marginnote)
  {: .fs-2 ... } + párrafo (listings)   -> ::: caption       (\\marginnote)
  {{ '/x/' | relative_url }}            -> URL absoluta del sitio
  {% include cita.html id="x" %}        -> la referencia, armada de papers.yml
  TOC de just-the-docs, {: .no_toc }    -> se descartan
"""
import html
import re
import sys
import unicodedata
from pathlib import Path

import yaml

SITE = "https://clasesdistribuidos.github.io"

FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
DETAILS = re.compile(r"<details\b.*?</details>\s*", re.S)
FIGURE = re.compile(r'<figure class="([^"]*)">(.*?)</figure>', re.S)
IMG_TAG = re.compile(r"<img\b[^>]*>")
AR = re.compile(r"--ar:\s*([\d.]+)")
IMG_SRC = re.compile(r"""<img src="\{\{\s*'(/assets/[^']+)'\s*\|\s*relative_url\s*\}\}\"""")
FIGCAPTION = re.compile(r"<figcaption>(.*?)</figcaption>", re.S)
SPAN = re.compile(r'<span class="figura-(label|ref)">.*?</span>', re.S)
REF = re.compile(r'<span class="figura-ref">(.*?)</span>', re.S)
LINK_HTML = re.compile(r'<a href="([^"]+)">(.*?)</a>', re.S)
VIEWBOX = re.compile(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) [\d.]+"')
RETRATO = 110  # el ancho en bp de un retrato: entra en el margen
ROOT = None  # la raíz del repo; la fija main()
CITAS = {}  # los trabajos de papers.yml que tienen id, por id; los carga main()
LIQUID_URL = re.compile(r"""\{\{\s*'([^']+)'\s*\|\s*relative_url\s*\}\}""")
CITA = re.compile(r'\{%-?\s*include cita\.html\s+id="([^"]*)"(?:\s+(corta|sin_autor)=true)?\s*-?%\}')


def split_front_matter(text):
    m = FRONT_MATTER.match(text)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, text[m.end():]


def credito(caption):
    """El crédito de una imagen con licencia libre, o adaptada de una, para el
    pie. En el libro la figura-ref no sale (dice de qué página de la pizarra
    vino el dibujo), pero estas licencias exigen nombrar al autor y la
    licencia."""
    ref = REF.search(caption)
    if not ref or not re.search(r"creativecommons\.org|wikimedia\.org|apache\.org/licenses", ref.group(1)):
        return ""
    texto = LINK_HTML.sub(r"[\2](\1)", ref.group(1).strip())
    texto = re.sub(r"</?em>", "*", texto)
    return f". {texto[:1].upper()}{texto[1:]}"


def figure_to_md(m):
    body = m.group(2)
    cap = FIGCAPTION.search(body)
    caption = SPAN.sub("", cap.group(1)).strip() + credito(cap.group(1)) if cap else ""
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
        if path.endswith('.svg'):
            # El ancho del dibujo TikZ en bp, el del viewBox: el width del SVG
            # viene agrandado 1,5x para el sitio. libro.lua elige con él entre
            # margen, columna y ancho completo, y lo muestra a ese tamaño.
            vb = VIEWBOX.search((ROOT / path).read_text(encoding="utf-8")[:2000])
            if vb:
                attrs = f"{{ancho={vb.group(1)}}}"
            path = path[:-4] + '.pdf'  # build.sh lo convirtió a build/svg/
        elif "figura-retrato" in m.group(1):
            attrs = f"{{ancho={RETRATO}}}"
        return f"\n![{caption}]({path}){attrs}\n"
    kind = "Código pendiente" if "figura-codigo" in m.group(1) else "Figura pendiente"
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


def cita(m):
    """Lo mismo que arma _includes/cita.html en el sitio: la referencia
    completa a un trabajo de papers.yml; con corta=true, la abreviada, y con
    sin_autor=true, la completa sin el autor, que ya está en la frase."""
    id_, forma = m.groups()
    corta = forma == "corta"
    p = CITAS.get(id_)
    faltan = [c for c in (["corta"] if corta else ["autor", "publicado"])
              if p and c not in p]
    if not p or faltan:
        sys.exit(f"cita.html: en papers.yml falta el id «{id_}»" if not p else
                 f"cita.html: a «{id_}» le falta en papers.yml {', '.join(faltan)}")
    texto = p["corta"] if corta else f"*{p['titulo']}*"
    if p.get("url"):
        texto = f"[{texto}]({p['url']})"
    if corta:
        return texto
    autor = "" if forma == "sin_autor" else f"{p['autor']}, "
    return f"{autor}{texto} ({p['publicado']})"


def convert_page(body):
    body = DETAILS.sub("", body)
    body = FIGURE.sub(figure_to_md, body)
    body = CITA.sub(cita, body)
    if "include cita.html" in body:
        sys.exit("cita.html: una cita que prep.py no entiende: "
                 + re.search(r".{0,20}include cita\.html.{0,60}", body).group())
    body = LIQUID_URL.sub(lambda m: SITE + m.group(1), body)
    return "\n".join(convert_blocks(body.splitlines())).strip() + "\n"


def lecturas(root):
    """El recuadro de lecturas de cada clase, por número de clase: qué se lee
    sale de _data/lecturas.yml, y el autor, el link y la fecha, de papers.yml."""
    leer = lambda f: yaml.safe_load((root / "_data" / f).read_text(encoding="utf-8"))
    papers = {p["titulo"]: p for eje in leer("papers.yml") for p in eje["items"]}

    def referencia(lectura):
        p = papers.get(lectura["titulo"])
        if not p or "publicado" not in p:
            sys.exit(f"lecturas.yml: en papers.yml falta «{lectura['titulo']}», "
                     "o su campo publicado")
        titulo = f"*{p['titulo']}*"
        if p.get("url"):
            titulo = f"[{titulo}]({p['url']})"
        parte = f", {lectura['parte']}" if lectura.get("parte") else ""
        parte = re.sub(r"(\d) a (\d)", "\\1\u00a0a\u00a0\\2", parte)  # sin cortar "14.1 a 14.4"
        return f"{titulo}, de {p['autor']} ({p['publicado']}){parte}."

    recuadros = {}
    for c in leer("lecturas.yml"):
        principal, resto = c.get("principal"), c.get("complementarias", [])
        partes = []
        if principal:
            partes += ["[Lectura principal]{.rotulo}", referencia(principal)]
        if resto:
            rotulo = "Lecturas complementarias" if principal else "Lecturas"
            partes += [f"[{rotulo}]{{.rotulo}}", *map(referencia, resto)]
        recuadros[c["clase"]] = "\n\n".join(["::: lecturas", *partes, ":::\n"])
    return recuadros


def collection(root, name):
    chapters = []
    recuadros = lecturas(root)
    for d in sorted((root / name).iterdir()):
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


INTRO_BIBLIOGRAFIA = """\
Estos son los trabajos en los que se apoyan las clases, por orden alfabético
del apellido del primer autor, con las clases que usan cada uno."""


def primer_autor(p):
    """(apellido, nombre, lo que sigue) del primer autor. Las partículas van
    con el apellido, "van Renesse", y una organización va entera."""
    if p.get("organizacion"):
        return p["autor"], "", ""
    nombre, resto = re.match(r"(.+?)((?:,| y | e | et al\.| \().*)?$", p["autor"]).groups()
    palabras = nombre.split()
    i = len(palabras) - 1
    while i > 1 and palabras[i - 1].islower():
        i -= 1
    return " ".join(palabras[i:]), " ".join(palabras[:i]), resto or ""


def bibliografia(root):
    """El último capítulo: los trabajos de papers.yml que usa alguna clase, en
    una sola lista por apellido del primer autor y, si se repite, por año."""
    ejes = yaml.safe_load((root / "_data" / "papers.yml").read_text(encoding="utf-8"))
    trabajos = [p for eje in ejes for p in eje["items"] if p.get("clases")]

    def orden(p):
        apellido, nombre, _ = primer_autor(p)
        sin_tildes = unicodedata.normalize("NFD", f"{apellido}, {nombre}".casefold())
        anio = re.findall(r"\d{4}", p.get("publicado", ""))
        return ("".join(c for c in sin_tildes if not unicodedata.combining(c)),
                anio[-1:], p["titulo"])

    def entrada(p):
        apellido, nombre, resto = primer_autor(p)
        autor = apellido + (f", {nombre}" if nombre else "")
        # "Dean, Jeffrey, y Sanjay Ghemawat": la coma cierra el nombre invertido
        autor += ("," if re.match(r" (y|e|et) ", resto) else "") + resto
        titulo, url = f"*{p['titulo']}*", p.get("url")
        if url:
            titulo = f"[{titulo}]({url})"
        partes = [autor, titulo]
        tipo = p["tipo"].capitalize() if p.get("tipo") in ("tesis", "video") else ""
        datos = ", ".join(filter(None, [tipo, p.get("publicado")]))
        if datos:
            partes.append(datos)
        *varias, ultima = map(str, p["clases"])
        partes.append(f"Clases {', '.join(varias)} y\u00a0{ultima}" if varias
                      else f"Clase\u00a0{ultima}")
        # sin punto detrás de "et al." ni de "Postgres!"
        texto = " ".join(x if re.search(r"[.!?]\*?(\]\([^)]*\))?$", x) else x + "."
                         for x in partes)
        return texto.replace("ª ed.", "ª\u00a0ed.")

    return "\n\n".join(["::: bibliografia", "# Bibliografía {.bibliografia}",
                        INTRO_BIBLIOGRAFIA, "::: trabajos",
                        *map(entrada, sorted(trabajos, key=orden)), ":::", ":::\n"])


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
    cfg = yaml.safe_load((root / "_config.yml").read_text(encoding="utf-8"))
    papers = yaml.safe_load((root / "_data" / "papers.yml").read_text(encoding="utf-8"))
    CITAS.update((p["id"], p) for eje in papers for p in eje["items"] if "id" in p)
    # El bloque YAML va en un solo string: el join de abajo mete líneas en
    # blanco, y pandoc no lo reconoce si al --- de apertura le sigue una.
    header = "\n".join([
        "---",
        f"title: {cfg['title']!r}",
        f"subtitle: {cfg['description']!r}",
        # sin !r: repr duplicaría las barras, y en YAML con comillas simples
        # no hay escapes
        f"tapa: '{tapa(cfg['title'])}'",
        "lang: es",
        "---",
    ])
    doc = [header, *prefacio(root / "_clases"), *collection(root, "_clases"),
           bibliografia(root)]
    sys.stdout.write("\n\n".join(doc))


if __name__ == "__main__":
    main()
