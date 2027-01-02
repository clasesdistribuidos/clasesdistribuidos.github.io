---
title: "6. DynamoDB: modelo de datos y arquitectura"
parent: "Clase 9 — Dynamo II y DynamoDB"
nav_order: 6
---

# 6. DynamoDB: modelo de datos y arquitectura
{: .no_toc }

<details open markdown="block">
  <summary>En esta sección</summary>
  {: .text-delta }
- TOC
{:toc}
</details>


## Relación entre Dynamo y DynamoDB

La historia explica buena parte de lo que sigue. Las bases no relacionales se habían puesto de moda, y Amazon quiso hacer una en la nube. No fue la primera: antes estuvo SimpleDB, y DynamoDB surge de juntar su facilidad de uso con los objetivos de Dynamo, escalar de a poco y responder en un tiempo predecible. Y ese es el punto importante, antes que ningún otro: de la arquitectura de Dynamo, DynamoDB no conserva casi nada.

¿Por qué se llama así, entonces? Por marketing. El paper de Dynamo tuvo enorme repercusión en 2007: se lo discutía en blogs y en Twitter, junto con los de MapReduce y Google File System; eran los tres papers de moda. Capitalizando esa publicidad, al sucesor de SimpleDB lo llamaron DynamoDB, para vender más. El propio paper lo dice: comparte con Dynamo casi todo el nombre y poco de la arquitectura.

Cuando veamos la arquitectura vamos a comprobar que no tiene prácticamente nada que ver con la que estudiamos. Conserva la idea general de Dynamo, y nada más; conviene no confundirlos.

La primera diferencia está en la abstracción que se ofrece. Dynamo no tenía tablas: era simplemente un key-value store. DynamoDB incorpora la tabla, la que cualquiera conoce, con sus columnas. Lo importante es que tiene una clave, y esa clave determina cómo se shardea todo.

El servicio fue evolucionando: se parte del paper de Dynamo, varios años después sale DynamoDB, y con el tiempo se le incorporan nuevas funcionalidades, como los índices secundarios, los streams o las tablas globales. El paper que cuenta cómo está hecho llega recién en 2022. De todas esas funcionalidades vamos a estudiar una en particular: las transacciones. Primero veremos cómo las implementa DynamoDB, y después, en la última clase de bases de datos distribuidas, cómo las implementa Spanner. Son dos formas completamente diferentes.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/dynamodb-linea-de-tiempo.svg' | relative_url }}" alt="Línea de tiempo de DynamoDB, de 2007 a 2022">
  <figcaption>
    <span class="figura-label">Figura</span>
    la línea de tiempo de DynamoDB: el servicio sale cinco años después del paper de Dynamo, y el paper propio, diez años después del servicio; en verde, las transacciones, que vamos a estudiar
    <span class="figura-ref">dibujo propio; las fechas del servicio, del paper de DynamoDB</span>
  </figcaption>
</figure>

Vamos al modelo de datos. Las tablas tienen items, que vendrían a ser las filas, aunque como pueden tener JSON adentro la idea de fila no es del todo buena. Cada item tiene atributos, que serían las columnas y son lo que menos nos interesa, y una primary key. El paper describe dos variantes: una partition key sola, o una partition key con una sort key. La segunda no la vamos a ver en detalle porque excede el alcance de la clase; con la lectura del paper se comprende sin dificultad. Lo interesante es la primera.

La partition key importa porque es la que se usa para shardear, terreno que ya conocemos de sobra: la partition key pasa por una función de hash, y de ahí sale un hash.

