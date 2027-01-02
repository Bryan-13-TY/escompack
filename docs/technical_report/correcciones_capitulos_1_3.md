# Correcciones a los capítulos I a III del reporte anterior

Los capítulos I a III del «Reporte Técnico TT 2027-A020» (versión con
WebSocket) se conservan, salvo lo que describe el diseño anterior: captura
con Scapy desde una máquina virtual Linux, filtros BPF, WebSocket y
permisos de red del contenedor. Este documento lista, sección por sección,
qué cambiar y da el texto nuevo listo para pegar.

Cada sección indica su tipo de cambio:

- **Sin cambios:** se queda tal cual.
- **Corregir:** se reemplazan párrafos o filas concretas.
- **Reescribir:** se reemplaza la sección completa.

## 0. Decisiones del autor

En tres puntos, el reporte anterior prometía algo que el sistema final
hace de otra forma. El autor decidió (31 de diciembre de 2026) adoptar
los requerimientos nuevos y eliminar los anteriores.

| # | Dónde | Reporte anterior | Decisión |
|---|---|---|---|
| D1 | Objetivo específico 14, RNF-03 y caso de uso CU-06 | Modo claro/oscuro en todas las interfaces | Se elimina. El tema claro existió y se retiró el 12 de noviembre de 2026: un compañero señaló que el cambio de oscuro a claro cansaba la vista, y mantener los estilos de ambos temas se complicó conforme creció el proyecto. El objetivo 14 pasa a ser el módulo de construcción de topologías y RNF-03 se reformula |
| D2 | RF-22, RNF-10 y caso de uso «Bloquear reenvío de paquete inválido» | Impedir el reenvío de paquetes que no superen las validaciones | Solo se impide lo que no se puede construir (un valor que no cabe en su campo). Los paquetes incoherentes se advierten, se guardan y se reenvían **a propósito**, porque observar qué hace la red con ellos es parte del objetivo didáctico (sección 4.5) |
| D3 | Objetivo 11, RF-25, RF-26 y casos de uso CU-34 a CU-36 | Elegir uno o varios paquetes para exportarlos | Se exporta la captura completa, original o modificada. Para exportar solo algunos paquetes, el usuario guarda una captura derivada con ellos |

El contenido del protocolo (objetivos incluidos) sí se puede actualizar;
solo el título del proyecto no cambia. Por eso los objetivos se reescriben
directamente en las secciones 1.3 y 1.4.

## Capítulo I. Introducción

### 1.1 Problemática — Sin cambios

### 1.2 Solución — Corregir

Reemplazar desde «El sistema contará con una interfaz inicial…» hasta el
final de la sección por:

> El sistema cuenta con una interfaz inicial, seis módulos con sus
> respectivas interfaces y una API REST que orquesta las peticiones del
> usuario:
>
> **Interfaz inicial.** Presenta la aplicación y sus operaciones
> principales (captura, manipulación y construcción de topologías), una
> galería de los protocolos soportados con la topología sugerida para
> generar cada uno y las capturas más recientes.
>
> **Módulo de captura de paquetes.** Permite al usuario elegir un enlace
> de una topología de GNS3 y capturar de 5 a 100 paquetes de uno de los
> ocho protocolos, viendo cada paquete conforme llega.
>
> ➢ *Captura de tráfico de red:* mediante la API REST de GNS3, que captura
> en el enlace elegido y entrega los paquetes como un flujo en formato
> PCAP.
>
> ➢ *Filtrado por protocolo:* cada paquete se decodifica con la biblioteca
> Scapy y se conserva solo si pertenece al protocolo elegido.
>
> ➢ *Visualización del proceso de captura:* una barra de progreso y una
> tabla con el número, origen, destino, protocolo, longitud y resumen de
> cada paquete, que se actualiza en tiempo real.
>
> **Módulo de base de datos.** Almacena cada captura en un archivo .pcap
> al terminar o detenerse, y registra su documento en el gestor no
> relacional MongoDB, que funciona como índice de los archivos.
>
> **Módulo de manipulación de paquetes.** Permite buscar las capturas
> almacenadas por protocolo y fecha, elegir un paquete y modificar su
> contenido en cualquier capa de la arquitectura TCP/IP a nivel lógico,
> con una vista previa que recalcula los campos derivados y explica las
> inconsistencias. Los cambios se guardan como una captura nueva; la
> original no se modifica.
>
> **Módulo de reenvío de paquetes.** Inyecta los paquetes de una captura,
> original o modificada, en un puerto libre de un nodo de una topología de
> GNS3, con los tiempos originales o con un intervalo fijo.
>
> **Módulo de exportación de paquetes.** Permite descargar el archivo
> .pcap de una captura, con sus modificaciones, para analizarlo con
> herramientas como Wireshark.
>
> **Módulo de construcción de topologías.** Permite describir una
> topología en un lenguaje sencillo y crearla en GNS3 cableada y
> configurada (direcciones IP, OSPF, rutas estáticas y multicast), lista
> para capturar los protocolos de la unidad de aprendizaje.
>
> **API REST.** Construida con el framework FastAPI de Python, orquesta
> las peticiones del usuario en todos los módulos.

### 1.3 Objetivo general — Reescribir

> Desarrollar una aplicación web para la captura, manipulación,
> exportación y reenvío de paquetes de red del tráfico de topologías
> dentro de GNS3 que utilicen los protocolos ARP, ICMP, IGMP, DVMRP, PIM,
> MSDP, TCP y UDP, estudiados en la unidad de aprendizaje de Redes de
> Computadoras en ESCOM.

