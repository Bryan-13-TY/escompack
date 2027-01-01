# 4.4 Módulo de captura

El módulo de captura permite elegir un enlace de una topología de GNS3,
capturar de 5 a 100 paquetes de uno de los ocho protocolos y verlos llegar
en una tabla mientras se capturan. Al terminar, la captura se guarda como
archivo PCAP y queda disponible para manipularla, descargarla o reenviarla.

## 4.4.1 De dónde sale el tráfico

En el diseño anterior, una máquina virtual con Linux se conectaba a la
topología mediante un nodo Cloud, y Scapy capturaba en su tarjeta de red.
Ese diseño tenía tres problemas:

- solo veía el tráfico que llegaba a esa tarjeta;
- había que preparar la red de la máquina virtual para cada topología;
- el contenedor necesitaba permisos especiales de red.

El diseño actual usa una función que GNS3 ya ofrece: **capturar en
cualquier enlace**, la misma que usa su interfaz gráfica al abrir
Wireshark. ESCOMPack le pide a GNS3 que capture en el enlace elegido y
recibe los paquetes como un flujo continuo en formato PCAP (Figura 4.4.1).

```mermaid
flowchart LR
    subgraph TOPO["Topología en GNS3"]
        PC1["PC1<br/>192.168.1.2"] ---|"enlace capturado"| R1["R1<br/>192.168.1.1"]
        R1 --- R2["R2"]
        R2 --- PC2["PC2"]
    end
    CAP(("punto de<br/>captura")):::cap
    PC1 -.- CAP -.- R1
    CAP ==>|"flujo PCAP<br/>(bytes continuos)"| ESC["ESCOMPack"]
    ESC ==>|"un evento por paquete"| NAV["Tabla en el navegador"]
    classDef cap fill:#fde68a,stroke:#b45309
```

*Figura 4.4.1. GNS3 captura en el enlace y ESCOMPack recibe el flujo.*

Con esto se puede escuchar **cualquier** enlace de la topología, entre
routers o entre un switch y una PC, sin agregar equipos y sin que el
contenedor tenga acceso directo a la red.

## 4.4.2 Antes de capturar

La vista de captura muestra los proyectos de GNS3 y, al elegir uno, sus
enlaces con un nombre legible formado por los equipos y sus interfaces.
Para cada enlace, el servidor indica si se puede capturar en este momento
y, si no, por qué:

Ejemplo real con la topología de la sección 4.7 recién creada, con solo
PC1 encendida (el switch de GNS3 siempre está activo):

```http
GET /api/gns3/projects/1cf6f27d-e8b8-40fa-986a-41bc7161db17/links
```

```json
[
  {"link_id": "1074dc2e-…", "label": "PC1 e0 ↔ SW1 e1",
   "capturable": true,  "blocked_reason": null},
  {"link_id": "57982580-…", "label": "R1 f0/0 ↔ R2 f0/0",
   "capturable": false, "blocked_reason": "Inicia los nodos en GNS3: R1, R2."},
  {"link_id": "a72d5482-…", "label": "R1 f1/0 ↔ SW1 e0",
   "capturable": false, "blocked_reason": "Inicia los nodos en GNS3: R1."},
  {"link_id": "57140f46-…", "label": "R2 f1/0 ↔ PC2 e0",
   "capturable": false, "blocked_reason": "Inicia los nodos en GNS3: R2, PC2."}
]
```

Así el usuario sabe por qué un enlace no está disponible **antes** de
intentarlo. Al pulsar «Iniciar captura», el servidor vuelve a revisar las
mismas condiciones, porque el estado de GNS3 pudo cambiar mientras tanto
(Figura 4.4.2).

```mermaid
flowchart TD
    A(["Iniciar captura"]) --> B{"¿El proyecto<br/>existe?"}
    B -- No --> E1["404: El proyecto no existe en GNS3."]
    B -- Sí --> C{"¿Está abierto?"}
    C -- No --> E2["409: El proyecto «X» está cerrado.<br/>Ábrelo para continuar."]
    C -- Sí --> D{"¿El enlace existe?"}
    D -- No --> E3["404: El enlace no existe en este proyecto."]
    D -- Sí --> F{"¿Ya se captura<br/>en GNS3?"}
    F -- Sí --> E4["409: El enlace ya tiene una captura activa.<br/>Detén esa captura en GNS3 antes de continuar."]
    F -- No --> G{"¿Sus dos equipos<br/>están encendidos?"}
    G -- No --> E5["409: Inicia los nodos en GNS3: R1, R2."]
    G -- Sí --> H{"¿ESCOMPack ya<br/>captura ahí?"}
    H -- Sí --> E6["409: Ya hay una captura activa en este enlace."]
    H -- No --> OK(["201: sesión creada"])
```

