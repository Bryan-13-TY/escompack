# Módulo de captura de paquetes

Especificación del módulo que captura el tráfico de un enlace de una
topología de GNS3, lo filtra por protocolo, lo muestra en vivo en el
navegador y lo guarda como archivo PCAP con su registro en MongoDB.

**Estado:** terminado y probado contra GNS3 real con los ocho protocolos
(ARP, ICMP, IGMP, DVMRP, PIM, MSDP, TCP y UDP). El diseño actual (API de
GNS3 + Server-Sent Events) entró el 6 de diciembre de 2026 (`df98ed6`,
`1202d7d`); el WebSocket y la captura con `sniff()` se quitaron el 19 de
diciembre (`d9fde1f`). El guardado y el índice se describen en
[database_module.md](database_module.md).

## 1. Decisiones de diseño

| # | Decisión |
|---|---|
| 1 | Se captura con la **API de GNS3** (`start_capture` y el flujo `GET .../pcap` de un enlace), no con Scapy sobre una interfaz de red. Así se escucha cualquier enlace de la topología, sin máquinas virtuales ni permisos de red en el contenedor. |
| 2 | Los paquetes llegan al navegador por **Server-Sent Events** (SSE): el servidor solo empuja datos y el cliente solo pide iniciar o detener, que va por HTTP normal. |
| 3 | El **filtro por protocolo** se aplica en el backend, paquete por paquete, después de disecarlo con Scapy (no con BPF). |
| 4 | Cada captura es una **sesión** con su propio ID: puede haber varias a la vez, pero **una sola por enlace**. |
| 5 | La captura pide de **5 a 100 paquetes** del protocolo elegido; termina sola al reunirlos o cuando el usuario la detiene. |
| 6 | Al terminar con al menos un paquete, se guarda el **PCAP** y su **documento en MongoDB**. Si MongoDB falla, el PCAP se conserva (§8). |

## 2. Arquitectura

```
Navegador ──POST /api/capture/start──────────────► FastAPI ──► TopologyService.ensure_capturable
    │                                                 │            (proyecto abierto, enlace libre,
    │◄──────────────── 201 {session_id} ──────────────┤             nodos iniciados)
    │                                                 │
    ├──GET /api/capture/{id}/stream (EventSource)───► │ CaptureManager ──► CaptureSession.run()
    │◄──── event: packet ×N, capture_finished ────────┤                        │
    │                                                 │      Gns3Client ◄──────┤ start_capture
    └──POST /api/capture/{id}/stop──────────────────► │      (API v2)          │ stream_pcap (bytes)
                                                      │                        │ PcapStreamParser
                                                      │                        │ dissect + filtro
                                                      │      CaptureStorage ◄──┘ .pcap + MongoDB
```

| Archivo (`backend/app/`) | Para qué |
|---|---|
| `api/v1/routers/captures.py` | Endpoints `/api/capture/...` y el flujo SSE (§3) |
| `api/v1/routers/topology.py`, `services/topology.py` | Proyectos y enlaces de GNS3 para elegir dónde capturar; `ensure_capturable` (§4) |
| `services/capture_manager.py` | `CaptureManager`: crea, registra, detiene y apaga sesiones |
| `services/capture_session.py` | `CaptureSession`: una captura de principio a fin (§5) |
| `services/gns3_client.py` | `Gns3Client`: `start_capture`, `stop_capture`, `stream_pcap` |
| `services/pcap_stream.py` | `PcapStreamParser`: separa el flujo PCAP en paquetes (§6) |
| `services/packet_analysis.py` | Disecciona, filtra por protocolo y resume cada paquete (§7) |
| `services/capture_storage.py` | `CaptureStorage`: escribe el PCAP y su documento (§8) |
| `schemas/capture_request.py`, `capture_response.py`, `packet_summary.py` | `CaptureRequest`, `Protocols`, `CaptureStarted`, `CaptureSessionStatus`, `PacketSummary` |

`main.py` crea, al arrancar (*lifespan*), un solo `Gns3Client`, el
`CaptureStorage` y el `CaptureManager`; al apagar, `manager.shutdown()`
detiene las sesiones activas (les da 5 s y luego cancela sus tareas).

## 3. API