### 1.4 Objetivos específicos — Reescribir

Se conservan catorce objetivos. Cambian el 2, 3, 5, 9, 10, 11 y 14; los
demás quedan con su texto original (aquí se repiten para pegar la lista
completa).

> Contamos con un total de catorce objetivos para el desarrollo completo
> del sistema, que se describen a continuación:
>
> 1. Restringir la captura y el reenvío de paquetes a topologías dentro de
>    GNS3.
> 2. Diseñar una interfaz con un formulario para elegir el proyecto y el
>    enlace de GNS3, el protocolo y el número de paquetes a capturar, así
>    como una barra de progreso que muestre el porcentaje de captura y una
>    tabla en la que se mostrará información relevante de los paquetes
>    capturados en tiempo real, correspondiente al módulo de captura de
>    paquetes.
> 3. Construir e implementar un módulo (backend) para la captura de
>    paquetes de red en los enlaces de una topología dentro de GNS3,
>    mediante la API REST de GNS3, con filtrado por protocolo usando la
>    biblioteca Scapy de Python.
> 4. Construir e implementar un módulo para la base de datos usando el
>    gestor de base de datos no relacional MongoDB como un índice para las
>    distintas capturas de tráfico de red almacenadas en archivos .pcap.
> 5. Diseñar un modal para el filtrado de las capturas de tráfico de red
>    de acuerdo con el protocolo y fecha de captura, mostrando información
>    relevante de cada una y permitiendo borrarlas.
> 6. Diseñar una interfaz interactiva para la visualización de la
>    encapsulación/desencapsulación y manipulación de paquetes de red bajo
>    la arquitectura TCP/IP mediante formularios, correspondiente al
>    módulo de manipulación de paquetes.
> 7. Construir e implementar un módulo (backend) para la manipulación de
>    paquetes de red bajo la arquitectura TCP/IP, que permita modificar
>    cada una de sus capas.
> 8. Implementar validaciones adicionales que la biblioteca Scapy no hace
>    por defecto al manipular paquetes de red.
> 9. Diseñar una interfaz que permita elegir los paquetes de una captura,
>    el nodo de destino y el ritmo con que se inyectarán nuevamente al
>    tráfico de red de una topología dentro de GNS3.
> 10. Construir e implementar un módulo (backend) para el reenvío de
>     paquetes de red, originales o manipulados, a una topología dentro de
>     GNS3.
> 11. Diseñar una interfaz que permita exportar una captura, original o
>     modificada, en formato .pcap.
> 12. Construir e implementar un módulo (backend) para la exportación de
>     paquetes de red en el formato estándar PCAP para su análisis
>     independiente.
> 13. Construir e implementar una API REST mediante el framework de
>     FastAPI de Python para orquestar las peticiones del usuario
>     provenientes de las interfaces de la aplicación.
> 14. Construir e implementar un módulo para la
>     construcción de topologías dentro de GNS3 a partir de un lenguaje
>     descriptivo, que las cree cableadas y configuradas para generar el
>     tráfico de los protocolos soportados.

### 1.5 Justificación — Sin cambios

### 1.6 Alcances — Corregir

Reemplazar el párrafo por:

> Desarrollar una aplicación web educativa que permita capturar,
> visualizar y manipular de manera controlada paquetes de red, mostrando
> el proceso de encapsulamiento y desencapsulamiento dentro de la
> arquitectura TCP/IP. La aplicación permite trabajar con ARP, ICMP, IGMP,
> DVMRP, PIM, MSDP, TCP y UDP, modificar los campos de sus cabeceras,
> validar los cambios realizados, exportar las capturas en formato PCAP,
> reenviarlas a una topología de GNS3 y construir en GNS3 las topologías
> necesarias para generar esos protocolos. El producto final entregable es
> la aplicación web, instalable en un equipo local.

### 1.7 Limitaciones — Corregir

Limitaciones 1, 2 y 5: sin cambios.

Reemplazar la limitación 3:

> **3. Manipulación controlada.** El usuario no puede escribir en un campo
> un valor que no quepa en él (por ejemplo, un TTL de 300) ni cambiar el
> protocolo de un paquete o agregarle capas. Dentro de esos límites, puede
> construir paquetes incoherentes a propósito: la aplicación los acepta,
> pero explica cada inconsistencia con advertencias basadas en las reglas
> de cada protocolo.

Reemplazar la limitación 4:

> **4. No es un simulador/emulador de redes.** La aplicación no es un
> simulador ni un emulador de redes. A diferencia de herramientas como
> Cisco Packet Tracer (que simula el comportamiento lógico mediante
> software) o GNS3 (que emula sistemas operativos reales), no cuenta con
> una pila de red propia ni gestiona tablas de enrutamiento o estados de
> protocolo. Aunque puede crear topologías en GNS3, el comportamiento de la
> red y su plano de control (*Control Plane*) los ejecutan los equipos
> emulados por GNS3.

Agregar:

> **6. Uso local.** La aplicación se instala en el equipo del usuario
> junto con GNS3, para un solo usuario y sin cuentas ni contraseñas. Solo
> se abre desde el mismo equipo: no está pensada para publicarse en un
> servidor ni para usarse desde otras computadoras.

## Capítulo II. Antecedentes

### 2.1 Estado del arte — Sin cambios

### 2.2.1 y 2.2.2 — Sin cambios

