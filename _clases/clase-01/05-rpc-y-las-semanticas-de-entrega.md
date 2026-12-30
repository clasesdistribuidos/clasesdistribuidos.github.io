---
title: "5. RPC y semánticas de entrega"
parent: "Clase 1 — Introducción, TCP/IP y RPC"
nav_order: 5
---

# 5. RPC y semánticas de entrega
{: .no_toc }

<details open markdown="block">
  <summary>En esta sección</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Remote procedure call

En el programa que le pregunta al depósito, los productos y las cantidades son cosa del ejemplo. Lo que no lo es, y que en cambio resulta prácticamente inevitable, es la terna de operaciones que aparece cada vez. Decir "siempre" sería demasiado, pero muy frecuentemente los canales de comunicación se van a usar de una forma muy particular: mandamos un mensaje, recibimos un mensaje, y lo deserializamos para saber qué contenido tiene. Eso se repite infinitas veces, cada vez que queramos que un componente se comunique con otro.

¿Y por qué vamos a estar haciendo eso una y otra vez? Porque esa secuencia se parece bastante a la forma que ya tenemos de llamar a un procedimiento. Cuando uno llama a un procedimiento, llama a una funcionalidad; esa funcionalidad hace algo y devuelve un valor. Son los parámetros que se le pasan, más el nombre del procedimiento, más la respuesta: exactamente las mismas tres piezas.

Eso es tan común que existe una solución general que se construye como una capa por encima de los sockets que va a ser la primitiva principal que vamos a usar durante toda la materia. Prácticamente nunca vamos a escribir sockets directamente: vamos a usar en cambio algo que se llama **remote procedure call**, o RPC. El estilo request-response es tan común que directamente recibió ese nombre propio. A veces no está del todo explícito que algo sea RPC, pero conceptualmente casi siempre termina siéndolo.

El origen de RPC está en los años ochenta, y responde otra vez a la ambición de agregar transparencia: querían que una llamada a un procedimiento local se pudiera reemplazar por una llamada a uno remoto, y que funcionara igual. Es exactamente la misma ambición que produjo el Network File System. RPC se sigue usando muchísimo, pero ya no se enfatiza tanto aquella transparencia, porque hay problemas que emergen de ahí.

¿Qué cambia respecto de lo que teníamos hasta ahora? Seguimos en la capa end to end, pero dentro de ella podemos imaginar a su vez dos capas. Arriba está la aplicación que uno escribe. Abajo está la capa de RPC, que le esconde a uno toda la interacción con los sockets. Más abajo todavía están los sockets, donde queda metida también la capa de transporte, y por debajo la red. Introducimos entonces una capa intermedia, y esa capa resuelve el problema de las comunicaciones.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/rpc-middleware-capas.svg' | relative_url }}" alt="La aplicación y la capa de RPC dentro de end to end, sobre los sockets y la red">
  <figcaption>
    <span class="figura-label">Figura</span>
    RPC como middleware: una capa entre la aplicación y los sockets, las dos dentro de la capa end to end, con la red por debajo
    <span class="figura-ref">pizarra pág. 15</span>
  </figcaption>
</figure>

Este es uno de los tantos ejemplos de lo que se suele llamar el **middleware** en los sistemas distribuidos, concepto que era muy popular en los años noventa y que ya está un poco en desuso. Conviene desambiguarla, porque quienes escriben aplicaciones con Node y Express también tienen middlewares, y no son los mismos. Aquí el middleware era más bien una capa intermedia, porque resuelve exclusivamente problemas de comunicación y de acceso a un sistema distribuido, y es lo que provee transparencia hasta cierto punto. El término, de todos modos, no termina de convencer: es tan amplio que no dice nada. Resulta preferible decir directamente que vamos a usar RPC como nuestro principal paradigma de comunicación entre componentes de nuestro sistema distribuido. Vamos a ver que en los papers que estudiaremos, la interfaz basada en RPC es prácticamente estándar.

