# 4.1 Arquitectura

Esta sección describe las partes de ESCOMPack, qué hace cada una, cómo se
comunican y en qué equipo se ejecutan. Las secciones 4.4 a 4.7 detallan
cada módulo; aquí solo se presenta el conjunto.

## 4.1.1 Visión general

ESCOMPack es una aplicación web que trabaja **sobre** un simulador de redes:
no genera tráfico propio. Las topologías se ejecutan en GNS3 y ESCOMPack se
conecta a él para crear topologías, observar el tráfico que pasa por un
enlace, guardarlo y volver a inyectarlo. La Figura 4.1.1 muestra los
participantes.

```mermaid
flowchart LR
    U(["Estudiante o profesor"])
    subgraph ESC["ESCOMPack"]
        V["Interfaz web<br/>(navegador)"]
        B["Servidor de la aplicación<br/>(API)"]
        DB[("Índice de capturas<br/>MongoDB")]
        F[/"Archivos de captura<br/>(.pcap)"/]
        I["Inyector<br/>(proceso auxiliar)"]
    end
    subgraph G["GNS3"]
        C["Controlador de GNS3<br/>(API REST)"]
        T["Topología en ejecución<br/>routers, switches, PCs"]
    end
    W["Wireshark u otra<br/>herramienta de análisis"]

    U --> V
    V <-->|"peticiones y respuestas"| B
    B <--> DB
    B <--> F
    B <-->|"proyectos, nodos,<br/>enlaces, capturas"| C
    C <--> T
    B -->|"tramas a reenviar"| I
    I -->|"tramas"| T
    F -.->|"descarga"| W
```

*Figura 4.1.1. Participantes de ESCOMPack y su relación con GNS3.*

- **Interfaz web.** Es lo único que ve el usuario. Tiene cuatro vistas:
  Inicio, Captura, Manipulación y Topologías.
- **Servidor de la aplicación.** Recibe las peticiones de la interfaz,
  aplica las reglas de cada módulo y habla con GNS3, con la base de datos y
  con el disco.
- **Archivos de captura.** Cada captura se guarda como un archivo PCAP, el
  formato estándar que abren Wireshark y tcpdump. Los paquetes viven en
  estos archivos y no en la base de datos.
- **Índice de capturas.** MongoDB guarda un documento por archivo, con su
  protocolo, fecha y número de paquetes, para poder buscarlo (sección 4.3).
- **Controlador de GNS3.** GNS3 ofrece una API REST con la que se manejan
  sus proyectos. ESCOMPack la usa para listar proyectos y enlaces, iniciar
  una captura en un enlace, crear nodos y conectarlos.
- **Inyector.** Un programa pequeño que se ejecuta fuera de los contenedores.
  Solo lo usa el reenvío, porque GNS3 no ofrece una forma directa de meter
  tramas en una topología (sección 4.6).

Sobre esta base se construyen los módulos de la Tabla 4.1.1.

| Módulo | Qué permite hacer | Sección |
|---|---|---|
| Captura | Elegir un enlace de una topología abierta, capturar de 5 a 100 paquetes de un protocolo y verlos llegar en vivo | 4.4 |
| Almacenamiento | Guardar cada captura, buscarla por protocolo o fecha y borrarla | 4.3 |
| Manipulación | Ver un paquete por capas TCP/IP, cambiar sus campos con vista previa y guardar el resultado como captura nueva | 4.5 |
| Exportación | Descargar el archivo PCAP de una captura | 4.5 |
| Reenvío | Volver a meter los paquetes de una captura en un nodo de GNS3 | 4.6 |
| Construcción de topologías | Escribir una topología en un lenguaje sencillo y crearla en GNS3, ya cableada y configurada | 4.7 |

*Tabla 4.1.1. Módulos de ESCOMPack.*

Los ocho protocolos de la unidad de aprendizaje (ARP, ICMP, IGMP, DVMRP,
PIM, MSDP, TCP y UDP) se pueden capturar, manipular y reenviar.

