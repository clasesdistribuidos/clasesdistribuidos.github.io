# kaobook

La clase con la que se arma el libro. No está en TeX Live, así que va acá,
sin modificar: `kaobook.cls` y `kao.sty` de
[fmarotta/kaobook](https://github.com/fmarotta/kaobook), versión 0.9.8, commit
`22225a174f1b667a50c0a80afb48c498e8126dc1` (master del 23 de diciembre de 2025).
Licencia LPPL 1.3c. El template no usa `kaorefs`, `kaotheorems` ni
`kaobiblio`, así que no están.

Lo que hay que corregir de la clase se corrige en `../kaobook.latex`, nunca
en estos archivos: así se pueden reemplazar por una versión nueva sin perder
nada. Hoy hay un arreglo, el del `\caption` con LaTeX ≥ 2025-11 (issue 316).