### 2.2.3 Inyección, filtrado y manipulación lógica de tráfico — Corregir

Reemplazar los párrafos «Filtrado de paquetes mediante BPF…» y «La
aplicación propuesta utilizará este mecanismo…» por:

> **Filtrado de paquetes.** El filtrado de tráfico permite seleccionar los
> paquetes que cumplen determinadas condiciones, evitando que el usuario
> tenga que revisar toda la información capturada. Herramientas como
> tcpdump y Wireshark lo hacen con expresiones BPF (*Berkeley Packet
> Filter*) de la biblioteca libpcap, que se evalúan mientras se captura
> en una interfaz de red (Group).
>
> En la aplicación, el tráfico no se captura en una interfaz propia: lo
> entrega GNS3 desde el enlace elegido. Por eso el filtro se aplica en el
> servidor, paquete por paquete, después de decodificarlo con Scapy. El
> criterio sigue los encabezados de cada protocolo (por ejemplo, el campo
> Protocolo de IPv4 igual a 2 para IGMP, o el puerto TCP 639 para MSDP) y
> se comporta igual que los filtros BPF equivalentes.

Al final de la sección, en el párrafo sobre IPv4, se puede agregar el
nombre del algoritmo:

> La suma de verificación del encabezado IPv4, y las de ICMP, IGMP, PIM,
> TCP y UDP, se calculan con el algoritmo de suma de verificación de
> Internet descrito en la RFC 1071.

### 2.2.4 Arquitectura y protocolos para aplicaciones web en tiempo real

2.2.4.1 (MVC) y 2.2.4.2 (cliente-servidor): sin cambios.

**2.2.4.3 — Reescribir con el título «API REST, Server-Sent Events y
consulta periódica»:**

> Una API REST permite que distintos componentes de software intercambien
> información mediante recursos y operaciones definidas sobre HTTP. Este
> mecanismo resulta adecuado para solicitudes que requieren una respuesta
> asociada a una operación específica, como iniciar o detener una captura
> de paquetes (Fielding, 2000).
>
> Cuando el servidor necesita enviar datos conforme se producen, existen
> dos mecanismos estándar. WebSocket establece un canal bidireccional
> persistente entre el cliente y el servidor (Fette, 2011). Server-Sent
> Events (SSE), definido en el estándar HTML, establece en cambio un canal
> unidireccional del servidor al cliente sobre una respuesta HTTP común,
> por la que el servidor escribe eventos de texto; el navegador lo
> consume con la interfaz `EventSource`, que además se reconecta sola
> (WHATWG, s.f.).
>
> En el proyecto, durante una captura solo el servidor envía datos: el
> cliente inicia y detiene la captura con peticiones REST. Por eso se usa
> SSE para transmitir los paquetes conforme se capturan. Para las tareas
> largas que avanzan por etapas, como el reenvío de una captura o la
> creación de una topología, se usa la consulta periódica (*polling*): el
> servidor acepta la tarea y el cliente consulta su avance cada medio
> segundo, lo que le permite retomarla después de recargar la página.

**2.2.4.4 — Reemplazar los párrafos segundo y tercero por:**

> En el proyecto, el servidor espera continuamente datos externos: los
> paquetes que entrega GNS3 durante una captura, las respuestas de su API
> al crear una topología o el momento de enviar la siguiente trama de un
> reenvío. Todas estas esperas son operaciones de entrada y salida de red
> que se realizan de forma asíncrona, de modo que el servidor sigue
> atendiendo otras solicitudes mientras tanto. Las operaciones que sí son
> bloqueantes, como leer o escribir un archivo PCAP en disco, se ejecutan
> en un hilo aparte para no detener el ciclo de eventos.
>
> En conjunto, MVC, la arquitectura cliente-servidor, la API REST, SSE y
> el procesamiento asíncrono proporcionan las bases para construir una
> aplicación web que combine operaciones de control con la actualización
> continua de información.

### 2.2.5 — Reescribir con el título «Virtualización de redes y contenedores»

> La aplicación se apoya en dos tecnologías de virtualización: los
> contenedores, que empaquetan y ejecutan sus componentes, y la emulación
> de redes, que proporciona la topología en la que se genera y observa el
> tráfico.
>
> **2.2.5.1 Contenedores y Docker.** *(Conservar los dos primeros párrafos
> del texto anterior y reemplazar el tercero por:)* Docker se utiliza en el
> proyecto para ejecutar la interfaz, el servidor y la base de datos, cada
> uno en su contenedor, con sus dependencias declaradas. Como el tráfico
> lo captura y lo emula GNS3, los contenedores no necesitan acceso directo
> a interfaces de red ni permisos especiales.
>
> **2.2.5.2 Emulación de redes mediante GNS3.** GNS3 es una plataforma
> que permite construir topologías de red mediante dispositivos simulados
> y emulados, así como integrar equipos reales cuando la configuración lo
> permite. Su utilidad en la enseñanza y las pruebas de redes radica en
> que permite configurar dispositivos, establecer enlaces y observar el
> comportamiento de diferentes protocolos sin requerir una infraestructura
> física completa (GNS3, s.f.). Los equipos de una topología se ejecutan
> en una máquina virtual dedicada (GNS3 VM): los routers Cisco con el
> emulador Dynamips y las computadoras con VPCS (*Virtual PC Simulator*).
>
> **2.2.5.3 La API REST de GNS3.** El controlador de GNS3 expone una API
> REST con la que se manejan proyectos, nodos y enlaces, y con la que se
> puede iniciar una captura en cualquier enlace, cuyo resultado se
> entrega como un flujo en formato PCAP. La aplicación usa esta API para
> capturar tráfico, crear topologías y preparar el reenvío. Para este
> último se usa el nodo Cloud, que conecta un enlace de la topología con
> un túnel UDP del equipo anfitrión.