## 4.1.2 Patrón Modelo-Vista-Controlador

La aplicación sigue el patrón **Modelo-Vista-Controlador (MVC)**, con cada
capa en un proceso distinto que se comunica con las demás por red
(Figura 4.1.2).

```mermaid
flowchart TB
    subgraph Vista["Vista: interfaz web (React)"]
        direction LR
        V1["Inicio"] ~~~ V2["Captura"] ~~~ V3["Manipulación"] ~~~ V4["Topologías"]
    end
    subgraph Controlador["Controlador: API (FastAPI)"]
        direction LR
        C1["Valida la petición"] --> C2["Llama al Modelo"] --> C3["Traduce el resultado<br/>o el error a HTTP"]
    end
    subgraph Modelo["Modelo: lógica y datos (Python)"]
        direction LR
        M1["Captura y<br/>análisis"] ~~~ M2["Edición de<br/>paquetes"] ~~~ M3["Reenvío"] ~~~ M4["Construcción<br/>de topologías"] ~~~ M5["Almacenamiento"]
    end
    Vista -->|"1. petición HTTP"| Controlador
    Controlador -->|"2. llamada"| Modelo
    Modelo -->|"3. resultado o error"| Controlador
    Controlador -->|"4. respuesta JSON"| Vista
    Modelo <--> EXT[("GNS3 · MongoDB · archivos")]
```

*Figura 4.1.2. Las tres capas del patrón MVC en ESCOMPack.*

- **Vista.** Una aplicación de una sola página hecha con React. Muestra los
  datos y recoge las acciones del usuario; no contiene reglas de redes.
- **Controlador.** Una API hecha con FastAPI, organizada en grupos de rutas
  (uno por área: captura, capturas guardadas, manipulación, reenvío, GNS3 y
  constructor de topologías). Cada ruta revisa que la petición tenga la
  forma correcta, llama al Modelo y convierte su respuesta en JSON.
- **Modelo.** Toda la lógica: cómo se identifica el protocolo de un
  paquete, qué cambios son válidos, cómo se arma una configuración de
  IOS, etc. El Modelo **no sabe que existe HTTP**. Gracias a eso, sus más
  de 570 pruebas automáticas se ejecutan sin servidor, sin GNS3 y sin
  MongoDB (capítulo V).

### Ejemplo: una petición recorre las tres capas

El usuario pide capturar 5 paquetes ICMP de un enlace. La Vista envía:

```http
POST /api/capture/start
Content-Type: application/json

{
  "project_id": "583f47df-8728-4909-8b8f-62fd2f857daa",
  "link_id": "7bf6c4fd-8488-4d07-ba9c-4667aa13747f",
  "packets": 5,
  "protocol": "icmp"
}
```

1. **Controlador.** Revisa la forma: `packets` debe estar entre 5 y 100 y
   `protocol` debe ser uno de los ocho protocolos. Si se pidieran 500
   paquetes, respondería **422** sin llegar al Modelo.
2. **Modelo.** Revisa el estado de la red: que el proyecto exista y esté
   abierto en GNS3, que el enlace exista, que sus dos extremos estén
   encendidos y que nadie lo esté capturando ya. Si un router está
   apagado, lanza un error de dominio.
3. **Controlador.** Traduce ese error a HTTP:

   ```http
   HTTP/1.1 409 Conflict

   {"detail": "Inicia los nodos en GNS3: R1."}
   ```

   Si todo está bien, responde con el identificador de la sesión:

   ```http
   HTTP/1.1 201 Created

   {"session_id": "0d5c4b1e-6a0f-4e57-9a43-2b8e1f3c7a90"}
   ```

4. **Vista.** Muestra el mensaje de error tal como llega o empieza a
   recibir los paquetes (sección 4.1.3).

La validación ocurre en dos niveles. La Vista restringe el formulario para
avisar al usuario de inmediato, y el Controlador valida siempre, porque es
la única validación que no se puede omitir.