Y aquí aparece la diferencia que importa: no hay ningún anillo. Hay un espacio de direcciones del hash de 2¹²⁸ posiciones, desde el 0 hasta el último valor. Son unas 3,4 × 10³⁸ direcciones, muchas más que las claves que va a tener jamás cualquier tabla, y esa desproporción le permite al sistema partir el espacio donde quiera y con la granularidad que quiera: siempre quedan direcciones libres a los dos lados de cualquier corte. El hash de una clave cae en algún lugar de ese espacio. Dónde empieza y termina cada partición es arbitrario: no es aleatorio, sino que lo elige el sistema según varias consideraciones. Tendería a ser uniforme, aunque no necesariamente: una región muy accedida se puede volver a subdividir. Así el espacio queda partido en las particiones uno, dos, tres, cuatro y cinco.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/hash-de-la-partition-key.svg' | relative_url }}" alt="El hash de la partition key sobre el espacio de 0 a 2^128 − 1">
  <figcaption>
    <span class="figura-label">Figura</span>
    el hash de la partition key: cae en un punto del espacio que va de 0 a 2¹²⁸ − 1, partido en cinco particiones de tamaños distintos; es un segmento y no un anillo, así que no hay consistent hashing
    <span class="figura-ref">notas pág. 6 / pizarra pág. 6</span>
  </figcaption>
</figure>

Hasta aquí nada raro. Pero lo importante es que no usa consistent hashing, que era lo fundamental del otro paper. Ni siquiera lo hicieron. Y eso deja una pregunta abierta: si nadie puede calcular con una función conocida por todos dónde cayó cada partición, ¿quién sabe dónde está cada una?

---

## Request router y partition metadata system

La arquitectura de DynamoDB, en la figura 4 del paper, responde esa pregunta. Tiene bastantes más componentes que Dynamo, pero para lo que nos interesa se reduce a dos piezas. De un lado están el usuario y la red que lo conecta, que no importan demasiado. Lo primero que encuentra el request al llegar es el **request router**.

El request router es, básicamente, el servidor web por el que entran todas las peticiones y que después las manda a alguno de los storage nodes. Tiene además dos tareas propias, que no son lo que más nos interesa. Una es autenticar el request: verificar que nadie trate de acceder a la base de datos de otro. La otra es contar cuántos requests por segundo se hacen, que es justamente lo que se le manda al metering que describimos antes.

Lo que sí nos interesa es la otra pieza, el **partition metadata system**: una base de datos adicional donde vive cómo se reparten las particiones sobre el espacio del hash y en qué nodo está cada una. No es una tabla auxiliar menor, sino una base de datos en sí misma, con una gran tabla adentro. El paper menciona un detalle curioso: la primera versión guardaba esa tabla en DynamoDB, una circularidad incómoda —el sistema que dice dónde está cada cosa, guardado dentro del sistema que uno quiere consultar—. Después la movieron a un sistema aparte, MemDS, un datastore distribuido en memoria: los request routers le consultan a MemDS tanto cuando su caché local falla como cuando acierta, para que la carga sobre el metadata service sea constante y una caché fría no provoque una avalancha. Y dentro de cada nodo de MemDS vive una estructura llamada *Perkle*, un híbrido entre un Patricia trie y un árbol de Merkle: los mismos árboles de hashes de la sección 3, reaparecidos para otra tarea, la de buscar por prefijo y por rango sobre las claves ordenadas.

{: .nota }
> MemDS y el Perkle no tienen un paper propio; están descritos en el paper de DynamoDB —{% include cita.html id="elhemali-2022" %}—, el mismo que la clase toma como fuente. La fuente de verdad de esa metadata son los propios storage nodes: cada vez que cambia qué nodos forman una partición, le mandan la actualización a MemDS.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/arquitectura-de-dynamodb.svg' | relative_url }}" alt="Request router, storage nodes y partition metadata">
  <figcaption>
    <span class="figura-label">Figura</span>
    la arquitectura de DynamoDB, figura 4 del paper: el request router le pregunta al partition metadata system dónde vive la clave y manda el pedido al grupo de replicación de tres storage nodes que la guarda; no hay ningún anillo
    <span class="figura-ref">notas pág. 7</span>
  </figcaption>
</figure>

Esa gran tabla tiene dos columnas: el rango del hash y los storage nodes que le corresponden. Por ejemplo: el rango del 0 al 1000 —del hash, no de la clave— está en S1, S2 y S3; el del 1001 al 5000, en S4, S8 y S10; y así hasta el último valor del espacio, ese FF de la notación hexadecimal. La tabla tiene que cubrir el rango completo: ninguna porción del espacio de hash puede quedar sin nadie que la atienda.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/partition-metadata.svg' | relative_url }}" alt="La tabla de rangos de hash y storage nodes">
  <figcaption>
    <span class="figura-label">Figura</span>
    la tabla del partition metadata system: cada rango de hash con los tres storage nodes que lo guardan, desde 0 hasta FF…F
    <span class="figura-ref">pizarra pág. 7 / notas pág. 7</span>
  </figcaption>