(Se elimina la sección «Capacidades del kernel de Linux»: el diseño final
no requiere `CAP_NET_RAW` ni `CAP_NET_ADMIN`.)

## Capítulo III. Análisis

### 3.1.1 Sistema operativo — Reescribir

> **3.1.1 Sistema Operativo (SO)**
>
> La aplicación se ejecuta en el mismo equipo que GNS3. En el laboratorio
> y en los equipos de los estudiantes, ese equipo usa Windows, por lo que
> el entorno se diseñó para Windows 11 con tres componentes:
>
> | Componente | Uso en el proyecto |
> |---|---|
> | GNS3 2.2 con su GNS3 VM (VirtualBox) | Emula las topologías: routers Cisco 7200, switches, hubs y VPCS |
> | Docker Desktop (sobre WSL 2) | Ejecuta los contenedores de la interfaz, el servidor y MongoDB |
> | WSL 2 con Ubuntu 26.04 | Ejecuta el inyector del módulo de reenvío |
>
> **3.1.1.1 Requerimientos que el proyecto impone al sistema operativo**
>
> 1. Ejecutar GNS3 y su máquina virtual.
> 2. Ejecutar contenedores Docker y levantar el sistema completo con
>    Docker Compose.
> 3. Permitir que el servidor, dentro de un contenedor, se comunique con
>    la API de GNS3.
> 4. Permitir enviar tramas a una topología desde un puerto UDP de origen
>    fijo (módulo de reenvío).
>
> **3.1.1.2 Evolución de la solución**
>
> En la primera versión, la captura se hacía con Scapy desde la interfaz
> de red de una máquina virtual Linux conectada a la topología. Ese
> diseño exigía que el contenedor del servidor compartiera la red de la
> máquina virtual (modo *host*) y tuviera permisos especiales. Docker
> Desktop en Windows no ofrece ese acceso para protocolos por debajo de
> TCP y UDP, por lo que todo el sistema debía ejecutarse dentro de una
> máquina virtual Linux con Docker Engine.
>
> El diseño final captura mediante la API de GNS3: el tráfico ya no se lee
> de una interfaz de red, sino del flujo que entrega GNS3. Con ello
> desaparecen los requisitos de modo *host* y de permisos especiales, y el
> sistema puede ejecutarse directamente en Windows con Docker Desktop.
>
> **3.1.1.3 Limitante: el puerto de origen en Docker Desktop**
>
> Queda una sola limitante de Docker Desktop, que afecta al reenvío: al
> salir de un contenedor, los datagramas UDP cambian de puerto de origen,
> y el nodo Cloud de GNS3 solo acepta datagramas de un puerto fijo. Se
> resolvió con un programa auxiliar, el inyector, que se ejecuta en WSL 2
> fuera de Docker (sección 4.6.1).
>
> **3.1.1.4 Comparativa de alternativas**
>
> | Criterio | VM Linux + Docker Engine (diseño anterior) | Windows + Docker Desktop + WSL 2 (adoptada) |
> |---|---|---|
> | Captura en la topología | Solo en la interfaz de la VM conectada con un Cloud | En cualquier enlace, mediante la API de GNS3 |
> | Configuración de red | Dos adaptadores y direccionamiento manual en la VM | Ninguna adicional |
> | Permisos del contenedor | `NET_RAW` y `NET_ADMIN`, modo *host* | Ninguno especial, red *bridge* |
> | Reenvío | Desde la interfaz de la VM | Mediante un Cloud temporal y el inyector en WSL |
> | Versión de MongoDB | 4.4 (la VM no exponía AVX) | 4.4 (se conservó; no se ha probado una más nueva) |

### 3.1.2 Tecnologías — Corregir

**3.1.2.1 Criterios de selección.** Reemplazar el criterio 4:

> 4. **Operaciones de larga duración sin bloquear el servidor.** Las
> capturas, los reenvíos y la creación de topologías no deben impedir que
> el servidor atienda otras peticiones.

**Tabla 5 (tecnologías por capa).** Reemplazar por las versiones
actuales:

| Capa o componente | Tecnología elegida | Lenguaje | Versión |
|---|---|---|---|
| Vista. Interfaz de usuario | React, con Vite como servidor de desarrollo y herramienta de construcción | JavaScript (JSX) | React 19.2.8; Vite 8.4.6 |
| Vista. Enrutamiento, cliente HTTP y recorridos guiados | React Router, axios y React Joyride | JavaScript | 7.18.7; 1.23.0; 3.2.0 |
| Controlador. API REST y SSE | FastAPI sobre uvicorn | Python | 0.139.0; 0.49.0; imagen base python:3.14.4-slim |
| Controlador. Validación de datos | Pydantic | Python | 2.14.3 |
| Modelo. Análisis y edición de paquetes | Scapy | Python | 2.7.0 (fijada) |
| Modelo. Comunicación con GNS3 | httpx (cliente HTTP asíncrono) | Python | 0.28.1 |
| Modelo. Acceso a base de datos | PyMongo Async (AsyncMongoClient) | Python | 4.19.0 |
| Modelo. Cifrado de la contraseña de GNS3 | cryptography (AES-256-GCM) | Python | 51.0.1 |
| Despliegue | Docker Desktop y Docker Compose | YAML y Dockerfile | 29.10.2; imagen del frontend node:24.19-alpine |
| Despliegue. Paquete de instalación local | nginx y scripts de Windows | Configuración de nginx, PowerShell y archivos por lotes | nginx 1.28.3 (imagen nginx:1.28.3-alpine); compatible con Windows PowerShell 5.1 |
| Entorno de pruebas de red | GNS3 con su GNS3 VM en VirtualBox | — | 2.2.63 |

