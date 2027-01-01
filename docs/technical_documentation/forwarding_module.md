# Módulo de reenvío de paquetes a GNS3

Especificación del módulo que mete los paquetes de una captura guardada
(original o editada en Manipulación) en un puerto libre de un nodo de una
topología de GNS3.

**Estado:** diseño aprobado el 22 de diciembre de 2026. El backend está en
el commit `b1a3f0c` (22 de diciembre) y el frontend en `150876d` (23 de
diciembre). El autor lo probó contra GNS3 real con ARP, ICMP e IGMP.

## 1. Decisiones de diseño

| # | Decisión |
|---|---|
| 1 | Las tramas entran a GNS3 por un **nodo Cloud temporal** con un túnel UDP, enlazado al puerto elegido. Al terminar se borra (GNS3 borra su enlace). |
| 2 | Un **inyector auxiliar en WSL** (`backend/scripts/injector.py`) manda los datagramas UDP. El backend en Docker no puede: ver §2. |
| 3 | El reenvío se lanza desde **Manipulación**, con «Reenviar a GNS3» junto a «Descargar PCAP». |
| 4 | Ritmo: **tiempos originales** de la captura o un **intervalo fijo** (0 a 60 000 ms). |
| 5 | Paquetes: **toda la captura** o una **selección** como «1-3, 7». |
| 6 | Un solo reenvío a la vez: los puertos del túnel son fijos. |
| 7 | Las tramas salen **tal cual** están en el PCAP: no se cambian MAC, IP ni checksums. |

## 2. Por qué hace falta el inyector

GNS3 no tiene un endpoint para inyectar tramas. Lo más cercano es el Cloud
con un puerto de tipo `udp`: uBridge escucha en `lport` y entrega al enlace
cada datagrama que llega desde `rhost:rport`. uBridge hace `connect()` al
socket, así que **solo acepta datagramas que vengan exactamente de
`rhost:rport`**.

- El backend en Docker Desktop no sirve como origen: Docker reescribe el
  puerto de origen de los datagramas UDP que salen del contenedor.
- El Cloud va en el servidor de GNS3 de Windows (`local`), porque WSL (en
  modo de red *mirrored*) no llega a la red de la GNS3 VM (192.168.56.x),
  pero su `127.0.0.1` es el de Windows. El enlace del Cloud con un nodo de
  la VM lo arma GNS3 entre sus servidores.
- El inyector corre en WSL, recibe las tramas del backend por TCP y las
  manda por UDP desde el puerto fijo `31500` hacia `127.0.0.1:20500`.

```
backend (Docker) ──TCP 8765──▶ inyector (WSL) ──UDP 31500 → 20500──▶ Cloud temporal (local) ──enlace──▶ nodo elegido
```

En la máquina de desarrollo también se creó una regla del firewall de
Windows que deja entrar UDP a `C:\Program Files\GNS3\ubridge\ubridge.exe`.
No se comprobó si es indispensable.

## 3. Inyector (`backend/scripts/injector.py`)

Servidor TCP con `asyncio` y solo la biblioteca estándar (no usa la
aplicación). Se arranca en WSL con `make inyector` (puerto
`INJECTOR_PORT`, 8765 por omisión) y escucha en `127.0.0.1`.

Protocolo (**length-prefixed framing**): cada mensaje lleva delante su
longitud en 4 bytes *big-endian*.

1. El primer mensaje es un JSON con `action`:
   - `{"action":"ping"}` → `{"ok":true,"version":1}`;
   - `{"action":"send","target_host","target_port","source_port"}` abre el
     socket UDP (sin `SO_REUSEADDR`, para que un segundo envío falle en
     lugar de compartir el puerto) y responde `{"ok":true}`.
2. Después de `send`, cada mensaje es una trama que se manda como un
   datagrama. Un mensaje vacío termina: responde `{"ok":true,"sent":n}`.