El truco de RPC fue poder generar esa parte de manera reutilizable, de modo de no tener que programar nosotros mismos esa secuencia de tres operaciones cada vez. Queremos que lo que veamos tenga la interfaz de un procedimiento común, aunque por debajo esté ocurriendo algo completamente distinto.

La forma en que típicamente se hace esto, desde los ochenta hasta la actualidad, es mediante generación automática de código, en lo que se ha dado en llamar un **stub**. Un stub es una pieza que representa a la función, pero donde la función en realidad no está. Desde nuestro código de aplicación vamos a ver una función común, con todo el aspecto de una función común: en el ejemplo del depósito se va a llamar `consultar_stock`. Pero cuando la llamemos, y siendo que la implementación real vive en el servidor remoto, no vamos a estar llamando a esa implementación sino al stub: una especie de proxy, un sustituto que está ahí en el medio. Lo que ese stub hace es el marshalling de los parámetros: toma los parámetros y el nombre de la función, y se los manda por el socket a otro stub que está del otro lado. Ese segundo stub los desarma, los extrae, y es él quien termina llamando a la implementación real. La función hace lo que tiene que hacer y devuelve algo; el stub del servidor captura ese resultado y se lo devuelve al que había llamado. Es, en definitiva, un truco: pareciera que la función está implementada de este lado, y en realidad está del otro. La figura muestra ese recorrido con el servidor de tiempo, donde la función es `get_time` y lo que vuelve es la hora, pero es el mismo para cualquier función.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/rpc-stubs.svg' | relative_url }}" alt="Cliente y servicio, cada uno con su aplicación y su stub">
  <figcaption>
    <span class="figura-label">Figura</span>
    una llamada remota a través de los stubs: la llamada baja al stub del cliente, viaja como request y el stub del servicio se la entrega a la aplicación; la hora vuelve por el camino inverso, como response
    <span class="figura-ref">notas pág. 6 / pizarra pág. 16</span>
  </figcaption>
</figure>

En los ochenta se enfatizaba mucho que el engaño fuera total, igual que en el caso del NFS: quien llamaba a la función no sabía que vivía en otro lado. El modelo se sigue usando hoy, pero el cliente (y en particular el programador que desarrollo al cliente) sabe que está llamando a algo que vive en otro lugar. Más que una forma de esconder la distribución, es una forma de acceder a un servidor remoto sin tener que programar uno mismo el socket y el marshalling, que es la parte engorrosa, repetitiva y propensa a errores.

Así termina viéndose el código, sobre el mismo ejemplo del depósito, ahora escrito con stubs.

```python
import json
import socket

DEPOSITO = ("deposito", 9000)

# el programa
def faltantes(compra):
    return [producto for producto, cantidad in compra.items()
            if consultar_stock(producto) < cantidad]

# el stub del cliente
def consultar_stock(producto):
    pedido = {"funcion": "consultar_stock", "args": [producto]}
    s = socket.create_connection(DEPOSITO)
    with s, s.makefile("rwb") as canal:
        mensaje = json.dumps(pedido) + "\n"
        canal.write(mensaje.encode())
        canal.flush()
        respuesta = json.loads(canal.readline())
    if "error" in respuesta:
        raise RuntimeError(respuesta["error"])
    return respuesta["resultado"]
```

{: .fs-2 .text-grey-dk-000 }
Programa del local con stubs: `faltantes` llama a `consultar_stock` como a una función local, y el stub del cliente se ocupa de los mensajes.