Todos los errores tienen la misma forma, `{"detail": "mensaje"}`, con un
mensaje en español pensado para el usuario. La Tabla 4.1.2 muestra qué
significa cada código.

| Código | Cuándo | Ejemplo de mensaje |
|---|---|---|
| 404 | Lo pedido no existe | Una captura o un proyecto que ya se borró |
| 409 | La petición es válida, pero el estado actual lo impide | «Ya hay un reenvío en curso. Espera a que termine o cancélalo.» |
| 422 | Los datos no tienen sentido | Un rango de paquetes inválido o una topología con errores |
| 502 | GNS3 no responde | «No se pudo comunicar con GNS3. Comprueba que esté abierto.» |
| 503 | El inyector no está en marcha (solo en el reenvío) | «El inyector no está en ejecución. Arráncalo con «Inyector.bat» (paquete de instalación) o con «make inyector» en WSL y vuelve a intentarlo.» |

*Tabla 4.1.2. Códigos de error de la API.*

## 4.1.3 Comunicación entre la interfaz y el servidor

Las interacciones no son todas iguales, así que se usan tres mecanismos.
En todos los casos la interfaz habla solo con su propio origen (rutas
`/api/...`), y el servidor de la interfaz reenvía esas peticiones a la API.
Así el navegador nunca necesita conocer la dirección del servidor.

```mermaid
sequenceDiagram
    autonumber
    participant N as Navegador
    participant A as API
    Note over N,A: 1) REST: una pregunta, una respuesta
    N->>A: GET /api/captures/?protocol=icmp
    A-->>N: 200 [lista de capturas]
    Note over N,A: 2) Server-Sent Events: el servidor empuja datos
    N->>A: GET /api/capture/{sesión}/stream
    A-->>N: event: packet (paquete 1)
    A-->>N: event: packet (paquete 2)
    A-->>N: event: capture_finished
    Note over N,A: 3) Trabajo largo: 202 y consulta periódica
    N->>A: POST /api/forwarding/jobs
    A-->>N: 202 {state: "preparing"}
    loop cada 500 ms
        N->>A: GET /api/forwarding/jobs/current
        A-->>N: {state: "sending", sent: 2, total: 5}
    end
    A-->>N: {state: "finished", sent: 5}
```

*Figura 4.1.3. Los tres mecanismos de comunicación.*

### REST para lo puntual

Listar, validar, editar, guardar, borrar, iniciar y cancelar son acciones
de pregunta y respuesta. Usan REST sobre HTTP con cuerpos JSON. Ejemplo:
buscar las capturas ICMP guardadas. La respuesta real trae varias; aquí se
muestra solo una original (las derivadas de una edición traen además
`modified_packets` y el origen, sección 4.3).

```http
GET /api/captures/?protocol=icmp
```

```json
[
  {
    "id": "6b32e166eacfc4c5b204f65f",
    "filename": "Capture_icmp_20261228_222319_a559ee0c.pcap",
    "protocol": "icmp",
    "packet_count": 5,
    "captured_at": "2026-12-28T22:23:19.139000",
    "source_capture_id": null,
    "modified_packets": null,
    "source_filename": null
  }
]
```

### Server-Sent Events para los paquetes en vivo

Durante una captura, los paquetes deben aparecer en la tabla conforme
llegan, sin que la interfaz pregunte por cada uno. Para eso se usa
**Server-Sent Events (SSE)**: el navegador abre una sola conexión HTTP y el
servidor escribe un evento por paquete. El texto que viaja por la conexión
es este:

```text
event: packet
data: {"number": 1, "source": "192.168.1.1", "destination": "192.168.1.2", "protocol": "icmp", "length": 98, "summary": "Ether / IP / ICMP 192.168.1.1 > 192.168.1.2 echo-request 0 / Raw"}

event: packet
data: {"number": 2, "source": "192.168.1.2", "destination": "192.168.1.1", "protocol": "icmp", "length": 98, "summary": "Ether / IP / ICMP 192.168.1.2 > 192.168.1.1 echo-reply 0 / Raw"}

: keep-alive

event: capture_finished
data: {"session_id": "0d5c4b1e-…", "packet_count": 5, "filename": "Capture_icmp_20261228_222319_a559ee0c.pcap"}
```

