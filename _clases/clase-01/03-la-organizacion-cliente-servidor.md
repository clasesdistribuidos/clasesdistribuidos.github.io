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

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-01/servidor-de-tiempo.svg' | relative_url }}" alt="Diagrama de tiempo del servidor de tiempo, con sus dos get time">
  <figcaption>
    <span class="figura-label">Figura</span>
    medir cuánto tarda una función con un servidor de tiempo: el cliente pide la hora antes y después de ejecutarla, y la duración es la resta de las dos respuestas
    <span class="figura-ref">notas pág. 4 / pizarra pág. 13</span>
  </figcaption>
</figure>

Para ver cómo se escribe todo esto cambiemos de servicio, por uno en el que la asimetría sea más evidente. Una cadena de locales tiene un solo depósito, y el inventario vive en un servidor del depósito: cuántas unidades quedan de cada producto lo sabe él y nadie más. Antes de confirmar una compra, el programa del local necesita averiguar qué productos no alcanzan, y no tiene otra forma de hacerlo que preguntar. En Python, y directamente sobre los sockets, el cliente queda así.

```python
import json
import socket

DEPOSITO = ("deposito", 9000)

def faltantes(compra):
    faltan = []
    s = socket.create_connection(DEPOSITO)
    with s, s.makefile("rwb") as canal:
        for producto, cantidad in compra.items():
            pedido = {"op": "consultar_stock",
                      "producto": producto}
            mensaje = json.dumps(pedido) + "\n"
            canal.write(mensaje.encode())
            canal.flush()
            respuesta = json.loads(canal.readline())
            if respuesta["unidades"] < cantidad:
                faltan.append(producto)
    return faltan
```

{: .fs-2 .text-grey-dk-000 }
Programa del local: por cada producto de la compra le pregunta al depósito cuántas unidades quedan, y devuelve los que no alcanzan.

```python
import json
import socket

STOCK = {"teclado": 12, "monitor": 3, "parlante": 0}

def servir_deposito():
    puerta = socket.create_server(("", 9000))
    while True:
        s, _ = puerta.accept()
        with s, s.makefile("rwb") as canal:
            for linea in canal:
                pedido = json.loads(linea)
                if pedido["op"] != "consultar_stock":
                    respuesta = {"error": "operación desconocida"}
                else:
                    unidades = STOCK.get(pedido["producto"], 0)
                    respuesta = {"unidades": unidades}
                mensaje = json.dumps(respuesta) + "\n"
                canal.write(mensaje.encode())
                canal.flush()
```

{: .fs-2 .text-grey-dk-000 }
Programa del depósito: un bucle que recibe pedidos, revisa que la operación exista y contesta con las unidades que quedan o con un error.

Del lado del cliente, `faltantes` abre la conexión y recorre la compra. El `canal` es el socket visto como un archivo, en el que se puede escribir y del que se puede leer, y por cada producto lo primero que hacemos es mandar un mensaje con `canal.write`. El `flush` que le sigue es para que salga en ese momento y no se quede esperando en un buffer. El mensaje lleva adentro el nombre de lo que queremos ejecutar del otro lado, `consultar_stock`, y lo acompaña un parámetro, el producto. Termina con un fin de línea porque TCP entrega un stream de bytes, sin marcas que digan dónde termina un mensaje y empieza el siguiente, así que esa marca la tenemos que poner nosotros: un mensaje por línea.

Después de mandar hay que quedarse a la espera de la respuesta, y eso es `canal.readline`, que no vuelve hasta que llega una línea entera. Y cuando llega todavía falta hacer una conversión, que es lo que hace `json.loads`: esos bytes hay que transformarlos en algo con lo que el programa pueda operar, que aquí significa poder comparar las unidades que quedan con las que pide la compra. Vale la pena enfatizar las tres, porque se repiten siempre: 
1. Hubo que mandar un mensaje
1. Hubo que quedarse esperando la respuesta
1. Hubo que convertir lo que llegó.

Del lado del servidor está la contracara. `servir_deposito` es un bucle que no termina nunca: acepta a un cliente, lee sus pedidos de a uno, los convierte, y mira qué operación le están pidiendo antes de hacer nada, porque del otro lado de un socket puede llegar cualquier cosa. Si no la conoce contesta un error, y si la conoce busca el producto en su inventario y contesta las unidades que quedan.

En este ejemplo la secuencia del cliente está escrita una sola vez porque hay una sola operación. Si el depósito ofreciera otra, reservar unidades, por ejemplo, habría que escribirla entera de nuevo: mandar, esperar y convertir, casi con las mismas líneas, y lo único que cambiaría es qué se manda y qué se hace con lo que vuelve.

Esa conversión, que aparece en los dos programas y en los dos sentidos, tiene nombre propio: en la jerga se la suele llamar *marshalling*, y también serializar. Consiste en tomar un objeto de más alto nivel —un struct, un objeto, prácticamente cualquier estructura del lenguaje— y transformarlo en un stream de bytes, que es lo que hacen `json.dumps` y `encode`. La razón es la que ya conocemos: por los sockets uno manda bytes, como si fuera un archivo. Del otro lado se recorre el camino inverso y se reconstruye algo que el programa pueda usar, que es lo que hace `json.loads`.

---
