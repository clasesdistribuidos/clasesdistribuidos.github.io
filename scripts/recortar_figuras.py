#!/usr/bin/env python3
"""Recorta las figuras de una clase desde la pizarra y los scans manuscritos.

Las figuras del apunte salen de dos fuentes que viven en el repo de trabajo
(`clases-apuntes`, que por default se busca al lado de este y si no se pasa
con `--apuntes`): la pizarra virtual que el profesor dibujó
en vivo (`raw/claseN/pizarra.pdf`) y los scans de las notas que preparó antes
(`raw/claseN/notas/pagina-NN.jpg`). Cada página trae varias figuras, así que
hay que recortarlas de a una.

Esa N no es necesariamente la de la clase en el sitio: la numeración del repo
de apuntes cuenta las grabaciones y la del sitio cuenta las clases publicadas,
y ya se separaron. `FUENTE_POR_CLASE` guarda las que no coinciden, para que
`--clase N` a secas siga dando lo mismo; `--fuente` lo pisa para probar.

Las cajas de recorte se escriben a mano, mirando las páginas. Están en el
espacio de coordenadas de la pizarra renderizada a 150 dpi (1241x1754), que es
un tamaño cómodo para leer coordenadas de un render con grilla; el render de
trabajo es a 300 dpi y el script escala las cajas solo. Las cajas de los scans
están en las coordenadas nativas del jpg.

La caja no tiene que ser precisa: después de recortar, el script ciñe el
resultado al contenido real y le deja un margen parejo. Lo que sí importa es
que no se cuele texto vecino, y para eso está `borrar`.

    python3 scripts/recortar_figuras.py --clase 2

Regenera todo `assets/clase-NN/`. Es idempotente: se puede correr de nuevo
después de tocar una caja.

    python3 scripts/recortar_figuras.py --clase 2 --grilla

Escribe en un directorio temporal cada página de la pizarra y de las notas con
una grilla de coordenadas encima, rotulada en el mismo espacio en el que se
escriben las cajas. Es el paso previo: se miran esas páginas, se leen las
coordenadas de cada figura y recién ahí se llena la tabla de acá abajo.

Hace falta `pdftoppm` (poppler) además de Pillow y numpy.
"""

import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# El material crudo no vive en este repo y su ubicación es de cada máquina: se
# pasa con --apuntes. Este default vale cuando `clases-apuntes` está clonado al
# lado de este repo, que es lo habitual, pero no se da por sentado.
APUNTES_DEFAULT = os.path.join(os.path.dirname(REPO), "clases-apuntes")

# Clase del sitio -> clase del repo de apuntes, para las que no coinciden. La
# clase 3 del sitio se grabó como la 4: `raw/clase3/` es otra cosa y ni siquiera
# tiene `notas/`. Desde ahí el desfasaje se arrastra: la 4 del sitio es la 5 del
# repo, la 5 es la 6 y la 6 es la 7. Lo que falta acá se asume igual a sí mismo.
# La 12 del sitio, la de cachés, rompe el orden: se grabó como la 9, antes de
# Dynamo, y en el sitio se publicó después de Spanner.
FUENTE_POR_CLASE = {3: 4, 4: 5, 5: 6, 6: 7, 7: 8, 8: 10, 9: 11, 10: 12, 11: 14,
                    12: 9, 13: 15, 14: 16}

# Recortes que son fotos aunque salgan de la pizarra, y por lo tanto van en
# jpeg. El peso no alcanza para distinguirlos: la foto de Lamport pesa 234 KB en
# png y el diagrama de capas de la clase 1, que es todo trazo y tiene que
# quedarse en png, pesa 238 KB. El único caso era la foto de Lamport, que ahora
# sale de Wikimedia Commons y no de acá.
FOTOS: set = set()

# La otra mitad del mismo problema: recortes que son puro trazo y se pasan del
# umbral de peso, así que el criterio automático los mandaría a jpeg y se
# ensuciarían. Los tres casos de falla de la cadena son una figura alta —tres
# bloques uno debajo del otro— y por eso pesa: 301 KB en png contra 132 en jpeg.
TRAZOS = {(3, "fallas-de-la-cadena"), (9, "operaciones-de-cada-plano"),
          (10, "ordenes-seriales"), (11, "two-phase-commit"),
          (12, "invalidacion-cross-region"),
          (13, "arquitectura-interna-de-sns")}

ANCHO_MAX = 1400  # el ancho de la columna del theme es bastante menor
DPI = 300         # el doble de las coordenadas de las cajas