Hay tres tipos de evento: `packet`, `capture_finished` y `capture_error`.
La línea `: keep-alive` es un comentario que el servidor manda cada 15
segundos cuando no hay tráfico. Evita que la conexión se cierre mientras se
espera, por ejemplo, el siguiente mensaje de PIM, que los routers mandan
cada 30 segundos.

**Por qué SSE y no WebSocket.** La versión anterior usaba WebSocket, que
permite enviar datos en ambos sentidos. En una captura, sin embargo, solo
el servidor envía datos: la interfaz inicia y detiene la captura con
peticiones REST normales. SSE es HTTP común, el navegador ya lo trae
(`EventSource`) y se reconecta solo. Además, si el usuario cierra la
pestaña, el servidor lo detecta y detiene la captura en GNS3.

### Trabajo largo con consulta periódica

Reenviar una captura y crear una topología tardan de segundos a minutos y
avanzan por etapas. En estos casos la API valida todo, arranca el trabajo
en segundo plano y responde de inmediato **202 Accepted**. Después, la
interfaz pregunta por el avance cada 500 ms:

```http
GET /api/forwarding/jobs/current
```

```json
{
  "job_id": "3f1c…",
  "filename": "Capture_icmp_20261228_222319_a559ee0c.pcap",
  "target": "PC1 Ethernet0",
  "state": "sending",
  "total": 5,
  "sent": 2,
  "estimated_seconds": 4.0,
  "error": null,
  "created_at": "2026-12-31T18:02:11Z",
  "finished_at": null
}
```

**Por qué no SSE aquí.** El usuario puede salir de la vista o recargar la
página mientras el trabajo sigue. Con la consulta periódica, al volver
basta preguntar por el trabajo actual (`.../current`) para retomar la barra
de avance. La interfaz no guarda nada y no hay que reconstruir una
conexión.

### Comunicación con GNS3, la base de datos y el inyector

| Entre | Cómo | Para qué |
|---|---|---|
| Servidor ↔ GNS3 | HTTP con autenticación básica (API REST v2 de GNS3); el usuario y la contraseña se configuran desde la interfaz (sección 4.1.5) | Proyectos, nodos, enlaces y configuraciones. El tráfico de una captura llega como un flujo PCAP continuo |
| Servidor ↔ MongoDB | Protocolo de MongoDB | Índice de capturas y datos de la conexión con GNS3 |
| Servidor → inyector | TCP: cada trama precedida de su longitud | Tramas a reenviar |
| Inyector → GNS3 | UDP hacia un nodo Cloud temporal | Las mismas tramas, que GNS3 entrega en el enlace |

*Tabla 4.1.3. Comunicación con los sistemas externos.*

Un detalle importante para redes: ESCOMPack **no captura con una tarjeta de
red propia** ni necesita permisos especiales. Le pide a GNS3 que capture en
un enlace y lee el resultado. Esto reemplaza el diseño anterior, que
capturaba con Scapy desde una máquina virtual conectada a la topología por
un nodo Cloud.

## 4.1.4 Arquitectura física

La Figura 4.1.4 muestra dónde se ejecuta cada parte en el equipo de
desarrollo y de pruebas. Todo corre en un solo equipo con Windows; no hay
servidores externos ni servicios en la nube.

