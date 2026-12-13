---
title: "2. Linealizabilidad"
parent: "Clase 7 — Linealizabilidad y Zookeeper"
nav_order: 2
---

# 2. Linealizabilidad
{: .no_toc }

<details open markdown="block">
  <summary>En esta sección</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Definición: una sola copia y puntos de ejecución

La consistencia eventual, tal como quedó planteada, admite casi cualquier comportamiento. Lo contrario tiene nombre —consistencia fuerte—, pero ese nombre significa cosas distintas según con quién se hable. Vamos a adoptar la definición concreta que se usa en los libros de sistemas distribuidos: linealizabilidad.

Es concreta porque surgió de un paper: el de Herlihy y Wing, de 1990, *Linearizability: A Correctness Condition for Concurrent Objects*, donde se definió un criterio sobre cómo puede ser la consistencia fuerte en un sistema distribuido, pensado para diseñar sistemas.

La consistencia fuerte no emerge por sí sola: uno diseña el sistema deliberadamente para que sea linealizable. Después vamos a ver cómo garantizar que Raft lo sea, en contraste con lo que acabamos de observar al leer de un follower; y vamos a ver también que Zookeeper deliberadamente no lo hace, para obtener más performance.

La definición informal —muy informal, pero nos aproxima a la otra— es que el sistema se comporta como si hubiera una sola copia de los datos. El ejemplo es una base de datos convencional, MySQL, Postgres, cualquiera: es linealizable porque no se comporta *como si* tuviera una sola copia, efectivamente la tiene. Ese comportamiento es el que quisiéramos obtener en un sistema que diseñemos nosotros. Vamos a comprobar que no es sencillo y que resulta costoso —hay un tradeoff muy marcado con la performance, porque se requieren muchas más verificaciones—, pero es posible.

Hay una clave del análisis que conviene tener presente desde el comienzo: lo que se observa son varios clientes al mismo tiempo. El sistema como un todo es linealizable o no lo es; no se trata de que lo sea desde la perspectiva de un cliente. Todo lo que hicieron y cómo interactuaron todos los clientes tiene que haber sido fuertemente consistente.

Empecemos por el caso sencillo, el de las operaciones separadas en el tiempo, las no concurrentes. Un cliente escribe uno y otro lee, y debe leer uno. Si la operación del primero comenzó y terminó antes de que el segundo iniciara la suya, la única opción posible es esa: `Wx1` primero y `Rx1` después.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/operaciones-no-concurrentes.svg' | relative_url }}" alt="Dos operaciones que no se solapan">
  <figcaption>
    <span class="figura-label">Figura</span>
    operaciones no concurrentes: C₂ empieza a leer después de que terminó la escritura de C₁, así que el único orden posible es Wx1 → Rx1
    <span class="figura-ref">notas pág. 2, fig. 1</span>
  </figcaption>
</figure>

Lo que no sería linealizable es que allí se hubiera leído un cero: en ese caso el sistema no se comporta como una base de datos única, con el dato en un solo lugar, sin replicar. Si eso le ocurriera a una base de datos, afirmaríamos sin dudar que está rota. Y puede suceder perfectamente si leemos de un follower de Raft: si lo hacemos, no estamos tomando a Raft como un sistema linealizable. Con operaciones no concurrentes no hay duda posible: las cosas que se escribieron antes deben leerse en ese orden.

Con operaciones concurrentes la situación es más compleja, porque las operaciones en un sistema distribuido demoran un tiempo: se envían y eventualmente retornan. Si cada una fuera un punto instantáneo, el criterio sería evidente y todo se ordenaría como antes. Pero son concurrentes aquellas que se solapan, aunque sea levemente: el cliente dos comenzó a enviar su operación antes de que el cliente uno recibiera la respuesta.

Y este es el punto donde el paper define qué hacer. Las operaciones se consideran como si, dentro de ese rango entre el request y el response, se hubieran ejecutado en un punto específico. No importa cuál: importa que sea posible encontrar puntos en el tiempo donde las operaciones tengan sentido. Coloquemos una marca roja vertical dentro de cada segmento, ubicadas de manera tal que la de la escritura caiga antes que la de la lectura. Así la historia tiene sentido y el resultado es lógicamente consistente, porque la lectura está leyendo lo que la escritura escribió antes. Parecería evidente, y en efecto esto es linealizable.