```python
import json
import socket

STOCK = {"teclado": 12, "monitor": 3, "parlante": 0}

# la implementación
def consultar_stock(producto):
    return STOCK.get(producto, 0)

# el stub del servidor
FUNCIONES = {"consultar_stock": consultar_stock}

def ejecutar(pedido):
    funcion = FUNCIONES.get(pedido["funcion"])
    if funcion is None:
        return {"error": "función desconocida"}
    return {"resultado": funcion(*pedido["args"])}

def servir():
    puerta = socket.create_server(("", 9000))
    while True:
        s, _ = puerta.accept()
        with s, s.makefile("rwb") as canal:
            for linea in canal:
                respuesta = ejecutar(json.loads(linea))
                mensaje = json.dumps(respuesta) + "\n"
                canal.write(mensaje.encode())
                canal.flush()
```

{: .fs-2 .text-grey-dk-000 }
Programa del depósito con stubs: la implementación de `consultar_stock` es una función común, y el stub del servidor recibe el pedido, busca la función por su nombre, la llama y manda el resultado.

Comparadas las dos versiones, lo que antes era una función que en el medio tenía que mandar, esperar y convertir ahora se ve como si fuera una llamada local. `faltantes` es una función común y corriente, que compara lo que le devuelve otra función con la cantidad que necesita. Todo lo que antes estaba a la vista —el `write`, el `readline`, la conversión— quedó encapsulado en el `consultar_stock` del cliente, que es el stub: tiene el nombre y los parámetros de la función remota, pero adentro no hay ningún inventario. Hasta el error que contesta el servidor sale de ahí convertido en una excepción, que es como falla una función local. El stub abre una conexión por llamada, para no complicar el ejemplo; uno de verdad la reutilizaría.

Del otro lado ocurre lo simétrico. El `consultar_stock` del servidor es la implementación real, y no se entera de que quien la llama está en otra máquina. De eso se ocupa el stub del servidor: `servir` recibe los pedidos y manda las respuestas, y `ejecutar` busca en una tabla la función que corresponde a ese nombre y la llama con los parámetros que venían en el mensaje. Nada de eso habla de productos ni de depósitos: para ofrecer otra función alcanza con escribirla y agregarla a la tabla.

Alguien tiene que escribir esos stubs, y si hubiera que escribirlos a mano para cada función, buena parte de la ganancia se perdería. La clave, y lo que hace que RPC sea usable en la práctica, es que los stubs se generan automáticamente.

## Caso de estudio: gRPC

El ejemplo concreto va a ser la forma en que lo implementa Google en el lenguaje Go. La herramienta se llama **gRPC**. Uno tiende a leer la G como la inicial de Google, que efectivamente es quien lo inventó, pero el propio proyecto se encarga de desmentirlo: la sigla se lee como *gRPC Remote Procedure Calls*, en una definición recursiva, y la G cambia de significado en cada versión que publican.

{: .nota }
> El repositorio del proyecto mantiene el archivo `doc/g_stands_for.md` con la lista completa: en la versión 1.0 la G era por *gRPC*, en la 1.1 por *good*, en la 1.2 por *green*, en la 1.3 por *gentle*, y así sucesivamente.

Tanto el programa del cliente como el del servidor tienen sus particularidades, pero lo más llamativo aparece antes que los dos. La especificación del protocolo no vive adentro del código: va en un archivo aparte, que en este ejemplo, donde volvemos al servidor de tiempo, se llama `time.proto`. Ahí adentro se define un **servicio** —así se llama—, con el nombre que uno quiera, y dentro de ese servicio el nombre de cada función que se quiera poder ejecutar, junto con el tipo de lo que recibe y el tipo de lo que devuelve. En este caso el pedido no lleva ningún parámetro, porque es simplemente un get; y la respuesta lleva justamente el tiempo. Ese archivo es lo que une todo con todo.

<figure class="figura figura-codigo">
  <figcaption>
    <span class="figura-label">Código pendiente</span>
    el archivo time.proto con la definición del servicio, y los programas de cliente y servidor en Go que usan los stubs generados
  </figcaption>
</figure>