# nombre, (fuente, página), caja, ceñir, [rectángulos a borrar]
#
# Los rectángulos a borrar tapan texto que quedó dentro de la caja pero no es
# parte de la figura: títulos de la pizarra que el apunte ya dice con palabras.
FIGURAS_POR_CLASE = {
    1: [
        ("sistema-interfaz-entorno",       ("pizarra", 1),  (309, 245, 1088, 730),   True),
        ("memoria-dispositivos",           ("pizarra", 2),  (417, 452, 1241, 905),   True),
        ("interprete-estructura",          ("pizarra", 3),  (355, 950, 1015, 1320),  True),
        ("enlace-dos-nodos",               ("pizarra", 4),  (800, 40, 1100, 265),    True),
        ("capas-osi-tcpip-materia",        ("pizarra", 4),  (30, 395, 1235, 950),    True),
        ("multiprocesador-vs-distribuido", ("pizarra", 5),  (60, 70, 1040, 580),     True),
        # La pizarra pág. 6 (dos fotos de clústeres) no se recorta: la de abajo
        # tiene copyright. En su lugar van rack-google-1999.jpg y
        # datacenter-bing-maps.jpg, de Wikimedia Commons (CC BY 2.0); no salen de acá.
        # La pizarra pág. 7 (el diagrama de inundación de S. Halpern) no se recorta:
        # tiene copyright. En su lugar va titanic-plano-lateral.png, el plano de
        # 1911 en dominio público, bajado de Wikimedia Commons; no sale de acá.
        # La pizarra pág. 9 (el comunicado de AWS por la caída de S3) tampoco se
        # recorta: es texto ajeno. La página lo cuenta y lo linkea.
        # La pizarra pág. 8 quedó sin dibujo: el monigote está solo en las notas.
        ("transparencia-usuario",          ("notas", 3),    (420, 1550, 870, 1770),  False),
        ("nfs-arquitectura",               ("pizarra", 10), (150, 90, 1210, 690),    True),
        ("cliente-servicio-p2p",           ("pizarra", 11), (55, 20, 1215, 450),     True),
        # En la pizarra (pág. 13) el diagrama quedó apretado contra la figura del
        # libro; el de las notas es el mismo dibujo pero legible.
        ("servidor-de-tiempo",             ("notas", 4),    (620, 1520, 1250, 2010), False),
        ("http-cliente-servidor",          ("pizarra", 14), (240, 30, 730, 355),     True),
        ("load-balancer",                  ("pizarra", 14), (60, 370, 900, 875),     True,
         [(0, 370, 300, 465),                                      # "en la realidad"
          (700, 800, 900, 900)]),                                  # separador de secciones
        ("replicacion-lecturas",           ("pizarra", 14), (55, 935, 1010, 1500),   True),
        ("rpc-middleware-capas",           ("pizarra", 15), (25, 95, 895, 535),      True),
        ("rpc-stubs",                      ("pizarra", 16), (215, 90, 840, 415),     True),
        ("fallas-rpc-no-response",         ("pizarra", 17), (235, 160, 1065, 435),   True,
         [(0, 160, 640, 240)]),                                    # "2. nuevas formas de fallas"
        ("at-least-once",                  ("pizarra", 17), (350, 585, 750, 805),    True),
        ("at-most-once",                   ("pizarra", 17), (225, 1135, 645, 1465),  True),
        ("idempotencia",                   ("pizarra", 18), (110, 10, 930, 470),     True),
    ],

    2: [
        # Es una foto, no un trazo: se corta a medida y no se ciñe, porque el
        # fondo claro del follaje confundiría al ceñido.
        # La pizarra pág. 1 (la foto de Lamport) no se recorta: va el original de
        # Wikimedia Commons, de uso libre, que tiene mejor resolución.
        ("recursos-no-compartidos",     ("pizarra", 1),  (380, 150, 1241, 400),   True),
        ("maquina-de-estados-orden",    ("pizarra", 1),  (330, 555, 1000, 880),   True),
        ("capas-y-middleware",          ("pizarra", 2),  (285, 40, 950, 300),     True),
        # La pizarra pág. 3 (la captura de un tweet de Jeff Dean) no se recorta: es
        # texto ajeno. La página lo cuenta y lo linkea.
        # La pizarra pág. 6 dibuja el flujo pero no llegó a escribir los
        # resultados (a,2) (b,2) (c,1); las notas sí los tienen.
        ("flujo-map-reduce",            ("notas", 3),    (225, 820, 1265, 1450),  False),
        ("nodos-y-jobs-logicos",        ("pizarra", 6),  (200, 570, 1241, 950),   True),
        ("shuffle-mappers-reducers",    ("pizarra", 7),  (285, 45, 740, 500),     True),
        ("particion-de-claves",         ("pizarra", 7),  (35, 440, 1150, 930),    True,
         [(360, 435, 580, 505)]),                                  # "SHUFFLE" de la figura de arriba
        ("mapper-por-dentro",           ("pizarra", 8),  (20, 15, 950, 600),      True),
        ("reducer-por-dentro",          ("pizarra", 8),  (40, 670, 1241, 1250),   True,
         [(700, 730, 1241, 805),                                   # "M x R archivos intermedios"
          (700, 1045, 1241, 1255)]),                               # el ejemplo del sort
        ("figure-1-anotada",            ("pizarra", 10), (140, 120, 1225, 820),   True),
        # El nodo con el coordinador decidiendo no está en la pizarra: la pág. 9
        # dibuja el nodo pero sin el coordinador.
        ("colocacion-worker-chunkserver", ("notas", 5),  (1150, 1848, 1665, 2105), False),
        ("chunk-local-y-shuffle",       ("pizarra", 9),  (60, 5, 750, 650),       True),
        ("tolerancia-a-fallas",         ("pizarra", 9),  (35, 730, 1150, 1090),   True),
    ],

    # Las 21 figuras salen de la pizarra: no hubo que ir a las notas ni una vez.
    # Es la primera clase en la que pasa. La pizarra de esta clase está bien
    # separada en bloques y casi no hay dibujos apretados contra otros; lo que
    # sí abunda son los títulos de sección, y de ahí que haya tantos `borrar`.
    3: [
        ("web-servers-y-base-de-datos",   ("pizarra", 1), (340, 995, 830, 1490),  True),
        ("dataset-shardeado",             ("pizarra", 2), (60, 335, 500, 790),    True,
         [(40, 335, 245, 405)]),                                   # "SHARDING"
        ("mapeo-dato-ubicacion",          ("pizarra", 2), (690, 505, 1200, 775),  True),
        ("replicas-desincronizadas",      ("pizarra", 3), (385, 60, 830, 215),    True),
        ("tipos-de-falla",                ("pizarra", 3), (50, 240, 850, 440),    True),
        ("state-transfer",                ("pizarra", 3), (180, 822, 600, 1145),  True,
         [(170, 805, 330, 826)]),                                  # "STATE TRANSFER"
        # El borde de abajo lo fija el subíndice de S₀, que baja hasta 1362;
        # justo debajo arranca la llave de "¿cómo conseguimos eso?".
        ("maquina-de-estados-replicada",  ("pizarra", 3), (155, 1168, 1241, 1370), True,
         [(145, 1352, 480, 1420)]),                                # la llave de abajo
        ("clientes-sin-orden",            ("pizarra", 4), (200, 0, 490, 400),     True),
        ("el-log",                        ("pizarra", 4), (330, 685, 880, 980),   True),
        ("wal-de-postgres",               ("pizarra", 4), (300, 1080, 1040, 1480), True),
        ("raft-y-su-log",                 ("pizarra", 5), (200, 15, 960, 560),    True,
         [(185, 15, 280, 82)]),                                    # "Eg2 RAFT"
        ("log-como-versionado",           ("pizarra", 5), (70, 600, 1140, 840),   True),
        ("log-externo-kafka",             ("pizarra", 6), (90, 20, 860, 500),     True),
        ("primary-backup",                ("pizarra", 6), (150, 610, 1190, 890),  True),
        ("change-data-capture",           ("pizarra", 7), (140, 15, 1220, 545),   True,
         [(130, 8, 470, 80)]),                                     # "COMBINACIÓN INTERESANTE"
        ("chain-replication",             ("pizarra", 8), (320, 80, 878, 415),    True),
        ("fallas-de-la-cadena",           ("pizarra", 8), (180, 412, 1200, 1355), True),
        ("agregar-un-nodo",               ("pizarra", 9), (210, 0, 700, 375),     True),
        ("split-brain",                   ("pizarra", 9), (250, 505, 930, 910),   True),
        ("servicio-de-configuracion",     ("pizarra", 9), (280, 950, 830, 1295),  True),
        ("raft-como-servicio-de-configuracion", ("pizarra", 9), (280, 1300, 760, 1700), True),
    ],

    # Es la primera clase en la que el material de las dos fuentes no se
    # superpone: la pizarra tiene los dibujos y las notas tienen escritos los
    # protocolos paso por paso, así que hay dos figuras que solo están ahí.
    4: [
        # La pizarra (pág. 2) dibuja el archivo partido en chunks, pero no anota
        # que cada uno se replica en varios chunkservers, que es la mitad de lo
        # que la figura tiene que decir. Las notas sí lo escriben.
        ("archivo-en-chunks",           ("notas", 1),   (30, 1420, 715, 2025),   False),
        ("arquitectura-gfs",            ("pizarra", 3), (148, 145, 1000, 520),   True,
         [(996, 296, 1006, 326)]),                                 # la punta de la llave de "metadata"
        # Los dos pasos del read, en la pizarra, son los rótulos de la figura 1
        # del paper —o sea la figura anterior—, así que recortarlos sería
        # repetirla. En las notas están escritos aparte, paso por paso.
        ("flujo-de-lectura",            ("notas", 2),   (200, 610, 1445, 960),   False),
        ("anti-patron-de-escritura",    ("pizarra", 3), (340, 575, 750, 905),    True),
        ("coordinador-y-replica-group", ("pizarra", 3), (340, 1026, 1215, 1752), True,
         [(335, 1400, 715, 1700)]),                                # las tres funciones del coordinador
        ("flujo-de-escritura",          ("pizarra", 4), (340, 345, 866, 845),    True,
         [(828, 345, 872, 640)]),                                  # "si todas responden OK / si alguna, error"
        # El "} región inconsistente" del final se sale de la hoja y queda
        # cortado en la fuente, así que el recorte termina en el padding.
        ("region-inconsistente",        ("pizarra", 4), (0, 1135, 1080, 1615),   True),
        ("colocacion-worker-chunkserver", ("pizarra", 6), (190, 100, 600, 605),  True),
        ("chunk-por-mapper",            ("pizarra", 6), (660, 100, 1241, 570),   True),
        ("coordinador-por-dentro",      ("pizarra", 7), (50, 220, 305, 500),     True),
        ("promocion-de-primary",        ("pizarra", 7), (350, 955, 830, 1345),   True),
        ("split-brain",                 ("pizarra", 7), (130, 1350, 955, 1710),  True,
         [(840, 1610, 960, 1715)]),                                # "} SPLIT BRAIN"
        ("coordinador-y-backup",        ("pizarra", 8), (280, 300, 690, 560),    True),
    ],

    # Sale de la grabación 6 (ver FUENTE_POR_CLASE). Tres figuras vienen de las
    # notas, cada una con su porqué.
    5: [
        ("gfs-append-sin-atomicidad",   ("pizarra", 1),  (250, 145, 1110, 500),   True),
        ("spf-y-split-brain",           ("pizarra", 1),  (5, 758, 1110, 920),     True),
        ("particion-o-caida",           ("pizarra", 1),  (140, 940, 1210, 1355),  True),
        ("particion-mayoria-minoria",   ("pizarra", 2),  (225, 250, 1030, 765),   True),
        # La pizarra pág. 2 dibuja la elección pero sin rotular el REQUEST VOTE;
        # las notas sí lo tienen.
        ("candidato-request-vote",      ("notas", 2),    (400, 1540, 945, 2010),  False,
         [(0, 1520, 615, 1625)]),                                  # "Eg elegir un líder"
        ("eleccion-con-particion",      ("pizarra", 3),  (225, 15, 960, 485),     True),
        ("dos-quorums-se-tocan",        ("pizarra", 3),  (290, 610, 870, 830),    True),
        # La pizarra pág. 3 no tiene la leyenda "C2 siempre lee un valor actual
        # al menos una vez" que describe el pie; las notas sí.
        ("quorum-lectura-escritura",    ("notas", 3),    (470, 1355, 1215, 2045), False,
         [(0, 1870, 560, 2160)]),                                  # "Quorums W = R = 3"
        ("quorum-w4-r2",                ("pizarra", 4),  (380, 215, 1100, 580),   True),
        ("cuatro-nodos-n4-m3",          ("pizarra", 4),  (10, 955, 200, 1120),    True),
        ("estructura-basica-raft",      ("pizarra", 6),  (80, 25, 1110, 575),     True,
         [(20, 28, 430, 100)]),                                    # "Estructura básica Raft"
        # La pizarra no tiene el nodo con los estados C y L punteados.
        ("estados-follower-candidato-lider", ("notas", 6), (740, 1355, 1115, 1790), False),
        ("lider-y-followers-rv",        ("pizarra", 7),  (385, 70, 790, 480),     True,
         [(0, 20, 400, 85)]),                                      # "Elección de líder"
        ("voto-dividido",               ("pizarra", 7),  (245, 635, 975, 955),    True,
         [(0, 586, 300, 650)]),                                    # "Voto dividido"
        ("election-timeout-jitter",     ("pizarra", 7),  (40, 975, 730, 1445),    True),
        ("logs-iguales",                ("pizarra", 8),  (10, 485, 510, 835),     True),
        ("replicacion-con-falla",       ("pizarra", 8),  (750, 418, 1160, 925),   True),
        ("logs-divergentes",            ("pizarra", 9),  (5, 90, 390, 400),      True),
        ("dos-lideres-y-falla",         ("pizarra", 9),  (700, 10, 1205, 600),    True,
         [(690, 540, 740, 600)]),                                  # la flecha que viene de la tabla
    ],

    # Sale de la grabación 7 (ver FUENTE_POR_CLASE). Son 14 de las 18 figuras
    # de la clase; las otras cuatro no están dibujadas en ninguna fuente y sus
    # placeholders quedan como están:
    #   - la mitad mayor eligiendo líder con los términos 7, 8 vacante y 9: el
    #     profesor la contó de palabra; la fig. 2 de las notas pág. 1 que cita
    #     el apunte es la partición con "no reciben 2 votos", otra cosa.
    #   - las tres sobre la figura 7 del paper, que no está en la pizarra y en
    #     las notas es solo el rótulo "FIGURA 7".
    6: [
        ("cluster-put-y-ack",           ("pizarra", 1),  (215, 395, 730, 775),    True),
        ("cluster-particionado",        ("pizarra", 1),  (160, 880, 745, 1385),   True),
        # La pizarra no tiene el cluster con el líder caído.
        ("lider-caido",                 ("notas", 1),    (610, 1010, 1000, 1465), False),
        ("candidato-si-y-no",           ("pizarra", 2),  (330, 70, 730, 535),     True),
        ("log-rollback-appendentries",  ("pizarra", 2),  (10, 795, 1110, 1300),   True),
        # El recuadro del caso favorable solo está en las notas.
        ("caso-favorable",              ("notas", 2),    (1165, 125, 1645, 512),  False,
         [(1100, 505, 1240, 560)]),                                # "parte de AppendEntries"
        ("rebobinado",                  ("pizarra", 3),  (5, 20, 1025, 405),      True),
        ("logs-567-y-58",               ("pizarra", 3),  (60, 750, 410, 970),     True),
        # La traza cronológica solo está en las notas.
        ("traza-cronologica",           ("notas", 3),    (1120, 400, 1660, 745),  False),
        ("lider-persiste-y-responde",   ("pizarra", 4),  (685, 130, 1035, 325),   True),
        ("log-compaction",              ("pizarra", 5),  (40, 25, 1090, 575),     True,
         [(0, 20, 330, 80)]),                                      # "Log compaction"
        # En la pizarra (pág. 5) el restore quedó a medio dibujar: sin la caja
        # del servidor ni las flechas ① y ② que describe el pie.
        ("restore",                     ("notas", 5),    (480, 235, 890, 695),    False),
        ("log-eliminado",               ("pizarra", 6),  (0, 160, 550, 420),      True),
        ("install-snapshot",            ("pizarra", 6),  (360, 450, 1025, 855),   True),
    ],

    # Sale de la grabación 8 (ver FUENTE_POR_CLASE) y es la única clase sin
    # `pizarra.pdf`: el cronograma no tiene el link. Así que por una vez no hay
    # nada que elegir —las 20 figuras salen de los scans— y no hace falta
    # justificar ninguna, al revés que en las clases anteriores.
    #
    # Las otras siete figuras de la clase no salen de acá. Seis las dibujó en
    # vivo y solo existen en el video (ver el comentario del final); la séptima
    # es la figura 1 del paper de ZooKeeper, que también está abajo.
    7: [
        ("leer-de-un-follower",          ("notas", 1), (310, 532, 1560, 1362),  False),
        ("una-historia-de-ejecucion",    ("notas", 1), (20, 1470, 640, 1755),   False,
         [(10, 1395, 190, 1512), (10, 1395, 300, 1479)]),         # "UNA HISTORIA" y su subrayado
        ("consistencia-eventual",        ("notas", 1), (650, 1640, 1485, 1775), False),
        ("operaciones-no-concurrentes",  ("notas", 2), (292, 377, 765, 558),    False),
        # La definición formal queda adentro de la caja, entre el dibujo y las
        # dos flechas del costado que el pie sí nombra; el apunte la dice con
        # palabras justo antes.
        ("operaciones-concurrentes",     ("notas", 2), (348, 645, 1675, 1080),  False,
         [(940, 635, 1699, 800)]),                                 # la definición formal
        ("contraejemplo",                ("notas", 2), (825, 1120, 1665, 1510), False),
        ("ejemplo-1",                    ("notas", 2), (20, 1700, 760, 1960),   False,
         [(15, 1675, 235, 1765)]),                                 # "EJEMPLOS" y su subrayado
        ("ejemplo-2",                    ("notas", 3), (18, 25, 1250, 268),     False),
        ("ejemplo-3",                    ("notas", 3), (20, 338, 1150, 590),    False),
        ("ejemplo-4",                    ("notas", 3), (15, 630, 1090, 1010),   False),
        # El título de la hoja se mete en la caja porque arranca a la misma
        # altura que el cuadrado, un poco más a la izquierda.
        ("servicio-como-caja-negra",     ("notas", 4), (395, 165, 935, 392),    False,
         [(390, 120, 670, 182)]),                                  # "SERVICIO DE COORDINACIÓN"
        ("arquitectura-de-zookeeper",    ("notas", 4), (405, 1528, 1210, 1760), False),
        ("garantias-de-zookeeper",       ("notas", 5), (310, 612, 1490, 1000),  False),
        ("escritura-y-su-zxid",          ("notas", 5), (305, 1105, 945, 1440),  False),
        ("lectura-con-zxid",             ("notas", 5), (330, 1445, 1600, 2020), False),
        ("servicio-de-configuracion",    ("notas", 6), (140, 338, 1600, 772),   False),
        ("uso-de-watches",               ("notas", 6), (20, 845, 1670, 1360),   False),
        ("contador-distribuido",         ("notas", 6), (30, 1500, 1580, 2045),  False,
         [(15, 1480, 1010, 1546)]),                                # "OPTIMISTIC LOCKING"
        ("cuando-se-chequea-la-version",  ("notas", 7), (320, 118, 940, 475),   False),
        ("cola-de-locks",                ("notas", 7), (1070, 708, 1640, 955),  False),
    ],

    # Sale de la grabación 10 (ver FUENTE_POR_CLASE): la 9 es la de Memcache, que
    # no está en el sitio. Son 20 de las 22 figuras; las otras dos son la figura
    # 1 del paper de Lamport, que está abajo.
    8: [
        ("primary-backup",               ("pizarra", 1), (300, 150, 940, 430),   True),
        ("triangulo-cap",                ("pizarra", 1), (740, 515, 1200, 795),  True),
        ("split-brain",                  ("pizarra", 1), (475, 1152, 760, 1250), True),
        ("claves-en-shards",             ("pizarra", 2), (825, 535, 1200, 655),  True),
        ("rehashing",                    ("pizarra", 3), (360, 125, 1005, 300),  True),
        ("anillo",                       ("pizarra", 3), (305, 325, 745, 730),   True),
        ("agregar-un-nodo",              ("pizarra", 3), (355, 780, 740, 1120),  True),
        ("preference-list",              ("pizarra", 3), (420, 1190, 975, 1620), True),
        ("relojes-desincronizados",      ("pizarra", 5), (245, 126, 815, 400),   True,
         [(225, 115, 292, 142)]),                                  # la cola de "relojes" del título
        ("round-trip-get-time",          ("pizarra", 5), (455, 420, 780, 775),   True),
        ("secuenciador-centralizado",    ("pizarra", 5), (330, 1135, 800, 1500), True),
        # La pizarra (pág. 6) tiene la bifurcación pero no la llave con "da
        # información limitada" que nombra el pie.
        ("bifurcacion-clock-condition",  ("notas", 6),   (850, 1410, 1440, 1800), False),
        # En la pizarra (pág. 6) la tira quedó sin las dos flechas de "orden
        # parcial" que señalan a y b, que el pie sí describe.
        ("orden-total",                  ("notas", 7),   (415, 600, 1005, 840),   False),
        # El chat room solo está en las notas: la pág. 7 de la pizarra es una
        # foto pegada de esta misma hoja.
        ("chat-room",                    ("notas", 7),   (205, 1195, 1555, 1990), False,
         [(940, 1832, 1555, 2060)]),                               # el orden reacomodado de abajo
        ("reglas-vector-clocks",         ("pizarra", 8), (240, 145, 1005, 400),  True),
        ("vector-clocks-ejemplo",        ("pizarra", 8), (350, 560, 1025, 830),  True),
        ("primera-escritura",            ("pizarra", 9), (315, 15, 840, 295),    True),
        ("update",                       ("pizarra", 9), (190, 390, 930, 935),   True,
         [(670, 830, 1090, 895)]),                                 # "reconciliación sintáctica"
        ("escrituras-concurrentes",      ("pizarra", 9), (215, 1040, 1105, 1390), True,
         [(30, 1060, 390, 1125)]),                                 # "Caso concurrente"
        # El split brain reconciliado solo está en las notas.
        ("split-brain-reconciliado",     ("notas", 10),  (410, 1740, 930, 1960),  False),
    ],

    # Sale de la grabación 11 (ver FUENTE_POR_CLASE). Son 23 de las 25 figuras;
    # las otras dos son las figuras 1 y 2 del paper de DynamoDB, que están abajo.
    9: [
        ("tecnicas-de-dynamo",          ("pizarra", 1), (95, 45, 570, 575),     True),
        # El anillo de la pizarra (pág. 1) no tiene rotulados los nodos, y el pie
        # nombra S1, S2, S3 y S4.
        ("anillo-preference-list",      ("notas", 1),   (140, 1190, 470, 1490), False),
        ("escritura-con-quorum",        ("notas", 1),   (550, 1255, 1220, 1445), False,
         [(550, 1255, 580, 1275)]),                                # resto del rótulo de arriba
        ("lectura-version-vieja",       ("pizarra", 2), (260, 20, 940, 262),    True),
        ("hinted-handoff",              ("pizarra", 2), (230, 266, 930, 545),   True),
        ("sincronizacion-directa",      ("pizarra", 2), (90, 875, 495, 1150),   True),
        ("arbol-de-hashes",             ("notas", 2),   (180, 1650, 1000, 2100), False),
        ("descenso-por-los-arboles",    ("pizarra", 2), (40, 1295, 1010, 1754), True),
        ("group-membership",            ("pizarra", 3), (60, 110, 570, 450),    True,
         [(400, 140, 640, 210)]),                                  # "ALTERNATIVA #1"
        ("servicio-de-configuracion",   ("pizarra", 3), (680, 170, 1215, 535),  True),
        # En la pizarra (pág. 3) gossip es una estrella de flechas de una punta
        # que salen de un nodo; el pie describe la versión de las notas, pares
        # unidos por flechas de doble punta.
        ("gossip-entre-pares",          ("notas", 3),   (520, 1225, 790, 1475), False),
        ("tabla-host-ip",               ("pizarra", 3), (835, 635, 1060, 875),  True),
        # En la pizarra (pág. 4) el tercer estilo quedó sin rótulo; en las notas
        # están los tres nombrados, push, pull y push-pull.
        ("push-pull",                   ("notas", 4),   (60, 100, 1500, 375),   False),
        ("cliente-contra-la-api",       ("notas", 5),   (270, 662, 1530, 1030), False,
         [(270, 655, 900, 684)]),                                  # la cola de "1. FULLY MANAGED"
        ("circuito-del-cobro",          ("pizarra", 6), (100, 490, 550, 860),   True),
        ("genealogia-de-dynamodb",      ("pizarra", 6), (340, 880, 1125, 1000), True),
        ("hash-de-la-partition-key",    ("pizarra", 6), (40, 1262, 1175, 1754), True),
        # La pizarra (pág. 7) tiene el recorrido del put pero no el dibujo de la
        # arquitectura con el partition metadata y "no usa un anillo".
        ("arquitectura-de-dynamodb",    ("notas", 7),   (400, 130, 1150, 660),  False,
         [(390, 180, 432, 330)]),                                  # el recuadro "VER FIGURA 4"
        ("partition-metadata",          ("pizarra", 7), (110, 125, 505, 480),   True),
        ("recorrido-de-un-put",         ("pizarra", 7), (120, 476, 1010, 1015), True),
        ("operaciones-de-cada-plano",   ("pizarra", 8), (180, 118, 950, 660),   True),
        ("disponibilidad-no-uniforme",  ("pizarra", 8), (280, 805, 935, 1033),  True,
         [(640, 1033, 940, 1100)]),                                # "DATA PLANE" y la frontera, de la de abajo
        ("create-table",                ("pizarra", 8), (25, 1045, 1095, 1515), True),
    ],
    # Sale de la grabación 12 (ver FUENTE_POR_CLASE). Son 19 de las 20 figuras;
    # la otra es la figura 1 del paper de transacciones de DynamoDB, abajo.
    10: [
        ("sistema-de-reserva",          ("pizarra", 1), (330, 320, 990, 680),   True),
        ("implementacion-naive",        ("pizarra", 1), (110, 672, 710, 1040),  True,
         [(400, 672, 600, 686)]),                                  # el pie de la caja ASIENTOS de arriba
        ("ordenes-seriales",            ("pizarra", 2), (10, 575, 1040, 1480),  True),
        ("fases-del-2pl-riguroso",      ("pizarra", 4), (290, 505, 1200, 600),  True),
        ("donde-viven-los-locks",       ("pizarra", 4), (155, 730, 1010, 1070), True),
        ("two-phase-commit",            ("pizarra", 5), (60, 75, 1235, 720),    True,
         [(20, 70, 300, 96)]),                                     # el subrayado del título
        # Los dos regímenes del participante solo están en las notas: en la
        # pizarra (pág. 5) quedaron como dos frases sueltas, sin dibujo.
        ("regimenes-del-participante",  ("notas", 4),   (30, 962, 1640, 1465),  False,
         [(30, 962, 200, 976)]),                                   # el subrayado de "TODOS"
        ("coordinador-persiste-estado", ("pizarra", 5), (100, 1005, 500, 1390), True),
        ("arquitectura-de-dynamodb",    ("pizarra", 6), (140, 0, 1145, 480),    True,
         [(0, 0, 180, 90)]),                                       # "DYNAMO DB"
        ("two-phase-commit-dynamodb",   ("pizarra", 6), (340, 795, 1195, 1250), True),
        ("ledger-y-recovery-manager",   ("pizarra", 7), (290, 60, 1205, 570),   True,
         [(0, 0, 450, 110)]),                                      # "TRANSACTION COORDINATOR"
        ("orden-serial-por-timestamps", ("pizarra", 7), (180, 930, 785, 1200),  True),
        ("validacion-del-timestamp",    ("pizarra", 7), (25, 1250, 615, 1650),  True,
         [(25, 1250, 180, 1315)]),                                 # "EJEMPLO"
        ("thomas-write-rule",           ("pizarra", 8), (235, 120, 1110, 480),  True),
        ("max-delete-timestamp",        ("pizarra", 8), (50, 765, 1150, 1345),  True),
        ("snapshot-entre-transacciones", ("pizarra", 9), (270, 195, 790, 430),  True),
        # En la pizarra (pág. 9) la mitad de TX₂ dice y = 1, que contradice el
        # GET(y) = 2; en las notas están los valores que describe el pie.
        ("lectura-que-no-es-snapshot",  ("notas", 8),   (100, 805, 680, 1105),  False),
        ("dos-timestamps-del-item",     ("pizarra", 9), (85, 1195, 960, 1490),  True),
        # La pizarra (pág. 10) no tiene el rótulo "si no cambiaron, es un
        # snapshot", que el pie nombra; las notas sí.
        ("two-phase-read",              ("notas", 9),   (430, 390, 1660, 835),  False),
    ],
    # Sale de la grabación 14 (ver FUENTE_POR_CLASE).
    11: [
        ("transaccion-de-ejemplo",      ("pizarra", 1), (500, 215, 800, 500),   True),
        ("tabla-por-rangos-de-pk",      ("pizarra", 1), (30, 622, 645, 930),    True,
         [(644, 600, 660, 664), (632, 692, 660, 960)]),            # el borde de DS1, que la flecha toca
        ("grupo-de-replicacion",        ("pizarra", 1), (640, 465, 1205, 950),  True,
         [(630, 660, 645, 690)]),                                  # la punta de la flecha de "RANGOS DE PK"
        ("two-phase-commit",            ("pizarra", 2), (10, 10, 1215, 830),    True,
         [(0, 0, 370, 108), (0, 108, 345, 132)]),                  # "READ/WRITE TX" y su subrayado
        # La pizarra (pág. 2) tiene solo la lectura que cae bien entre dos
        # celdas; el caso en rojo de la que mezcla transacciones está en las notas.
        ("cinta-del-log",               ("notas", 2),   (1055, 1900, 1699, 2115), False),
        ("transaccion-read-only",       ("pizarra", 2), (810, 1455, 1030, 1690), True),
        ("external-consistency",        ("pizarra", 3), (210, 290, 760, 480),   True),
        ("serializable-no-linealizable", ("pizarra", 3), (310, 745, 1100, 1180), True),
        ("timestamp-ordering",          ("pizarra", 4), (320, 100, 1180, 685),  True,
         [(0, 0, 545, 215)]),                                      # "CÓMO LO LOGRAMOS?" y "REPASO TIMESTAMP ORDERING"
        ("tabla-del-mvcc",              ("pizarra", 4), (20, 848, 1000, 1195),  True),
        ("replica-desactualizada",      ("pizarra", 4), (215, 1342, 1241, 1640), True),
        ("lector-atrasado",             ("pizarra", 5), (186, 1089, 910, 1524), True,
         [(0, 1040, 225, 1112)]),                                  # la cola de "EJEMPLO"
        ("tt-after",                    ("pizarra", 6), (255, 775, 765, 955),   True),
        ("arquitectura-de-truetime",    ("pizarra", 6), (160, 1100, 1125, 1490), True),
        ("caso-con-tiempo-absoluto",    ("pizarra", 7), (241, 176, 1100, 545),  True),
        ("lectura-en-el-latest",        ("pizarra", 7), (165, 730, 1241, 1225), True),
        ("escritura-en-el-latest",      ("pizarra", 8), (240, 82, 990, 455),    True),
        ("commit-wait",                 ("pizarra", 8), (220, 1192, 1241, 1754), True),
    ],
    12: [
        ("servidor-una-maquina",        ("pizarra", 1), (150, 30, 770, 345),   True,
         [(0, 0, 200, 115)]),                                      # la cola de "CACHES"
        ("escalado-web",                ("pizarra", 1), (120, 380, 730, 815),  True),
        ("sistema-caja-negra",          ("pizarra", 1), (230, 972, 960, 1450), True),
        ("sistema-que-se-llena",        ("pizarra", 2), (580, 40, 870, 320),   True),
        ("cafe-ley-de-little",          ("pizarra", 2), (20, 905, 1215, 1170), True),
        ("variantes-del-consultorio",   ("pizarra", 3), (0, 430, 1060, 935),   True,
         [(100, 920, 300, 940)]),                                  # la punta del λ de la figura de abajo
        ("subsistemas-en-serie",        ("pizarra", 3), (140, 930, 840, 1380), True,
         [(700, 900, 860, 950)]),                                  # el "6 P" de la figura de arriba
        ("web-como-tres-sistemas",      ("pizarra", 4), (0, 15, 450, 425),     True),
        ("pool-de-conexiones",          ("pizarra", 4), (590, 20, 1010, 355),  True,
         [(780, 0, 1241, 300)]),                                   # λ = L/W en verde, que va aparte
        # La pizarra (pág. 4) tiene el diagrama sin los cuatro pasos del
        # algoritmo, que el pie nombra; en las notas están al lado.
        # Arranca en el APP: el rótulo "LOOK ASIDE CACHE" tiene encima un "LOOK"
        # tachado, y taparlo deja un parche blanco sobre el gris del papel.
        ("look-aside-cache",            ("notas", 4),   (480, 965, 1660, 1295), False),
        ("look-aside-y-look-through",   ("pizarra", 5), (90, 100, 760, 445),   True),
        # La pizarra no tiene la arquitectura: el profesor mostró la figura 2
        # del paper. Las dos regiones dibujadas están solo en las notas. El
        # título "CACHES EN FACEBOOK" se queda: comparte altura con PRIMARY y
        # SECONDARY, y taparlo deja un parche blanco sobre el gris del papel.
        ("arquitectura-de-facebook",    ("notas", 5),   (10, 670, 1444, 1350), False),
        ("algoritmos-read-write",       ("pizarra", 9), (35, 40, 850, 695),    True),
        ("race-condition-set",          ("pizarra", 9), (160, 830, 850, 1220), True),
        ("sharding-de-memcache",        ("pizarra", 5), (240, 595, 1140, 870), True),
        # Los clusters no se dibujaron en la pizarra.
        ("clusters-en-una-region",      ("notas", 7),   (470, 1565, 955, 1970), False),
        ("invalidacion-cross-region",   ("pizarra", 5), (150, 1040, 1000, 1545), True,
         [(945, 1340, 1241, 1480)]),                               # "CDC" y "DEBEZIUM", que el apunte dice aparte
        ("replica-atrasada",            ("pizarra", 6), (228, 0, 790, 385),    True,
         [(228, 0, 250, 100)]),                                    # la punta del subrayado de "OTRO RACE"
        ("algoritmo-con-marcador",      ("pizarra", 6), (30, 430, 1100, 740),  True),
        ("thundering-herd",             ("pizarra", 7), (30, 110, 700, 540),   True,
         [(590, 400, 700, 540)]),                                  # el "C1: GET" de la figura siguiente
        ("mecanismo-de-leases",         ("pizarra", 7), (20, 415, 1200, 965),  True,
         [(0, 400, 560, 545)]),                                    # el último FE y su llave, de la figura anterior
        ("lease-como-optimistic-locking", ("pizarra", 8), (70, 105, 1090, 810), True),
    ],
    # Sale de la grabación 15 (ver FUENTE_POR_CLASE).
    13: [
        ("comunicacion-directa",        ("pizarra", 1),  (315, 160, 745, 335),   True,
         [(0, 140, 326, 190)]),                                    # "COMUNICACIÓN DIRECTA"
        # La pizarra (pág. 1) no tiene el rótulo CAMBIOS ni las flechas MSG
        # hacia BANCO2 y BANCO3, que el pie nombra; las notas sí.
        ("comunicacion-indirecta",      ("notas", 1),    (430, 780, 1235, 1240), False,
         [(430, 770, 570, 832),                                    # "COMUNICACIÓN INDIRECTA"
          (100, 1058, 930, 1152),                                  # la línea del SUBSCRIBE
          (100, 1152, 990, 1240)]),                                # la línea del PUSH
        ("tres-desacoples",             ("pizarra", 3),  (130, 100, 1135, 590),  True),
        ("modelos-de-integracion",      ("pizarra", 3),  (0, 735, 375, 1310),    True,
         [(300, 740, 375, 1010)]),                                 # la lista de los tres modelos
        ("producer-consumer",           ("pizarra", 4),  (97, 105, 1234, 662),   True,
         [(760, 110, 1241, 458),                                   # las propiedades de la cola
          (0, 600, 420, 680)]),                                    # "MENSAJERÍA DIRECTA"
        # La pizarra (pág. 4) dibuja el P con los tres C pero no la llave
        # BIBLIOTECA, que es lo que el pie nombra; las notas la tienen.
        ("mensajeria-directa",          ("notas", 3),    (125, 205, 655, 520),   False,
         [(0, 150, 400, 222)]),                                    # el subrayado del título
        ("message-broker",              ("pizarra", 6),  (125, 122, 570, 440),   True),
        ("visibility-timeout",          ("pizarra", 7),  (215, 622, 1120, 1100), True,
         [(755, 795, 1160, 885)]),                                 # "SQS VISIBILITY TIMEOUT"
        ("pipeline-de-transcodificacion", ("pizarra", 9), (160, 80, 1180, 652),  True,
         [(0, 0, 300, 112)]),                                      # el subrayado de "EJEMPLO"
        ("fan-out-de-sns",              ("pizarra", 10), (295, 226, 1030, 670),  True),
        ("arquitectura-interna-de-sns", ("pizarra", 11), (15, 137, 1150, 778),   True),
        # Las dos opciones para los suscriptores lentos solo están en las notas:
        # la pizarra (pág. 11) tiene la cola de lentos dentro de la arquitectura.
        ("volver-a-encolar",            ("notas", 5),    (430, 958, 640, 1055),  False),
        ("cola-de-retry",               ("notas", 5),    (340, 1148, 790, 1290), False),
        ("fan-out-mas-buffer",          ("pizarra", 11), (90, 860, 885, 1225),   True,
         [(0, 860, 530, 925)]),                                    # "PATRÓN FAN-OUT + BUFFER"
        ("broker-sobre-postgres",       ("pizarra", 12), (170, 115, 300, 480),   True),
        # Dibujada sobre la tarjeta de código, así que se lleva su fondo gris; el
        # borde derecho corta antes del "encolar" de la tarjeta.
        ("tabla-de-la-cola",            ("pizarra", 14), (620, 160, 1044, 360),  True),
        ("flujo-cola-como-tabla",       ("pizarra", 14), (325, 700, 1190, 1045), True),
        ("sharding-aleatorio",          ("pizarra", 15), (90, 140, 400, 455),    True),
        ("sharding-con-replicacion",    ("pizarra", 15), (130, 660, 630, 1000),  True),
        ("solo-el-primary-responde",    ("pizarra", 15), (35, 1110, 510, 1460),  True),
        # La pizarra (pág. 16) anota REPLAY y FANOUT al costado del log; las
        # anotaciones que nombra el pie están en las notas.
        ("log-y-consumidores",          ("notas", 7),    (95, 570, 1645, 870),   False),
        # La pizarra (pág. 16) tiene solo la mitad del log; la comparación con
        # SNS + SQS está en las notas.
        ("fan-out-con-colas-y-con-log", ("notas", 7),    (180, 975, 1650, 1510), False),
        ("figura-11-3-kleppmann",       ("pizarra", 17), (140, 330, 1090, 1205), True,
         [(150, 767, 1000, 830)]),                                 # el epígrafe del libro
        ("consumer-group-y-coordinador", ("pizarra", 18), (65, 345, 1000, 805),  True,
         [(0, 0, 760, 419)]),                                      # el log con dos C de arriba
        ("replicacion-de-particiones",  ("pizarra", 20), (195, 165, 1085, 480),  True),
    ],
    # Sale de la grabación 16 (ver FUENTE_POR_CLASE). Son 18 de las 21 figuras;
    # las otras tres son del paper y están anotadas abajo.
    14: [
        ("linea-de-tiempo-zeitgeist",   ("pizarra", 1),  (150, 185, 840, 480),   True),
        ("micro-batching",              ("pizarra", 2),  (165, 245, 640, 535),   True),
        ("sistema-de-streaming",        ("pizarra", 2),  (125, 695, 670, 950),   True),
        ("enriquecer-un-stream",        ("pizarra", 3),  (70, 470, 720, 775),    True),
        ("event-time-y-processing-time", ("pizarra", 3), (310, 1015, 1165, 1310), True,
         [(300, 1010, 450, 1045)]),                                # el subrayado de "GROUP BY WINDOW"
        ("join-stream-stream",          ("pizarra", 4),  (5, 95, 900, 420),     True,
         [(0, 40, 480, 104)]),                                     # "Eg JOIN STREAM-STREAM"
        ("punto-de-corte",              ("pizarra", 4),  (310, 563, 1110, 895),  True),
        ("watermark-log-particionado",  ("pizarra", 4),  (40, 1340, 1180, 1690), True),
        ("event-time-contra-processing-time", ("pizarra", 5), (220, 405, 790, 862), True,
         [(560, 800, 694, 870)]),                                  # la punta del watermark del gráfico de abajo
        ("cerrar-ventana-con-watermark", ("pizarra", 5), (285, 815, 780, 1240),  True,
         [(697, 780, 800, 860)]),                                  # "EVENT TIME", que es del gráfico de arriba
        ("shuffle-por-rangos",          ("pizarra", 10), (330, 250, 745, 675),   True),
        ("master-y-nodos",              ("pizarra", 10), (60, 750, 310, 1045),   True),
        ("reasignacion-con-epoch",      ("pizarra", 10), (5, 1225, 670, 1754),   True),
        ("semanticas-de-entrega",       ("pizarra", 11), (55, 85, 1080, 310),    True,
         [(0, 0, 480, 120)]),                                      # el subrayado de "SEMÁNTICA EXACTLY-ONCE"
        ("protocolo-exactly-once",      ("pizarra", 11), (10, 345, 1000, 1050),  True),
        ("pipeline-de-watermarks",      ("pizarra", 11), (125, 1270, 1160, 1525), True,
         [(0, 1250, 230, 1284)]),                                  # la cola del subrayado de "WATERMARKS"
        ("autoridad-de-watermarks",     ("pizarra", 12), (40, 0, 1000, 430),     True),
        ("genealogia-de-millwheel",     ("pizarra", 12), (85, 590, 1065, 830),   True),
    ],
}