*Figura 4.4.2. Condiciones para iniciar una captura, con sus mensajes reales.*

La vista también permite abrir un proyecto cerrado y cerrar uno abierto
sin ir a GNS3. Al cerrar un proyecto se detienen sus equipos, y no se
permite cerrarlo si tiene una captura en curso.

Puede haber varias capturas a la vez, por ejemplo en dos pestañas, pero
solo **una por enlace**.

## 4.4.3 Recorrido de una captura

La Figura 4.4.3 muestra una captura completa de 5 paquetes ICMP.

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant V as Interfaz
    participant A as Servidor ESCOMPack
    participant G as GNS3
    participant D as Disco y MongoDB

    U->>V: Elige enlace, ICMP y 5 paquetes
    V->>A: POST /api/capture/start
    A->>G: Consulta proyecto, nodos y enlace
    A->>G: Inicia la captura en el enlace
    A-->>V: 201 {session_id}
    V->>A: GET /api/capture/{id}/stream (SSE)
    loop hasta reunir 5 paquetes ICMP
        G-->>A: fragmento del flujo PCAP
        A->>A: separa los paquetes y revisa su protocolo
        alt es ICMP
            A-->>V: event: packet
            V-->>U: nueva fila en la tabla
        else otro protocolo
            A->>A: lo descarta
        end
    end
    A->>G: Detiene la captura
    A->>D: Escribe el .pcap y su documento
    A-->>V: event: capture_finished {filename}
    V-->>U: «Captura guardada»
```

*Figura 4.4.3. Secuencia de una captura.*

La captura en GNS3 empieza en cuanto el servidor acepta la petición. Los
paquetes que lleguen antes de que la interfaz abra el flujo SSE esperan en
una cola de la sesión, así que no se pierde ninguno.

Los pasos 7 a 10 son el centro del módulo. Por el enlace pasa **todo** el tráfico
(ARP, OSPF, PIM…), y el servidor solo publica y cuenta los paquetes del
protocolo elegido. La sección 4.4.6 explica cómo los reconoce.

Si el usuario pulsa «Detener captura» antes de reunir los paquetes, se
guarda lo que se haya capturado hasta ese momento. Si cierra la pestaña o
sale de la vista, el servidor detecta que la conexión se cerró y detiene
la captura en GNS3, para que no quede ninguna corriendo sin nadie que la
reciba.

## 4.4.4 Estados de una captura

```mermaid
stateDiagram-v2
    [*] --> Capturando: POST /start validado
    Capturando --> Capturando: llega un paquete del protocolo
    Capturando --> Guardando: se reunieron los paquetes
    Capturando --> Guardando: el usuario la detiene
    Capturando --> Guardando: se cerró la pestaña
    Guardando --> Terminada: PCAP y documento guardados
    Guardando --> Terminada: sin paquetes (no se guarda nada)
    Capturando --> Fallida: GNS3 falla o el flujo está dañado
    Guardando --> Fallida: MongoDB falla (el PCAP se conserva)
    Terminada --> [*]
    Fallida --> [*]
```

*Figura 4.4.4. Estados de una sesión de captura.*

**La detención es inmediata.** Mientras captura, el servidor espera dos
cosas a la vez: el siguiente fragmento de GNS3 y una orden de detención. Lo
que ocurra primero gana, y lo otro se cancela. En el diseño anterior, la
orden de detener se revisaba solo al llegar el siguiente paquete. Con PIM,
cuyos routers envían un *Hello* cada 30 segundos, eso podía significar
esperar medio minuto.

En todos los casos, terminada o fallida, el servidor ordena a GNS3 detener
su captura: nunca queda una captura abierta en el enlace.

## 4.4.5 Cómo se separan los paquetes del flujo

GNS3 entrega la captura como un flujo de bytes en formato **PCAP**, el
mismo de un archivo `.pcap`. El flujo llega en fragmentos de tamaño
arbitrario que no respetan los límites de los paquetes: un paquete puede
llegar partido en dos fragmentos, o varios paquetes en uno solo.

El formato PCAP permite separarlos porque **cada paquete va precedido de
su longitud**, una técnica conocida como *length-prefixed framing*. La
Figura 4.4.5 muestra los primeros bytes reales de una captura ICMP de
ESCOMPack.

```text
Encabezado global (24 bytes, una sola vez)
d4 c3 b2 a1   número mágico: PCAP clásico, bytes en orden little-endian,
              marcas de tiempo en microsegundos
