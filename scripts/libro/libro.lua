--[[
Filtro pandoc para el libro, con kaobook o tufte-book (LIBRO_CLASE).

  ::: nota / ::: pendiente / ::: caption  -> \marginnote{...}
      (se cuelga del párrafo anterior; si no hay, del siguiente)
  Figure                                  -> marginfigure, figure o figure*,
                                             según el ancho (ver figure)
  CodeBlock                               -> lstlisting en la columna (kaobook)
                                             o Verbatim a ancho completo (tufte)

Decisión propia: las notas van al margen sin número (\marginnote). Las dos
clases prefieren sidenotes numeradas, ancladas a una palabra, pero los apuntes
usan bloques {: .nota } y no footnotes, así que no hay dónde poner el número.
Las figuras van a su tamaño natural, con un tope del 42 % del alto de página,
y el código va sin resaltado de sintaxis.
]]

local CLASE = os.getenv("LIBRO_CLASE") or "kaobook"
local PAPEL = os.getenv("LIBRO_PAPEL") or "a4"  -- a4 o 8x10 (ver build.sh)
local IDIOMA = os.getenv("LIBRO_IDIOMA") or "es"  -- es o en, la traducción

-- Marcas de posición (solo kaobook): \marcapos, del template, anota en el
-- .aux la página y la altura en que quedó cada nota y cada figura, y
-- margen.py lista las que se pisan en el margen. La marca va con un nombre:
-- n12 es la nota 12 y f7, w7 o m7 la figura 7 (en la columna, ancha o en el
-- margen); :t es el borde de arriba, :c el primer renglón del pie y :e el
-- último renglón.
local function marca(nombre)
  if CLASE ~= "kaobook" then return "" end
  return "\\marcapos{" .. nombre .. "}"
end

local function latex(blocks)
  return pandoc.write(pandoc.Pandoc(blocks), "latex")
end