Hasta aquí no hay una sola línea de código Go. El `.proto` no es un programa, es una especificación, y una especificación no se ejecuta. Por eso, en algún momento hay que llamar a una herramienta especial que tome ese archivo y lo transforme en código Go propiamente dicho; en el ejemplo eso se dispara con un `make gen`. Y de esa herramienta hay una implementación para cada lenguaje: del mismo `time.proto` se puede generar código Go, código C o código Java.

Al ejecutar ese comando aparece un archivo nuevo. Lo primero que dice, en su primera línea, es que es código generado por gRPC y que no hay que modificarlo, porque cualquier cambio se pierde y puede romper el sistema. No tiene mucho sentido leer sus detalles —ni siquiera resulta cómodo navegarlo—, pero sí importa saber qué es: ese archivo es el stub, una biblioteca que generamos nosotros mismos y que implementa la especificación que definimos en el `.proto`.

Del lado del cliente, entonces, lo que hay que hacer es importar ese código generado, abrir una conexión con el servidor y, con esa conexión, generar un objeto cliente. Después se llama al método y con eso alcanza: a partir de ese momento uno se despreocupa del resto, el objeto responde, se conecta internamente con el remoto y resuelve el resto.

El servidor es un poco más complicado. Ahí hay que implementar esas funciones, las que declaramos en el `.proto`, y después pasárselas de alguna forma al código generado. Como Go no tiene clases, las implementaciones se meten en un **struct**, y ese struct se le pasa a `RegisterTimeServiceServer`, que también es código generado. Es la operación simétrica a la del cliente: al stub se le conectan las cosas implementadas por nosotros.

Lo que hay que escribir uno mismo son tres piezas: el `time.proto`, que define la interfaz; el código principal del cliente; y el código principal del servidor. Toda la parte tediosa —usar el socket, serializar y deserializar— la resuelve automáticamente gRPC, y ese reparto es el punto de todo esto.

## Disgresión: REST

¿Por qué usaríamos RPC, con todo este aparato encima, y no REST, más allá de la diferencia de velocidad? Lo primero es desarmar la premisa, porque la velocidad no es el problema aquí: REST se podría usar tranquilamente.

La diferencia real es otra. REST es mucho más rígido, en el sentido de que no permite definir métodos propios. En REST hay básicamente cuatro o cinco métodos (`GET`, `POST`, `PUT`, `DELETE`, etc), y sobre eso hay que construir algunos paths que representen las operaciones que uno puede hacer. Eso viene bien cuando lo que tenemos está implementado sobre un servidor HTTP que no podemos modificar demasiado. Pero cuando tenemos control sobre todos los nodos del sistema resulta mucho más claro, semántica y conceptualmente, hacerlo con un framework de RPC directamente, y no construir un mecanismo de RPC sobre REST.

Supongamos que queramos iniciar una máquina. En REST eso típicamente se resuelve con un `POST` y un path, con el método por un lado y el path por otro; con RPC uno simplemente lo diseña como si fuera una función normal, y encima la puede documentar como tal.

Hay además una ventaja técnica menor que según el caso tendrá mayor o menor peso: como gRPC es binario, tiene el beneficio de ser más compacto y en consecuencia más rápido. Pero no diríamos que la velocidad es el argumento: a menos que haya que enviar grandes volúmenes de datos por la red, no se nota. Lo importante está a nivel del programador. No hace falta pensar cómo adaptar cada operación a lo que sería una interfaz REST: directamente se escribe el servicio, se escribe la interfaz como uno la quiere escribir. Y esas son procedimientos, que son mucho más flexibles que los métodos que ofrece REST.

Más allá de estas cuestiones con REST vamos a comprobar que se suele poder hacer lo mismo, pero forzando un poco la semántica: por ejemplo si la operación es un verbo (que no es de los que vienen en la especificación REST) vamos a tener que construirlo a partir de uno de los verbos existentes. El verbo de "encender máquina virtual" por ejemplo se va a traducir a alguna variación de `POST` a pesar de que no se está posteando nada.

