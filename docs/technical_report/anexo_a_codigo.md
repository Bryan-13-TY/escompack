# Anexo A. Módulos y archivos del código

Este anexo relaciona cada parte del diseño con los archivos que la
implementan, para quien quiera revisar el código. Las rutas son relativas a
la raíz del repositorio. La documentación para desarrolladores, con el
detalle de clases y funciones, está en `docs/technical_documentation/`.

## A.1 Tamaño del código

| Parte | Lenguaje | Líneas |
|---|---|---|
| Servidor (`backend/app` y `backend/scripts`) | Python | 10 860 |
| Interfaz (`frontend/src`, sin hojas de estilo ni los componentes de terceros de `components/sounds`) | JavaScript (React) | 13 816 |
| Pruebas automáticas (`backend/tests`) | Python | 6 469 |
| Paquete de instalación (`deploy/`, `frontend/nginx.conf`) | Python, PowerShell, YAML y configuración de nginx | 649 |

*Tabla A.1. Tamaño del código al 1 de enero de 2027 (líneas totales,
con comentarios y documentación).*

## A.2 Organización del servidor

El servidor está organizado por capas, de acuerdo con el patrón MVC de la
sección 4.1.2 (Figura A.1).

```mermaid
flowchart LR
    R["api/v1/routers/<br/>una ruta por petición<br/>(Controlador)"] --> S["services/<br/>lógica de cada módulo<br/>(Modelo)"]
    R --> SC["schemas/<br/>forma de las peticiones<br/>y respuestas"]
    S --> E["services/packet_editor/<br/>services/topology_builder/<br/>motores sin dependencias externas"]
    S --> X[("GNS3 · MongoDB ·<br/>archivos · inyector")]
    EH["api/v1/error_handlers.py<br/>errores → códigos HTTP"] -.-> R
    M["main.py<br/>crea los servicios al arrancar"] -.-> S
```

*Figura A.1. Capas del servidor y sus carpetas.*

| Carpeta (`backend/app/`) | Contenido |
|---|---|
| `main.py` | Arranque: crea el cliente de GNS3 y los servicios una sola vez y los cierra al apagar |
| `core/` | Configuración (variables de entorno), conexión a MongoDB y cifrado AES-256-GCM |
| `schemas/` | Esquemas de Pydantic: la forma de cada petición y respuesta de la API |
| `api/v1/routers/` | Un archivo por área de la API; cada ruta valida, llama a un servicio y responde |
| `api/v1/dependencies.py` | Entrega a cada ruta el servicio que necesita |
| `api/v1/error_handlers.py` | Traduce los errores de dominio a códigos HTTP con un mensaje en español |
| `services/` | La lógica de cada módulo |

*Tabla A.2. Carpetas del servidor.*

## A.3 Archivos por módulo

### Captura (sección 4.4)

| Archivo | Qué hace |
|---|---|
| `backend/app/api/v1/routers/captures.py` | Iniciar, detener y consultar capturas; flujo SSE |
| `backend/app/api/v1/routers/topology.py` | Proyectos y enlaces de GNS3; abrir y cerrar proyectos |
| `backend/app/services/gns3_client.py` | Cliente de la API REST de GNS3 |
| `backend/app/services/topology.py` | Condiciones para capturar en un enlace |
| `backend/app/services/capture_manager.py` | Registro de las sesiones; una por enlace |
| `backend/app/services/capture_session.py` | Una captura de principio a fin |
| `backend/app/services/pcap_stream.py` | Lector incremental del flujo PCAP |
| `backend/app/services/packet_analysis.py` | Identificación del protocolo y resumen de cada paquete |
| `frontend/src/pages/PackageCapture/` | Vista: formulario, selector de topología, avance, tabla y recorrido guiado |

### Conexión con GNS3 (secciones 4.1.5 y 4.3.7)

| Archivo | Qué hace |
|---|---|
| `backend/app/services/gns3_connection.py` | Prueba, guarda y aplica la conexión; la lee al arrancar |
| `backend/app/core/secret_box.py` | Cifrado AES-256-GCM y la clave en el volumen de Docker |
| `backend/app/schemas/gns3_connection.py` | Forma de la conexión en la API (sin contraseña) y validación de la URL |
| `frontend/src/components/Gns3ConnectionDialog.jsx` | Ventana «Conexión con GNS3» |
| `frontend/src/hooks/useGns3Connection.js` | Leer y guardar la conexión desde la interfaz |
| `docker-compose.yml` | Puertos en `127.0.0.1` y volumen `escompack_secrets` |

### Almacenamiento (sección 4.3)

| Archivo | Qué hace |
|---|---|
| `backend/app/core/database.py` | Conexión a MongoDB y colecciones `captures` y `settings` |
| `backend/app/services/capture_storage.py` | Escribe el PCAP de una captura nueva y su documento |
| `backend/app/api/v1/routers/captures_index.py` | Listado y filtro de capturas |
| `backend/app/schemas/capture_index.py` | Documento de una captura y su forma en la API |

### Manipulación y exportación (sección 4.5)