Allí aparece la parte contraintuitiva. Misma situación, mismo solapamiento, con una sola diferencia: el primer cliente escribió `Wx1` y el segundo leyó cero, `Rx0`. ¿Podría esa ejecución corresponder a un sistema linealizable? La pregunta genera cautela, y con razón, porque todo indica que la respuesta debería ser negativa. La respuesta es que sí.

Puede haber ocurrido lo siguiente. El cliente dos envió la lectura y la recibió tarde, pero ese tramo puede haber sido absorbido por un delay de la red, y la lectura concreta sobre una de las réplicas se ejecutó antes que la escritura. Entonces el orden es primero `Rx0` y después `Wx1`, con las marcas invertidas, y el orden lógico también tiene sentido: primero leímos un valor anterior y después actualizamos al nuevo. Contrariamente a lo que uno imaginaría, esto también es linealizable, y esa es la intuición del asunto: los dos órdenes son legales.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/operaciones-concurrentes.svg' | relative_url }}" alt="Dos casos de operaciones concurrentes con sus puntos de ejecución">
  <figcaption>
    <span class="figura-label">Figura</span>
    operaciones concurrentes: con los mismos dos segmentos solapados, la marca de cada operación puede caer en cualquier punto; si la escritura va primero se lee Rx1, si va primero la lectura se lee Rx0, y los dos órdenes son legales
    <span class="figura-ref">notas pág. 2, fig. 2</span>
  </figcaption>
</figure>

De allí surge una idea más general: hasta que las operaciones no responden, los sistemas suelen encontrarse en un estado ambiguo, en el que pueden responder una cosa o la otra. Ya lo habíamos observado de otra manera: la garantía firme aparece cuando el cliente que envió la escritura recibió la confirmación de que terminó. Ahora estamos formalizando esa idea siguiendo el paper.

Con eso podemos enunciar la definición, que tiene dos condiciones. La primera es que el orden de las operaciones respeta el tiempo real. Somos nosotros quienes definimos dónde van las marcas rojas, y ese va a ser el orden; si no resulta adecuado, podemos probar invirtiendo la marca, y vamos a comprobar que en muchos casos no es posible. Y eso no alcanza. La segunda condición, la más importante, es que el orden sea válido lógicamente: a partir de esa secuencia, si escribimos algo, después no debemos leer un valor anterior. Y, nuevamente, se trata de una visión global: si un cliente cualquiera escribe algo, otro cliente tiene que leer eso.

Con las dos condiciones planteadas, el ejemplo evidente de algo no linealizable es el que ya habíamos mencionado: un cliente escribe `Wx1` y el otro lee `Rx0`, sin solapamiento. Necesariamente una ocurrió primero, de modo que sobre el orden no tenemos opción: no hay marcas que desplazar. La condición uno se cumple; la dos no tiene sentido, y allí está la falla. En rojo: no es legal leer valores anteriores.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/contraejemplo.svg' | relative_url }}" alt="Wx1 y después Rx0, con el chequeo de las dos condiciones">
  <figcaption>
    <span class="figura-label">Figura</span>
    un contraejemplo: C₂ lee Rx0 después de que terminó Wx1; el orden respeta el tiempo real, pero no es legal, porque la lectura tendría que devolver 1
    <span class="figura-ref">notas pág. 2, fig. 3</span>
  </figcaption>
</figure>

Y si la escritura sucede primero y le sigue la lectura, ¿no está obligada esa lectura a leer la información nueva? Sí, y por eso ese sistema no es consistente: si nos lo presentaron como consistente, tenemos fundamentos sólidos para objetarlo. Pero en un sistema como el de la sección anterior, donde la advertencia se plantea desde el comienzo, eso simplemente significa que no es linealizable: que su consistencia es eventual y no fuerte. Puede ocurrir y lo admitimos, porque estamos leyendo de un follower desactualizado. La premisa es esa: si nos encontramos con esta situación, no estamos frente a un sistema con consistencia fuerte.