Y sin embargo, como en la práctica hay margen para la flexibilidad, muchas veces se usa REST de todos modos, porque es más conveniente: porque ya tenemos un servidor HTTP y no queremos instalarle encima uno de gRPC. En particular se usa mucho cuando la comunicación va a través de internet. En un Chrome no podemos instalarle un stub generado por nosotros apuntando a un servidor remoto; REST es más fácil, porque el browser ya implementa directamente ese protocolo. Ahí está, dicho al revés, la dificultad de gRPC: el cliente tiene que generar la biblioteca, insertarla con los mecanismos del lenguaje y compilarla.

## Límites de la transparencia en RPC

Si bien en los ochenta se pretendía que una llamada remota fuera completamente transparente, no puede serlo, y hay dos razones. Es el mismo fracaso de ambición del Network File System.

La primera es breve y casi obvia: hay más latencia. No es lo mismo llamar a un procedimiento local que a uno que está en otra máquina, y son los mismos problemas que ya enumeramos.

La segunda es la importante. Aparecen nuevas formas de falla: las cosas pueden fallar de otra manera. Normalmente, cuando uno llama a un procedimiento, si algo falla, falla en el procedimiento. Aquí, en cambio, puede fallar de una forma muy molesta.

Normalmente uno hace el request y el otro le responde. Pero pueden pasar varias cosas. Una es que el request no llegue al servidor de destino. La otra es que llegue, pero que no llegue la respuesta de vuelta. Una se rompe cuando estamos mandando; la otra se rompe cuando el otro está respondiendo.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/fallas-rpc-no-response.svg' | relative_url }}" alt="Diagrama de tiempo de las dos fallas: el request que no llega y la respuesta que no vuelve">
  <figcaption>
    <span class="figura-label">Figura</span>
    las dos formas en que falla una llamada remota: el request no llega al servidor, o llega, se ejecuta y se pierde la respuesta; desde el cliente las dos se ven igual, una espera sin respuesta hasta el timeout
    <span class="figura-ref">notas pág. 6 / pizarra pág. 17</span>
  </figcaption>
</figure>

Parece una sutileza, pero no lo es, porque desde nuestro punto de vista —somos el cliente— no hay una forma fácil de diferenciar una de la otra. En los dos casos observamos exactamente lo mismo: mandamos un request y no nos llegó nada. Puede ser que nunca haya llegado al servidor; o que sí haya llegado, que se haya ejecutado allá (bien o mal, eso tampoco lo sabemos) y que lo que falló haya sido la respuesta.

Más allá de si la operación funcionó o falló del otro lado, estos son problemas del enlace, de la capa de comunicación. Y no alcanza con elegir bien la capa de transporte. Incluso con TCP, que garantiza la entrega, puede fallar la conexión, se nos puede romper el socket y desconectarse. Y entonces no sabemos si lo que queríamos hacer llegó y se terminó ejecutando, o si nunca llegó.

A esta altura uno ya estará pensando formas de solucionarlo. De eso se trata lo que viene.

## Semánticas de entrega

Esa imposibilidad de distinguir un request que se perdió de una respuesta que se perdió es la que da lugar a lo que vamos a llamar **semánticas de entrega**. Hay tres, básicamente, y lo que las distingue es qué podemos afirmar cuando la llamada termina.

{: .nota }
> La clasificación viene de la literatura fundacional de RPC. La primera taxonomía sistemática está en la tesis doctoral de Bruce Jay Nelson, *Remote Procedure Call* (Carnegie Mellon, 1981; publicada también como informe de Xerox PARC, CSL-81-9), cuya sección 2.2.2 se titula justamente "Call Semantics" y enumera bastante más de tres casos: *exactly-once*, *last-one*, *last-of-many*, *at-least-once*, *crash semantics*. Un trabajo paralelo de Alfred Spector, *Performing remote operations efficiently on a local computer network* (CACM 25(4), 1982), llegaba a distinciones parecidas del lado de los mensajes. La reducción a los tres nombres que usamos acá es la que hacen Saltzer y Kaashoek en el capítulo 4 del libro que seguimos. Vale la pena notar que Nelson perseguía *exactly-once* por la misma ambición de transparencia que produjo el Network File System, y que la implementación real que hizo después con Andrew Birrell en Xerox —*Implementing Remote Procedure Calls*, ACM TOCS 2(1), 1984— terminó ofreciendo garantías más débiles.