# No todas las figuras salen de la pizarra o de las notas. Las que siguen están
# versionadas en `assets/` y este script no las toca; van acá para que no queden
# como archivos sueltos sin explicación al leer la tabla.
#
# `jeff-dean.jpg` de la clase 2 es una foto CC BY-SA 4.0 de Wikimedia Commons
# (https://commons.wikimedia.org/wiki/File:Jeff_Dean_in_2025_x.jpg), sin
# recortar. Reemplazó a la de Dean y Ghemawat que publicó ACM.
#
# `arbol-de-znodes.png` de la clase 7 es la figura 1 del paper de ZooKeeper
# (https://www.usenix.org/legacy/event/atc10/tech/full_papers/Hunt.pdf), a la
# que el profesor apunta en las notas con un recuadro que dice "FIGURA 1 /
# SECCIÓN 2.2" en vez de volver a dibujarla. Sale de la página 3 del PDF
# renderizada a 300 dpi, recortando el árbol sin el epígrafe del paper: la caja
# es x 407-1126, y 630-1043 más 16 px de margen. Es puro trazo, así que png.
#
# `happens-before-figura-1.png` de la clase 8 es la figura 1 del paper de
# Lamport, *Time, Clocks, and the Ordering of Events in a Distributed System*
# (https://lamport.azurewebsites.net/pubs/time-clocks.pdf): el profesor la
# mostró del paper y en las notas solo dice "VER FIGURA 1 LAMPORT". Sale de la
# página 2 del PDF renderizada a 300 dpi, sin el rótulo "Fig. 1." ni el texto
# de abajo: la caja es x 224-1240, y 212-1044, ceñida con 16 px de margen. Es
# puro trazo, así que png.
#
# `relojes-logicos-figura-1.png`, la misma figura 1 con los valores del reloj
# anotados sobre cada evento, no está en ninguna de las dos fuentes —en las
# notas es solo el rótulo "NUEVAMENTE FIGURA 1"— porque el profesor la anotó
# en vivo sobre el paper pegado en Xournal, en una página que el `pizarra.pdf`
# exportado no trae. Sale del video (https://www.youtube.com/watch?v=pyxXqi3wC7s),
# del frame de 58:45 a 1080p: la caja es x 225-760, y 330-748, ceñida con 12 px
# de margen. Es el último frame antes de que dibuje la flecha de r2 a q7, que
# ya es de la explicación siguiente.
#
# Las otras seis figuras de la clase 7 el profesor las dibujó en vivo, y como
# esa clase es la única sin `pizarra.pdf`, solo existen en el video
# (https://www.youtube.com/watch?v=Taiz1RYsX3Y).
#
# `cluster-particionado.png` sale del frame de 33:30 a 1080p, el último antes
# de que la página baje para la figura siguiente: la caja es x 330-810,
# y 265-610, con el título "RAFT Y LINEALIZABILIDAD" tapado (x 180-615,
# y 265-340), ceñida con 12 px de margen.
#
# Las otras, también de frames a 1080p, ceñidas con 12 px de margen:
#   - `lectura-escrita-al-log.png`, frame de 35:10, caja x 440-930, y 430-800.
#   - `anillo-consistent-hashing.png`, frame de 50:45, el último antes de que
#     la página baje; caja x 1095-1320, y 470-720, con el cursor de Xournal
#     tapado (x 1100-1148, y 575-622).
#   - `google-file-system.png`, frame de 53:00, caja x 280-620, y 480-740. Es
#     el estado final, con el master ya reemplazado por el grupo con consenso;
#     el master solo (51:15) lo dibujó en el mismo lugar y no quedó al lado.
#   - `zookeeper-como-servicio.png`, frame de 45:55, caja x 360-1370,
#     y 300-715, con restos del título tapados (x 360-420, y 300-330 y
#     x 360-990, y 300-314). El pie pedía las dos opciones enfrentadas, pero
#     solo dibujó la del servicio —a las 43:00 la página está vacía salvo el
#     título—, así que el pie se ajustó a lo que muestra.
#   - `algoritmo-del-lock.png`, frame de 1:40:35, caja x 330-1150, y 250-582.
#     El ciclo no lo dibujó: mostró el pseudocódigo del paper anotado, y el pie
#     se ajustó a eso. Queda afuera el "L-4" del margen, que solo no se entiende.
#
# `dynamodb-linea-de-tiempo.png` y `dynamodb-storage-node.png` de la clase 9
# son las figuras 1 y 2 del paper de DynamoDB, *Amazon DynamoDB: A Scalable,
# Predictably Performant, and Fully Managed NoSQL Database Service*
# (https://www.usenix.org/system/files/atc22-elhemali.pdf): en las notas solo
# están los recuadros "VER FIGURA 1 PAPER" y "VER FIGURA 2". Salen de las
# páginas 3 y 5 del PDF renderizadas a 300 dpi, sin el epígrafe, ceñidas con
# 16 px de margen: la línea de tiempo es x 247-2293, y 315-641, reducida a
# 1400 de ancho; el storage node es x 253-1198, y 301-682, con el bucket de
# S3 incluido porque es parte de la figura. Las dos en png.
#
# `dynamodb-transaction-coordinator.png` de la clase 10 es la figura 1 del
# paper de transacciones de DynamoDB, *Distributed Transactions at Scale in
# Amazon DynamoDB* (https://www.usenix.org/system/files/atc23-idziorek.pdf):
# en las notas solo está el recuadro "VER FIGURA 1". Sale de la página 5 del
# PDF renderizada a 300 dpi, sin el epígrafe, ceñida con 16 px de margen: la
# caja es x 593-1958, y 301-944, reducida a 1400 de ancho. En png.
#
# `grafo-de-computos-zeitgeist.png` y `arquitectura-de-millwheel.png` de la
# clase 14 son las figuras 1 y 8 del paper de MillWheel, *MillWheel:
# Fault-Tolerant Stream Processing at Internet Scale*
# (https://static.googleusercontent.com/media/research.google.com/en//pubs/archive/41378.pdf):
# en las notas solo están los recuadros azules que remiten al paper, y la
# pizarra no las tiene. Salen de las páginas 2 y 5 del PDF renderizadas a
# 300 dpi, sin el epígrafe, ceñidas con 16 px de margen: el grafo es
# x 400-2140, y 2200-2850, reducido a 1400 de ancho; la arquitectura es
# x 1370-2245, y 240-870. Las dos en png. La 15, el lag del low watermark, no
# se recorta: salió del apunte, que cuenta los promedios en el texto.