Vamos a usar la palabra linealizable, que es la formal, con un mapeo mental directo: linealizable equivale a consistencia fuerte, en el sentido de que todas las operaciones deben estar ordenadas. Y lo notable de los sistemas distribuidos es que muchas veces admitimos un sistema que no cumple esa condición porque igualmente resulta útil: vamos a ver que Zookeeper es útil sin esa propiedad.

---

## Ejemplos: historias linealizables y no linealizables

En los cuatro ejemplos que siguen vamos a ubicar esas marcas rojas en distintos lugares para determinar si es posible que el sistema sea fuertemente consistente. No son originales: figuran en los videos del MIT. Rehacerlos resulta útil igualmente, porque después de recorrerlos el criterio de las marcas rojas deja de ser una definición y se convierte en un procedimiento.

En los diagramas, cada línea representa un cliente. Y hay algo fácil de olvidar: lo que observamos es una visión global e hipotética, difícil de obtener de un sistema real. Si pudiéramos ver el sistema entero y lo que reciben todos los clientes al mismo tiempo —o si todos tuvieran un log y después se unificaran en uno solo—, entonces sí podría armarse un gráfico como estos y verificar si la ejecución fue consistente. Los diagramas son la herramienta de análisis, no algo observable desde adentro.

El primer ejemplo: un cliente envía `Wx1` y después `Wx2`; otro cliente lee y obtiene `Rx2`. Lo particular es que esa lectura queda levemente solapada con la escritura de `x = 2`, y vista así resulta extraña. Pero hay un orden posible. La primera escritura puede materializarse en cualquier momento de su segmento; no introduce diferencia. La clave está en la otra: `Wx2` debe ocurrir antes que la lectura, y puede, porque ambas se solapan. De izquierda a derecha, las tres marcas quedan `Wx1`, `Wx2`, `Rx2`.

El procedimiento mental es el mismo que vamos a emplear siempre: recorrer el tiempo de izquierda a derecha, ubicar las marcas rojas a medida que aparecen, y después examinar la secuencia y verificar si tiene orden lógico. Aquí lo tiene, y puede enunciarse casi en voz alta: escribimos uno, lo sobrescribimos con dos, y leímos dos. Es linealizable, y lo único que hubo que hacer fue asignar los puntos de ejecución.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-1.svg' | relative_url }}" alt="Historia del ejemplo 1">
  <figcaption>
    <span class="figura-label">Figura</span>
    el primer ejemplo: Wx1 y Wx2 consecutivos en C₁, y Rx2 en C₂, solapado con Wx2; las marcas dan el orden Wx1 → Wx2 → Rx2, y la historia es linealizable
    <span class="figura-ref">notas pág. 2, fig. 4</span>
  </figcaption>
</figure>

El segundo ejemplo tiene tres clientes. El primero escribió `Wx1` y después `Wx2`; un segundo leyó `Rx2` y un tercero leyó `Rx1`. Están dispuestos así deliberadamente, de manera simétrica, para que resulte llamativo: dos clientes casi al mismo tiempo leyeron valores distintos, en un sistema de consistencia fuerte. ¿Sería posible? Conviene intentar resolverlo antes de continuar. La respuesta es afirmativa, y el orden que lo justifica es el siguiente: la primera escritura se materializa en algún punto de su segmento, después la lectura del cliente que leyó uno, después la segunda escritura, y por último la lectura del que leyó dos. Nos queda `Wx1`, `Rx1`, `Wx2`, `Rx2`, y funciona: cada lectura devolvió el último valor escrito antes de su propia marca.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-2.svg' | relative_url }}" alt="Historia del ejemplo 2, con tres clientes">
  <figcaption>
    <span class="figura-label">Figura</span>
    el segundo ejemplo: con tres clientes, un Rx2 largo que cruza las dos escrituras y un Rx1 más corto; las marcas dan el orden Wx1 → Rx1 → Wx2 → Rx2, y la historia es linealizable
    <span class="figura-ref">notas pág. 3, fig. 1</span>
  </figcaption>