La primera se llama **at-least-once**, al menos una vez. El escenario es el mismo diagrama anterior: del lado del cliente, la aplicación arriba y el stub abajo; del lado del servidor, el stub abajo y la aplicación arriba. Una forma de recuperarse ante ese tipo de problemas —siempre desde la perspectiva del cliente, que mandó algo y no está obteniendo respuesta— es hacer **retry**. Y lo hace el stub automáticamente: la capa de gRPC manda un request, no recibe respuesta, lo vuelve a mandar, y así insiste hasta que el otro responde.

Para seguir lo que pasa conviene cambiar de dibujo y pasar a un diagrama de tiempo. Cada recuadro es una máquina, el cliente a la izquierda y el servidor a la derecha, y adentro de cada una están los mismos dos pisos de antes, la aplicación y el stub, ahora como líneas verticales punteadas. El tiempo corre hacia abajo, así que una flecha inclinada es un mensaje que tarda en llegar: llena si es un pedido, punteada si es una respuesta, y la cruz marca el mensaje que se perdió en el camino. El punto sobre la aplicación del servidor es el momento en que la operación efectivamente se ejecuta. En este diagrama y en los dos que siguen, la aplicación del cliente hace el mismo pedido, `add(200)`, que suma 200 a una cuenta; lo que cambia de una semántica a otra es cuántas veces termina ejecutándose.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/at-least-once.svg' | relative_url }}" alt="Diagrama de tiempo de at-least-once: tres reintentos y tres ejecuciones en el servidor">
  <figcaption>
    <span class="figura-label">Figura</span>
    at-least-once: se pierden las respuestas y el stub reintenta después de cada timeout; los tres pedidos llegan, y la aplicación del servidor suma tres veces
    <span class="figura-ref">notas pág. 7 / pizarra pág. 17</span>
  </figcaption>
</figure>

Todo esto ocurre a nivel de la capa de gRPC. Cuando uno compila la biblioteca tiene que saber qué comportamiento va a tener, si va a hacer retries o no, porque a fuerza de insistir el pedido termina pasando eventualmente. Quizá pase un tiempo y, después de un timeout, el stub desista y avise que no pudo entregar el pedido. Pero en principio, una forma de recuperarse es esa: insistir.

¿Cuál es el problema que introduce el retry? Que el servidor tiene que estar preparado para que un mensaje pensado para hacer un pedido le llegue múltiples veces. Y hay una observación fina: si bien TCP es un canal confiable, cuando hacemos retry la duplicación la estamos introduciendo nosotros, desde el lado del cliente. No es la red la que está duplicando.

El razonamiento hay que seguirlo hasta arriba de todo, hasta la aplicación, porque es ahí donde se paga la cuenta. Si le mandamos muchos requests y se van perdiendo en el camino, no llegan. Pero si lo que estaba fallando eran las respuestas, entonces todos esos retries sí le llegaron al servidor, y eso se traduce en que el stub le entrega varias veces el mismo mensaje a la aplicación que tiene arriba. Esa aplicación tiene que poder soportar que un mensaje le llegue muchas veces y seguir funcionando bien.

Eso quiere decir que la operación tiene que ser **idempotente**. Una operación idempotente es, básicamente, una que si se ejecuta una vez, o dos, o mil veces, da el mismo resultado.

