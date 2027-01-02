# Conceptos para entender ESCOMPack

Guía de estudio para los autores: qué hay que saber para explicar cómo
funciona la aplicación y defenderla ante los sinodales. Cada concepto dice
**qué es**, **dónde aparece en ESCOMPack** y una **pregunta** para
comprobar que se entendió.

No repite los campos de los protocolos: están en
[PROTOCOLS_STUDY_GUIDE.md](PROTOCOLS_STUDY_GUIDE.md). Tampoco el código
archivo por archivo: para eso están `docs/technical_documentation/` y el
anexo A del reporte.

## Índice

1. [Ruta de estudio](#1-ruta-de-estudio)
2. [Redes](#2-redes)
3. [Captura de paquetes](#3-captura-de-paquetes)
4. [Manipulación de paquetes](#4-manipulación-de-paquetes)
5. [Reenvío](#5-reenvío)
6. [Construcción de topologías](#6-construcción-de-topologías)
7. [Backend](#7-backend)
8. [Base de datos](#8-base-de-datos)
9. [Frontend](#9-frontend)
10. [Contenedores y despliegue](#10-contenedores-y-despliegue)
11. [Seguridad](#11-seguridad)
12. [Pruebas](#12-pruebas)
13. [Preguntas probables de los sinodales](#13-preguntas-probables-de-los-sinodales)

---

## 1. Ruta de estudio

Si el tiempo es poco, este orden da una visión completa de afuera hacia
adentro:

| # | Tema | Sección | Por qué primero |
|---|---|---|---|
| 1 | Arquitectura: navegador → nginx/Vite → FastAPI → MongoDB y GNS3 | [7.1](#71-arquitectura-en-capas-y-mvc) | Es el mapa de todo lo demás |
| 2 | Encapsulamiento y modelo TCP/IP | [2.1](#21-encapsulamiento-y-modelo-tcpip) | Manipulación muestra los paquetes por capas |
| 3 | Formato PCAP y cómo GNS3 entrega la captura | [3.1](#31-formato-pcap), [3.2](#32-cómo-captura-gns3) | Es la materia prima de tres módulos |
| 4 | Server-Sent Events | [3.3](#33-server-sent-events-sse) | Así se ven los paquetes en vivo |
| 5 | Disección, campos automáticos y checksum | [4](#4-manipulación-de-paquetes) | El módulo más grande |
| 6 | Por qué existe el inyector | [5](#5-reenvío) | La decisión técnica más difícil de explicar |
| 7 | Lenguaje de topologías y su validación | [6](#6-construcción-de-topologías) | El módulo más nuevo |
| 8 | Docker, volúmenes y el paquete | [10](#10-contenedores-y-despliegue) | Cómo se instala |
| 9 | Seguridad | [11](#11-seguridad) | Pregunta segura en la defensa |

---

## 2. Redes

### 2.1 Encapsulamiento y modelo TCP/IP

- **Qué es:** cada capa envuelve los datos de la de arriba con su propio
  encabezado: datos → segmento TCP/UDP → paquete IP → trama Ethernet. Al
  recibir, se desenvuelve en orden inverso.
- **En ESCOMPack:** Manipulación muestra cada paquete en **cuatro pestañas**
  (enlace, internet, transporte, aplicación). ARP está en la de enlace;
  IGMP, PIM y DVMRP van directo sobre IP (número de protocolo 2, 103, 2);
  MSDP va sobre TCP (puerto 639).
- **Pregunta:** ¿por qué IGMP aparece en la capa de internet y MSDP en la
  de aplicación?

### 2.2 Dominio de difusión y segmento

- **Qué es:** el conjunto de equipos que reciben una trama de difusión
  (`ff:ff:ff:ff:ff:ff`). Un switch o un hub **no** lo divide; un router sí.
- **En ESCOMPack:** el validador de topologías agrupa en un segmento todo lo
  conectado por switches y hubs, y exige **una sola red IP por segmento**.
- **Pregunta:** si PC1 y PC2 están en el mismo switch pero en redes
  distintas, ¿qué problema reporta ESCOMPack y por qué?

### 2.3 Unicast, difusión y multicast

- **Qué es:** a un equipo, a todos los del segmento, o a un **grupo**
  (direcciones 224.0.0.0/4) al que solo se unen los interesados.
- **En ESCOMPack:** cuatro de los ocho protocolos son de multicast:
  - **IGMP:** la PC o el router avisa «quiero recibir el grupo 239.1.1.1»;
  - **PIM:** los routers construyen el árbol por donde viaja el grupo;
  - **DVMRP:** protocolo viejo de multicast; en la topología aparece con
    `mrinfo`;
  - **MSDP:** dos routers de dominios PIM distintos se cuentan qué fuentes
    conocen.
- **Pregunta:** ¿qué hace `R2 igmp-join 239.1.1.1` y qué paquetes genera?

### 2.4 Enrutamiento: OSPF y rutas estáticas

- **Qué es:** cómo un router sabe a dónde mandar un paquete de otra red.
  Una **ruta estática** se escribe a mano; **OSPF** es un protocolo de
  estado de enlace en el que los routers se descubren y calculan rutas
  solos.
- **En ESCOMPack:** `R1 ospf` activa OSPF (proceso 1, área 0) en todas las
  interfaces con IP; `ruta R1 0.0.0.0/0 via 10.0.12.2` es una estática. El
  validador revisa con una búsqueda en anchura (BFS) que cada router
  alcance las redes que necesita.
- **Pregunta:** ¿por qué se descartó RIPv2? (Lenguaje, temporizadores,
  alcance, mezcla con OSPF y paquetes RIP dentro de las capturas UDP.)

### 2.5 Direcciones MAC y cómo aprende un switch

- **Qué es:** el switch anota en qué puerto vio cada MAC de origen y manda
  las tramas solo a ese puerto.
- **En ESCOMPack:** en el reenvío las tramas salen **tal cual se
  capturaron**, con sus MAC originales; el switch aprende esas MAC en el
  puerto del Cloud temporal.
- **Pregunta:** ¿qué pasa en la tabla del switch cuando se reenvía una
  captura?

---

## 3. Captura de paquetes

### 3.1 Formato PCAP

- **Qué es:** el formato de archivo de Wireshark y tcpdump. Un
  **encabezado global** de 24 bytes (número mágico, versión, tipo de enlace)
  y, por cada paquete, un **encabezado de registro** de 16 bytes (segundos,
  microsegundos, longitud guardada, longitud original) seguido de los bytes
  de la trama.
- **En ESCOMPack:** `services/pcap_stream.py` lee el flujo poco a poco
  (`PcapStreamParser`): GNS3 lo manda en fragmentos que no coinciden con
  los límites de los paquetes, así que acumula bytes hasta tener un registro
  completo. `services/pcap_file.py` lee y escribe archivos completos **sin
  tocar los bytes** de los paquetes.
- **Pregunta:** ¿qué pasa si un fragmento del flujo termina a la mitad de un
  paquete?

### 3.2 Cómo captura GNS3

- **Qué es:** GNS3 no captura en la tarjeta de red de la computadora.
  **uBridge**, el programa que une los equipos simulados, copia lo que pasa
  por un **enlace** y el servidor de GNS3 lo entrega como un flujo PCAP por
  su API (`/v2/projects/{id}/links/{id}/pcap`).
- **En ESCOMPack:** `services/gns3_client.py` pide ese flujo con `httpx`.
  Por eso la aplicación no necesita permisos de administrador ni sockets
  *raw*: solo habla HTTP con GNS3.
- **Pregunta:** ¿por qué ESCOMPack puede capturar sin ser administrador?

### 3.3 Server-Sent Events (SSE)

- **Qué es:** una respuesta HTTP que **no termina**: el servidor va
  escribiendo eventos (`event: packet`, `data: {...}`) y el navegador los
  recibe con `EventSource`. Solo va del servidor al cliente; para eso basta
  y es más simple que WebSocket.
- **En ESCOMPack:** la captura en vivo manda los eventos `packet`,
  `capture_finished` y `capture_error`. nginx del paquete lleva
  `proxy_buffering off` para que cada paquete llegue en cuanto sale, y el
  backend manda un comentario cada 15 s para que la conexión no se cierre.
- **Pregunta:** ¿por qué SSE y no WebSocket? ¿Qué pasaría con el búfer de
  nginx activado?

### 3.4 Identificación del protocolo

- **Qué es:** decidir qué protocolo trae una trama leyendo campos clave:
  EtherType (0x0806 = ARP, 0x0800 = IPv4), número de protocolo de IP (1
  ICMP, 2 IGMP, 6 TCP, 17 UDP, 103 PIM) y puertos (639 = MSDP).
- **En ESCOMPack:** `services/packet_analysis.py`. DVMRP va dentro de IGMP
  (tipo 0x13), así que hay que mirar un nivel más.
- **Pregunta:** ¿cómo distingue ESCOMPack un paquete DVMRP de uno IGMP?

---

## 4. Manipulación de paquetes

### 4.1 Disección y reconstrucción con Scapy

- **Qué es:** **disecar** es convertir bytes en capas con campos;
  **reconstruir** es volver a bytes. Scapy hace ambas cosas para Ethernet,
  ARP, IPv4, ICMP, TCP y UDP.
- **En ESCOMPack:** `services/packet_editor/headers.py`. Scapy está
  **fijado en 2.7.0**: la 2.8 disecciona IGMP a su manera y agrega una
  opción *Router Alert* que la trama no traía.
- **Pregunta:** ¿por qué IGMP, DVMRP, PIM y MSDP se editan sobre sus bytes
  y no con Scapy?

### 4.2 Fidelidad

- **Qué es:** editar un campo con su propio valor debe devolver **los
  mismos bytes**. Si Scapy reconstruye lo que el usuario no tocó, puede
  cambiar el relleno, el orden de las opciones o un checksum.
- **En ESCOMPack:** hay pruebas con una captura real
  (`tests/data/captura_gns3.pcap`). El **relleno de Ethernet** (tramas de
  menos de 60 bytes) se corta con la longitud total de IP y solo se repone
  si el tamaño no cambió.
- **Pregunta:** ¿qué es el relleno de Ethernet y por qué no es parte de los
  datos?

### 4.3 Campos editables, automáticos y de solo lectura

- **Qué es:** longitudes y checksums dependen de otros campos
  (**automáticos**); algunos no tienen sentido editarlos (**solo lectura**,
  como los tipos de ARP).
- **En ESCOMPack:** los automáticos se recalculan solos; «Fijar a mano»
  (`manual: true`) deja el valor del usuario y el paquete queda marcado
  `auto_inconsistent`. Se permiten paquetes incoherentes **a propósito**:
  sirven para ver cómo reacciona la red.
- **Pregunta:** ¿qué diferencia hay entre un **error**, una **advertencia**
  y un aviso **informativo**?

### 4.4 Checksum de Internet (RFC 1071)

- **Qué es:** suma en complemento a uno de palabras de 16 bits, y se
  invierte el resultado. TCP y UDP lo calculan con un **pseudoencabezado**
  (IP de origen y destino, protocolo y longitud).
- **En ESCOMPack:** `services/packet_editor/messages.py` lo calcula para los
  mensajes editados por bytes. En UDP, un checksum 0 significa «sin
  checksum».
- **Pregunta:** ¿por qué cambiar la IP de destino obliga a recalcular el
  checksum de TCP?

### 4.5 Opciones de IPv4 y TCP

- **Qué es:** campos opcionales al final del encabezado (MSS, *window
  scale*, *timestamps*, NOP, fin de lista). El encabezado se mide en
  palabras de 32 bits (IHL en IPv4, `dataofs` en TCP), así que a veces lleva
  relleno.
- **En ESCOMPack:** se pueden editar, quitar y agregar al final. Se leen y
  escriben **como bytes**, porque Scapy las normaliza. El catálogo no ofrece
  una opción que ya está (ni NOP si la lista ya la trae).
- **Pregunta:** si se agrega una opción de 3 bytes, ¿qué pasa con IHL o
  `dataofs` y con el relleno?

### 4.6 PCAP derivado

- **Qué es:** la captura original **nunca** se modifica; «Guardar» escribe
  un PCAP nuevo con los paquetes editados y un documento que recuerda de qué
  captura salió.
- **En ESCOMPack:** `services/manipulation.py`. Al borrar una original, las
  derivadas se conservan (`source_capture_id: None`, `source_filename`
  guarda el nombre).
- **Pregunta:** ¿por qué no se edita la captura original?

---

## 5. Reenvío

### 5.1 El camino de los paquetes

```text
backend (Docker) --TCP 8765--> inyector (WSL) --UDP--> Cloud temporal de GNS3 --enlace--> nodo elegido
```

- **Qué es:** GNS3 tiene un nodo **Cloud** que conecta un puerto de la
  topología con un túnel UDP. ESCOMPack crea uno temporal
  (`ESCOMPack-reenvio`), lo enlaza a un puerto libre del nodo elegido y
  manda cada trama como un datagrama UDP.
- **Por qué el inyector:** uBridge solo acepta datagramas de **un origen
  exacto** (IP y puerto), y Docker Desktop **reescribe el puerto de origen**
  al salir del contenedor. Por eso los datagramas los manda un programa
  pequeño fuera de Docker (`scripts/injector.py`, en WSL), que recibe las
  tramas del backend por TCP.
- **WSL en modo *mirrored*:** el 127.0.0.1 de WSL es el de Windows, donde
  escucha uBridge.
- **Pregunta:** ¿por qué no manda el backend los datagramas directamente?

### 5.2 *Length-prefixed framing*

- **Qué es:** TCP es un flujo de bytes, sin mensajes. Para separar tramas,
  cada una va precedida de su longitud; un mensaje de longitud 0 termina la
  sesión.
- **En ESCOMPack:** el protocolo entre `services/injector_client.py` y
  `scripts/injector.py` (`ping` y `send`).
- **Pregunta:** ¿qué pasaría si se mandaran las tramas por TCP sin
  longitud?

### 5.3 Tiempos con reloj monótono

- **Qué es:** un reloj que solo avanza (`time.monotonic`), aunque cambie la
  hora del sistema.
- **En ESCOMPack:** para respetar los **tiempos originales** de la captura
  o un intervalo fijo, el reenvío calcula cada envío con ese reloj.
- **Pregunta:** ¿por qué no usar la hora del sistema?

### 5.4 Tareas en segundo plano y estado

- **Qué es:** la API responde **202 Accepted** en cuanto valida la
  petición, y el trabajo sigue en una tarea de `asyncio`; el frontend
  pregunta el estado cada 500 ms.
- **En ESCOMPack:** `services/forwarding.py` (y lo mismo en el despliegue
  de topologías). Un reenvío a la vez. Al terminar, primero **borra el
  Cloud** y después fija el estado final, para no decir «terminado» con
  basura en GNS3.
- **Pregunta:** ¿por qué validar todo antes de responder 202?

---

## 6. Construcción de topologías

### 6.1 Un lenguaje descriptivo

- **Qué es:** una instrucción por línea (`router R1 R2`, `R1 f0/0 -- R2
  f0/0`, `ip R1 f0/0 10.0.12.1/24`, `R1 ospf`). Se eligió en lugar de un
  editor visual porque GNS3 ya es uno, y porque la IA de la fase 4
  escribirá el mismo lenguaje.
- **En ESCOMPack:** `services/topology_builder/parser.py`. Una línea mala
  se reporta y se salta; `difflib` sugiere el nombre más parecido.
- **Pregunta:** ¿por qué un lenguaje y no arrastrar equipos?

### 6.2 Algoritmos del validador

| Algoritmo | Para qué |
|---|---|
| **Union-find** (con *path halving*) | Agrupar en segmentos lo conectado por switches y hubs |
| Detección de **ciclos** | Switches en anillo sin STP inundan la red |
| **BFS** (búsqueda en anchura) | Comprobar que cada router alcance las redes por vecinos OSPF o rutas |
| **Fruchterman-Reingold** | Dibujar el diagrama: los enlaces atraen y los equipos se repelen; empieza en círculo para ser determinista |

- **Pregunta:** ¿por qué union-find es adecuado para agrupar segmentos?

### 6.3 Configuración generada

- **Qué es:** para cada router, una *startup-config* de IOS (interfaces,
  OSPF, PIM, IGMP, MSDP); para cada PC, un script de VPCS. Se escriben
  **antes** de arrancar los nodos.
- **En ESCOMPack:** `configs.py`. La consola entra directo en `R1#`
  (`privilege level 15`). El router es un **Cisco c7200**, que GNS3 no trae;
  la vista ofrece su imagen y avisa mientras falte la plantilla.
- **Pregunta:** ¿qué pasa si el despliegue falla a la mitad? (Se borra el
  proyecto completo y después se informa.)

### 6.4 Fase 4 (especificada, no construida)

La IA recibirá la descripción en español y escribirá el lenguaje;
`analyze` valida y los errores vuelven al modelo, hasta 3 vueltas. Nunca
despliega. Ver
[topology_ai_module.md](../technical_documentation/topology_ai_module.md).

---

## 7. Backend

### 7.1 Arquitectura en capas y MVC

- **Qué es:** separar la presentación, la lógica y los datos.
- **En ESCOMPack:**

  | Capa | Dónde | Papel |
  |---|---|---|
  | Vista | `frontend/` (React) | Lo que ve el usuario |
  | Controlador | `api/v1/routers/` | Reciben la petición, validan con Pydantic y delegan; son **delgados** |
  | Modelo y lógica | `services/` | Todo el trabajo real |
  | Datos | MongoDB y archivos `.pcap` | Persistencia |

- **Pregunta:** ¿por qué los routers no contienen lógica?

### 7.2 API REST y códigos HTTP

- **Qué es:** recursos con URL y verbos (`GET` leer, `POST` crear o actuar,
  `PUT` reemplazar, `DELETE` borrar). El código dice qué pasó.
- **En ESCOMPack:** 200 y 201 éxito, 202 aceptado (en segundo plano), 404
  no existe, 409 conflicto (ya hay una captura o un reenvío), 422 datos
  inválidos, 503 servicio no disponible (GNS3 o el inyector). Los errores
  siempre son `{"detail": "..."}` en español (`error_handlers.py`).
- **Pregunta:** ¿qué diferencia hay entre 409 y 422?

### 7.3 Programación asíncrona

- **Qué es:** con `async`/`await`, un solo hilo atiende muchas peticiones:
  mientras una espera la red, atiende otra. El trabajo pesado de archivos va
  a otro hilo con `asyncio.to_thread` para no bloquear.
- **En ESCOMPack:** FastAPI, PyMongo async y `httpx` son asíncronos. Una
  captura puede durar minutos sin detener el resto de la aplicación.
- **Pregunta:** ¿qué pasaría si se leyera un PCAP grande sin `to_thread`?

### 7.4 Pydantic y validación

- **Qué es:** modelos que validan la forma de los datos de entrada y salida
  (tipos, longitudes, rangos).
- **En ESCOMPack:** `schemas/`. Un JSON mal formado nunca llega a los
  servicios: FastAPI responde 422 antes.

---

## 8. Base de datos

### 8.1 MongoDB, documentos y colecciones

- **Qué es:** base de datos de documentos JSON (BSON), sin esquema fijo.
- **En ESCOMPack:** las capturas guardan su **índice** en MongoDB
  (proyecto, enlace, protocolo, fecha, número de paquetes, nombre del
  archivo) y los **bytes** en el `.pcap`. La colección `settings` guarda la
  conexión con GNS3.
- **Pregunta:** ¿por qué los paquetes no se guardan dentro de MongoDB?
  (Los `.pcap` se abren en Wireshark y el tamaño de un documento es
  limitado.)

### 8.2 Consistencia entre archivo e índice

- Al guardar una captura, si MongoDB falla se **conserva** el `.pcap` y el
  error dice su nombre. Al borrar, primero el documento, luego las
  referencias de las derivadas y al final el archivo: nunca queda un
  documento que apunte a un archivo inexistente.

---

## 9. Frontend

### 9.1 React: componentes, estado y *hooks*

- **Qué es:** la interfaz se arma con **componentes** (funciones que
  devuelven JSX). El **estado** (`useState`) cambia lo que se ve; los
  **efectos** (`useEffect`) hablan con el exterior (API, temporizadores). Un
  *hook* propio (`usePacketPreview`, `useForwardJob`…) agrupa lógica
  reutilizable.
- **En ESCOMPack:** cada pantalla tiene sus `components/` y `hooks/`.
  **React Compiler** memoriza solo los componentes.
- **Pregunta:** ¿qué hace `usePacketEdits`?

### 9.2 Patrones que se repiten

| Patrón | Qué es | Dónde |
|---|---|---|
| ***Debounce*** | Esperar 300 ms sin cambios antes de pedir algo | Vista previa de Manipulación, análisis del texto de topologías |
| **Cancelar peticiones** (`AbortController`) | Si llega una petición nueva, se cancela la vieja | `useApiGet` |
| **Sondeo** | Preguntar el estado cada cierto tiempo | Reenvío y despliegue (500 ms), requisitos del c7200 (5 s) |
| **Estado en la URL** | La captura abierta va en `?capture=<id>` | Manipulación |
| **`localStorage`** | Guardar en el navegador | Borrador de topologías, posiciones, recorridos vistos, sonido |
| **Confirmar al salir** (`useBlocker`) | Avisar antes de perder cambios | Manipulación |

### 9.3 Proxy de Vite y un solo origen

- En desarrollo, Vite reenvía `/api/...` al backend; en el paquete lo hace
  nginx. El navegador solo habla con **un origen**, así que no hace falta
  CORS.

---

## 10. Contenedores y despliegue

### 10.1 Docker: imagen, contenedor, volumen y red

| Concepto | Qué es | En ESCOMPack |
|---|---|---|
| **Imagen** | Plantilla de solo lectura con el sistema y el programa | Una para el backend y otra para el frontend |
| **Contenedor** | Una imagen en ejecución | `frontend`, `backend`, `mongodb` |
| **Volumen** | Carpeta que sobrevive al contenedor | `mongo_data`, `captures`, `secrets` |
| **Red de Compose** | Los contenedores se llaman por nombre | El backend llega a `mongodb:27017` |
| **Puerto publicado** | Lo que se ve desde fuera de Docker | Solo `127.0.0.1:8090` en el paquete |

- **Pregunta:** si se borra el contenedor del backend, ¿se pierden las
  capturas? (No: están en un volumen.)

### 10.2 Desarrollo y paquete

| Desarrollo | Paquete |
|---|---|
| Vite con recarga, el código montado desde la carpeta | nginx con la interfaz compilada; el código dentro de la imagen |
| API y MongoDB publicados en `127.0.0.1` | Solo nginx publicado |
| Backend como `root` | Backend como el usuario sin privilegios `escompack` |

### 10.3 nginx como proxy inverso

- **Qué es:** un servidor que recibe todas las peticiones y las reparte:
  los archivos de la interfaz los sirve él; `/api/` lo pasa al backend.
- **En ESCOMPack:** `frontend/nginx.conf`. Es la única puerta: la API no
  tiene puerto propio fuera de Docker. Agrega cabeceras de seguridad.

### 10.4 El paquete de instalación

- `make paquete` arma un `.zip` con el código; `Instalar.bat` construye las
  imágenes en el equipo. Los `.bat` llaman a un script de PowerShell que
  revisa los requisitos (Docker Desktop, puerto libre, WSL con python3 y
  modo *mirrored*). `Actualizar.bat` reconstruye con la carpeta nueva sin
  tocar los volúmenes.

---

## 11. Seguridad

| Medida | Qué protege |
|---|---|
| Puertos solo en `127.0.0.1` | Nadie de la red local llega a la aplicación ni a MongoDB |
| nginx como única puerta | La API y la documentación automática no quedan expuestas |
| Contraseña de GNS3 cifrada con **AES-256-GCM** | Quien lea la base de datos no la obtiene. GCM cifra y **autentica**: detecta si alguien alteró el dato |
| **Nonce** de 96 bits nuevo por cifrado | Cifrar dos veces lo mismo da resultados distintos |
| **AAD** (`escompack/gns3.password`) | El dato cifrado no sirve si se copia a otro campo |
| Clave en un volumen aparte, permisos 0600 | Separada de la base de datos |
| La API nunca devuelve la contraseña | Ni el formulario la ve |
| Backend sin privilegios | Si se aprovecha una falla, no es `root` en el contenedor |
| Probar antes de guardar la conexión | No se guardan datos que GNS3 rechaza |

- **Pregunta:** ¿qué diferencia hay entre cifrar y *hashear*, y por qué
  aquí se cifra? (Hay que recuperar la contraseña para mandarla a GNS3.)

---

## 12. Pruebas

| Tipo | Herramienta | Qué comprueba |
|---|---|---|
| Unitarias y de API | `pytest` con `anyio` | Lógica, servicios y rutas (642 pruebas) |
| Dobles de prueba | Clientes falsos de GNS3, `httpx.MockTransport` | Probar sin GNS3 ni red |
| Interfaz | jsdom (un navegador simulado en Node) | Pantallas completas contra el backend real |
| Reales | GNS3, Wireshark, Windows | Capturas, reenvío, topologías y el paquete |

- **Pregunta:** ¿cómo se prueba el reenvío sin GNS3? ¿Y cómo se comprobó
  con GNS3 real?

---

## 13. Preguntas probables de los sinodales

1. **¿Qué aporta ESCOMPack sobre Wireshark?** Wireshark captura y analiza,
   pero no edita ni reenvía paquetes a la topología, ni construye
   topologías configuradas. ESCOMPack junta todo en un flujo guiado para la
   materia.
2. **¿Por qué GNS3 y no equipos reales o Packet Tracer?** GNS3 ejecuta IOS
   real y deja capturar el tráfico de cualquier enlace por su API.
3. **¿Cómo garantizan que editar no daña el paquete?** Fidelidad: mismo
   valor, mismos bytes, probado con capturas reales; la original nunca se
   modifica.
4. **¿Por qué dejan mandar paquetes incoherentes?** Es didáctico: ver cómo
   reacciona la red a un checksum o una longitud equivocados.
5. **¿Por qué el inyector está fuera de Docker?** Docker reescribe el
   puerto de origen y uBridge solo acepta uno exacto (sección 5.1).
6. **¿Cómo se usaron los ocho protocolos?** Con dos topologías de captura
   (dos VPCS y dos routers con multicast), que hoy el constructor crea
   solo.
7. **¿Qué metodología siguieron?** Modelo en espiral: una vuelta por módulo
   (objetivos, riesgos, desarrollo y prueba, planeación de la siguiente).
8. **¿Qué limitaciones tiene?** PIM y DVMRP se muestran como bytes más allá
   del encabezado; MSDP no reensambla TCP; un reenvío a la vez; solo GNS3
   2.2; la IA está especificada, no construida (sección 4.8 del reporte).
9. **¿Cómo lo instala un alumno?** Un `.zip`, doble clic en `Instalar.bat`
   con Docker Desktop y WSL; los datos quedan en volúmenes.
10. **¿Qué pasa si alguien más usa la computadora?** La aplicación solo
    escucha en `127.0.0.1` y la contraseña de GNS3 está cifrada.