3. Si la conexión se corta a la mitad (cancelación), registra «cortó el
   envío» y cierra el socket.

`services/injector_client.py` es su cliente: `ping()` comprueba la versión
del protocolo y `session()` abre un envío como *context manager*. Si no se
puede conectar lanza `InjectorUnavailableError` («El inyector no está en
ejecución. Arráncalo con «Inyector.bat» (paquete de instalación) o con
«make inyector» en WSL…»; la indicación es la constante `START_HINT`).

## 4. Servicio (`services/forwarding.py`)

`ForwardingService.start` valida todo **antes** de responder, bajo un
candado:

1. que no haya otro reenvío en curso (409);
2. que la captura sea de Ethernet (`link_type` 1; si no, 422);
3. la selección (`parse_selection`; 422 si un trozo no es número ni rango,
   un rango va al revés o un paquete no existe);
4. el proyecto abierto, el nodo (no Cloud ni NAT), el puerto Ethernet y
   libre, y el nodo iniciado (404 o 409);
5. que el inyector responda (503).

Luego crea el reenvío en `preparing` y responde 202. En segundo plano
(`_run`):

1. borra los Cloud temporales que hayan quedado (`ESCOMPack-reenvio`);
2. crea el Cloud junto al destino, el enlace y lo arranca;
3. espera `settle_seconds` (1 s) a que uBridge abra el puerto;
4. pasa a `sending` y manda las tramas. Cada una tiene su instante
   absoluto respecto a un reloj monótono, así que los retrasos no se
   acumulan;
5. en `finally` borra el Cloud y **solo entonces** fija el estado final
   (`finished`, `failed` o `cancelled`). Así un reenvío nuevo no empieza
   mientras el puerto del túnel sigue ocupado.

`schedule` calcula los instantes: con `original`, las pausas de la captura
entre los paquetes elegidos (una pausa negativa cuenta como 0); con
`interval`, `n × interval_ms`. `estimated_seconds` es el último instante.

Cancelar interrumpe el envío y espera a que se borre el Cloud; si ya lo
está borrando (`cleaning_up`), solo espera. Si GNS3 no deja borrarlo, el
reenvío termina con `warning` y el siguiente lo borra. Se recuerdan los
últimos 20 reenvíos. Al apagar el backend se cancela el que esté en curso.

Configuración (`core/config.py`, variables `ESCOMPACK_*`):

| Variable | Por omisión | Para qué |
|---|---|---|
| `injector_host` / `injector_port` | `host.docker.internal` / `8765` | Dónde escucha el inyector |
| `forwarding_compute_id` | `local` | Servidor de GNS3 donde se crea el Cloud |
| `forwarding_tunnel_host` | `127.0.0.1` | Dirección del túnel |
| `forwarding_cloud_port` | `20500` | `lport` del Cloud |
| `forwarding_source_port` | `31500` | Puerto de origen del inyector (`rport`) |
| `forwarding_settle_seconds` | `1.0` | Espera tras arrancar el Cloud |

`Gns3Client` ganó `create_node`, `start_node`, `delete_node` y
`create_link`; `ManipulationService.packets` devuelve los paquetes crudos
y el tipo de enlace de una captura.

## 5. API (`/api/forwarding`)

| Método y ruta | Qué hace |
|---|---|
| `GET /projects/{id}/targets` | Nodos que pueden recibir, con `started` y sus puertos Ethernet (`free`) |
| `GET /injector` | `{"running": true}`, o 503 si el inyector no responde |
| `POST /jobs` | Lanza un reenvío (202) |
| `GET /jobs/current` | El reenvío en curso, o `null` |
| `GET /jobs/{job_id}` | Estado de un reenvío |
| `POST /jobs/{job_id}/cancel` | Lo cancela y responde cuando ya se borró el Cloud |

```json
// POST /jobs
{"capture_id": "...", "project_id": "<uuid>", "node_id": "<uuid>",
 "adapter_number": 0, "port_number": 1,
 "selection": "1-3, 7", "timing": "interval", "interval_ms": 100}
```

