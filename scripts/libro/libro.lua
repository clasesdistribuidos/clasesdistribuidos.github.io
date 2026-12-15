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

local function latex(blocks)
  return pandoc.write(pandoc.Pandoc(blocks), "latex")
end

local function margin_note(div)
  local body = latex(div.content):gsub("%s+$", "")
  -- Los párrafos de una nota se separan con \notapar (un \par que define el
  -- template): el \marginnote de kaobook no acepta en su argumento ni una
  -- línea en blanco ni un \par.
  body = body:gsub("\n%s*\n", "\\notapar\n")
  if div.classes:includes("pendiente") then
    body = "\\itshape " .. body
  end
  return pandoc.RawInline("latex", "\\marginnote{" .. body .. "}")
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
  local out, pending = pandoc.List(), {}
  for _, b in ipairs(blocks) do
    if is_note(b) then
      local prev = out[#out]
      if prev and prev.t == "Para" then
        prev.content:insert(margin_note(b))
      else
        table.insert(pending, margin_note(b))
      end
    else
      if #pending > 0 and b.t == "Para" then
        for k = #pending, 1, -1 do b.content:insert(1, pending[k]) end
        pending = {}
      end
      out:insert(b)
    end
  end
  for _, n in ipairs(pending) do out:insert(pandoc.Para({ n })) end
  return out
end

-- Las figuras TikZ se muestran a su tamaño natural, para que la letra de
-- todas mida lo mismo, y el ancho decide adónde van (prep.py lo pasa en bp
-- como atributo "ancho"). Si no entran, se achican hasta el ancho disponible.
-- build.sh pasa la clase en LIBRO_CLASE: kaobook (por defecto) o tufte-book.
local CLASE = os.getenv("LIBRO_CLASE") or "kaobook"
local MEDIDAS = {  -- margen, columna y ancho completo en bp, en A4
  ["tufte-book"] = { 140.5, 304.4, 468.3 },
  kaobook = { 135.7, 304.4, 457.7 },
}
local MARGEN, COLUMNA, COMPLETO = table.unpack(MEDIDAS[CLASE])
local HASTA_MARGEN, HASTA_COLUMNA = 160, 338  -- achicar como mucho ~0,9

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

local function figure(fig)
  local src, ancho, otras, ar
  fig:walk({ Image = function(img)
    src = img.src
    ancho = tonumber(img.attributes.ancho)
    otras, ar = img.attributes.otras, img.attributes.ar
  end })
  if not src then return nil end
  local cap = latex(fig.caption.long):gsub("%s+$", "")
  if otras then
    return pandoc.RawBlock("latex", table.concat({
      "\\begin{figure}[!htbp]",
      fotos_lado_a_lado(src, otras, ar),
      "\\caption{" .. cap .. "}",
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
  return pandoc.RawBlock("latex", table.concat({
    "\\begin{" .. env .. "}" .. opt,
    "\\includegraphics[width=" .. w .. ",height=0.42\\textheight,keepaspectratio]{" .. src .. "}",
    "\\caption{" .. cap .. "}",
    "\\end{" .. env .. "}",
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
-- Saltzer en la clase 1, que el texto cita por número): si listings lo
-- numera de nuevo, sale dos veces. Cuenta como numerado si la mayoría de sus
-- renglones con texto empieza con un número.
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

-- En la columna entran unos 62 caracteres de código. Un renglón más largo
-- que termina en un comentario se parte en dos: el comentario sube a su
-- propio renglón, arriba y con la misma sangría, en vez de que listings lo
-- corte por la mitad. En el sitio el código no cambia. Si el renglón trae su
-- propio número (ver ya_numerado), el del comentario va sin número.
local ENTRAN = 62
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

local function code(cb)
  if CLASE == "kaobook" then
    cb.text = subir_comentarios(cb.text, COMENTARIO[cb.classes[1] or ""])
    local lang = LENGUAJES[cb.classes[1] or ""]
    local opciones = {}
    if lang then table.insert(opciones, "language={" .. lang .. "}") end
    if ya_numerado(cb.text) then table.insert(opciones, "numbers=none") end
    local opt = #opciones > 0 and ("[" .. table.concat(opciones, ",") .. "]") or ""
    return pandoc.RawBlock("latex",
      "\\begin{lstlisting}" .. opt .. "\n" .. cb.text .. "\n\\end{lstlisting}")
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

return {
  { Figure = figure, CodeBlock = code, Code = code_inline },
  { Blocks = attach_notes },
}