El ejemplo típico es borrar un archivo, aunque mirado con cuidado hay que afinarlo. Si uno hace un delete de un archivo que no existe y eso devuelve un error, técnicamente no es idempotente: la primera vez funciona y la segunda devuelve error. No rompe nada, pero no es exactamente lo mismo. Ahora bien, si el delete no falla cuando no encuentra el archivo, y teniendo en cuenta que su objetivo es en definitiva que ese archivo no exista más, entonces sí tenemos una operación idempotente de verdad: un cliente puede mandar delete catorce veces y no pasa nada.

El anti-ejemplo es una transacción bancaria. Supongamos que alguien nos transfiere doscientos mil pesos y que el sistema funciona mal y reintenta la operación. Entonces, en vez de acreditarnos doscientos mil pesos, genera dinero de la nada y termina acreditándonos un millón. Ese millón, además, dice exactamente cuántas veces se ejecutó la operación: cinco. El stub reintentó cuatro veces sobre un pedido que ya había llegado, y cada reintento sumó doscientos mil pesos que nadie transfirió. Sumar a una cuenta, obviamente, no es una operación idempotente. Lo importante es que estamos ante una propiedad de la capa de gRPC, y hay que saber cuál es para poder diseñar correctamente lo que va arriba.

La segunda forma de resolver el problema se llama **at-most-once**, a lo sumo una vez, y es mucho más simple que su nombre. El esquema es el mismo: se manda el pedido, falla por lo que sea, no se obtiene respuesta, y no se reintenta. Es, simplemente, decir "no retry".

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/at-most-once.svg' | relative_url }}" alt="Diagrama de tiempo de at-most-once: un solo envío y un error para el cliente">
  <figcaption>
    <span class="figura-label">Figura</span>
    at-most-once: el pedido sale una sola vez, se ejecuta y se pierde la respuesta; el stub no reintenta y le devuelve un error a la aplicación, que no sabe si la operación se hizo o no
    <span class="figura-ref">notas pág. 7 / pizarra pág. 17</span>
  </figcaption>
</figure>

Por qué se llama así merece un poco de cuidado, porque el nombre describe lo que podemos afirmar y no lo que hacemos. Si el stub responde OK, tenemos la seguridad de que el servidor lo ejecutó una sola vez, y nada más que una vez. Si el stub responde un error de comunicación, en cambio, no podemos garantizar nada: puede que se haya ejecutado una vez, o cero veces. El error no nos dice nada; el OK sí. De ahí el "a lo sumo": nunca más de una vez, quizá ninguna.

¿Y qué se hace entonces cuando llega un error de comunicación? Se puede hacer un retry, pero a nivel de la aplicación: la aplicación se lo vuelve a pasar al stub, y entre las dos aplicaciones se entienden en que eso es un retry y lo manejan como corresponda. La capa del stub, por su parte, no asume nada.

Todo esto en general no es tan difícil, pero tampoco es tan automático como parece, y hay aquí una sutileza. Si la comunicación de abajo fuera UDP, la red misma podría duplicar mensajes, y podría llegar varias veces el mismo mensaje y ejecutarse varias veces, sin que nadie del lado del cliente haya reintentado nada. Por eso con UDP no se puede implementar at-most-once: aquí hay que usar TCP. Es exactamente la decisión que tomábamos al principio, cuando armábamos el socket en C y elegíamos `SOCK_STREAM` y no `SOCK_DGRAM`. Ahí parecía una flag más; aquí se ve para qué servía. Es el ejemplo que habíamos prometido de por qué el diseñador de un sistema distribuido tiene que conocer la capa de transporte, y decidirla.

Sobre gRPC, todo indica que esta es la semántica que trae por defecto: intenta mandar el pedido una vez y, a menos que uno lo configure, no hace retry automáticamente. Los retries hay que hacerlos de forma controlada. At-least-once, del otro lado, es algo que se activa.

{: .nota }
> Efectivamente, en gRPC los reintentos vienen deshabilitados y se habilitan declarando una `retryPolicy` en la configuración del servicio, donde se fijan la cantidad máxima de intentos, los tiempos de espera entre uno y otro y los códigos de estado que ameritan reintentar.