-- Notas movidas a mano porque se pisaban con una figura (las lista
-- margen.py). Cada una se reconoce por sus primeras palabras. Un número la
-- mueve esa cantidad de renglones: negativo sube, positivo baja. Una nota
-- movida así queda fuera de la cuenta de marginfix, así que después hay que
-- volver a correr margen.py. { parrafos = k } la cuelga de otro párrafo: el
-- k-ésimo siguiente, o con k negativo el k-ésimo anterior, salteando el
-- código y las figuras que haya en el medio; sirve cuando en su página no
-- hay lugar y conviene que pase a la de al lado. Si el texto de una nota
-- cambia y deja de coincidir, build.sh avisa.
--
-- La traducción corre distinto y sus notas empiezan con otras palabras: tiene
-- sus propias tablas, AJUSTES_EN y las que siguen, con la misma forma.
local AJUSTES_ES = {
  ["El Titanic tenía quince mamparos estancos"] = -2,                   -- clase 1
  ["El paper confirma esto y agrega dos precisiones"] = -10,          -- clase 2
  ["Es Philip A. Bernstein. El trabajo de referencia"] = -5,            -- clase 10
  ["La documentación oficial de zmq"] = { parrafos = 3 },               -- clase 13
  ["Lo anterior vale para las colas standard de SQS"] = { parrafos = 2 },  -- clase 13
  ["El encuadre como balanceo de carga es de Martin Kleppmann"] = -4,  -- clase 13
  ["La definición del paper es recursiva y coincide"] = -9,             -- clase 14
  -- las dos notas de la figura 19 no entran juntas en el margen: esta pasa
  -- a la página siguiente
  ["Esa figura tiene números, y conviene tenerlos"] = { parrafos = 2 },   -- clase 14
  -- habla del código que está justo antes: al párrafo que lo presenta
  ["Quien vaya al paper a buscar las dos versiones"] = { parrafos = -3 },  -- clase 14
  -- a donde aparece Dataflow, en la página siguiente
  ["MillWheel descartó mandar el watermark junto"] = { parrafos = 3 },     -- clase 14
}
-- En otro tamaño de página el texto corre distinto, y los ajustes de A4 no
-- sirven todos: los de esta tabla reemplazan a los de AJUSTES para ese
-- tamaño, y false saca el ajuste de A4.
local AJUSTES_PAPEL_ES = {
  ["8x10"] = {
    ["El propio Eric Brewer matizó después esa formulación"] = -4,        -- clase 8
    ["Es Philip A. Bernstein. El trabajo de referencia"] = false,         -- clase 10
    -- al pie no entra junto con la nota anterior: va arriba, al párrafo que
    -- presenta esos números
    ["Los números de este pasaje —la tasa aplicada"] = { parrafos = -5, renglones = -1.5 },  -- clase 11
    ["Los tres desacoples y la figura vienen de Patrick"] = -3,           -- clase 13
    ["Las fechas. Amazon SQS estuvo disponible"] = { parrafos = 1 },      -- clase 13
    ["La figura es la 11-3 del capítulo 11"] = { parrafos = 2 },          -- clase 13
    ["La definición del paper es recursiva y coincide"] = 12,             -- clase 14
    ["Esa figura tiene números, y conviene tenerlos"] = false,            -- clase 14
  },
}
local AJUSTES_EN = {
  ["The Titanic had fifteen watertight bulkheads"] = -2,   -- lecture 1
  ["According to the paper (section 3), that millisecond"] = -2, -- lecture 11
  ["The official zmq"] = -5,                                     -- lecture 13
  ["The above holds for SQS standard queues"] = { parrafos = 2 }, -- lecture 13
  ["The framing as load balancing is Martin Kleppmann"] = -5,    -- lecture 13
  ["The figure is Figure 11-3 from Chapter 11"] = 3,             -- lecture 13
  ["The paper’s definition is recursive and matches"] = -9,      -- lecture 14
  ["That figure has numbers, and they’re worth"] = { parrafos = 2 }, -- lecture 14
  ["Anyone who goes to the paper looking for the two"] = { parrafos = -3 }, -- lecture 14
  ["MillWheel ruled out sending the watermark along"] = { parrafos = 3 }, -- lecture 14
}
local AJUSTES_PAPEL_EN = {
  ["8x10"] = {
    ["Eric Brewer himself later qualified that formulation"] = -4, -- lecture 8
    ["The three decouplings and the figure come from Patrick"] = -3, -- lecture 13
    ["According to the paper (section 3), that millisecond"] = false, -- lecture 11
    ["The figure is Figure 11-3 from Chapter 11"] = { parrafos = 2 }, -- lecture 13
    ["The dates. Amazon SQS became generally"] = { parrafos = 1 }, -- lecture 13
    ["The paper’s definition is recursive and matches"] = 12,    -- lecture 14
    ["That figure has numbers, and they’re worth"] = false,      -- lecture 14
    ["The reference is Adya, Dunagan and Wolman"] = { parrafos = 2 },        -- lecture 14
  },
}
local AJUSTES = IDIOMA == "en" and AJUSTES_EN or AJUSTES_ES
local AJUSTES_PAPEL = IDIOMA == "en" and AJUSTES_PAPEL_EN or AJUSTES_PAPEL_ES
local AJUSTE_USADO = {}