**Tabla 6 (lenguajes y formatos).** Quitar la fila «Expresiones BPF».
Cambiar la fila JSON a «API REST y eventos SSE». Agregar:

| Lenguaje o formato | Dónde se usa | Propósito |
|---|---|---|
| Lenguaje de topologías de ESCOMPack | Módulo de construcción de topologías | Describir una topología como texto |
| Configuración de Cisco IOS y scripts de VPCS | Módulo de construcción de topologías | Configuración que se genera para cada equipo |

**Tabla 7 (captura y procesamiento).** En la fila de Scapy, reemplazar la
columna «Limitaciones»:

> Sus capas pueden alterar bytes al reconstruir un paquete (normaliza
> opciones, reinterpreta cargas) y no tiene capas para DVMRP ni MSDP;
> el comportamiento cambia entre versiones (2.7 y 2.8 decodifican IGMP
> de forma distinta).

y la columna «Decisión»:

> Elegida. Cubre la decodificación y la edición de los encabezados
> comunes y la escritura de archivos PCAP. La captura la realiza GNS3, y
> IGMP, DVMRP, PIM y MSDP se editan sobre sus bytes con código propio.

**Tabla 8 (Controlador).** En la fila de FastAPI, columna «Ventajas»,
cambiar «Soporte de WebSocket» por «Respuestas en *streaming* para SSE»;
columna «Limitaciones», reemplazar por «Ninguna relevante para el
alcance». En la fila de Django, la cita dice «2206»: corregir a «2026».

**Párrafo de Vite.** Reemplazar «reenvía las rutas de la API y del
WebSocket (ws: true)» por «reenvía las rutas de la API».

**Tabla 10 (comunicación).** Reemplazar por:

| Alternativa | Ventajas | Limitaciones en este proyecto | Decisión |
|---|---|---|---|
| REST sobre HTTP con JSON | Petición y respuesta simple | El servidor no puede enviar datos por iniciativa propia | Elegida para todas las acciones puntuales |
| Server-Sent Events | Canal del servidor al cliente sobre HTTP común; el navegador lo trae integrado (`EventSource`) y se reconecta solo | Unidireccional | Elegida para transmitir los paquetes de una captura: en ese flujo solo el servidor envía datos |
| Consulta periódica (*polling*) | No requiere conexión persistente; permite retomar una tarea después de recargar la página | Una petición cada medio segundo mientras dura la tarea | Elegida para seguir el avance del reenvío y de la creación de topologías |
| WebSocket | Canal persistente y bidireccional | Exige gestionar la conexión; la bidireccionalidad no se necesita | Usada en la primera versión; sustituida por SSE |

**Tabla 11 (despliegue).** En la fila de Docker, columna «Limitaciones»,
reemplazar por «El reenvío requiere un programa auxiliar fuera de Docker
(sección 3.1.1.3)». En la fila «Instalación directa en la máquina
virtual», cambiar a «Instalación directa en el equipo».

**Tabla 12 (entorno de pruebas).** En la fila de GNS3, columna «Ventajas»,
reemplazar «Se conecta a la máquina virtual mediante un nodo Cloud» por
«Ofrece una API REST para capturar en cualquier enlace y crear
topologías»; columna «Limitaciones», reemplazar por «Requiere la GNS3 VM
y su configuración inicial».

**3.1.2.5 Recorrido de una captura — Reescribir:**

> 1. El usuario elige un enlace, el protocolo y el número de paquetes, y
>    axios envía `POST /api/capture/start`.
> 2. El proxy de Vite reenvía la petición al servidor.
> 3. FastAPI valida el cuerpo con Pydantic y revisa en GNS3 que el
>    proyecto esté abierto y los equipos del enlace encendidos.
> 4. El servidor pide a GNS3 que capture en el enlace y responde con el
>    identificador de la sesión.
> 5. El navegador abre el flujo SSE de la sesión con `EventSource`.
> 6. GNS3 entrega los paquetes como un flujo PCAP; el servidor los separa,
>    los decodifica con Scapy y envía como evento los del protocolo
>    elegido. React los agrega a la tabla.
> 7. Al terminar, el servidor escribe el archivo PCAP e inserta su
>    documento en MongoDB.

**3.1.2.6 Riesgos y limitaciones tecnológicas — Reescribir:**

> ➢ **Inyector fuera de Docker.** El reenvío necesita un programa
> auxiliar que se arranca a mano en WSL 2.
>
> ➢ **Cambios entre versiones de Scapy.** La versión se fijó en 2.7.0 y
> las pruebas del editor están escritas para pasar también con la 2.8.
>
> ➢ **Uso local.** La aplicación atiende a un solo usuario y no tiene
> cuentas. Sus puertos se publican solo en la dirección local del equipo
> (`127.0.0.1`), así que no se abre desde otras computadoras.
>
> ➢ **Contraseña de GNS3.** Se guarda cifrada con AES-256-GCM; la clave
> vive en el mismo equipo, en un volumen de Docker. Protege la contraseña
> de quien copie la base de datos, no de quien controle el equipo.
>
> ➢ **Versiones.** MongoDB se mantiene en la 4.4 (sección 3.1.3).