| Método y ruta | Qué hace |
|---|---|
| `POST /api/capture/start` | Valida y crea la sesión (201 `{session_id}`). Cuerpo: `{project_id, link_id, packets, protocol}` |
| `GET /api/capture/{session_id}/stream` | Flujo SSE de la sesión (`text/event-stream`) |
| `POST /api/capture/{session_id}/stop` | Pide detenerla (202 `{"status": "stopping"}`); el cierre llega por el flujo |
| `GET /api/capture/{session_id}/status` | `{session_id, status, packet_count}`; `status` es `pending`, `running`, `finished` o `failed` |
| `GET /api/gns3/status` | Si GNS3 responde y su versión |
| `GET /api/gns3/projects` | Proyectos, ordenados por nombre |
| `POST /api/gns3/projects/{id}/open` / `close` | Abre o cierra un proyecto (cerrar detiene sus nodos; 409 con una captura activa) |
| `GET /api/gns3/projects/{id}/links` | Enlaces con su etiqueta legible («PC1 e0 ↔ SW1 e1»), `capturable` y `blocked_reason` |

`CaptureRequest` valida con Pydantic: `project_id` y `link_id` son UUID,
`packets` va de 5 a 100 y `protocol` es uno de los ocho valores de
`Protocols` (`arp`, `icmp`, `igmp`, `dvmrp`, `pim`, `msdp`, `tcp`, `udp`).

Errores: 404 si el proyecto, el enlace o la sesión no existen; 409 si el
proyecto está cerrado, algún nodo del enlace está detenido, el enlace ya
captura en GNS3 o ya tiene una sesión de ESCOMPack (`LinkBusyError`); 422
si el cuerpo es inválido; 502 si GNS3 no responde. Los errores posteriores
al 201 llegan por el flujo como `capture_error`.

### 3.1 Eventos del flujo

```
event: packet
data: {"number": 1, "source": "192.168.1.1", "destination": "192.168.2.1",
       "protocol": "icmp", "length": 98, "summary": "Ether / IP / ICMP ..."}

event: capture_finished
data: {"session_id": "...", "packet_count": 20, "filename": "Capture_icmp_..._1a2b3c4d.pcap"}

event: capture_error
data: {"message": "..."}
```

`capture_finished` y `capture_error` son terminales: después el servidor
cierra el flujo. Cada 15 s sin eventos se manda un comentario SSE
(`: keep-alive`) para que ningún intermediario corte la conexión. Si el
cliente se desconecta antes del evento final (cierra la pestaña o sale de
la vista), el generador del flujo termina y **detiene la captura**: no
queda ninguna corriendo sin nadie que la reciba.

## 4. Antes de iniciar: `ensure_capturable`

`POST /start` primero pregunta a GNS3 por el proyecto, sus nodos y sus
enlaces, y rechaza con un mensaje claro:

- proyecto inexistente (404) o cerrado (409, «Ábrelo para continuar»);
- enlace inexistente (404);
- enlace que ya captura en GNS3 (409; p. ej. una captura iniciada desde la
  interfaz gráfica);
- algún nodo del enlace detenido o suspendido (409, «Inicia los nodos en
  GNS3: R1, PC1»).

Las mismas reglas dan `capturable` y `blocked_reason` en la lista de
enlaces, de modo que la vista explica por qué un enlace no está disponible
antes de intentarlo. Después, `CaptureManager.start` rechaza un segundo
inicio en el mismo enlace mientras haya una sesión activa en él.

## 5. Una sesión: `CaptureSession.run`

1. Estado `running`; se anota la hora (`captured_at`, UTC).
2. `Gns3Client.start_capture` (`data_link_type: DLT_EN10MB`, Ethernet).
3. Dos tareas compiten con `asyncio.wait(FIRST_COMPLETED)`:
   - **consumidor**: lee `stream_pcap` (respuesta HTTP en *streaming*, sin
     límite de tiempo de lectura), separa los paquetes y procesa cada uno;
     termina al reunir los pedidos o si GNS3 cierra el flujo;
   - **parada**: espera el `asyncio.Event` que pone `request_stop()`
     (botón «Detener captura», desconexión del cliente o apagado).

   La que pierde se cancela. Así la parada es **inmediata**, aunque no
   llegue ningún paquete más (con `sniff()` había que esperar al siguiente).
4. `stop_capture` en GNS3, siempre que la captura llegó a iniciarse
   (`finally`). Si falla, solo se registra en el log para no ocultar el
   error original.
5. Si hubo paquetes, `CaptureStorage.save` (§8).
6. Evento final: `capture_finished` con el nombre del archivo (o `null` si
   no hubo paquetes), o `capture_error` con el mensaje de cualquier
   excepción (estado `failed`).

