---
title: "1. Objetivos y técnicas de Dynamo"
parent: "Clase 9 — Dynamo II y DynamoDB"
nav_order: 1
---

# 1. Objetivos y técnicas de Dynamo

En el paper de Dynamo ({% include cita.html id="decandia-2007" corta=true %}) hay una tabla, la tabla uno, que resume todas las técnicas de sistemas distribuidos que usa el sistema. Se parece mucho a nuestro propio programa: son casi las mismas técnicas que nos interesan, algunas mucho más que otras.

| Problema | Técnica | Ventaja |
|:--|:--|:--|
| particionado | consistent hashing | escalabilidad incremental |
| alta disponibilidad para escrituras | relojes vectoriales, con reconciliación en las lecturas | el tamaño de las versiones no depende de la tasa de actualizaciones |
| fallas temporarias | sloppy quorum y hinted handoff | alta disponibilidad y durabilidad aunque algunas réplicas no estén disponibles |
| recuperación de fallas permanentes | anti-entropía con árboles de Merkle | sincroniza en segundo plano las réplicas que divergieron |
| membresía y detección de fallas | protocolo de membresía y detección de fallas basado en gossip | preserva la simetría y evita un registro centralizado de los miembros y de qué nodos están vivos |

Parte de esa tabla ya está cubierta. Casi toda la clase pasada hablamos de la alta disponibilidad basada en relojes vectoriales, y vimos algo de consistent hashing, aunque eso ya se sabía de antes y no fuimos muy a fondo. Quedan las otras, que vamos a ver más por arriba: no son tan fundamentales, pero hacen falta para que el paper quede completo.

El objetivo de Dynamo era un SLA de 99,9% con una latencia menor a 300 milisegundos. SLA quiere decir Service Level Agreement, y nombra lo que uno trata de obtener del sistema; en este caso, en términos de latencia. El 99,9% de los requests se tienen que resolver en menos de 300 milisegundos. No hay que tomarlo a la ligera: no es un promedio, es prácticamente la totalidad de los requests. De cada mil, solamente uno tiene permiso para pasarse. A los de Dynamo les interesaba la cola de la distribución: que todos los requests se resolvieran rápido y solo ese pequeño porcentaje fallara. Por eso distribuirlo tanto, y por eso el anillo con replicación y sharding. Y todo eso con fallas constantes: en un sistema con miles de nodos, siempre hay componentes fallando de forma aleatoria.

El otro objetivo era ser *always writable*, a costa de la consistencia. Se admitía leer datos inconsistentes —no linealizables, no fuertemente consistentes— y eso estaba bien. Lo importante era que la escritura quedara durable y persistida en varias réplicas.

Eso lo lograba principalmente con tres ideas, de las cuales vamos a recordar dos. La primera es la consistencia eventual. Dynamo fue el primer sistema que puso de moda que una base de datos pudiera tener consistencia eventual; antes, una base de datos tenía que ofrecer las garantías fuertes de siempre —linealizabilidad, serializabilidad— y devolver siempre la última versión escrita. La segunda es la replicación con sloppy quorum: un quórum perezoso, o mejor dicho desordenado, que es probablemente la traducción correcta. Qué significa exactamente es lo que vamos a ver ahora.

{: .nota }
> El término "consistencia eventual" es anterior a Dynamo: lo acuñó Doug Terry en el paper del sistema Bayou, en 1995 ({% include cita.html id="terry-1995" corta=true %}). Lo que Dynamo puso de moda fue llevar la idea a una base de datos de producción.

---