02 00 04 00   versión 2.4
00 00 00 00   zona horaria (sin uso)
00 00 00 00   precisión (sin uso)
ff ff 00 00   longitud máxima capturada: 65 535 bytes
01 00 00 00   tipo de enlace 1: Ethernet

Registro del paquete 1 (16 bytes de encabezado + 98 bytes de datos)
66 e1 32 6b   segundos:      28/12/2026 22:23:34 UTC
bb 19 0d 00   microsegundos: 858 555
62 00 00 00   bytes guardados: 98   ◄── longitud que permite separar
62 00 00 00   bytes originales: 98
00 50 79 66 68 01  00 50 79 66 68 00  08 00     Ethernet: destino, origen, IPv4
45 00 00 54 e1 66 00 00 40 01 15 ef            IPv4: TTL 64, protocolo 1 (ICMP)
c0 a8 01 01 c0 a8 01 02 …                      192.168.1.1 → 192.168.1.2
```

*Figura 4.4.5. Bytes reales del inicio de un flujo PCAP.*

El lector funciona como una **máquina de estados con un búfer**
(Figura 4.4.6).

```mermaid
stateDiagram-v2
    [*] --> EsperaEncabezado
    EsperaEncabezado --> EsperaEncabezado: hay menos de 24 bytes
    EsperaEncabezado --> LeeRegistros: llegan 24 bytes (se leen orden y tipo de enlace)
    LeeRegistros --> LeeRegistros: hay un registro completo (16 + longitud): se entrega el paquete
    LeeRegistros --> LeeRegistros: falta parte del registro: espera el siguiente fragmento
    LeeRegistros --> Error: longitud mayor a 256 KiB
    Error --> [*]
```

*Figura 4.4.6. Lector incremental del flujo PCAP.*

Cada fragmento nuevo se agrega al búfer. Mientras el búfer contenga un
registro completo, el lector lo extrae; lo que sobra espera al siguiente
fragmento. Ejemplo con el paquete anterior, de 114 bytes entre encabezado
y datos:

| Llega | Búfer | El lector |
|---|---|---|
| Fragmento de 60 bytes | 60 | Lee el encabezado global (24). Quedan 36: el registro necesita 114, espera |
| Fragmento de 100 bytes | 136 | Completa el registro de 114 y entrega el paquete 1. Quedan 22, espera |

*Tabla 4.4.1. El mismo paquete llega partido en dos fragmentos.*

El número mágico también indica el orden de los bytes y si las marcas de
tiempo vienen en micro o nanosegundos. Un registro que dijera medir más de
256 KiB se rechaza: ninguna trama Ethernet real mide eso, así que solo
puede deberse a un flujo dañado, y aceptarlo llenaría la memoria. Las
pruebas automáticas entregan el mismo flujo **byte por byte** y comprueban
que el resultado es idéntico al de entregarlo completo.

## 4.4.6 Cómo se reconoce cada protocolo

Cada paquete separado se decodifica con Scapy y se compara con el
protocolo elegido. El criterio sigue los encabezados que estudia la unidad
de aprendizaje (Tabla 4.4.2).

| Protocolo | Se reconoce por | Ejemplo real capturado con ESCOMPack |
|---|---|---|
| ARP | EtherType 0x0806 | `ARP who has 192.168.1.50 says 192.168.1.1` |
| ICMP | IPv4, campo *Protocolo* = 1 | `ICMP 192.168.1.1 > 192.168.1.2 echo-request` |
| IGMP | IPv4, *Protocolo* = 2 | Consulta general de R1 a 224.0.0.1 (tipo 0x11) |
| DVMRP | IGMP cuyo primer byte (tipo) es 0x13 | 10.0.12.1 → 10.0.12.2, tipo 0x13, código 0x05 (*Ask Neighbors 2*, el que manda `mrinfo`) |
| PIM | IPv4, *Protocolo* = 103 | *Hello* de 10.0.12.1 a 224.0.0.13 (todos los routers PIM) |
| MSDP | TCP con puerto de origen o destino 639 | `TCP 10.0.12.1:59028 > 10.0.12.2:639` |
| TCP | IPv4, *Protocolo* = 6 | `TCP 10.10.1.10:63755 > 10.10.2.10:http S` (un SYN) |
| UDP | IPv4, *Protocolo* = 17 | `UDP 192.168.1.1:7124 > 192.168.1.2:5000` |

*Tabla 4.4.2. Criterio de cada protocolo.*

Hay dos protocolos que viajan **dentro** de otro:

- **DVMRP** no tiene número de protocolo propio: viaja como un mensaje
  IGMP de tipo 0x13. Por eso, al capturar IGMP también aparecen los
  mensajes DVMRP.
- **MSDP** es una sesión TCP entre dos routers en el puerto 639. Por eso,
  al capturar TCP también aparece MSDP.

Este comportamiento es el mismo que tenían los filtros BPF del diseño
anterior (`igmp` y `tcp`). Para que la tabla no confunda al estudiante, la
columna «Protocolo» siempre muestra el más específico: un paquete al puerto
639 dice «msdp» aunque se haya capturado como TCP.

Cada paquete aceptado llega a la tabla con número, origen, destino,
protocolo, longitud y resumen. Así se ve en el flujo SSE un mensaje DVMRP
real:

```json
{"number": 1, "source": "10.0.12.1", "destination": "10.0.12.2",
 "protocol": "dvmrp", "length": 60,
 "summary": "Ether / 10.0.12.1 > 10.0.12.2 igmp / Raw / Padding"}