Cada paquete aceptado se guarda en memoria (a lo sumo 100) y se publica de
inmediato como evento `packet` en una `asyncio.Queue` de la sesión, que el
flujo SSE va vaciando. Todo corre en el *event loop*: no hay hilos ni
bloqueos, porque leer de GNS3 es E/S asíncrona con `httpx`.

`CaptureManager` guarda las sesiones por ID para el flujo, la parada y el
estado; conserva las 20 terminadas más recientes y descarta las demás.

## 6. Separar el flujo en paquetes: `PcapStreamParser`

GNS3 entrega el PCAP como un flujo de bytes en fragmentos de tamaño
arbitrario: un paquete puede llegar partido en dos fragmentos, o varios en
uno. El formato PCAP clásico permite delimitarlos sin conocer el final:

- **encabezado global** de 24 bytes: número mágico, versión, *snaplen* y
  tipo de enlace;
- cada **registro**: encabezado de 16 bytes (segundos, fracción, longitud
  capturada, longitud original) seguido de los bytes del paquete.

`PcapStreamParser.feed(chunk)` implementa esto como una máquina de estados
con búfer de acumulación (*length-prefixed framing*): agrega el fragmento
al búfer, lee el encabezado global una vez, y luego extrae registros
mientras el búfer contenga uno completo; lo que sobra espera al siguiente
fragmento. El número mágico decide el orden de bytes (`0xA1B2C3D4` o
invertido) y la precisión de las marcas de tiempo (microsegundos, o
nanosegundos con `0xA1B23C4D`). Un registro de más de 256 KiB se rechaza
(`PcapFormatError`): ninguna trama legítima mide eso y protege la memoria
de un flujo corrupto. Cada paquete sale como `RawPacket`
(`timestamp_ns`, longitudes y `data`).

## 7. Filtro por protocolo y resumen

`dissect_packet` convierte cada `RawPacket` en un paquete de Scapy
(`Ether(data)`; solo se acepta el tipo de enlace Ethernet).
`matches_protocol` decide si pertenece al protocolo elegido:

| Protocolo | Criterio |
|---|---|
| ARP | Capa `ARP` |
| ICMP | Capa `ICMP` |
| IGMP | IPv4 con protocolo 2 (incluye DVMRP) |
| DVMRP | IGMP cuyo primer byte (tipo) es `0x13` |
| PIM | IPv4 con protocolo 103 |
| MSDP | TCP con puerto de origen o destino 639 |
| TCP | Capa `TCP` (incluye MSDP) |
| UDP | Capa `UDP` |

Como en los filtros BPF del diseño anterior, elegir TCP también acepta
MSDP y elegir IGMP también acepta DVMRP. Para la columna «Protocolo» de la
tabla, `identify_protocol` prueba del más específico al más general (MSDP
antes que TCP, DVMRP antes que IGMP), así que cada fila dice el protocolo
real.

`summarize_packet` arma la fila (`PacketSummary`): número (desde 1, solo
los aceptados), origen y destino (de IPv4, IPv6, ARP o Ethernet, el primero
que tenga), protocolo, longitud original y el resumen de Scapy.

PIM, DVMRP y MSDP no aparecen solos: hacen falta routers con multicast.
La [guía de topologías](../guides/CAPTURE_TOPOLOGIES_GUIDE.md) explica cómo
generar el tráfico de cada protocolo, y el constructor de topologías crea
esas topologías ya configuradas.

## 8. Guardado

`CaptureStorage.save` escribe el archivo con `wrpcap` de Scapy (en un hilo,
`asyncio.to_thread`, porque es E/S de disco bloqueante) y después inserta
su documento en MongoDB. Nombre:
`Capture_<protocolo>_<AAAAMMDD>_<HHMMSS>_<8 hex del ID de sesión>.pcap`.

Si MongoDB rechaza el documento, el PCAP **se conserva** y se lanza
`CaptureIndexError`, cuyo mensaje nombra el archivo: los paquetes de una
captura no se pueden volver a capturar, y así al menos se abren en
Wireshark. La sesión lo reporta como `capture_error`. El documento, el
listado y el borrado están en [database_module.md](database_module.md).

## 9. Frontend (`frontend/src/pages/PackageCapture/`)