```mermaid
flowchart TB
    subgraph WIN["Equipo con Windows 11"]
        NAV["Navegador<br/>127.0.0.1:5173"]
        subgraph GNS["GNS3 2.2.63 (aplicación de escritorio)"]
            GL["Controlador y servidor «local»<br/>127.0.0.1:3080"]
            CL["Cloud temporal<br/>del reenvío"]
        end
        subgraph VM["GNS3 VM en VirtualBox<br/>red solo-anfitrión 192.168.56.0/24"]
            NODOS["Servidor «vm»: routers c7200,<br/>switches, hubs y VPCS"]
        end
        subgraph WSL["WSL 2 (Ubuntu 26.04)"]
            INY["Inyector<br/>127.0.0.1:8765"]
        end
        subgraph DOCK["Docker Desktop: red bridge ESCOMPack-network (172.18.0.0/16)"]
            FE["frontend · 172.18.0.4<br/>Vite · puerto 5173"]
            BE["backend · 172.18.0.3<br/>FastAPI · puerto 8000"]
            MG[("mongodb · 172.18.0.2<br/>MongoDB 4.4 · puerto 27017")]
        end
        VOL[/"Carpeta de capturas<br/>backend/captures"/]
        MV[("Volumen mongo_data")]
        SV[("Volumen escompack_secrets<br/>clave de cifrado")]
    end

    NAV -->|"HTTP"| FE
    FE -->|"/api → backend:8000"| BE
    BE -->|"mongodb:27017"| MG
    MG --- MV
    BE --- VOL
    BE --- SV
    BE -->|"host.docker.internal:3080"| GL
    GL <-->|"controla"| NODOS
    BE -->|"host.docker.internal:8765"| INY
    INY -->|"UDP"| CL
    CL ---|"enlace"| NODOS
```

*Figura 4.1.4. Diagrama de despliegue.*

| Nodo | Qué ejecuta | Características |
|---|---|---|
| Equipo anfitrión | Windows 11, el navegador, GNS3 y los demás nodos | AMD Ryzen 5 7530U (6 núcleos, 12 hilos), 16 GB de RAM |
| GNS3 2.2.63 | El controlador (recibe las peticiones de ESCOMPack) y el servidor «local», donde se crea el Cloud del reenvío | Aplicación de Windows, puerto 3080 |
| GNS3 VM | El servidor «vm», donde corren los equipos de las topologías: routers Cisco 7200 (Dynamips), switches, hubs y PCs virtuales (VPCS) | Máquina virtual de VirtualBox, red solo-anfitrión 192.168.56.0/24 |
| WSL 2 | El inyector del reenvío | Ubuntu 26.04, red en modo *mirrored* |
| Docker Desktop 29 | Los tres contenedores de ESCOMPack | Tabla 4.1.5 |

*Tabla 4.1.4. Nodos de despliegue.*

| Contenedor | Imagen | Software principal | Puerto | Datos persistentes |
|---|---|---|---|---|
| `frontend` | node:24.19-alpine | Node 24.19, React 19, Vite | 127.0.0.1:5173 | — |
| `backend` | python:3.14.4-slim | Python 3.14.4, FastAPI 0.139, Scapy 2.7.0, PyMongo 4.19, cryptography 51 | 127.0.0.1:8000 | Carpeta de capturas del proyecto y volumen `escompack_secrets` |
| `mongodb` | mongo:4.4 | MongoDB 4.4.30 | 127.0.0.1:27017 | Volumen `mongo_data` |

*Tabla 4.1.5. Contenedores.*

Ningún contenedor necesita permisos especiales de red: ESCOMPack no abre
sockets *raw*, porque el tráfico lo captura GNS3. Las capturas se escriben
en una carpeta del equipo y la base de datos en un volumen de Docker, así
que ambas sobreviven aunque se borren los contenedores.

Los tres puertos se publican **solo en `127.0.0.1`**: la aplicación se abre
desde el mismo equipo y no se ve desde otras redes (sección 4.1.5).

### Recorrido de una petición

Para que el navegador llegue al servidor y el servidor llegue a GNS3 se
combinan tres mecanismos de red de Docker:

1. El navegador abre `http://localhost:5173`. Docker publica el puerto 5173
   del contenedor `frontend` en la dirección `127.0.0.1` de Windows, así
   que la petición llega a Vite, pero solo desde el mismo equipo.