### 3.1.3 Sistema gestor de base de datos — Corregir

- **3.1.3.1, requerimiento 6:** cambiar por «Compatibilidad con el entorno
  de desarrollo (sección 3.1.1)».
- **Tabla 15, fila «PyMongo síncrono»:** cambiar «igual que sniff() de
  Scapy, y exigiría un hilo aparte» por «y exigiría un hilo aparte».
- **3.1.3.5, «Motivo de la versión»:** agregar al final: «El entorno
  actual (Docker Desktop sobre WSL 2) no se ha probado con una versión más
  nueva; se conservó la 4.4».
- **3.1.3.5, «Acceso desde el backend»:** reemplazar por «Los contenedores
  comparten una red *bridge* de Docker; el servidor alcanza MongoDB por el
  nombre de su servicio (`mongodb:27017`)».
- **3.1.3.6, «Versión sin parches de seguridad»:** cambiar «ya que el
  backend lo alcanza por localhost» por «ya que el servidor lo alcanza por
  la red interna de Docker».
- **3.1.3.6, «Cambio de driver»:** la última oración se puede quitar: la
  versión ya está fijada en el archivo de dependencias.
- **3.1.3.6, «Consistencia entre la base de datos y los archivos»:**
  reemplazar por «El documento y el archivo se escriben en un orden que
  evita que un documento apunte a un archivo inexistente; los casos de
  falla se describen en la sección 4.3.6».

### 3.2.1.1 Requerimientos técnicos — Corregir

Se conservan los identificadores para no romper las referencias. Filas
que cambian en la **Tabla 16**:

| ID | Texto nuevo |
|---|---|
| RF-06 | El sistema deberá capturar los paquetes de un enlace de una topología de GNS3 elegido por el usuario, mediante la API REST de GNS3 |
| RF-07 | El sistema deberá filtrar los paquetes capturados de acuerdo con el protocolo seleccionado |
| RF-20 | El sistema deberá permitir guardar los cambios realizados como una captura nueva, siempre que todos los valores sean válidos para sus campos, sin modificar la captura original |
| RF-21 | El sistema deberá permitir elegir una captura, original o modificada, y los paquetes de ella que se reenviarán |
| RF-22 | El sistema deberá advertir al usuario de las inconsistencias de los paquetes antes de reenviarlos, sin impedir el reenvío de paquetes incoherentes a propósito |
| RF-23 | El sistema deberá enviar los paquetes elegidos a un puerto libre de un nodo de la topología de GNS3, con sus tiempos originales o con un intervalo fijo |
| RF-25 | El sistema deberá permitir exportar una captura, original o modificada, en formato PCAP |
| RF-26 | Se elimina: la selección de paquetes para exportar se sustituye por guardar una captura derivada (decisión D3) |

Filas nuevas al final de la Tabla 16:

| ID | Requerimiento funcional |
|---|---|
| | **Módulo de construcción de topologías** |
| RF-28 | El sistema deberá permitir describir una topología de red mediante un lenguaje de texto, a partir de cero o de una plantilla |
| RF-29 | El sistema deberá validar la descripción mientras se escribe e indicar cada problema con su línea |
| RF-30 | El sistema deberá mostrar el diagrama de la topología y la configuración que se generará para cada equipo |
| RF-31 | El sistema deberá crear la topología en un proyecto nuevo de GNS3, cableada y configurada, informando el avance y permitiendo cancelar |
| | **Gestión de capturas y proyectos** |
| RF-32 | El sistema deberá permitir borrar una captura almacenada, conservando las capturas derivadas de ella |
| RF-33 | El sistema deberá permitir abrir y cerrar proyectos de GNS3 desde el módulo de captura |
| RF-34 | El sistema deberá permitir configurar la conexión con GNS3 (URL, usuario y contraseña) desde la interfaz, comprobándola antes de guardarla |

Filas que cambian en la **Tabla 17**:

| ID | Texto nuevo |
|---|---|
| RNF-03 | La interfaz deberá mantener una apariencia homogénea en todas las vistas: una misma paleta, tipografía, iconos de protocolos y componentes |
| RNF-09 | El servidor no deberá requerir privilegios especiales del sistema operativo ni acceso directo a las interfaces de red del equipo |
| RNF-10 | El sistema deberá impedir la construcción de paquetes con valores que no quepan en sus campos, y explicar las inconsistencias de los demás |
| RNF-20 | El sistema deberá operar con la infraestructura de Windows, Docker Desktop, WSL 2 y GNS3 definida para el proyecto |

La Tabla 17 salta de RNF-11 a RNF-13. Se propone ocupar el RNF-12 con el
requerimiento de seguridad del diseño final:

| ID | Requerimiento no funcional |
|---|---|
| RNF-12 | El sistema deberá guardar cifrada la contraseña de GNS3, no enviarla nunca al navegador y aceptar conexiones solo desde el equipo donde está instalado |

### 3.2.1.2 Recursos de software — Corregir

Reemplazar la Tabla 18 (cuyo título dice «Nombre»; cambiar por «Recursos
de software»):

