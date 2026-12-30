---
title: "3. Organización cliente-servidor"
parent: "Clase 1 — Introducción, TCP/IP y RPC"
nav_order: 3
---

# 3. Organización cliente-servidor

Cambiamos ahora de tema y pasamos a algo mucho más concreto: la organización cliente-servidor. Muchas veces la vamos a llamar cliente-servicio, que es como la nombra el libro de Saltzer y Kaashoek, para diferenciarla un poco de la noción de cliente y servidor a nivel de sockets. 

Lo primero es dejar de pensar en TCP/IP: esto es distinto. El énfasis, en esta organización, está puesto en otra parte: en que hay una asimetría entre estos dos nodos. El cliente sigue siendo el que inicia la comunicación, es cierto, pero la definición que nos interesa es más semántica, casi filosófica: no es el cliente porque inicie la conexión TCP, sino porque es el que *necesita algo* que le puede proveer el servicio del otro lado. Y el servidor le responde.

Esos dos mensajes tienen nombre propio, y son términos que van a reaparecer a lo largo de la materia: el mensaje que el cliente le manda al servidor se llama **request**; el mensaje con el que el servidor le contesta se llama **response**. Las definiciones no son tan estrictas: no necesariamente tiene que haber siempre un response con contenido, y a veces es apenas un "okay, lo recibí".

La diferencia con el cliente y el servidor de TCP es sutil, y por eso mismo puede resultar confusa. El cliente de TCP es el mismo cliente del que estamos hablando ahora, y el servidor de TCP es el mismo servidor: no estamos apuntando a otras máquinas ni a otros roles. Lo que se agrega es la asimetría.

La asimetría se ve mejor por contraste con los sistemas peer to peer, donde todos son compañeros entre sí, todos comparten información y a lo sumo alguno obtiene temporalmente un rol. El ejemplo es Raft, un protocolo esencialmente peer to peer: todos los nodos pueden actuar de cualquier cosa, y ninguno tiene información más privilegiada. En cliente-servidor la situación es distinta: el servidor tiene algo y el cliente tiene otra cosa.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/cliente-servicio-p2p.svg' | relative_url }}" alt="Cliente y servicio unidos por request y response; al lado, tres nodos peer to peer">
  <figcaption>
    <span class="figura-label">Figura</span>
    cliente-servicio frente a peer to peer: de un lado, un cliente que pide y un servicio que responde; del otro, tres pares iguales que se hablan en todos los sentidos
    <span class="figura-ref">notas pág. 4 / pizarra pág. 11</span>
  </figcaption>
</figure>

Un ejemplo pequeño alcanza para ver la mecánica completa, y de paso introduce una convención de dibujo que vamos a usar varias veces: el diagrama de tiempo. El tiempo va de arriba hacia abajo, hay una línea para la máquina cliente y otra para el servidor, y los mensajes se representan con flechas.

El servicio del ejemplo es un servidor de tiempo: lo único que hace es decir la hora que es. Cabe preguntarse por qué un cliente le preguntaría eso a otra máquina en lugar de mirar su propio reloj, y la respuesta es que no confía en su reloj y quiere un reloj global.

El cliente quiere calcular cuánto tarda la ejecución de una función. La secuencia es esta: manda un `get time` y el servidor le responde con el tiempo; ejecuta la función; vuelve a mandar un `get time` y el servidor le responde de nuevo; y hace la resta. Eso le da la duración de la función, más un pequeño excedente que para el ejemplo no importa.

{: .nota }
> El ejemplo de medir una función con un servidor de tiempo es de {% include cita.html id="saltzer-2009" corta=true %}, cap. 4.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/servidor-de-tiempo.svg' | relative_url }}" alt="Diagrama de tiempo del servidor de tiempo, con sus dos get time">
  <figcaption>
    <span class="figura-label">Figura</span>
    medir cuánto tarda una función con un servidor de tiempo: el cliente pide la hora antes y después de ejecutarla, y la duración es la resta de las dos respuestas
    <span class="figura-ref">notas pág. 4 / pizarra pág. 13</span>
  </figcaption>
</figure>

Implementarlo en abstracto no lleva mucho: alcanza con un pseudocódigo que después podría escribirse en cualquier lenguaje.

```text
 1  medir(funcion):
 2      send(canal, marshal("get_time", "ms"))
 3      inicio = unmarshal(receive(canal))
 4      funcion()
 5      send(canal, marshal("get_time", "ms"))
 6      fin = unmarshal(receive(canal))
 7      return fin - inicio
```

{: .fs-2 .text-grey-dk-000 }
Programa del cliente: mide cuánto tarda `funcion` pidiéndole la hora al servicio de tiempo antes y después de llamarla.

```text
 8  servicio_de_tiempo():
 9      while true:
10          operacion, unidad = unmarshal(receive(canal))
11          if operacion != "get_time" or unidad not in UNIDADES:
12              respuesta = "pedido inválido"
13          else:
14              respuesta = leer_reloj(unidad)
15          send(canal, marshal(respuesta))
```

{: .fs-2 .text-grey-dk-000 }
Programa del servicio de tiempo: un bucle que recibe pedidos, valida la operación y la unidad, y contesta con la hora o con un error.

Del lado del cliente, la línea 2 es la función del socket: `send`, que recibe dos cosas. La primera es el nombre del canal, que en la práctica sería un file descriptor. La segunda es el mensaje que lleva adentro el nombre de la función que queremos ejecutar del otro lado, `"get_time"`. Lo acompaña un parámetro, la unidad en la que pedimos el tiempo, y el servicio la valida: la línea 11 exige que la operación sea la que espera y que la unidad sea una de las que conoce, y si algo de eso falla contesta `"pedido inválido"`.

Después de mandar hay que quedarse a la espera de la respuesta, y eso es el `receive` de la línea 3, que sería un `read` del socket. Y cuando llega todavía falta el `unmarshal` de la misma línea: hacer una conversión. Esos bytes hay que transformarlos en un tiempo, en algo con lo que el programa pueda operar, que aquí significa poder restarlo. Vale la pena enfatizar las tres, porque se repiten siempre:

1. Hubo que mandar un mensaje
1. Hubo que quedarse esperando la respuesta
1. Hubo que convertir lo que llegó.

Toda esa secuencia hay que repetirla, entera, para la segunda medición. Las líneas 5 y 6 son idénticas a las 2 y 3, y lo único que cambia es dónde se guarda el resultado.

Esa función de conversión que aparece cuatro veces en un programa tan corto tiene nombre propio: en la jerga se lo suele llamar *marshalling*, y también serializar. Consiste en tomar un objeto de más alto nivel —un struct, un objeto, prácticamente cualquier estructura del lenguaje— y transformarlo en un stream de bytes. La razón es la que ya conocemos: por los sockets uno manda bytes, como si fuera un archivo. Del otro lado se recorre el camino inverso y se reconstruye algo que el programa pueda usar, que es lo que hacen las llamadas a `unmarshal`.

---