| Archivo | Qué hace |
|---|---|
| `PackageCapture.jsx` | La vista: formulario, avance y tabla; acepta `?project=<id>` (lo usa «Ir a Captura» de Topologías) |
| `components/CaptureForm.jsx` | Proyecto y enlace (`TopologySelector`), protocolo (`ProtocolInput`), cantidad, iniciar y detener |
| `components/TopologySelector.jsx` | Selectores de proyecto y enlace con sus avisos: «Abrir proyecto», «Cerrar proyecto», motivo de un enlace bloqueado |
| `components/CaptureProgress.jsx`, `PacketsTable.jsx` | Barra de avance y tabla en vivo |
| `components/CaptureTour.jsx` | Recorrido guiado (Joyride) |
| `hooks/useTopology.js` | `/api/gns3/...`: proyectos, enlaces, abrir y cerrar |
| `hooks/usePackageCapture.js` | Inicia la captura, abre el `EventSource` y la detiene |

`usePackageCapture`:

1. `POST /start`; con el `session_id` abre
   `new EventSource('/api/capture/{id}/stream')`.
2. Cada `packet` agrega una fila. `capture_finished` deja el estado en
   `finished` (si se reunieron todos) o `stopped`; `capture_error` muestra
   el mensaje. Los dos cierran el `EventSource`.
3. Un error de conexión del `EventSource` también lo cierra (si no,
   reintentaría solo) y se muestra como error.
4. «Detener captura» manda `POST /stop`; el cierre llega por el flujo. Si
   el `stop` falla, se cierra el flujo, lo que también detiene la captura
   en el backend.
5. Al salir de la vista se cierra el flujo, y con él la captura. Si se sale
   antes de que responda `/start`, se manda `stop` a la sesión recién
   creada.

Suenan `captureStarted`, `captureFinished` y `error`, siempre junto a un
mensaje visible. El frontend usa rutas relativas (`/api/...`): el proxy de
Vite las manda al backend, así que el navegador nunca conoce su dirección.

## 10. Configuración

La conexión con GNS3 se configura desde la interfaz («Configurar» en
Inicio) y se guarda en MongoDB con la contraseña cifrada
(`database_module.md` §8). Las variables de entorno (o `backend/.env`, si
existe; nunca en el repositorio) quedan como valor inicial:

| Variable | Para qué |
|---|---|
| `GNS3_URL` | Servidor de GNS3 (el cliente usa su API v2); por omisión `http://host.docker.internal:3080` |
| `GNS3_USER`, `GNS3_PASSWORD` | Autenticación básica, si GNS3 la pide (lo guardado desde la interfaz tiene prioridad) |
| `ESCOMPACK_CAPTURES_DIR` | Carpeta de los PCAP (por omisión `captures`, dentro de `backend/`) |
| `ESCOMPACK_MONGO_URL` | Conexión a MongoDB (por omisión `mongodb://mongodb:27017`) |

El backend corre en la red *bridge* de Docker Compose, sin permisos
especiales: no abre sockets *raw* ni necesita `libpcap`, porque los bytes
los produce GNS3.

En GNS3 conviene desmarcar *Edit > Preferences > Packet capture >
Automatically start the packet capture application*: si no, GNS3 abre
Wireshark cada vez que ESCOMPack inicia una captura (ver el README).

## 11. Pruebas

| Archivo (`backend/tests/`) | Qué prueba |
|---|---|
| `test_pcap_stream.py` | Flujo completo, el mismo flujo entregado byte a byte, número mágico desconocido y registro demasiado grande |
| `test_pcap_real.py` | Una captura real de GNS3 (`tests/data/captura_gns3.pcap`) |
| `test_capture_session.py` | Con una fuente simulada: se detiene al reunir los pedidos y filtra por protocolo; la parada corta un flujo sin tráfico; un flujo que termina sin coincidencias no guarda nada; fallas al iniciar y un flujo corrupto publican `capture_error` y aun así detienen la captura en GNS3 |
| `test_capture_manager.py` | Una sesión por enlace (y el enlace se libera al terminar), parada de una sesión desconocida, descarte de las terminadas más antiguas, apagado |
| `test_capture_router.py` | Flujo completo por HTTP y SSE, 409 por enlace ocupado o proyecto cerrado, 422 y 404 |
| `test_capture_storage.py` | PCAP y documento; sin paquetes no escribe nada; si MongoDB falla, el PCAP se conserva |
| `test_topology_service.py`, `test_topology_router.py` | Proyectos, enlaces, `ensure_capturable`, abrir y cerrar |
| `test_packet_analysis.py` | Criterio de cada protocolo (TCP incluye MSDP, IGMP incluye DVMRP; TCP normal no es MSDP), extremos por capa, resumen de ARP con relleno, tipo de enlace no Ethernet |

Contra GNS3 real: los ocho protocolos con las topologías de la guía de
captura, y el recorrido guiado de la vista en jsdom.