| Archivo | Qué hace |
|---|---|
| `backend/app/services/packet_editor/model.py` | Capas, encabezados, campos, cambios y problemas |
| `backend/app/services/packet_editor/values.py` | Lectura y validación de cada tipo de campo |
| `backend/app/services/packet_editor/headers.py` | Ethernet, ARP, IPv4, ICMP, TCP, UDP y datos, con sus reglas |
| `backend/app/services/packet_editor/options.py` | Opciones de IPv4 y TCP |
| `backend/app/services/packet_editor/messages.py` | Marco de los mensajes editados sobre sus bytes; checksum de Internet (RFC 1071) |
| `backend/app/services/packet_editor/igmp.py`, `dvmrp.py`, `pim.py`, `msdp.py` | Formato y reglas de cada protocolo multicast |
| `backend/app/services/packet_editor/editor.py` | Ver, validar y aplicar cambios a un paquete |
| `backend/app/services/pcap_file.py` | Lectura y escritura de archivos PCAP sin alterar los paquetes |
| `backend/app/services/manipulation.py` | Lista, vista previa, guardado de derivadas, descarga y borrado |
| `backend/app/api/v1/routers/manipulation.py` | API de la manipulación |
| `backend/scripts/dump_multicast.py` | Herramienta de diagnóstico para DVMRP, PIM y MSDP |
| `frontend/src/pages/PackageManipulation/` | Vista: filtro, lista, editor por capas, vista hexadecimal, guardado y descarga |

### Reenvío (sección 4.6)

| Archivo | Qué hace |
|---|---|
| `backend/scripts/injector.py` | El inyector (solo biblioteca estándar) |
| `backend/app/services/injector_client.py` | Cliente del inyector |
| `backend/app/services/forwarding.py` | Validación, Cloud temporal, plan de tiempos y envío |
| `backend/app/api/v1/routers/forwarding.py` | API del reenvío |
| `frontend/src/pages/PackageManipulation/components/ForwardDialog/` | Ventana de reenvío: formulario y avance |

### Construcción de topologías (sección 4.7)

| Archivo | Qué hace |
|---|---|
| `backend/app/services/topology_builder/catalog.py` | Equipos disponibles y sus puertos |
| `backend/app/services/topology_builder/parser.py` | Lectura del lenguaje, línea por línea |
| `backend/app/services/topology_builder/validator.py` | Validación: segmentos (union-find), direcciones y alcance (BFS) |
| `backend/app/services/topology_builder/model.py` | Modelo de una topología ya validada |
| `backend/app/services/topology_builder/configs.py` | Configuraciones de IOS y VPCS |
| `backend/app/services/topology_builder/layout.py` | Posiciones (Fruchterman-Reingold) |
| `backend/app/services/topology_builder/note.py` | Nota de direcciones IP para GNS3 |
| `backend/app/services/topology_deploy.py` | Despliegue en GNS3 y limpieza ante fallas; plantillas que le faltan a GNS3 |
| `backend/app/services/router_image.py` | Busca la imagen de IOS del c7200 que se ofrece para descargar (`backend/descargas/`, fuera de git) |
| `backend/app/api/v1/routers/topology_builder.py` | API del constructor |
| `frontend/src/pages/TopologyBuilder/` | Vista: editor, problemas, diagrama, despliegue, configuraciones, plantillas y recorrido guiado |

### Paquete de instalación local (sección 4.1.6)

| Archivo | Qué hace |
|---|---|
| `deploy/build_package.py` | Arma el `.zip` (`make paquete`) con los archivos que git conoce |
| `deploy/docker-compose.yml` | Servicios del paquete: solo la interfaz publicada en `127.0.0.1:8090` y tres volúmenes |
| `deploy/paquete/windows/escompack.ps1` | Instalar, iniciar, detener, inyector, estado, exportar y desinstalar |
| `deploy/paquete/LEEME.txt` | Instrucciones para quien instala |
| `frontend/Dockerfile.prod`, `frontend/nginx.conf` | Compilación de la interfaz y servidor nginx, con el *proxy* de `/api/` |
| `backend/Dockerfile` | Imagen del servidor, con el usuario sin privilegios |

### Inicio y elementos compartidos de la interfaz

| Archivo | Qué hace |
|---|---|
| `frontend/src/routes.jsx`, `App.jsx` | Rutas de la aplicación |
| `frontend/src/pages/Home/` | Página de inicio: operaciones, protocolos con su topología y capturas recientes |
| `frontend/src/components/` | Componentes compartidos: encabezado, paneles, tarjetas, ventanas, estado de GNS3 |
| `frontend/src/utils/` | Sonidos, configuración de los recorridos guiados y su marca de «ya visto» |
| `frontend/src/constants.js` | Protocolos y topologías de captura |

## A.4 Pruebas por módulo

| Módulo | Archivos (`backend/tests/`) |
|---|---|
| Captura | `test_pcap_stream.py`, `test_pcap_real.py`, `test_packet_analysis.py`, `test_capture_session.py`, `test_capture_manager.py`, `test_capture_router.py`, `test_topology_service.py`, `test_topology_router.py`, `test_gns3_client.py` |
| Almacenamiento | `test_capture_storage.py`, `test_captures_index_router.py` |
| Manipulación | `test_packet_editor.py`, `test_packet_editor_arp_udp.py`, `test_packet_editor_messages.py`, `test_packet_editor_options.py`, `test_manipulation.py` |
| Reenvío | `test_forwarding.py`, `test_injector.py`, `test_gns3_client_additions.py` |
| Topologías | `test_topology_builder.py`, `test_topology_deploy.py`, `test_topology_note.py`, `test_router_image.py` |
| Conexión con GNS3 | `test_gns3_connection.py` |
| Paquete de instalación | `test_build_package.py` |

*Tabla A.3. Archivos de prueba.* La captura real de GNS3 que usan las
pruebas de fidelidad está en `backend/tests/data/captura_gns3.pcap`.

## A.5 Convenciones del código

- Python según PEP 8, con anotaciones de tipos y documentación en formato
  reStructuredText (Sphinx).
- Comentarios, mensajes de error y respuestas de la API en español; nombres
  de variables, funciones y campos de la API en inglés.
- Cuando el código usa un algoritmo conocido, su documentación lo nombra:
  checksum de Internet (RFC 1071), *length-prefixed framing*, union-find,
  búsqueda en anchura, Fruchterman-Reingold.
- Cada cambio de lógica lleva su prueba automática.