def renderizar_pizarra(tmp, apuntes, obligatoria=True):
    """Rinde la pizarra, si la hay.

    La clase 8 del repo de apuntes —la 7 del sitio— no tiene `pizarra.pdf`: es
    la única de la serie sin export de la pizarra virtual, y todas sus figuras
    salen de los scans. Por eso faltar no siempre es un error; lo es solo
    cuando la tabla de la clase pide alguna página de la pizarra.
    """
    pdf = os.path.join(apuntes, "pizarra.pdf")
    if not os.path.exists(pdf):
        if obligatoria:
            sys.exit(f"no está la pizarra en {pdf}")
        print(f"sin pizarra en {pdf}: se recorta solo de las notas")
        return
    subprocess.run(
        ["pdftoppm", "-r", str(DPI), "-png", pdf, os.path.join(tmp, "p")], check=True
    )


def paginas_pizarra(tmp):
    """Número de página -> archivo, para lo que dejó pdftoppm.

    pdftoppm rellena con ceros a la izquierda según cuántas páginas tenga el
    PDF: con 18 páginas escribe `p-01.png` y con 9 escribe `p-1.png`. Así que
    el ancho no se puede dar por sentado —dárlo por sentado hacía que las
    clases de menos de diez páginas se saltearan enteras— y se descubre.
    """
    return {int(re.search(r"p-(\d+)\.png$", f).group(1)): f
            for f in glob.glob(os.path.join(tmp, "p-*.png"))}