| Necesidad | Recurso | Estado |
|---|---|---|
| Análisis y edición de paquetes | Scapy | En uso |
| API REST y SSE | FastAPI, uvicorn y Pydantic | En uso |
| Comunicación con GNS3 | httpx | En uso |
| Interfaz de usuario | React, Vite, React Router, axios y React Joyride | En uso |
| Persistencia | MongoDB 4.4 y PyMongo Async | En uso |
| Cifrado de la contraseña de GNS3 | cryptography (AES-256-GCM) | En uso |
| Contenedores y despliegue | Docker Desktop y Docker Compose | En uso |
| Simulación de red | GNS3 y GNS3 VM | En uso |
| Virtualización | VirtualBox (para la GNS3 VM) y WSL 2 | En uso |
| Verificación externa de archivos PCAP | Wireshark | En uso |

### 3.2.1.3 Recursos de hardware y entorno — Corregir

Conservar el equipo anfitrión y reemplazar el resto por:

> ➢ **GNS3 VM (VirtualBox):** ejecuta los equipos de las topologías
> (routers Cisco 7200, switches, hubs y VPCS). Red solo-anfitrión
> 192.168.56.0/24.
>
> ➢ **WSL 2 (Ubuntu 26.04 LTS):** ejecuta el inyector del reenvío. Red en
> modo *mirrored*.
>
> ➢ **Docker Desktop:** ejecuta los contenedores de la interfaz, el
> servidor y MongoDB en una red *bridge*.
>
> ➢ **Restricción identificada:** cada router Cisco 7200 ocupa 512 MB en
> la GNS3 VM, por lo que una topología admite hasta 6 routers.

### 3.2.1.4 Conocimientos técnicos — Sin cambios

### 3.2.1.5 Evidencia de viabilidad — Reescribir con el título «Estado final del sistema»

| Capacidad | Resultado observado | Estado |
|---|---|---|
| Captura en un enlace de GNS3 | Capturas de los ocho protocolos en topologías de GNS3 | Validada |
| Filtrado por protocolo | 763 paquetes de 37 capturas, identificados correctamente al 100 % | Validada |
| Transmisión en tiempo real al navegador | Los paquetes aparecen conforme se capturan (SSE) | Validada |
| Detención de la captura | Inmediata, aun sin tráfico | Validada |
| Guardado en PCAP e indexado | Archivo y documento en MongoDB | Validada |
| Búsqueda de capturas por protocolo y fecha | Filtro en la vista de manipulación | Validada |
| Compatibilidad del PCAP con Wireshark | Una captura ARP con la IP de origen modificada: la derivada muestra el cambio en Wireshark y la original no se altera | Validada |
| Desencapsulación por capas y edición lógica | Ocho protocolos, con opciones de IPv4 y TCP | Validada |
| Validación de coherencia y recálculo | Longitudes y checksums (RFC 1071); reglas por protocolo y entre capas | Validada |
| Reenvío a una topología | Tramas idénticas a las de la captura, con el ritmo original o un intervalo | Validada |
| Exportación | Descarga del PCAP de una captura original o modificada | Validada |
| Construcción de topologías | Topología creada en GNS3 con OSPF, PIM y MSDP funcionando | Validada |

### 3.2.1.6 Riesgos técnicos — Reescribir la tabla

| Riesgo | Mitigación | Estado |
|---|---|---|
| Docker Desktop no da acceso a las interfaces de red | Captura mediante la API de GNS3 | Resuelto |
| La captura requería privilegios de red | Ya no se captura en una interfaz propia | Resuelto |
| Detener la captura podía demorar sin tráfico | La captura espera a la vez el tráfico y la orden de detener | Resuelto |
| MongoDB 5.0 o posterior requiere AVX | Se usa MongoDB 4.4, sin parches de seguridad | Mitigado |
| Motor llegó al fin de su vida | Migración a PyMongo Async | Resuelto |
| Scapy no decodifica DVMRP ni MSDP | Formatos propios sobre los bytes, validados con capturas reales y `mrinfo` | Resuelto |
| Los protocolos multicast son difíciles de generar | Módulo de construcción de topologías con la configuración multicast | Resuelto |
| Un paquete editado de forma inconsistente puede corromper el PCAP | Motor de validación, recálculo y escritura sin alterar los bytes no editados | Resuelto |
| El reenvío puede afectar la red | El reenvío solo se dirige a nodos de GNS3 | Resuelto |
| Docker cambia el puerto de origen UDP del reenvío | Inyector en WSL 2 | Resuelto, con un paso manual |
| La contraseña de GNS3 quedaba en texto plano en un archivo editado a mano | Formulario con prueba de conexión; contraseña cifrada con AES-256-GCM | Resuelto |
| La aplicación y MongoDB (sin contraseña) se podían abrir desde otra computadora de la red | Puertos publicados solo en `127.0.0.1` | Resuelto |
| Instalar la aplicación exigía conocer git y Docker Compose | Paquete de instalación local con archivos de doble clic (sección 4.1.6) | Resuelto; la primera instalación necesita internet |

### 3.2.1.7 Conclusión — Reemplazar

> Con base en lo anterior, el proyecto resultó técnicamente factible. Las
> capacidades planteadas en los objetivos están implementadas y validadas
> contra GNS3 real, y los riesgos técnicos encontrados durante el
> desarrollo se resolvieron o tienen una mitigación definida (capítulo V).

### 3.2.2 Factibilidad operativa — Sin cambios

### 3.2.3 Factibilidad económica — Corregir

- **Tabla de software:** cambiar «Ubuntu Linux (VM)» por «Windows 11
  (licencia del equipo) y Ubuntu en WSL 2». Agregar Docker Desktop
  (gratuito para uso educativo y personal).