2. Todas las peticiones de la interfaz usan rutas relativas (`/api/...`).
   Vite actúa como *proxy* inverso: las reenvía a `http://backend:8000`.
   El nombre `backend` lo resuelve el DNS interno de la red
   `ESCOMPack-network` a 172.18.0.3. Como el navegador solo habla con su
   propio origen, no hace falta configurar CORS.
3. El servidor llega a MongoDB por el mismo DNS interno (`mongodb:27017`).
4. Para salir hacia Windows, el servidor usa `host.docker.internal`, un
   nombre que Docker Desktop resuelve a la dirección del anfitrión. Así
   llega al controlador de GNS3 (puerto 3080) y al inyector (puerto 8765).
5. El controlador de GNS3 manda las órdenes de nodos y enlaces a la GNS3
   VM por la red solo-anfitrión (192.168.56.0/24).

La capa lógica se reparte así:

| Capa lógica | Dónde se ejecuta |
|---|---|
| Vista | Contenedor `frontend`, que entrega la aplicación al navegador |
| Controlador y Modelo | Contenedor `backend` |
| Índice de capturas | Contenedor `mongodb` |
| Archivos PCAP | Carpeta del equipo, montada en `backend` |

*Tabla 4.1.6. De la arquitectura lógica a la física.*

El Controlador y el Modelo comparten contenedor, así que su separación es
lógica y no física.

### Por qué el reenvío necesita el inyector y el Cloud en Windows

Para reenviar, se crea en GNS3 un nodo **Cloud** que recibe tramas por UDP
y las entrega en un enlace. GNS3 solo acepta datagramas que vengan de una
dirección y un puerto fijos. Desde un contenedor eso no es posible, porque
Docker Desktop cambia el puerto de origen de los datagramas que salen. Por
eso el servidor entrega las tramas al inyector por TCP, y el inyector,
fuera de Docker, las manda por UDP desde el puerto acordado.

El Cloud se crea en el servidor «local» de Windows y no en la VM: WSL 2
comparte su dirección `127.0.0.1` con Windows, pero no con la VM. GNS3 se
encarga de unir el enlace entre el Cloud (en Windows) y el nodo de destino
(en la VM). El detalle está en la sección 4.6.

> **Nota.** Esta es la arquitectura de desarrollo, con recarga automática
> del código. La forma de instalar ESCOMPack en el equipo de un estudiante
> o profesor (paquete de instalación local) se describe en la sección 4.1.6.

## 4.1.5 Protección de la aplicación local

ESCOMPack se instala en la computadora de cada estudiante o profesor, para
un solo usuario y sin cuentas propias. Por eso su protección se basa en dos
medidas: que no se pueda abrir desde otra computadora y que la contraseña
de GNS3 no quede legible en el disco.

**Solo desde el mismo equipo.** Docker publica los puertos de la interfaz
(5173), de la API (8000) y de MongoDB (27017) únicamente en `127.0.0.1`.
En el paquete de instalación local la medida va más lejos: solo se publica
la interfaz y la API y MongoDB no tienen ningún puerto fuera de Docker
(sección 4.1.6).
Otra computadora de la misma red no puede abrir la aplicación ni leer la
base de datos, que no pide usuario ni contraseña. Entre contenedores, el
tráfico va por la red interna de Docker y no usa esos puertos.

**La conexión con GNS3 se configura desde la interfaz.** GNS3 protege su
API con un usuario y una contraseña. En lugar de escribirlos en un archivo
de configuración, el usuario los captura en la ventana «Conexión con GNS3»
(botón **Configurar** de Inicio, sección 4.2). Al guardar:

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant V as Interfaz
    participant S as Servidor
    participant G as GNS3
    participant M as MongoDB

    U->>V: URL, usuario y contraseña
    V->>S: PUT /api/gns3/connection
    S->>G: GET /v2/version con esos datos
    alt GNS3 responde con su versión 2.2
        S->>S: cifra la contraseña (AES-256-GCM)
        S->>M: guarda URL, usuario y contraseña cifrada
        S->>S: el cliente de GNS3 usa los datos nuevos
        S-->>V: 200 · «Conectado a GNS3 2.2.63.»
    else GNS3 no responde
        S->>M: guarda igual (se puede configurar antes de abrir GNS3)
        S-->>V: 200 · aviso «GNS3 no respondió en esa URL»
    else 401, otro servicio o versión distinta
        S-->>V: 422 · motivo (no se guarda nada)
    end
