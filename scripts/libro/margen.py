#!/usr/bin/env python3
"""Lista las notas del margen que se pisan con una figura o con otra nota.

    python3 scripts/libro/margen.py [build/apuntes-kaobook]

marginfix acomoda las notas y las figuras del margen para que no se pisen
entre sí, pero no ve las figuras flotantes: el pie de una figura de la
columna va al margen, y una figura ancha lo ocupa entero. Cada nota y cada
figura deja en el .aux una marca con la página y la altura en que quedó (ver
\\marcapos en kaobook.latex y libro.lua); este script cruza esas alturas.

Las marcas caen en la línea de base de un renglón, así que las alturas son
aproximadas: se le suma al primer renglón lo que sube la letra y al último lo
que baja. Una nota pegada a un pie, sin blanco entre los dos, también se
lista: se lee como parte del pie. Algo que aparezca acá hay que mirarlo en el
PDF. Sale con 1 si
encuentra alguna superposición.
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

SUBE, BAJA = 8.0, 3.0   # pt sobre y bajo la línea de base de un renglón
HOLGURA = 2.0           # pt que una nota movida puede salirse de la caja
SEPARACION = 4.0        # pt de blanco que una nota deja, como mínimo, con lo demás

base = Path(sys.argv[1] if len(sys.argv) > 1 else
            Path(__file__).parent / "build" / "apuntes-kaobook")
aux = base.with_suffix(".aux").read_text(encoding="latin-1")
tex = base.with_suffix(".tex").read_text(encoding="utf-8")

caja = re.search(r"\\libroarea\{([\d.]+)pt\} ?\{([\d.]+)pt\}", aux)
ARRIBA, ABAJO = (float(caja[1]), float(caja[2])) if caja else (None, None)

marcas = defaultdict(dict)     # "n12" -> {"t": (hoja, página, y), ...}
for nombre, parte, hoja, pag, y in re.findall(
        r"\\libropos\{(\w+):(\w)\}\{(\d+)\}\{([^}]*)\}\{(-?\d+)\}", aux):
    marcas[nombre][parte] = (int(hoja), pag, int(y) / 65536)


def texto(nombre):
    """Las primeras palabras de la nota o del pie, para reconocerlos."""
    parte = "t" if nombre[0] in "na" else "c"
    m = re.search(r"\\marcapos\{" + nombre + ":" + parte + r"\}(.{0,200})", tex, re.S)
    t = re.sub(r"\\[a-zA-Z]+\*?|[{}\[\]]", "", m.group(1)) if m else ""
    return " ".join(t.split())[:60]


def franja(nombre, m):
    """(hoja, página, abajo, arriba) de lo que ocupa en el margen, o None."""
    tipo = nombre[0]
    if tipo in "na":                    # una nota: de arriba al último renglón
        if "t" not in m or "e" not in m or m["t"][0] != m["e"][0]:
            return None
        return m["t"][0], m["t"][1], m["e"][2] - BAJA, m["t"][2] + SUBE
    if tipo == "g" or "c" not in m or "e" not in m:
        return None                     # g: figura con el pie debajo
    hoja, pag = m["c"][0], m["c"][1]
    abajo = m["e"][2] - BAJA
    if tipo in "fl":                    # en la columna: solo el pie va al margen
        arriba = m["c"][2] + SUBE
    else:                               # ancha o en el margen: toda la figura
        arriba = max(m["c"][2] + SUBE, m.get("t", m["c"])[2])
    return hoja, pag, abajo, arriba


# Las notas y las figuras del margen las ubica marginfix: entre ellas no se
# pisan, salvo una nota movida a mano (ver AJUSTES en libro.lua), que queda
# fuera de su cuenta. Las figuras de la columna y las anchas son flotantes.
# El pie de un bloque de código (l) también queda fuera: kaobook lo pone con
# \marginnote a la altura del código, así que se cruza con todo.
cosas = defaultdict(list)
for nombre, m in marcas.items():
    f = franja(nombre, m)
    if f:
        cosas[f[0]].append((nombre, f[1], f[2], f[3]))

choques = []
for hoja, lista in sorted(cosas.items()):
    for i, (a, pag, a0, a1) in enumerate(lista):
        for b, _, b0, b1 in lista[i + 1:]:
            if a[0] not in "nal" and b[0] not in "nal":
                continue                # dos figuras: no es cosa del margen
            if a[0] in "nm" and b[0] in "nm":
                continue                # las acomoda marginfix
            if min(a1, b1) - max(a0, b0) > -SEPARACION:
                nota, otra = (a, b) if a[0] in "nal" else (b, a)
                choques.append((hoja, pag, nota, otra, min(a1, b1) - max(a0, b0)))

# Una nota movida a mano no la acomoda marginfix: puede salirse de la caja
# de texto, por arriba o por abajo, y hasta de la hoja.
for hoja, lista in sorted(cosas.items()):
    for nombre, pag, n0, n1 in lista:
        if nombre[0] == "a" and ARRIBA and (n1 > ARRIBA + SUBE + HOLGURA or n0 < ABAJO - HOLGURA):
            choques.append((hoja, pag, nombre, None, max(n1 - ARRIBA - SUBE, ABAJO - n0)))

QUE = {"f": "el pie de una figura", "w": "una figura ancha",
       "m": "una figura del margen", "n": "una nota", "a": "una nota movida",
       "l": "el pie de un código"}
for hoja, pag, nota, otra, mm in choques:
    cual = "el pie del código" if nota[0] == "l" else "la nota"
    print(f"pág. {pag} (hoja {hoja} del PDF), {mm:.0f} pt: {cual} «{texto(nota)}…»")
    if otra:
        como = "se pisa con" if mm > 0 else "queda pegada a"
        print(f"    {como} {QUE[otra[0]]}: «{texto(otra)}…»")
    else:
        print("    se sale de la caja de texto: moverla menos")
print(f"{len(choques)} problemas en el margen")
sys.exit(1 if choques else 0)