- **Párrafo con «virtualización (VirtualBox y Docker)»:** cambiar por
  «virtualización (GNS3 VM en VirtualBox, WSL 2 y Docker)».

### 3.3 Diagramas de casos de uso — Corregir

**3.3.1 Actores, «Topología GNS3».** Reemplazar la primera oración por:

> Sistema externo que representa GNS3 y sus topologías, con el que
> ESCOMPack se comunica mediante su API REST.

y agregar al final:

> También participa en la construcción de topologías, como el sistema en
> el que se crea el proyecto.

**Tabla 30 y diagrama general.**
- Quitar «Cambiar tema claro / oscuro» (CU-06, decisión D1) y, en la
  sección 3.3.1 «Interfaz inicial», la oración sobre el tema.
- Cambiar «Reenviar paquete modificado» por «Reenviar captura».
- Agregar «Construir topología» (módulo de construcción de topologías,
  CU-39 a CU-45) y «Borrar captura» (base de datos, CU-46).
- Agregar «Configurar la conexión con GNS3» (interfaz inicial, CU-47),
  que incluye probar la conexión; GNS3 participa como actor secundario.

**3.3.2 Captura.** Reemplazar el segundo párrafo por:

> Mientras la captura está en curso, el usuario ve cada paquete en la
> tabla y el avance en la barra de progreso; ambos llegan por Server-Sent
> Events. La acción de detener captura extiende a CU-09: solo se puede
> ejecutar con una captura activa, se aplica de inmediato y también
> termina en el guardado del archivo.

En el primer párrafo, cambiar «capturar el tráfico de la interfaz de
red» por «capturar el tráfico del enlace elegido», y «la aplicación del
filtro BPF» por «la aplicación del filtro por protocolo». Agregar al
diagrama «Elegir enlace» (incluido por Iniciar captura) y «Abrir o cerrar
proyecto de GNS3» (extensión).

**3.3.3 Base de datos.** Agregar:

> Borrar captura almacenada, que conserva las capturas derivadas de ella.

**3.3.4 Manipulación.** Reemplazar la última oración por:

> Por último, guardar cambios crea una captura nueva sin modificar la
> original. Solo se impide si algún valor no cabe en su campo; las
> inconsistencias se muestran como advertencias y no impiden guardar.

**3.3.5 Reenvío.** Reescribir (decisión D2); se elimina el caso «Bloquear
reenvío de paquete inválido»:

> Participan el Usuario y la Topología GNS3. El usuario elige la captura,
> original o modificada, el nodo y el puerto libre de destino, los
> paquetes y el ritmo, y solicita el reenvío. Este caso incluye validar la
> selección y el destino, y comprobar que el inyector esté en marcha;
> mientras dura, el usuario ve su avance y puede cancelarlo. Los paquetes
> incoherentes se reenvían tal cual, para observar la reacción de la red.

**3.3.6 Exportación.** Reescribir (decisión D3); los casos de seleccionar
paquetes para exportar se eliminan:

> Solo interviene el Usuario. Desde el resumen de la captura abierta
> solicita la descarga del archivo PCAP, original o modificado. Si hay
> cambios sin guardar, se le avisa que no van incluidos. El análisis
> posterior del archivo en Wireshark ocurre fuera del sistema.

**3.3.7 Construcción de topologías (nuevo).**

> Participan el Usuario y la Topología GNS3. El usuario escribe la
> descripción de la topología o carga una plantilla (CU-39). Mientras
> escribe, el sistema valida el texto y muestra los problemas con su
> línea (CU-40), el diagrama (CU-41) y la configuración de cada equipo
> (CU-42). El usuario puede acomodar los equipos en el diagrama ampliado
> (CU-43, extensión). Si no hay errores, solicita crear la topología en
> GNS3 (CU-44), que incluye crear el proyecto, los nodos con su
> configuración y los enlaces, y puede cancelarse. Al terminar, puede ir
> directamente al módulo de captura con el proyecto elegido (CU-45,
> extensión).

### 3.4 Metodología del desarrollo — Corregir

Los párrafos de 3.4 y la explicación del modelo en espiral de 3.4.1 se
conservan. La parte «Iteraciones del desarrollo del sistema», que
describía las iteraciones **planeadas**, se reemplaza por las
iteraciones **como se ejecutaron**, agrupadas por módulo, con la Tabla
3.4.1 y la Figura 3.4.1: ver [3_4_metodologia.md](3_4_metodologia.md).

## Erratas encontradas en los capítulos I a III

| Dónde | Dice | Debe decir |
|---|---|---|
| 1.2, módulo de manipulación | «arquitectura TPC/IP» | «arquitectura TCP/IP» |
| Tabla 7 | «Sacpy» | «Scapy» |
| Tabla 8, fila de Django | «2206» | «2026» |
| 3.1.1.4, Tabla 2 | «127.17.0.1» | «172.17.0.1» (se elimina con la reescritura) |
| 3.1.3.6 | «PyMongo Aync» | «PyMongo Async» |
| 3.1.3.6 | «particionando» | «particionamiento» |
| 3.2.1.3 | «lo que me impide» | «lo que impide» |
| 3.2.1.7 | «Con base en los anterior» | «Con base en lo anterior» |
| Tabla 18 | Título «Nombre» | «Recursos de software» |
| 3.3.5 | «reenvió» (título) | «reenvío» |
