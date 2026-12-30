# Glosario y reglas de la traducción

Lo que tiene que seguir cualquiera que traduzca una página o una figura, para
que las catorce clases suenen como un solo libro. Si aparece un término que
no está y se va a repetir, se suma acá.

## El tono

El apunte está escrito como se da la clase, y la traducción también: párrafos
largos y corridos, en primera persona del plural ("we saw", "let's look at",
"what we're going to do"), con el mismo orden de ideas y los mismos
enganches entre un concepto y el siguiente. Un profesor que habla, no un
manual.

- **Inglés norteamericano**: *behavior*, *color*, *analyze*.
- **Natural, no calcado.** Se traduce lo que dice, no palabra por palabra.
  Las muletillas rioplatenses van a su equivalente en inglés ("vale la pena
  desarmarla despacio" → "it's worth taking apart slowly"), y el "uno"
  impersonal pasa a "you" o a "we" según el caso ("uno piensa en la red" →
  "the first thing you think of is the network").
- **No se agrega ni se saca contenido.** Nada de resumir, explicar de más o
  "mejorar" el argumento. Si algo en castellano es ambiguo, se deja igual de
  ambiguo; si está mal, se traduce igual y se avisa.
- **La prosa sigue siendo prosa.** Las enumeraciones escritas como texto
  seguido no se convierten en listas. Las listas que ya son listas, quedan.
- **Negritas e itálicas en el mismo lugar.** La negrita marca el término que
  se define; la itálica, énfasis.
- **Los números van con el formato inglés**: el punto decimal y la coma de
  miles ("1,5" → "1.5", "10.000" → "10,000", "2,5 %" → "2.5%").
- **Comillas dobles rectas** `"…"` donde el castellano usa comillas.
- **Las rayas, a la inglesa**: pegadas a las dos palabras y sin coma después
  ("un sistema —algo que no vimos—, y solo" → "a system—something we haven't
  seen—and only"). Una raya con espacios a los dos lados, como en el título
  de una norma, queda.
- **Las citas de un autor que escribió en inglés** (un paper, Kleppmann,
  Lamport) van con sus palabras originales, no retraducidas de la versión
  en castellano. Si no se encuentra el original, se traduce y se avisa.
- **Los detalles locales se adaptan** para un lector de afuera: los montos
  en pesos pasan a dólares, con la misma cifra ("doscientos mil pesos" →
  "two hundred thousand dollars"). Lo que es propio de la materia (FIUBA, el
  código TA050, los trabajos prácticos) queda.
- **master-slave → primary-replica**: "the primary" y "the replicas" (o
  "readers"). No vale para los sistemas cuyo paper llama *master* a un
  componente (el master de GFS o de MapReduce, ver la tabla): ahí es el
  nombre propio del componente.
- Los términos que el castellano ya dice en inglés (*sharding*, *lease*,
  *watermark*, *split brain*) quedan como están, sin itálica que no tuvieran.

## La estructura

- El front matter se traduce (`title`, `parent`) y suma `traducido_de:` con
  el hash que te pasen. `nav_order` y el resto quedan iguales.
- El título de la página (`# N. …`) y los `##` se traducen; las marcas de
  kramdown (`{: .no_toc }`, `{: .nota }`, `{: .fs-2 .text-grey-dk-000 }`,
  `{:toc}`) y el bloque `<details>` quedan, con `<summary>In this section</summary>`.
- Las figuras: el HTML queda igual, con el mismo `src`. Se traducen el `alt`,
  el pie, la etiqueta (`<span class="figura-label">Figure</span>`) y la
  referencia (`notas pág. 2 / pizarra pág. 4` → `notes p. 2 / whiteboard p. 4`;
  `agregada al apunte; no está en la pizarra` → `added to the notes; not on
  the whiteboard`). El pie arranca en minúscula, como en castellano.
- Las notas (`{: .nota }` + `>`) se traducen y arrancan en mayúscula.
- Los links quedan; si apuntan a una página del sitio, quedan igual (el sitio
  está en castellano).

## El código

- Los comentarios y las cadenas en castellano se traducen. Los nombres de
  variables, funciones y tipos en castellano también (`contador` →
  `counter`), de forma consistente en todo el bloque y con el texto que los
  menciona. Las palabras clave, las APIs reales y los nombres en inglés
  quedan.
- **66 caracteres por renglón, como máximo**, igual que en castellano (ver el
  `CLAUDE.md`). Si un comentario traducido no entra, sube a su propio
  renglón, arriba del código que comenta y con su misma sangría.
- El pseudocódigo con números de renglón propios conserva los números: el
  texto los cita.
- El pie del bloque (`{: .fs-2 .text-grey-dk-000 }` + párrafo) se traduce con
  la misma forma: lo que se muestra, sin artículo, en mayúscula y con punto
  ("Consumidor de SQS: …" → "SQS consumer: …").

## Las figuras

- Se copia el `.tex` de `figuras/clase-NN/` a `_en/figuras/clase-NN/`, con el
  mismo nombre, y se traducen solo los rótulos. Las variables (`\var{…}`), los
  nombres de mensajes y de APIs, y lo que ya está en inglés quedan.
- Los rótulos salen en mayúsculas solos (lo hace la fuente): se escriben en
  minúscula normal, como en el original.
- Si un rótulo traducido es más largo y se pisa con algo o se sale de su
  caja, se retoca la geometría de la copia: el ancho de la caja, una
  coordenada. El original no se toca.
- El texto que habla de la figura usa las mismas palabras que la figura.

## La terminología

Castellano → inglés. Lo que no está acá, se traduce con el término estándar
de la literatura de sistemas distribuidos (el que usan los papers que cita
la clase).

| Castellano | Inglés |
|---|---|
| Clase 3 (el capítulo) | Lecture 3 |
| la clase (la sesión) | the lecture, the class |
| la materia, el curso | the course |
| el apunte | the notes |
| la pizarra (la virtual del profesor) | the whiteboard |
| las notas del profesor | the professor's notes |
| la carrera, la facultad | the degree, university |
| caso de estudio | case study |
| disgresión | digression |
| sistema, subsistema, componente | system, subsystem, component |
| entorno | environment |
| abstracción | abstraction |
| nodo | node |
| proceso | process |
| máquina | machine |
| pedido | request |
| respuesta | response, reply |
| enlace | link |
| red | network |
| capa | layer |
| falla | failure (el evento); fault (en *fault tolerance*, *fault model*) |
| tolerancia a fallas | fault tolerance |
| modelo de fallas | failure model |
| caída, caerse | crash, to crash |
| punto único de falla | single point of failure |
| reintento, reintentar | retry |
| semántica de entrega | delivery semantics |
| como mucho una vez / al menos una vez / exactamente una vez | at most once / at least once / exactly once |
| idempotente, idempotencia | idempotent, idempotency |
| escalabilidad, escalar | scalability, to scale |
| escalado horizontal / vertical | horizontal / vertical scaling (*scaling out* / *up*) |
| balanceador de carga | load balancer |
| almacenamiento | storage |
| réplica, replicación | replica, replication |
| particionado, partición (de datos) | partitioning, partition |
| partición de red | network partition |
| clave, valor | key, value |
| lectura, escritura | read, write |
| coordinador (MapReduce, GFS) | coordinator (los papers dicen *master*: si el texto lo menciona, se mantiene) |
| master-slave, master, slaves (replicación de una base) | primary-replica, primary, replicas |
| trabajador | worker |
| líder, seguidor, candidato | leader, follower, candidate |
| elección (de líder) | (leader) election |
| voto, votar | vote |
| voto dividido | split vote |
| término (Raft) | term |
| mayoría | majority |
| quórum, quórums | quorum, quorums |
| entrada (del log) | (log) entry |
| comitear, comiteada | to commit, committed |
| máquina de estados | state machine |
| consenso | consensus |
| linealizable, linealizabilidad | linearizable, linearizability |
| serializable, serializabilidad | serializable, serializability |
| reloj físico / lógico / vectorial | physical / logical / vector clock |
| orden total / parcial | total / partial order |
| desincronización de relojes | clock skew |
| marca de tiempo | timestamp |
| transacción | transaction |
| bloqueo (lock) | lock, locking |
| control de concurrencia | concurrency control |
| membresía | membership |
| anillo | ring |
| cola, encolar | queue, to enqueue |
| mensaje, mensajería | message, messaging |
| productor, consumidor | producer, consumer |
| publicador, suscriptor | publisher, subscriber |
| desacople | decoupling |
| caché | cache |
| invalidación | invalidation |
| estampida | stampede (*thundering herd*) |
| lote | batch |
| flujo (de datos) | stream |
| procesamiento de streams | stream processing |
| ventana | window |
| clic | click |
| cuello de botella | bottleneck |
| rendimiento | performance; throughput (si es la tasa) |
| latencia | latency |
| disponibilidad | availability |
| consistencia | consistency |
| garantía | guarantee |
| sobrecarga | overhead (costo); overload (exceso de pedidos) |
| diagrama de tiempo | timing diagram |
| línea de vida (en un diagrama de tiempo) | lifeline |
| servidor / servicio de tiempo | time server / time service |
| peer to peer | peer-to-peer (adjetivo); peer to peer (sustantivo, como en la fuente) |
| serializar | to serialize (junto a *marshalling*) |
| modularidad forzada | enforced modularity |
| transparencia (en la distribución) | (distribution) transparency |
| falla parcial | partial failure |
| economía de escala | economies of scale |
| mamparo estanco | watertight bulkhead |
| sistema de archivos virtual | virtual file system |
| almacenamiento persistente, storage persistente | persistent storage |
| la clase que viene | next lecture |
| materia de cierre | capstone course |
| programa (de la materia) | syllabus |
| trabajo práctico, TP | no aparecen: los apuntes no mencionan los TP de la materia |
| capa física / de enlace / de red / de transporte / de aplicación (OSI) | physical / data link / network / transport / application layer |
| capa de enlace (en el modelo de tres capas del curso) | link layer |
| capa de acceso a la red | network access layer |
| Figura pendiente / Código pendiente | Figure to come / Code to come |
| acuse, acknowledge (sustantivo) | acknowledgment, ack (nunca "the acknowledge") |
| dato (un ítem individual) | data item |
| máquina de estados replicada | replicated state machine |
| hash consistente | consistent hashing |
| consistencia eventual / débil / fuerte | eventual / weak / strong consistency |
| fallas bizantinas | Byzantine failures |
| máquina caída | crashed machine |
| fuente de verdad | source of truth |
| el huevo y la gallina | chicken-and-egg problem |
| árbol B / B+ | B-tree / B+ tree |
| write-ahead log, redo log, append-only | quedan |
| escritor / lector (clientes) | writer / reader |
| nodo del medio (en una cadena) | middle node |
| eslabón (de una cadena) | link |
| servicio de configuración | configuration service |
| servicio de nombres | naming service |
| detección de fallas | failure detection |
| anti-patrón | anti-pattern |
| replica group, grupo de réplicas (GFS) | replica group |
| primary, secondaries (GFS) | quedan |
| clave intermedia / de entrada | intermediate key / input key |
| conteo de palabras | word count |
| ejecución especulativa | speculative execution |
| renames atómicos | atomic renames |
| el reparto (glosa de shuffle) | the redistribution |
| envío y me olvido | fire and forget |
| la clase anterior, la clase pasada | last lecture |
| la primera clase | the first lecture |
| Programación Concurrente, Bases de Datos (otras materias) | Concurrent Programming, the Databases course |
| split brain | split brain, sin guion |
| ZooKeeper | ZooKeeper, con K mayúscula |
| znode, zxid, watch, Zab | quedan |
| historia de ejecución | execution history |
| lecturas cruzadas | crossed reads |
| quórum, quórums | quorum, quorums |
| intersección de quórums | quorum intersection |
| modo degradado | degraded mode |
| partición de mayoría / de minoría | majority / minority partition |
| restricción de elección | election restriction |
| rebobinar (un log) | rewind |
| abdicar (el líder) | step down |
| postularse | run (for leader) |
| propiedad de coincidencia de logs | log matching property |
| ejemplo extenso | extended example |
| persistencia, estado persistente | persistence, persistent state |
| punto de snapshot | snapshot point |
| escritura condicional | conditional write |
| optimistic locking | queda |
| nodo efímero / secuencial | ephemeral / sequential node |
| membresía de grupo | group membership |
| dominado por lecturas | read-dominated |
| reloj vectorial | vector clock |
| reconciliación sintáctica / semántica | syntactic / semantic reconciliation |
| contexto (de Dynamo) | context |
| carrito de compras | shopping cart |
| *always writable* | queda, en itálica |
| replicación sin líder | leaderless replication |
| orden parcial por clave | per-key partial order |
| nodos virtuales | virtual nodes |
| happens-before | happens-before, con guion; la relación es *the happens-before relation* |
| condición del reloj | Clock Condition, con mayúsculas como Lamport |
| tiempo físico | physical time |
| secuenciador centralizado | centralized sequencer |
| preference list (extendida) | (extended) preference list |
| sloppy quorum, hinted handoff, anti-entropy | quedan |
| árbol de Merkle / de hashes | Merkle tree / hash tree |
| hash raíz | root hash |
| servicio cloud / proveedor de cloud | cloud service / cloud provider |
| aprovisionamiento / escalado | provisioning / scaling |
| request router, storage node, partition metadata system | quedan, como en el paper de DynamoDB |
| grupo de replicación | replication group |
| Multi-Paxos | Multi-Paxos, con M mayúscula como el paper |
| plano de control / de datos | control plane / data plane |
| particiones / claves calientes | hot partitions / hot keys |
| implementación naïve | naïve implementation |
| camino feliz, caso feliz | happy path |
| 2PL riguroso | rigorous 2PL; el otro nombre es *strong strict two-phase locking* |
| fase growing / shrinking | growing / shrinking phase |
| locks tomados | locks held |
| orden serial | serial order |
| serializabilidad estricta | strict serializability |
| participante (2PC) | participant |
| punto de no retorno | point of no return |
| comprometido a hacer commit | bound to commit |
| transacción trabada | stuck transaction |
| transaction coordinator, ledger, recovery manager | quedan, como en el paper de transacciones de DynamoDB |
| borrado lógico / físico | logical / physical deletion |
| lectura transaccional | transactional read |
| grupo de Paxos | Paxos group |
| transacción read-write / read-only | read-write / read-only transaction |
| external consistency | queda |
| incertidumbre (de TrueTime) | uncertainty (ε) |
| commit wait, safe time, snapshot read, time master | quedan |
| réplica atrasada / desactualizada | lagging replica / stale replica |
| diente de sierra | sawtooth |
| teoría de colas | queueing theory |
| ley de Little | Little's law |
| tasa de arribos / tiempo de servicio | arrival rate / service time |
| consultorio | doctor's office |
| caché | cache |
| look-aside / look-through | quedan |
| pool de conexiones | connection pool |
| clave caliente | hot key |
| estampida | stampede |
| la base (de datos) | the database |
| comunicación directa / indirecta | direct / indirect communication |
| desacople en espacio / tiempo / sincronización | space / time / synchronization decoupling |
| tópico | topic |
| cola de trabajo | work queue |
| dead-letter queue, poison pill, redrive policy | quedan |
| volver a encolar | requeue |
| cola de retry | retry queue |
| cola como tabla | queue as a table |
| flota consumidora | consumer fleet |
| consumer group, offset, broker | quedan |
| período de retención | retention period |
| rebalanceo | rebalancing |
| in-sync replicas | in-sync replicas (ISR) |
| cómputo (MillWheel) | computation |
| récord, registro | record |
| producciones (strong / weak) | (strong / weak) productions |
| inyector | injector |
| watermark perfecto / heurístico | perfect / heuristic watermark |
| low watermark | queda |
| punto de corte | cutoff point |
| event time / processing time | quedan |
| enriquecer un stream | enrich a stream (enrichment) |
| join stream-tabla / stream-stream | stream-table / stream-stream join |
| autoridad de watermarks | watermark authority |
| ID de idempotencia | idempotency ID |
| rango de claves | key range |
| nodo zombie | zombie node |
| epoch, sequencer, backing store | quedan |