Queda la tercera, **exactly-once**, exactamente una vez, que es la más simple de enunciar y ni siquiera necesita dibujo. Si el stub responde OK, se ejecutó una vez y nada más que una vez. Si el stub responde error, tenemos la seguridad de que no se ejecutó ninguna vez.

Exactly-once: es el caso ideal, y por lo tanto es imposible. Imposible en sentido estricto. Podemos aproximarnos bastante, y de hecho es lo que se hace en general, usando las dos semánticas anteriores y algunos trucos. Pero nunca lo vamos a poder garantizar en un sentido estricto. La razón es la separación física de las máquinas: uno le manda un request a la otra máquina y, en ese instante, el data center sufre una falla catastrófica. La operación se ejecutó, pero nunca vamos a obtener la respuesta, así que no podemos garantizar nada. Si el otro no responde, no hay exactly-once posible.

{: .nota }
> Por eso Martin Kleppmann escribe que a este principio "se lo conoce como exactly-once semantics, aunque **effectively-once** sería un término más descriptivo". El argumento es el mismo que estamos por hacer: reintentar significa que un pedido puede llegar y procesarse muchas veces, y lo único que se consigue que ocurra una sola vez es el efecto observable. El nombre es casi una receta: *effectively-once* es lo que se obtiene combinando at-least-once con operaciones idempotentes. Es literalmente lo que hacemos en lo que sigue con el idempotency id. Kleppmann, *Designing Data-Intensive Applications*, O'Reilly, 2017, cap. 11.

Ahora bien, esos casos son poco frecuentes, así que en general se puede lograr algo suficientemente parecido. Una forma es apoyarse en at-least-once y, si la función del servidor no es idempotente por naturaleza —una transacción, por ejemplo—, introducirle la idempotencia nosotros.

El ejemplo concreto de cómo se hace eso (que es una de las tantas formas que hay) es el siguiente. A nivel de la aplicación, y sobre una capa de abajo que es at-least-once, mandamos el request con la operación (digamos, agregar dinero) y con la suma, y le agregamos un tercer campo: un número generado que se llama **idempotency id**.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/idempotencia.svg' | relative_url }}" alt="Diagrama de tiempo con idempotency id: tres pedidos con el mismo id y una sola ejecución">
  <figcaption>
    <span class="figura-label">Figura</span>
    idempotencia sobre at-least-once: los reintentos llevan el mismo idempotency id, y la aplicación del servidor ejecuta el primero, guarda el id y descarta las copias que llegan después
    <span class="figura-ref">pizarra pág. 18</span>
  </figcaption>
</figure>

La mecánica es esta. La aplicación le manda el pedido a la capa de abajo, y esa capa se lo manda al otro las veces que quiera; hace muchísimos retries. El servidor puede recibir el mismo mensaje muchas veces, igual que antes. Pero la aplicación del servidor mantiene un **storage persistente** de esos idempotency ids. Entonces, si recibe varias veces un mensaje con el mismo idempotency id —y siempre va a ser el mismo, porque quien está haciendo los retries es la capa de abajo, sobre el mismo pedido original—, ejecuta uno e ignora todos los demás.

Esos retries, además, los podemos hacer nosotros mismos, mandando el mismo mensaje varias veces con el mismo idempotency id. No hace falta que la capa de abajo sea at-least-once: puede ser la otra semántica, y los retries los hace la aplicación directamente.

Eventualmente el pedido pasa. Y cuando pasa sabemos que, a pesar de haber mandado muchos requests y de no haber obtenido respuesta, si llegaron todos y se procesaron todos, la operación se ejecutó una sola vez, porque la aplicación se encargó de no ejecutar varias veces lo mismo. Es una de las técnicas que se usan para volver idempotente una operación que no lo es, valiéndose de un storage persistente. Y esta clase de técnicas es lo que vamos a ver durante el resto de la materia.
