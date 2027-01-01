# Estructura del código

Dónde está cada parte de ESCOMPack. La arquitectura (capas, comunicación y
despliegue) está en [general_architecture.md](general_architecture.md);
cada componente de React, con su uso, en
[COMPONENTS_GUIDE.md](../guides/COMPONENTS_GUIDE.md).

## 1. Repositorio

```
escompack/
├── backend/               API en FastAPI (Python)
├── frontend/              Interfaz en React + Vite (JavaScript)
├── docs/
│   ├── technical_documentation/   arquitectura y un documento por módulo
│   ├── guides/                    guías de uso y de desarrollo
│   └── cambios_AAAA-MM-DD.md      registro de cambios por periodo
├── docker-compose.yml     servicios frontend, backend y mongodb
├── Makefile, gns3.mk.example      `make inyector` (gns3.mk es local y no se versiona)
└── README.md
```

## 2. Backend (`backend/`)

```
backend/
├── app/
│   ├── main.py                  arranque (lifespan): crea los servicios y registra los routers
│   ├── core/
│   │   ├── config.py            AppSettings: variables ESCOMPACK_* (pydantic-settings)
│   │   ├── database.py          cliente de MongoDB y colecciones `captures` y `settings`
│   │   └── secret_box.py        cifrado AES-256-GCM y clave en el volumen de Docker
│   ├── api/v1/
│   │   ├── dependencies.py      servicios desde app.state (TopologyDep, ManipulationDep…)
│   │   ├── error_handlers.py    errores de dominio → HTTP con {"detail": "..."}
│   │   └── routers/
│   │       ├── captures.py          /api/capture: iniciar, flujo SSE, detener, estado
│   │       ├── captures_index.py    /api/captures: listar y filtrar capturas guardadas
│   │       ├── topology.py          /api/gns3: estado, conexión (GET/PUT), proyectos (abrir y cerrar), enlaces
│   │       ├── manipulation.py      /api/manipulation: paquetes, vista previa, guardar, descargar, borrar
│   │       ├── forwarding.py        /api/forwarding: destinos, inyector, reenvíos
│   │       ├── topology_builder.py  /api/topology-builder: catálogo, análisis, despliegues
│   │       └── health.py            /health/db: ping a MongoDB
│   ├── schemas/                 entrada y salida de la API (Pydantic v2)
│   │   ├── capture_request.py       CaptureRequest y el Enum Protocols
│   │   ├── capture_response.py      CaptureStarted, CaptureSessionStatus
│   │   ├── capture_index.py         CaptureIndex (documento) y CaptureIndexResponse (listado)
│   │   ├── packet_summary.py        fila de la tabla de paquetes
│   │   ├── gns3_connection.py       conexión con GNS3 (sin contraseña) y validación de la URL
│   │   ├── topology.py              proyectos, enlaces y estado de GNS3
│   │   ├── manipulation.py          paquetes, cambios, captura derivada y borrada
│   │   ├── forwarding.py            peticiones y estado de un reenvío
│   │   └── topology_builder.py      análisis, posiciones y estado de un despliegue
│   └── services/                lógica, sin nada de HTTP
│       ├── gns3_client.py           cliente asíncrono de la API v2 de GNS3 (reconfigure)
│       ├── gns3_connection.py       prueba, guarda (cifrada) y aplica la conexión con GNS3
│       ├── topology.py              proyectos y enlaces legibles; ¿se puede capturar?
│       ├── capture_manager.py       sesiones de captura (una por enlace)
│       ├── capture_session.py       una captura: GNS3 → paquetes → filtro → eventos → guardado
│       ├── pcap_stream.py           lector incremental de flujos PCAP
│       ├── packet_analysis.py       disección con Scapy, filtro por protocolo y resumen
│       ├── capture_storage.py       escribe el PCAP y su documento
│       ├── pcap_file.py             lee y escribe PCAP completos sin tocar los bytes
│       ├── manipulation.py          lista, representa, prueba, guarda y borra capturas
│       ├── packet_editor/           motor de edición de paquetes (ver abajo)
│       ├── injector_client.py       cliente del inyector
│       ├── forwarding.py            reenvío: Cloud temporal, envío con su ritmo, limpieza
│       ├── topology_builder/        lenguaje de topologías (ver abajo)
│       └── topology_deploy.py       crea la topología en un proyecto nuevo de GNS3
├── scripts/
│   ├── injector.py              inyector del reenvío (corre en WSL; solo biblioteca estándar)
│   └── dump_multicast.py        diagnóstico: vuelca y decodifica DVMRP, PIM y MSDP de un PCAP
├── tests/                       pytest + anyio; fakes.py con GNS3 y MongoDB en memoria
│   └── data/                    captura real de GNS3 usada por las pruebas
├── captures/                    los PCAP (no se versionan)
├── Dockerfile, requirements.txt (Scapy fijado en 2.7.0)
└── .env                         opcional: valores iniciales para desarrollo (no se versiona)
```