```

*Figura 4.1.5. Guardar la conexión con GNS3.*

Respuestas reales de los casos que no se guardan:

| Caso | Respuesta (422) |
|---|---|
| Usuario o contraseña incorrectos | «GNS3 rechazó el usuario o la contraseña. Están en %APPDATA%\GNS3\2.2\gns3_server.ini, sección [Server] (user y password).» |
| En la URL responde otro servicio | «En http://host.docker.internal:5173 responde otro servicio, no GNS3 (código 403).» |
| URL mal escrita | «La URL debe empezar con http:// o https:// y tener servidor.» |

*Tabla 4.1.7. Conexiones rechazadas.*

La contraseña **nunca vuelve al navegador**. La consulta de la conexión
responde así (respuesta real):

```json
{
  "url": "http://host.docker.internal:3080",
  "user": "admin",
  "password_set": true,
  "source": "saved",
  "updated_at": "2027-01-01T02:56:37.516000",
  "notice": null
}
```

La ventana muestra «Contraseña guardada (cifrada)» con un botón para
cambiarla. El cambio se aplica al momento, sin reiniciar el servidor. Cómo
se cifra y dónde vive la clave se explica en la sección 4.3.7.

## 4.1.6 Paquete de instalación local

El equipo del usuario no necesita el repositorio ni las herramientas de
desarrollo. Se le entrega un paquete de instalación: un archivo `.zip` con
el código de la aplicación y unos archivos de doble clic para Windows. Tres
decisiones le dan forma:

- **Se entrega el código, no las imágenes de Docker.** La primera vez,
  `Instalar.bat` construye las imágenes en el propio equipo (necesita
  internet unos minutos). Así no hace falta publicar imágenes en un
  registro ni que el usuario tenga una cuenta en él. El paquete pesa unos
  15 MB.
- **El inyector sigue en WSL**, por las mismas razones de la sección
  4.1.4. `Inyector.bat` lo arranca y revisa que WSL tenga python3 y la red
  en modo *mirrored*; si falta ese modo, ofrece agregarlo.
- **La lógica vive en un script de PowerShell** (`escompack.ps1`) y cada
  `.bat` solo lo llama. El `.bat` pide a PowerShell que ejecute el script
  sin cambiar la política de ejecución del equipo.

La Figura 4.1.6 muestra el despliegue resultante. La diferencia con la
Figura 4.1.4 está en el contenedor `frontend` y en lo que se publica.

```mermaid
flowchart TB
    subgraph WIN["Equipo del usuario con Windows"]
        NAV["Navegador<br/>http://localhost:8090"]
        GNS["GNS3 2.2 y GNS3 VM"]
        subgraph WSL["WSL 2"]
            INY["Inyector<br/>127.0.0.1:8765"]
        end
        subgraph DOCK["Docker Desktop: proyecto escompack-local"]
            FE["frontend<br/>nginx · interfaz compilada<br/>publicado en 127.0.0.1:8090"]
            BE["backend<br/>FastAPI · usuario sin privilegios<br/>sin puerto publicado"]
            MG[("mongodb<br/>sin puerto publicado")]
        end
        V1[("Volumen captures<br/>archivos PCAP")]
        V2[("Volumen mongo_data")]
        V3[("Volumen secrets<br/>clave de cifrado")]
        BAT["Instalar.bat, Iniciar.bat,<br/>Inyector.bat… → escompack.ps1"]
    end

    NAV -->|"HTTP"| FE
    FE -->|"/api → backend:8000"| BE
    BE -->|"mongodb:27017"| MG
    BE --- V1
    MG --- V2
    BE --- V3
    BE -->|"host.docker.internal:3080"| GNS
    BE -->|"host.docker.internal:8765"| INY
    INY -->|"UDP"| GNS
    BAT -.->|"docker compose"| DOCK
    BAT -.->|"wsl.exe"| INY