</figure>

Vamos a complicarlo un poco. El tercer ejemplo es parecido: arriba las mismas dos escrituras; abajo una lectura que obtuvo el dos, comenzando durante la primera escritura, y después otra que obtuvo `Rx1`. ¿Es linealizable? Aquí también la primera escritura puede ubicarse en cualquier lugar. La clave está en la otra: `Wx2` debe ocurrir siempre antes que `Rx2`. En el peor de los casos las ubicamos lo más próximas posible, para dejar el máximo de espacio libre a la derecha. Y entonces `Rx1` necesariamente viene después, todo lo cerca que se quiera pero después. Allí está el problema: la secuencia queda `Wx1`, `Wx2`, `Rx2` y solo al final `Rx1`, y no existe otra forma de acomodar las marcas. Esta historia no es linealizable.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-3.svg' | relative_url }}" alt="Historia del ejemplo 3">
  <figcaption>
    <span class="figura-label">Figura</span>
    el tercer ejemplo: Rx2 empieza durante Wx1 y después viene Rx1; aun con las marcas en el mejor lugar posible, el orden termina Wx1 → Wx2 → Rx2 → Rx1, esa última lectura no es legal y la historia no es linealizable
    <span class="figura-ref">notas pág. 3, fig. 2</span>
  </figcaption>
</figure>

El cuarto y último ejemplo tiene dos partes. Arriba `Wx1` y después, algo desplazado, `Wx2`, solapadas entre sí; abajo `Rx2` y después `Rx1`. Es deliberadamente contraintuitivo. ¿Es linealizable? También lo es. La forma de advertirlo es reordenar mentalmente: ubicando las dos marcas de arriba en un lugar y las dos de abajo en otro, se escribe `x = 2`, se lee `x = 2`, se escribe `x = 1` y se lee `x = 1`. Perfectamente válido.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-4.svg' | relative_url }}" alt="Historia del ejemplo 4">
  <figcaption>
    <span class="figura-label">Figura</span>
    el cuarto ejemplo: Wx0 y después Wx1 en C₁, Wx2 solapada en C₂, y C₃ que lee Rx2 y después Rx1; las marcas dan el orden Wx0 → Wx2 → Rx2 → Wx1 → Rx1, y la historia es linealizable
    <span class="figura-ref">notas pág. 3, fig. 3</span>
  </figcaption>
</figure>

Conviene admitir que el ejemplo es engañoso, y el equívoco está en los números elegidos: ¿por qué denominar `x = 2` a lo que en el resultado final aparece primero? Eso confunde, aunque la historia se transforme igualmente. Pero manteniendo la parte superior y modificando la inferior aparece la segunda parte del ejemplo: las mismas dos escrituras solapadas, y abajo las dos lecturas cruzadas, `Rx1` primero y `Rx2` después. El primer caso es linealizable y el segundo no. Cuesta un poco advertirlo, aunque la intuición debería ser suficiente: no hay forma de haber leído `Rx2`, después `Rx1`, y que además el cliente de arriba pueda volver a leer `Rx1`. Con las lecturas cruzadas, las marcas de los dos clientes inferiores se vuelven incompatibles, y eso invalida el esquema.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-07/ejemplo-4-lecturas-cruzadas.svg' | relative_url }}" alt="Historia del ejemplo 4 con las lecturas cruzadas">
  <figcaption>
    <span class="figura-label">Figura</span>
    el cuarto ejemplo con las lecturas cruzadas: las mismas escrituras, y C₄ que lee Rx1 y después Rx2, al revés que C₃; no hay forma de ubicar las marcas de los dos, y la historia no es linealizable
    <span class="figura-ref">notas pág. 3, fig. 3</span>
  </figcaption>
</figure>

En el curso del MIT presentan una demostración más matemática: si uno encuentra un orden que constituye un grafo y ese grafo tiene un ciclo, entonces no es linealizable. Es un criterio compacto y sirve para demostrarlo con rigor, pero no vamos a profundizar en él, porque excede el enfoque de la materia.

---
