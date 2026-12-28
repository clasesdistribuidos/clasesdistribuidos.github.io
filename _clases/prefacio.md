---
title: "Prefacio"
nav_order: 0
apertura: true
---

# Prefacio

Este libro reúne las clases de TA050 Sistemas Distribuidos I que dicté en la Facultad de Ingeniería de la Universidad de Buenos Aires durante 2026. Nació como un compendio de apuntes para que los alumnos pudieran seguir el programa de la materia. Cada capítulo corresponde a una clase y consiste, en lo esencial, en su transcripción, bastante editada. La mayoría de las ilustraciones las hice a mano durante las clases; para este libro fueron rehechas y, en algunos casos, ampliadas para que las explicaciones resultaran más claras.

Si bien estos apuntes funcionan como bibliografía de la cátedra, son una fuente secundaria. Casi todas las clases consistieron en el estudio de un paper, muchas veces un clásico de los sistemas distribuidos. Esos papers, elegidos entre otras razones por la claridad con que presentan sus conceptos, son la bibliografía primaria del curso. El libro está pensado para acompañar a quien todavía no está muy acostumbrado a leer este tipo de textos académicos.

Cabe preguntarse por qué elegí esta metodología. Es una forma de enseñanza basada en casos: en lugar de partir de la teoría abstracta, una opción válida que otros cursos y textos adoptan, se parte de problemas concretos que fueron resueltos de manera ejemplar por equipos expertos en el área. Es una técnica absolutamente normal en carreras como medicina o derecho, pero no tan habitual en nuestra facultad.

Casi todas las clases orbitan, entonces, en torno a un paper que sirve de excusa para introducir algunos temas fundamentales del programa en un contexto real. La mayoría de ellos son industriales, es decir, describen sistemas que distintas empresas desarrollaron y cuyos resultados luego compartieron con la comunidad científica. Una carrera como ingeniería necesita este enfoque práctico, sobre todo para alumnos avanzados que ya están por recibirse. La materia se encuentra al final del plan de estudios y debería ser unificadora y de aplicación.

Se podría haber optado por un curso centrado en un proyecto grande, pero creo que a esa altura los alumnos aún no han tenido suficiente exposición a sistemas complejos. Es a través del estudio de ejemplos concretos que van a adquirir un criterio propio para resolver los problemas que encuentren en la vida profesional.

Para armar el programa tomé como referencia los principales cursos de sistemas distribuidos del mundo. La deuda más grande es con el 6.5840 del MIT, que fue un recurso invalorable para confeccionar el temario y seleccionar los papers. De sus clases provienen también algunos ejemplos, como los cuatro de linealizabilidad de la clase 7 y el primero sobre los logs de Raft de la clase 5. El sitio del curso, [pdos.csail.mit.edu/6.824](https://pdos.csail.mit.edu/6.824/), se publica bajo licencia [Creative Commons Atribución 3.0](https://creativecommons.org/licenses/by/3.0/us/). El lector notará un gran paralelismo entre muchas de sus clases y las nuestras. Dynamo, los relojes lógicos, la mensajería y el procesamiento de streams, en cambio, son un agregado de este curso.

El campo de los sistemas distribuidos es muy amplio y fue necesario hacer un recorte con fines didácticos. En línea con el curso del MIT, los sistemas de storage distribuido ocupan aquí un lugar destacado. Esto responde a dos motivos: por un lado, son difíciles de entender y ameritan un tratamiento en profundidad; por otro, sirven como puerta de entrada a uno de los problemas fundamentales de la disciplina, el del consenso. A Raft, un algoritmo de consenso muy importante y uno de los temas más difíciles del libro, le dedicamos dos clases completas, en las que recorremos el paper en detalle. Es la pieza fundamental que nos va a permitir construir sistemas de storage más avanzados.

Las clases están pensadas para estudiarse de forma consecutiva. Cada sistema cambia lo que garantiza y lo que resigna respecto de los anteriores: Dynamo, por ejemplo, renuncia a la consistencia que Raft nos había dado para poder seguir siempre disponible. Sobre el final hacemos un paso por los sistemas de mensajería, entre los cuales los persistentes representan una instancia más de un sistema de storage.

El último capítulo trata sobre sistemas de streaming. En estos tiempos, en los que se generan datos de manera continua, construir un sistema escalable capaz de procesar grandes volúmenes en tiempo real no es trivial. Resulta interesante que estos sistemas, además de traer particularidades nuevas, también recurran a técnicas que ya habremos visto en los capítulos anteriores.

Voy a asumir que el lector ya tiene los conocimientos de un curso de programación concurrente, uno de redes y uno de sistemas operativos. Lo ideal es leer el paper antes que el capítulo que lo trata. A quien nunca leyó uno le recomiendo empezar por [*How to Read a Paper*](https://web.stanford.edu/class/ee384m/Handouts/HowtoReadPaper.pdf), de Srinivasan Keshav, como una introducción práctica a la lectura de papers académicos. Los errores que hayan sobrevivido son míos, y agradezco que me los avisen en el repositorio del sitio, en [github.com/clasesdistribuidos](https://github.com/clasesdistribuidos/clasesdistribuidos.github.io).

Los tiempos que se avecinan van a caracterizarse por una fuerte integración entre sistemas que procesan enormes cantidades de datos, entre los que se destacan los de entrenamiento e inferencia de machine learning. Esto le da a la disciplina una relevancia central en la actualidad. Espero que este volumen siente las bases para que el estudiante adquiera los fundamentos que le permitan seguir perfeccionándose en esta fascinante área de estudio.

Como en cualquier otra disciplina intelectual, adquirir estos conocimientos requiere, por sobre todo, ver cómo otros resolvieron estos problemas antes que nosotros. Borges comienza su poema «Un lector» (*Elogio de la sombra*, 1969) con estos versos: «Que otros se jacten de las páginas que han escrito; / a mí me enorgullecen las que he leído».

Emmanuel Espina<br>
Buenos Aires, diciembre de 2026