```

La longitud es de 60 bytes porque Ethernet exige ese mínimo y la trama se
completa con relleno (*Padding*). El módulo de manipulación separa ese
relleno de los datos reales (sección 4.5).

PIM, DVMRP y MSDP solo aparecen en topologías con routers configurados
para multicast. El módulo de construcción de topologías (sección 4.7)
crea esas topologías ya configuradas, con temporizadores cortos para que
los mensajes aparezcan en segundos.

## 4.4.7 Guardado

Al terminar, si hubo al menos un paquete, se escribe el archivo con un
nombre que identifica el protocolo, la fecha y la hora (UTC) y la sesión:

```text
Capture_icmp_20261228_222319_a559ee0c.pcap
```

Cada paquete conserva la **marca de tiempo que le puso GNS3** al
capturarlo, no la hora en que llegó a ESCOMPack. Así, al abrir el archivo
en Wireshark, los tiempos entre paquetes son los reales. El reenvío los
usa para reproducir el mismo ritmo (sección 4.6).

Después se registra el documento en MongoDB (sección 4.3). Si MongoDB
fallara, el archivo **no se borra**, porque esos paquetes no se pueden
volver a capturar. El usuario recibe un mensaje con el nombre del archivo
para abrirlo en Wireshark:

> La captura se guardó en el archivo «Capture_icmp_…pcap», pero no se pudo
> registrar en la base de datos (…), así que no aparecerá en la lista de
> capturas. Puedes abrir el archivo con Wireshark.

## 4.4.8 La vista de captura

> **[Captura de pantalla: vista de Captura durante una captura]**

La vista tiene tres partes:

- **Formulario:** proyecto (con «Abrir proyecto» y «Cerrar proyecto»),
  enlace (con el motivo si está bloqueado), protocolo con su icono y
  número de paquetes (5 a 100).
- **Avance:** barra con los paquetes capturados contra los pedidos y el
  botón «Detener captura».
- **Tabla en vivo:** una fila por paquete, en el orden en que llegan.

Cada inicio, fin y error suena (se puede silenciar) y siempre va
acompañado de un mensaje visible. Un recorrido guiado explica cada parte la
primera vez que se abre la vista. Desde el módulo de topologías, el botón
«Ir a Captura» abre esta vista con el proyecto recién creado ya elegido.

## 4.4.9 Limitaciones

| Limitación | Motivo |
|---|---|
| De 5 a 100 paquetes por captura | El propósito es didáctico: pocos paquetes, revisables uno por uno |
| Una captura a la vez por enlace | GNS3 admite una sola captura por enlace |
| Solo enlaces Ethernet | Todas las topologías de la unidad de aprendizaje son Ethernet; otro tipo de enlace se rechaza con un mensaje |
| El filtro se aplica en ESCOMPack | Todo el tráfico del enlace pasa por el servidor. Con el tráfico de una topología didáctica, unos cuantos paquetes por segundo, no es un problema |
| GNS3 puede abrir Wireshark al capturar | Es una preferencia de GNS3 (*Automatically start the packet capture application*); el manual indica cómo desactivarla |

*Tabla 4.4.3. Limitaciones del módulo de captura.*