</figure>

Esta es la primera diferencia de fondo con Dynamo. Dónde va cada cosa no se infiere de un anillo ni lo conoce entero ningún storage node: hay una base de datos aparte con los rangos, y cada rango dice a qué grupo de storage nodes pertenece. Tampoco hay preference list construida avanzando por un anillo: el rango está conectado directamente con sus tres storage nodes, y así se sabe dónde vive cada partición.

## Grupos de replicación de tres nodos

Que los storage nodes de cada rango sean tres no es casualidad. Forman un grupo de replicación que, según el paper, usa multi-Paxos. Como no vimos multi-Paxos, podemos suponer que corren Raft: para lo que nos importa es bastante equivalente, y todo lo que sabemos de Raft se aplica igual.

## Flujo de un get y de un put

Con las dos piezas presentadas, veamos el recorrido de un request completo. El cliente lo manda y llega al request router. El router, que por sí solo no sabe dónde vive cada clave, le manda al partition metadata system la clave hasheada —con MD5, por ejemplo—, y este le responde en qué tres storage nodes está.

Si es un get, el router se lo manda a uno cualquiera de esos tres, que responde, por defecto, con lo que tiene. La consecuencia es grande: por defecto la lectura no es linealizable, no es fuertemente consistente. Nadie buscó al líder ni armó un quórum de lecturas; se le preguntó a una réplica y se devolvió lo que tenía.

Si es un put, todo es igual hasta que el router se lo manda a un storage node. Ahí hay dos casos conocidos. Si llega al líder, este se lo manda a los otros dos, responden, se forma el quórum y contesta. Si llega a uno que no es líder, ese le reenvía el put al líder, que hace lo de siempre. Es la misma estrategia de Raft, y es lo elegante del asunto.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/recorrido-de-un-put.svg' | relative_url }}" alt="El put del cliente al storage node líder">
  <figcaption>
    <span class="figura-label">Figura</span>
    el recorrido de un put: el request router le manda al partition metadata el MD5 de la clave, este le responde en qué storage nodes está, y el router le manda el put al líder, que lo replica en los otros dos
    <span class="figura-ref">pizarra pág. 7</span>
  </figcaption>
</figure>

## Estructura de un storage node

Por dentro, un storage node tiene dos piezas que ya conocemos de Raft.

Una es un **write-ahead log**, que es justamente lo que se replica con los otros pares del grupo. La otra es un **B-tree**, donde terminan guardados los datos, porque es fácil de acceder y resuelve rápido gets y puts. No es esencial que sea un B-tree —podría ser un hash gigante, o cualquier estructura que resuelva el acceso por clave en un puñado de saltos de disco—, pero el conjunto es el mismo que en Raft: una mitad es el log replicado y la otra es la aplicación con sus datos, ambas dentro de la misma máquina. Por eso lo dibujamos igual que las máquinas de Raft, con el log abajo y los datos arriba.

<figure class="figura figura-con-imagen">
  <img src="{{ '/assets/clase-09/dynamodb-storage-node.svg' | relative_url }}" alt="El storage node: B-tree y write-ahead log">
  <figcaption>
    <span class="figura-label">Figura</span>
    el storage node: cada escritura entra al write-ahead log, que se replica en los otros storage nodes del grupo, y después se aplica al B-tree, donde viven los datos; el log, además, se archiva en S3
    <span class="figura-ref">los componentes del storage node del paper de DynamoDB, en un dibujo propio</span>
  </figcaption>
</figure>

Recapitulando las diferencias con Dynamo: no hay relojes vectoriales, no hay sloppy quorum, no hay nada de eso. DynamoDB es básicamente un conjunto de grupos de replicación, cada uno replicado con un algoritmo símil Raft, que con el request router y el partition metadata system se comporta como una gran unidad.

---