### 2.1 `services/packet_editor/`

```
packet_editor/
├── model.py       capas → encabezados → campos; cambios, problemas y resultado de la vista previa
├── values.py      convierte y valida cada tipo de valor (MAC, IPv4, entero, banderas, hex)
├── headers.py     encabezados basados en Scapy: Ethernet, ARP, IPv4, ICMP, TCP, UDP y datos
├── messages.py    marco de los mensajes editados sobre sus bytes y checksum de Internet (RFC 1071)
├── options.py     opciones de IPv4 y TCP: editar, quitar y agregar
├── igmp.py, dvmrp.py, pim.py, msdp.py   formato y reglas de cada mensaje
└── editor.py      PacketEditor: dissect (ver), validate (advertencias), apply (cambios → bytes)
```

### 2.2 `services/topology_builder/`

```
topology_builder/
├── catalog.py     equipos de GNS3 y sus puertos (router c7200, switch, hub, pc)
├── model.py       equipos, interfaces, enlaces, rutas, segmentos y problemas
├── parser.py      una instrucción por línea; sugerencias con difflib
├── validator.py   segmentos (union-find), IP, alcance (BFS), multicast y MSDP
├── configs.py     startup-config de IOS y script de VPCS
├── layout.py      posiciones con Fruchterman-Reingold (con equipos fijos)
├── note.py        nota «Direcciones IP» del proyecto
└── __init__.py    analyze(texto, max_routers, posiciones)
```

## 3. Frontend (`frontend/`)

```
frontend/
├── src/
│   ├── main.jsx               monta la aplicación
│   ├── App.jsx, routes.jsx    router de datos (createBrowserRouter) y rutas
│   ├── constants.js           protocolos, tarjetas, topologías de captura, roles de botones, desarrolladores
│   ├── components/            componentes compartidos (Header, Button, CapturePanel, DotGrid,
│   │                          TopologyModal, TourTooltip…); sounds/ es código de React Bits
│   ├── hooks/                 useGns3Status, useGns3Connection, useModalBehavior
│   ├── utils/                 sonidos, recorridos guiados (opciones y «ya visto»), formato de fechas y horas
│   ├── styles/                base.css, fonts.css (Kode Mono), tokens/ (colores, medidas y tipografía)
│   ├── assets/                iconos de protocolos e imágenes
│   └── pages/
│       ├── Home/                  portada, operaciones, protocolos, capturas recientes, desarrolladores
│       ├── PackageCapture/        captura: formulario, avance, tabla en vivo, recorrido
│       ├── PackageManipulation/   filtro, lista, editor por capas, guardar, descargar, reenviar, recorrido
│       ├── TopologyBuilder/       texto, problemas, referencia, diagrama, crear en GNS3, recorrido
│       └── NotFound.jsx
├── vite.config.js             alias (@, @assets, @components, @pages, @constants) y proxy de /api al backend
├── eslint.config.js
├── Dockerfile, package.json
└── index.html
```

Cada carpeta de `pages/` sigue el mismo molde:

```
pages/<Vista>/
├── <Vista>.jsx, <Vista>.css   la vista: junta los paneles y el estado
├── index.js                   exporta la vista
├── components/                componentes que solo usa esa vista (con su .css)
├── hooks/                     peticiones y estado (useApiGet, usePackageCapture, useDeployJob…)
└── *.js                       funciones puras de la vista (layers.js, templates.js, draft.js…)
```

## 4. Convenciones

- **Nombres:** código en inglés (variables, funciones, claves de la API);
  comentarios, mensajes de error y `detail` de la API en español.
- **Python:** PEP 8, *type hints* modernos (`X | None`, `list[str]`),
  docstrings en reST/Sphinx (`:param:`, `:returns:`, `:raises:`).
- **React:** un componente por archivo con su `.css`, `PropTypes` y
  JSDoc; clases CSS con el nombre del componente (`capture-panel__title`).
- **Pruebas:** todo cambio de lógica del backend lleva su prueba en
  `backend/tests/` (`python -m pytest`); el frontend se revisa con
  `npx eslint src` y `npm run build`.