local function buscar(tabla, texto)
  for inicio, valor in pairs(tabla) do
    if texto:sub(1, #inicio) == inicio then
      AJUSTE_USADO[inicio] = true
      return inicio, valor
    end
  end
end

local function ajuste(div)
  if CLASE ~= "kaobook" then return {} end
  local texto = pandoc.utils.stringify(div)
  local _, valor = buscar(AJUSTES, texto)
  local propio, otro = buscar(AJUSTES_PAPEL[PAPEL] or {}, texto)
  if propio then valor = otro end
  if not valor then return {} end
  return type(valor) == "number" and { renglones = valor } or valor
end

local NNOTA = 0

local function margin_note(div, aj)
  NNOTA = NNOTA + 1
  local body = latex(div.content):gsub("%s+$", "")
  -- Los párrafos de una nota se separan con \notapar (un \par que define el
  -- template): el \marginnote de kaobook no acepta en su argumento ni una
  -- línea en blanco ni un \par.
  body = body:gsub("\n%s*\n", "\\notapar\n")
  if div.classes:includes("pendiente") then
    body = "\\itshape " .. body
  end
  local mover = aj.renglones
  local id = (mover and "a" or "n") .. NNOTA  -- a: movida a mano
  local opt = mover and ("[*" .. mover .. "]") or ""
  return pandoc.RawInline("latex", "\\marginnote" .. opt .. "{" .. marca(id .. ":t")
    .. body .. marca(id .. ":e") .. "}")
end

local NOTE = { nota = true, pendiente = true, caption = true }

local function is_note(b)
  if b.t ~= "Div" then return false end
  for _, c in ipairs(b.classes) do
    if NOTE[c] then return true end
  end
  return false
end

-- Nota al margen: anclarla a un párrafo vecino, así no deja un renglón vacío.
local function attach_notes(blocks)
  local out, pending, despues = pandoc.List(), {}, {}
  for _, b in ipairs(blocks) do
    if is_note(b) then
      local aj = ajuste(b)
      local nota, k = margin_note(b, aj), aj.parrafos
      local prev = out[#out]
      if k and k < 0 then         -- el k-ésimo párrafo anterior
        local i, vistos = #out, 0
        while i > 0 do
          if out[i].t == "Para" then
            vistos = vistos + 1
            if vistos == -k then break end
          end
          i = i - 1
        end
        if i > 0 then out[i].content:insert(nota) else table.insert(pending, nota) end
      elseif k and k > 0 then     -- el k-ésimo siguiente
        table.insert(despues, { falta = k, nota = nota })
      elseif prev and prev.t == "Para" then
        prev.content:insert(nota)
      else
        table.insert(pending, nota)
      end
    else
      if b.t == "Para" then
        if #pending > 0 then
          for k = #pending, 1, -1 do b.content:insert(1, pending[k]) end
          pending = {}
        end
        local siguen = {}
        for _, d in ipairs(despues) do
          d.falta = d.falta - 1
          if d.falta == 0 then b.content:insert(d.nota) else table.insert(siguen, d) end
        end
        despues = siguen
      end
      out:insert(b)
    end
  end
  for _, n in ipairs(pending) do out:insert(pandoc.Para({ n })) end
  for _, d in ipairs(despues) do out:insert(pandoc.Para({ d.nota })) end
  return out
end

-- Las figuras TikZ se muestran a su tamaño natural, para que la letra de
-- todas mida lo mismo, y el ancho decide adónde van (prep.py lo pasa en bp
-- como atributo "ancho"). Si no entran, se achican hasta el ancho disponible.
-- build.sh pasa la clase en LIBRO_CLASE: kaobook (por defecto) o tufte-book.
local MEDIDAS = {  -- margen, columna y ancho completo en bp
  ["tufte-book"] = { 140.5, 304.4, 468.3 },
  kaobook = { 135.7, 304.4, 457.7 },              -- A4
  ["kaobook-8x10"] = { 139.0, 311.8, 468.9 },     -- con la columna de Letter
}
local MARGEN, COLUMNA, COMPLETO = table.unpack(
  MEDIDAS[CLASE .. (PAPEL ~= "a4" and ("-" .. PAPEL) or "")])
local HASTA_MARGEN, HASTA_COLUMNA = 160, 340  -- achicar como mucho 0,9

-- Varias fotos en un renglón, a la misma altura y al ancho de la columna
-- (prep.py pasa las demás en "otras" y la proporción ancho/alto de cada una
-- en "ar"). Entre foto y foto queda un 3 % del ancho.
local SEPARACION = 0.03

local function fotos_lado_a_lado(src, otras, ar)
  local paths, ars, suma = { src }, {}, 0
  for p in otras:gmatch("[^,]+") do table.insert(paths, p) end
  for a in ar:gmatch("[^,]+") do
    table.insert(ars, tonumber(a)); suma = suma + tonumber(a)
  end
  local alto = (1 - SEPARACION * (#paths - 1)) / suma
  local partes = {}
  for i, p in ipairs(paths) do
    table.insert(partes, string.format(
      "\\includegraphics[height=%.4f\\linewidth]{%s}", alto, p))
  end
  return table.concat(partes, "\\hfill\n")
end

local NFIG = 0

-- Figuras de la columna con el pie debajo, en la columna, en vez de al
-- margen: cuando el pie se pisa con una nota larga y la nota no tiene adónde
-- moverse. Se reconocen por las primeras palabras del pie y build.sh avisa si
-- alguna deja de coincidir, igual que con AJUSTES.
local PIE_ABAJO_ES = {
  ["Jobs lógicos y nodos físicos"] = true,                    -- clase 2
  ["La validación del timestamp en el storage node"] = true,  -- clase 10
  ["La cola y los consultorios como dos subsistemas"] = true,  -- clase 12
  ["Opción 2, una cola aparte de retry"] = true,             -- clase 13
  ["El master, que adentro son cinco réplicas"] = true,      -- clase 14
}
-- Como AJUSTES_PAPEL: reemplazan a los de PIE_ABAJO en otro tamaño.
local PIE_ABAJO_PAPEL_ES = {
  ["8x10"] = {
    ["Un quórum de escritura de cuatro y uno de lectura"] = true, -- clase 5
  },
}
local PIE_ABAJO_EN = {
  ["Logical jobs and physical nodes"] = true,                 -- lecture 2
  ["Two hospitals with the same input"] = true,               -- lecture 12
  ["The queue and the doctor"] = true,                        -- lecture 12
  ["The serial order by timestamps"] = true,                  -- lecture 10
  ["Validating the timestamp at the storage node"] = true,    -- lecture 10
  ["Option 2, a separate retry queue"] = true,                -- lecture 13
}
local PIE_ABAJO_PAPEL_EN = {
}
local PIE_ABAJO = IDIOMA == "en" and PIE_ABAJO_EN or PIE_ABAJO_ES
local PIE_ABAJO_PAPEL = IDIOMA == "en" and PIE_ABAJO_PAPEL_EN or PIE_ABAJO_PAPEL_ES

local function pie_abajo(fig)
  local texto = pandoc.utils.stringify(fig.caption.long)
  local _, valor = buscar(PIE_ABAJO, texto)
  local propio, otro = buscar(PIE_ABAJO_PAPEL[PAPEL] or {}, texto)
  if propio then valor = otro end
  return valor == true
end

-- El pie con las marcas del primer y el último renglón. La versión corta,
-- sin marcas, es la que va a la lista de figuras.
local function pie(tipo, cap)
  local id = tipo .. NFIG
  if CLASE ~= "kaobook" then return "\\caption{" .. cap .. "}" end
  return "\\caption[" .. cap .. "]{" .. marca(id .. ":c") .. cap .. marca(id .. ":e") .. "}"
end

local function figure(fig)
  local src, ancho, otras, ar
  fig:walk({ Image = function(img)
    src = img.src
    ancho = tonumber(img.attributes.ancho)
    otras, ar = img.attributes.otras, img.attributes.ar
  end })
  if not src then return nil end
  NFIG = NFIG + 1
  local cap = latex(fig.caption.long):gsub("%s+$", "")
  if otras then
    return pandoc.RawBlock("latex", table.concat({
      "\\begin{figure}[!htbp]",
      fotos_lado_a_lado(src, otras, ar),
      pie("f", cap),
      "\\end{figure}",
    }, "\n"))
  end
  local env, w, opt = "figure", "\\linewidth", "[!htbp]"
  if ancho then
    if ancho <= HASTA_MARGEN then
      env, opt = "marginfigure", ""
      w = string.format("%.1fbp", math.min(ancho, MARGEN))
    elseif ancho <= HASTA_COLUMNA then
      w = string.format("%.1fbp", math.min(ancho, COLUMNA))
    else
      env = "figure*"
      w = string.format("%.1fbp", math.min(ancho, COMPLETO))
    end
  end
  local tipo = ({ marginfigure = "m", figure = "f" })[env] or "w"
  local antes, despues = "", ""
  if tipo == "f" and CLASE == "kaobook" and pie_abajo(fig) then
    -- g: el pie no va al margen (margen.py no la cuenta). floatrow lee la
    -- posición del pie al abrir el entorno, así que \thisfloatsetup adentro
    -- no tiene efecto: se cambia antes, en un grupo.
    tipo = "g"
    antes = "{\\floatsetup[figure]{capposition=bottom,margins=centering,floatwidth=\\textwidth}\n"
    despues = "}"
  end
  return pandoc.RawBlock("latex", table.concat({
    antes .. "\\begin{" .. env .. "}" .. opt,
    marca(tipo .. NFIG .. ":t"),
    "\\includegraphics[width=" .. w .. ",height=0.42\\textheight,keepaspectratio]{" .. src .. "}",
    pie(tipo, cap),
    "\\end{" .. env .. "}" .. despues,
  }, "\n"))
end

-- El código. En kaobook va en la columna como lstlisting, con el estilo
-- kaolst que define kao.sty: renglones numerados, una línea vertical entre
-- los números y el código, colores, y los renglones largos partidos en dos
-- (breaklines). En tufte-book va a ancho completo en Verbatim, sin resaltar.
-- (En kaobook iba en widepar, pero un bloque que cruzaba de una página par a
-- una impar seguía corrido hacia el lado de la par y se salía de la hoja.)
local LENGUAJES = {  -- marca del bloque en markdown -> lenguaje de listings
  python = "Python", sql = "SQL", c = "C", java = "Java", cpp = "C++",
}

-- Un bloque que ya trae sus propios números de renglón (el pseudocódigo de
-- Saltzer en la clase 1, que el texto cita por número; el lock de ZooKeeper
-- en la clase 7). Cuenta como numerado si la mayoría de sus renglones con
-- texto empieza con un número.
local function ya_numerado(texto)
  local con, total = 0, 0
  for linea in texto:gmatch("[^\n]+") do
    if linea:match("%S") then
      total = total + 1
      if linea:match("^%s*%d+%s") then con = con + 1 end
    end
  end
  return total > 0 and con / total > 0.5
end

-- En la columna entran 66 caracteres de código. Un renglón más largo
-- que termina en un comentario se parte en dos: el comentario sube a su
-- propio renglón, arriba y con la misma sangría, en vez de que listings lo
-- corte por la mitad. En el sitio el código no cambia. Si el renglón trae su
-- propio número (ver ya_numerado), el del comentario va sin número.
local ENTRAN = 66
local COMENTARIO = {  -- marca del bloque -> cómo empieza un comentario
  c = "//", cpp = "//", java = "//", text = "//", python = "#", sql = "%-%-",
}

local function subir_comentarios(texto, marca)
  if not marca then return texto end
  local salida = {}
  for linea in (texto .. "\n"):gmatch("([^\n]*)\n") do
    -- el comentario tiene que venir después de código y de al menos un espacio
    local codigo, comentario = linea:match("^(.-%S)%s+(" .. marca .. "%s.*)$")
    if codigo and #linea:gsub("\t", "    ") > ENTRAN then
      local sangria = codigo:match("^(%s*%d*%s*)"):gsub("%d", " ")
      table.insert(salida, sangria .. comentario)
      table.insert(salida, codigo)
    else
      table.insert(salida, linea)
    end
  end
  return table.concat(salida, "\n")
end

-- Sus números no pueden ser los de listings, que van del 1 en adelante sin
-- saltear nada: los del bloque recomienzan, saltean los títulos ("Client
-- program") y no cuentan los comentarios que subieron a su propio renglón.
-- Se sacan del texto y se le pasan a listings en una tabla, renglón del
-- bloque -> número, para que los dibuje donde dibuja los suyos, a la
-- izquierda de la línea vertical (\numerolibro, en el template). El código
-- se corre a la izquierda lo que ocupaba la columna de los números.
local function separar_numeros(texto)
  local lineas = {}
  for l in (texto .. "\n"):gmatch("([^\n]*)\n") do table.insert(lineas, l) end
  local col  -- columna en la que empieza el código de los renglones numerados
  for _, l in ipairs(lineas) do
    local pre = l:match("^(%s*%d+%s+)%S")
    if pre and (not col or #pre < col) then col = #pre end
  end
  col = col or 0
  local salida, numeros = {}, {}
  for i, l in ipairs(lineas) do
    local n, resto = l:match("^%s*(%d+)(.*)$")
    if n and (resto == "" or resto:match("^%s")) then
      numeros[i] = n
      l = (l:gsub("%d", " ", #n)):sub(col + 1)
    elseif l:sub(1, col):match("^%s*$") then
      l = l:sub(col + 1)
    end
    table.insert(salida, l)
  end
  return table.concat(salida, "\n"), numeros
end

-- El pie de un bloque de código es el párrafo {: .fs-2 } que lo sigue en el
-- apunte (prep.py lo pasa como ::: caption). En el libro va como caption del
-- lstlisting: kaobook lo pone al margen, numerado "Código clase.n".
local LISTADOS = {}

local function pies_de_codigo(blocks)
  if CLASE ~= "kaobook" then return end
  local out, i = pandoc.List(), 1
  while i <= #blocks do
    local b, s = blocks[i], blocks[i + 1]
    if b.t == "CodeBlock" and s and s.t == "Div" and s.classes:includes("caption") then
      b.attributes.pie = latex(s.content):gsub("%s+$", "")
      i = i + 1
    end
    out:insert(b)
    i = i + 1
  end
  return out
end

local function code(cb)
  if CLASE == "kaobook" then
    local numerado = ya_numerado(cb.text)
    cb.text = subir_comentarios(cb.text, COMENTARIO[cb.classes[1] or ""])
    local lang = LENGUAJES[cb.classes[1] or ""]
    local opciones, antes, despues = {}, "", ""
    if lang then table.insert(opciones, "language={" .. lang .. "}") end
    if numerado then
      local numeros
      cb.text, numeros = separar_numeros(cb.text)
      local defs = {}
      for i, n in pairs(numeros) do
        table.insert(defs, "\\expandafter\\def\\csname libronum" .. i .. "\\endcsname{" .. n .. "}")
      end
      table.sort(defs)
      antes, despues = "{" .. table.concat(defs, "\n") .. "\n", "}"
      table.insert(opciones, "numberstyle=\\numerolibro")
    end
    if cb.attributes.pie then
      local id = "l" .. (#LISTADOS + 1)
      table.insert(LISTADOS, id)
      table.insert(opciones, "caption={[{" .. cb.attributes.pie .. "}]{" .. marca(id .. ":c")
        .. cb.attributes.pie .. marca(id .. ":e") .. "}}")
    end
    local opt = #opciones > 0 and ("[" .. table.concat(opciones, ",") .. "]") or ""
    -- Que no se corte en la página: uno corto va entero a la siguiente si no
    -- entra, y uno largo arranca con al menos 15 renglones.
    local _, renglones = cb.text:gsub("\n", "")
    antes = "\\needspace{" .. math.min(renglones + 1, 15) + 1 .. "\\baselineskip}\n" .. antes
    return pandoc.RawBlock("latex", antes ..
      "\\begin{lstlisting}" .. opt .. "\n" .. cb.text .. "\n\\end{lstlisting}" .. despues)
  end
  return pandoc.RawBlock("latex",
    "\\begin{fullwidth}\n\\begin{Verbatim}[fontsize=\\footnotesize]\n"
    .. cb.text .. "\n\\end{Verbatim}\n\\end{fullwidth}")
end

-- Una dirección escrita como código en línea (`https://...`) sale con \url,
-- que con xurl se puede cortar en cualquier carácter; en \texttt no se
-- corta y se sale de la columna o del margen.
local function code_inline(c)
  if c.text:match("^https?://%S+$") then
    return pandoc.RawInline("latex", "\\url{" .. c.text:gsub("[%%#]", "\\%0") .. "}")
  end
end

local function avisar_ajustes()
  if CLASE ~= "kaobook" then return end
  local todos = {}
  for inicio in pairs(AJUSTES) do todos[inicio] = true end
  for inicio in pairs(AJUSTES_PAPEL[PAPEL] or {}) do todos[inicio] = true end
  for inicio in pairs(todos) do
    if not AJUSTE_USADO[inicio] then
      io.stderr:write("libro.lua: ningún ajuste coincide con la nota «" .. inicio .. "»\n")
    end
  end
  local pies = {}
  for inicio in pairs(PIE_ABAJO) do pies[inicio] = true end
  for inicio in pairs(PIE_ABAJO_PAPEL[PAPEL] or {}) do pies[inicio] = true end
  for inicio in pairs(pies) do
    if not AJUSTE_USADO[inicio] then
      io.stderr:write("libro.lua: ninguna figura tiene el pie «" .. inicio .. "»\n")
    end
  end
end

-- El prefacio (::: prefacio, de prep.py) sale del cuerpo y pasa a la variable
-- $prefacio$ del template, que lo pone en las páginas preliminares, con
-- números romanos. No es una clase: no suma al contador ni lleva índice.
local function sacar_prefacio(doc)
  local cuerpo = pandoc.List()
  for _, b in ipairs(doc.blocks) do
    if b.t == "Div" and b.classes:includes("prefacio") then
      doc.meta.prefacio = pandoc.MetaBlocks(b.content)
    else
      cuerpo:insert(b)
    end
  end
  doc.blocks = cuerpo
  return doc
end

-- La firma del prefacio (::: firma), a la derecha, como en el ejemplo de
-- kaobook, y sin quedar sola en la página siguiente.
local function firma(div)
  if div.classes:includes("firma") then
    return { pandoc.RawBlock("latex", "\\nopagebreak\\begin{flushright}"),
      pandoc.Plain(pandoc.utils.blocks_to_inlines(div.content)),
      pandoc.RawBlock("latex", "\\end{flushright}") }
  end
end

-- El recuadro de lecturas con que abre cada clase (::: lecturas, de prep.py).
-- El entorno lecturas y \rotulo están en los templates. Queda adentro de su
-- Div, así attach_notes no le cuelga las notas del primer párrafo.
local function recuadro(div)
  if div.classes:includes("lecturas") then
    div.content:insert(1, pandoc.RawBlock("latex", "\\begin{lecturas}"))
    div.content:insert(pandoc.RawBlock("latex", "\\end{lecturas}"))
    return div
  end
end

local function rotulo(span)
  if span.classes:includes("rotulo") then
    return pandoc.RawInline("latex", "\\rotulo{" .. pandoc.utils.stringify(span) .. "}")
  end
end

-- Cada clase es un capítulo sin número, que no suma al contador del
-- capítulo; se lo suma acá, para que las figuras se numeren clase.figura
-- (ver el template). Y arranca con su índice al margen, el \margintoc de
-- kaobook: una entrada por página de la clase.
local function capitulo(h)
  if h.classes:includes("prefacio") then return nil end
  if CLASE == "kaobook" and h.level == 1 then
    return { pandoc.RawBlock("latex",
      "\\stepcounter{chapter}\n\\setchapterpreamble[u]{\\margintoc}"), h }
  end
end

return {
  { Blocks = pies_de_codigo },
  { Figure = figure, CodeBlock = code, Code = code_inline, Header = capitulo,
    Div = function(div) return firma(div) or recuadro(div) end, Span = rotulo },
  { Blocks = attach_notes },
  { Pandoc = sacar_prefacio },
  { Pandoc = function() avisar_ajustes() end },
}