```

*Figura 4.1.6. Despliegue del paquete de instalación local.*

| Aspecto | Desarrollo (sección 4.1.4) | Paquete de instalación |
|---|---|---|
| Interfaz | Servidor de Vite con recarga, puerto 5173 | Compilada una sola vez y servida por nginx 1.28 |
| Puertos publicados | 5173, 8000 y 27017, en `127.0.0.1` | Solo 8090, en `127.0.0.1` |
| Código | Carpeta del repositorio montada en los contenedores | Copiado dentro de las imágenes |
| Usuario del servidor | `root` | `escompack`, sin privilegios |
| Archivos PCAP | Carpeta `backend/captures` | Volumen de Docker |
| Conexión con GNS3 | Formulario o archivo `.env` | Solo el formulario: el paquete no lleva `.env` |

*Tabla 4.1.8. Diferencias entre el despliegue de desarrollo y el del paquete.*

nginx cumple el papel que tenía el *proxy* de Vite: entrega la interfaz y
reenvía `/api/` al servidor por la red interna de Docker, así que el
navegador sigue hablando con un solo origen. Para los Server-Sent Events
de la captura (sección 4.1.3) nginx no acumula la respuesta en un búfer:
cada paquete llega al navegador en cuanto el servidor lo envía. Además,
nginx agrega cabeceras que impiden que otra página incruste la aplicación
o que el navegador adivine el tipo de un archivo.

El servidor corre con un usuario sin privilegios porque no los necesita
(no abre sockets *raw*; el tráfico lo captura GNS3). Si alguien
aprovechara una falla de la API, no obtendría permisos de administrador
dentro del contenedor.

### Archivos del paquete

| Archivo | Qué hace |
|---|---|
| `Instalar.bat` | Revisa los requisitos, construye las imágenes y abre la aplicación |
| `Iniciar.bat` | Levanta los contenedores, espera a que la aplicación responda y abre el navegador |
| `Detener.bat` | Detiene los contenedores; los datos se conservan |
| `Inyector.bat` | Arranca el inyector del reenvío en WSL |
| `Estado.bat` | Muestra qué está en marcha y si la aplicación alcanza al inyector |
| `Exportar.bat` | Copia los archivos PCAP a una carpeta de Windows |
| `Actualizar.bat` | Pasa a la versión de la carpeta: detiene, reconstruye las imágenes, inicia y borra las imágenes viejas |
| `Desinstalar.bat` | Quita contenedores e imágenes; borra los datos solo si el usuario escribe BORRAR |
| `LEEME.txt` | Instrucciones de instalación, primer uso, actualización y problemas frecuentes |
| `VERSION.txt` | Versión del paquete; `Actualizar.bat` la muestra |

*Tabla 4.1.9. Archivos que ve el usuario.*

Antes de iniciar, el script revisa que Docker Desktop esté abierto y que el
puerto 8090 esté libre. Esta segunda revisión existe por un defecto
encontrado en las pruebas: Docker Desktop no avisa cuando el puerto ya lo
usa otro programa; los contenedores arrancan, pero la página nunca abre
(sección 5.7). El puerto se lee del archivo `docker-compose.yml` del
paquete, así que cambiarlo ahí basta.

Los datos viven en tres volúmenes de Docker y no en la carpeta del
paquete. Por eso se conservan al detener, al actualizar (se reemplaza la
carpeta por la del `.zip` nuevo y se ejecuta `Actualizar.bat`) y al
desinstalar, salvo que el usuario pida borrarlos. Las imágenes toman su
nombre del proyecto de Docker Compose (`escompack-local-backend`,
`escompack-local-frontend`); al actualizar se borran solo las de ese
proyecto que quedaron sin uso.