def abrir(tmp, apuntes, tipo, n):
    """Devuelve la página y la escala entre sus píxeles y los de la caja."""
    if tipo == "pizarra":
        paginas = paginas_pizarra(tmp)
        if n not in paginas:
            raise FileNotFoundError(f"la pizarra no tiene página {n}")
        return Image.open(paginas[n]).convert("RGB"), DPI // 150
    return Image.open(f"{apuntes}/notas/pagina-{n:02d}.jpg").convert("RGB"), 1


def ceñir_al_contenido(im, margen):
    a = np.array(im.convert("L"))
    tinta = a < 240
    filas, cols = tinta.any(axis=1).nonzero()[0], tinta.any(axis=0).nonzero()[0]
    if len(filas) == 0 or len(cols) == 0:
        return im
    return im.crop((
        max(0, cols.min() - margen),
        max(0, filas.min() - margen),
        min(im.width, cols.max() + 1 + margen),
        min(im.height, filas.max() + 1 + margen),
    ))


def dibujar_grilla(im, paso, escala):
    """Superpone una grilla rotulada en el espacio de coordenadas de las cajas."""
    im = im.copy()
    pincel = ImageDraw.Draw(im)
    for x in range(0, im.width, paso * escala):
        pincel.line([(x, 0), (x, im.height)], fill=(255, 150, 150))
        pincel.text((x + 4, 4), str(x // escala), fill=(200, 0, 0))
    for y in range(0, im.height, paso * escala):
        pincel.line([(0, y), (im.width, y)], fill=(150, 190, 255))
        pincel.text((4, y + 4), str(y // escala), fill=(0, 0, 200))
    return im


def exportar_grillas(tmp, apuntes, destino):
    """Vuelca las páginas con grilla, para leer de ahí las cajas de recorte."""
    os.makedirs(destino, exist_ok=True)
    # Cuántas páginas hay es cosa de cada clase, así que se descubren.
    paginas = [("pizarra", n) for n in sorted(paginas_pizarra(tmp))]
    paginas += [("notas", int(re.search(r"(\d+)", os.path.basename(f)).group(1)))
                for f in sorted(glob.glob(f"{apuntes}/notas/pagina-*.jpg"))]
    for tipo, n in paginas:
        pagina, escala = abrir(tmp, apuntes, tipo, n)
        paso = 100 if tipo == "pizarra" else 200
        im = dibujar_grilla(pagina, paso, escala)
        im.thumbnail((900, 1300))  # legible en un vistazo, sin ser enorme
        salida = os.path.join(destino, f"{tipo}-{n:02d}.png")
        im.save(salida)
        print(salida)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clase", type=int, required=True, help="número de clase")
    ap.add_argument("--apuntes", default=APUNTES_DEFAULT,
                    help="dónde está clonado el repo clases-apuntes "
                         f"(default: {APUNTES_DEFAULT})")
    ap.add_argument("--fuente", type=int,
                    help="clase del repo de apuntes de la que salen las páginas, "
                         "cuando no es la misma que --clase (default: FUENTE_POR_CLASE)")
    ap.add_argument("--grilla", action="store_true",
                    help="volcar las páginas con grilla en vez de recortar")
    args = ap.parse_args()

    fuente = args.fuente or FUENTE_POR_CLASE.get(args.clase, args.clase)
    apuntes = os.path.join(args.apuntes, "raw", f"clase{fuente}")
    if not os.path.isdir(apuntes):
        sys.exit(f"no está el material de la clase {args.clase} en {apuntes}\n"
                 f"pasá la ubicación de clases-apuntes con --apuntes")
    if args.clase not in FIGURAS_POR_CLASE:
        sys.exit(f"no hay tabla de figuras para la clase {args.clase}")
    figuras = FIGURAS_POR_CLASE[args.clase]
    destino = os.path.join(REPO, "assets", f"clase-{args.clase:02d}")

    if not args.grilla:
        os.makedirs(destino, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        necesita_pizarra = not args.grilla and any(
            f[1][0] == "pizarra" for f in figuras)
        renderizar_pizarra(tmp, apuntes, necesita_pizarra)
        if args.grilla:
            salida = tempfile.mkdtemp(prefix=f"figuras-grilla-clase{args.clase}-")
            exportar_grillas(tmp, apuntes, salida)
            print(f"\npáginas con grilla en {salida}")
            return
        for figura in figuras:
            nombre, fuente, caja, ceñir = figura[:4]
            borrar = figura[4] if len(figura) > 4 else []

            pagina, escala = abrir(tmp, apuntes, *fuente)
            if borrar:
                pincel = ImageDraw.Draw(pagina)
                for r in borrar:
                    pincel.rectangle([v * escala for v in r], fill=(255, 255, 255))

            im = pagina.crop(tuple(v * escala for v in caja))
            if ceñir:
                im = ceñir_al_contenido(im, 12 * escala)
            if im.width > ANCHO_MAX:
                alto = round(im.height * ANCHO_MAX / im.width)
                im = im.resize((ANCHO_MAX, alto), Image.LANCZOS)

            # Los trazos de la pizarra se ensucian en jpeg, así que van en png;
            # las fotos y los scans pesan mucho menos en jpeg y no se nota.
            es_foto = fuente[0] == "notas" or (args.clase, nombre) in FOTOS
            es_trazo = (args.clase, nombre) in TRAZOS
            png = os.path.join(destino, nombre + ".png")
            im.save(png, optimize=True)
            if not es_trazo and (os.path.getsize(png) > 250_000 or es_foto):
                os.remove(png)
                archivo = os.path.join(destino, nombre + ".jpg")
                im.save(archivo, quality=88, optimize=True, progressive=True)
            else:
                archivo = png
            peso = os.path.getsize(archivo) // 1024
            print(f"{os.path.basename(archivo):40s} {im.width}x{im.height}  {peso} KB")


if __name__ == "__main__":
    main()