La respuesta (`ForwardJobInfo`) trae `job_id`, `capture_id`, `filename`,
`target` («PC2 Ethernet0»), `state`, `total`, `sent`,
`estimated_seconds`, `error`, `warning`, `created_at` y `finished_at`.

Errores: 422 por selección o captura inválidas; 404 si el proyecto, nodo,
puerto o reenvío no existen; 409 si el proyecto está cerrado, el nodo
detenido, el puerto ocupado o ya hay un reenvío; 503 sin inyector; 502 si
el inyector o GNS3 fallan.

## 6. Frontend (`pages/PackageManipulation/`)

| Archivo | Qué hace |
|---|---|
| `components/ForwardDialog/ForwardDialog.jsx` | Ventana modal (portal, `useModalBehavior`): muestra el progreso si hay un reenvío, si no el formulario |
| `components/ForwardDialog/ForwardForm.jsx` | Estado del inyector (con el comando `make inyector` y «Comprobar de nuevo»); proyecto, nodo y puerto con ↻; nodos detenidos o sin puertos libres y puertos ocupados aparecen deshabilitados; paquetes (todos o «Solo algunos») y ritmo; «Reenviar N paquetes». Avisa si hay cambios sin guardar (no van incluidos) |
| `components/ForwardDialog/ForwardProgress.jsx` | Captura, destino, duración prevista, estado, barra y «X de N paquetes»; «Cancelar reenvío», «Preparar otro reenvío» y «Cerrar» |
| `hooks/useForwardTargets.js` | Proyectos (`/api/gns3/projects`), «Abrir proyecto» y destinos del proyecto, recargables |
| `hooks/useInjectorStatus.js` | `GET /api/forwarding/injector` y «Comprobar de nuevo» |
| `hooks/useForwardJob.js` | Retoma el reenvío en curso al montar (`/jobs/current`), sondea cada 500 ms (una petición a la vez), lanza y cancela; suena al terminar o fallar (no al cancelar) |
| `forwardSelection.js` | Valida la selección en el navegador con los mismos mensajes del backend y da formato a la duración |

Tras un 404 o 409 al lanzar, el formulario recarga los destinos; tras un
503, vuelve a comprobar el inyector. Mientras hay un reenvío, el botón del
resumen dice «Reenviando… X/N»; cerrar la ventana o recargar la página no
lo detiene.

## 7. Lo que hay que saber al usarlo

- **Las tramas conservan sus direcciones.** Si una captura entre PC1 y
  PC2 se reenvía a un switch de la misma topología, el switch aprende las
  MAC de PC1 y PC2 en el puerto del Cloud (las MAC de VPCS se repiten
  entre proyectos) y deja de entregarles tráfico: es suplantación de MAC.
  Con un hub, o reenviando solo las tramas de un sentido, no pasa.
- Para que el nodo responda, las IP de la captura deben ser las de la
  topología de destino.
- **Checksum de IPv4 contra el de ICMP:** el de IPv4 está en la tarjeta
  IPv4 y el de ICMP en la suya. Wireshark no valida el de IPv4 si no se
  activa en *Preferences → Protocols → IPv4*, y VPCS no lo revisa.

## 8. Pruebas

- `tests/test_injector.py`: el protocolo del inyector con sockets reales.
- `tests/test_forwarding.py`: selección, planificación, destinos, flujo
  completo con GNS3, inyector y reloj falsos, errores, cancelación, la
  carrera del borrado del Cloud y la API.
- Más pruebas en `test_gns3_client_additions.py` y `test_manipulation.py`.
- De punta a punta contra GNS3 real (proyectos temporales con dos hubs en
  la VM): tramas idénticas a las de la captura, pausas de intervalo y
  originales con ~1 ms de diferencia, cancelación a la mitad con el Cloud
  borrado, y 503 sin inyector.
