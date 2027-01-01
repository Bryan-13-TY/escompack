# Arquitectura general de ESCOMPack

**Proyecto:** ESCOMPack — Aplicación web para la manipulación de paquetes
de red aplicada a la unidad de aprendizaje de Redes de Computadoras en
ESCOM.
**Trabajo Terminal No.:** 2027-A020

Visión de conjunto: qué partes tiene el sistema, cómo se comunican, dónde
corre cada una y qué patrones comparten los módulos. El detalle de cada
módulo está en su propio documento (§8); la estructura de carpetas, en
[logic_structure.md](logic_structure.md).

## 1. Qué hace el sistema

| Módulo | Qué hace | Documento |
|---|---|---|
| Captura | Captura el tráfico de un enlace de GNS3, filtrado por protocolo, y lo muestra en vivo | [capture_module.md](capture_module.md) |
| Almacenamiento | Guarda cada captura como PCAP con su documento en MongoDB; la lista, abre y borra | [database_module.md](database_module.md) |
| Manipulación | Muestra cada paquete por capas TCP/IP, edita sus campos con vista previa y guarda una captura nueva | [manipulation_module.md](manipulation_module.md) |
| Exportación | Descarga el PCAP de una captura | [manipulation_module.md](manipulation_module.md) |
| Reenvío | Mete los paquetes de una captura en un nodo de GNS3 | [forwarding_module.md](forwarding_module.md) |
| Construcción de topologías | Crea en GNS3 una topología cableada y configurada a partir de un texto | [topology_module.md](topology_module.md) |

Protocolos: ARP, ICMP, IGMP, DVMRP, PIM, MSDP, TCP y UDP.

## 2. Capas

ESCOMPack sigue el patrón **Modelo-Vista-Controlador (MVC)** repartido en
procesos separados que se comunican por red:

| Capa MVC | En ESCOMPack | Tecnología |
|---|---|---|
| Vista | Aplicación de una sola página: vistas de Inicio, Captura, Manipulación y Topologías | React 19 + Vite (JavaScript), React Router, CSS plano |
| Controlador | Routers de la API: validan la entrada con Pydantic, llaman a un servicio y traducen sus errores a HTTP | FastAPI |
| Modelo | Servicios con la lógica (captura, análisis, edición de paquetes, reenvío, construcción de topologías) y la persistencia | Python 3 asíncrono, Scapy 2.7.0, PyMongo Async |

Fuera de la aplicación, el sistema depende de:

- el **controlador de GNS3** (API REST v2), que ejecuta las topologías y
  produce el tráfico;
- **MongoDB**, el índice de las capturas;
- el **inyector** (`backend/scripts/injector.py`), un proceso auxiliar en
  WSL que solo usa el reenvío.

Los routers son delgados: toda la lógica está en `services/`, que no sabe
nada de HTTP. Así una misma regla se prueba sin servidor, y la vista puede
cambiar sin tocar la lógica mientras el contrato de la API (rutas y
esquemas) se mantenga.

## 3. Comunicación

| Entre | Mecanismo | Se usa para |
|---|---|---|
| Navegador ↔ backend | **HTTP REST** (JSON) | Todo lo puntual: listar, validar, editar, guardar, borrar, iniciar o cancelar |
| Navegador ← backend | **Server-Sent Events** (`EventSource`) | Los paquetes de una captura, en vivo |
| Navegador → backend | **Sondeo** cada 500 ms (una petición a la vez) | El avance de un reenvío o de la creación de una topología, que corren en segundo plano después de un 202 |
| Backend ↔ GNS3 | HTTP con autenticación básica (`httpx`) | Proyectos, nodos, enlaces, plantillas, archivos de configuración; el PCAP de un enlace llega como respuesta en *streaming* |
| Backend → inyector | TCP con *length-prefixed framing* | Las tramas que se reenvían |
| Inyector → GNS3 | UDP hacia un nodo Cloud temporal | Las mismas tramas, desde un puerto fijo |
| Backend ↔ MongoDB | Protocolo de MongoDB (PyMongo Async) | El índice de capturas |

Por qué cada uno:

- **SSE y no WebSocket:** en una captura solo el servidor manda datos; el
  cliente inicia y detiene con peticiones normales. SSE es HTTP simple, el
  navegador lo trae (`EventSource`) y basta un generador en FastAPI. El
  diseño anterior usaba WebSocket; se quitó el 19 de diciembre de 2026.
- **Sondeo y no SSE para trabajos largos:** el reenvío y el despliegue
  duran segundos o minutos, avanzan por pasos y deben poder retomarse al
  volver a la vista o recargar (`.../current`). Una petición cada 500 ms
  es más simple y sobrevive a recargas sin estado en el cliente.
- **Inyector:** GNS3 no tiene un endpoint para inyectar tramas y Docker
  Desktop reescribe el puerto de origen de los datagramas UDP que salen de
  un contenedor; ver [forwarding_module.md](forwarding_module.md) §2.

El frontend usa siempre rutas relativas (`/api/...`). El servidor de
desarrollo de Vite las reenvía al backend (`proxy` en `vite.config.js`,
destino `http://backend:8000` o `API_PROXY_TARGET`), así que el navegador
nunca conoce la dirección del backend y no hace falta CORS.

## 4. Despliegue

```
Windows
├── Navegador ─────────────── http://localhost:5173
├── GNS3 (interfaz gráfica + servidor «local», :3080)
│     └── Cloud temporal del reenvío (UDP 127.0.0.1:20500)
├── GNS3 VM (red solo-anfitrión 192.168.56.x, servidor «vm»)
│     └── routers c7200, switches, hubs y VPCS de las topologías
├── WSL 2 (red «mirrored»: su 127.0.0.1 es el de Windows)
│     └── inyector (make inyector, TCP 127.0.0.1:8765)
└── Docker Desktop — red bridge ESCOMPack-network
      ├── frontend  (Vite, 127.0.0.1:5173)  ──/api──▶ backend
      ├── backend   (uvicorn, 127.0.0.1:8000, volumen escompack_secrets) ──▶ mongodb:27017
      │             ──▶ host.docker.internal:3080 (GNS3)
      │             ──▶ host.docker.internal:8765 (inyector)
      └── mongodb   (mongo:4.4, 127.0.0.1:27017, volumen mongo_data)
```

`docker compose up -d --build` levanta los tres contenedores. Los tres
están en la misma red *bridge* y se llaman por su nombre de servicio
(`backend`, `mongodb`); los puertos 5173, 8000 y 27017 también se publican
en Windows, pero **solo en `127.0.0.1`**: la aplicación no tiene cuentas y
MongoDB no pide contraseña, así que no debe verse desde otras redes. El código se monta como volumen (`./backend:/app`,
`./frontend:/app`), así que uvicorn (`--reload`) y Vite recargan al
guardar; las capturas quedan en `backend/captures/` del equipo.

El backend no necesita permisos especiales de red: no abre sockets *raw*,
porque el tráfico lo produce GNS3. La **conexión con GNS3** (URL, usuario y
contraseña) se configura desde la interfaz («Configurar» en Inicio) y se
guarda en MongoDB con la contraseña cifrada con AES-256-GCM; la clave vive
en el volumen `escompack_secrets` (`/var/lib/escompack/secret.key`). Las
variables `GNS3_*` del entorno o de `backend/.env` solo sirven de valor
inicial (desarrollo). Las `ESCOMPACK_*` (carpeta de capturas, URL de
MongoDB, archivo de la clave, inyector, puertos del reenvío, servidores de
GNS3 y límite de routers) se leen del entorno o de `.env`, si existe.

Los nodos de las topologías corren en la GNS3 VM; el Cloud del reenvío va
en el servidor `local` de Windows, porque es el único que comparte
`127.0.0.1` con el inyector en WSL. GNS3 arma los enlaces entre los dos
servidores.

## 5. Patrones comunes del backend

- **Servicios creados una vez.** El *lifespan* de `main.py` crea un solo
  `Gns3Client` y los servicios (`Gns3ConnectionService`, `CaptureManager`,
  `TopologyService`, `ManipulationService`, `ForwardingService`,
  `TopologyDeployService`, `InjectorClient`), los guarda en `app.state` y
  los cierra al apagar. Antes de crear los demás, `Gns3ConnectionService`
  carga la conexión guardada; al guardar una nueva,
  `Gns3Client.reconfigure` cambia el cliente HTTP interno sin reiniciar
  (todos los servicios comparten el mismo objeto). Los
  routers los reciben con dependencias de FastAPI
  (`api/v1/dependencies.py`: `TopologyDep`, `ManipulationDep`…).
- **Dependencias como `Protocol`.** Cada servicio declara lo mínimo que
  necesita de GNS3, de MongoDB o del inyector como un `typing.Protocol`.
  En producción lo cumple el cliente real; en las pruebas, un objeto falso
  en memoria (`tests/fakes.py`). Las pruebas no necesitan GNS3 ni MongoDB.
- **Errores de dominio → HTTP.** Los servicios lanzan excepciones propias
  (`CaptureNotFoundError`, `ProjectClosedError`, `ForwardingBusyError`…)
  y `api/v1/error_handlers.py` las traduce a un código (404, 409, 422,
  500, 502, 503) con `{"detail": "mensaje en español"}`. Un fallo de
  comunicación con GNS3 es 502 («Comprueba que esté abierto»; si GNS3
  respondió 401, «GNS3 rechazó el usuario o la contraseña…»); el inyector
  apagado, 503. Una conexión rechazada al guardarla es 422, y un fallo al
  guardarla (MongoDB o la clave), 503.
- **Todo asíncrono.** Las peticiones a GNS3 y a MongoDB usan `await`; la
  E/S de archivos (leer o escribir un PCAP) va en un hilo con
  `asyncio.to_thread`, para no bloquear el *event loop*.
- **Trabajos en segundo plano.** El reenvío y la creación de topologías
  siguen el mismo molde: validan todo antes de responder 202, corren de
  uno en uno en una tarea de `asyncio`, publican su avance para el sondeo,
  se pueden cancelar y, si fallan o se cancelan, **limpian primero** (borran
  el Cloud o el proyecto incompleto) y solo después fijan el estado final.
- **Configuración** con `pydantic-settings`: variables con prefijo
  (`ESCOMPACK_`, `GNS3_`) leídas del entorno o de `.env`; la contraseña de
  GNS3 es un `SecretStr` y lo guardado desde la interfaz tiene prioridad
  sobre `GNS3_*`.
- **Fidelidad de los bytes.** Las capturas originales nunca se modifican;
  editar crea una captura derivada, y lo que el usuario no tocó conserva
  sus bytes exactos.

## 6. Patrones comunes del frontend

- Una carpeta por vista en `pages/`, con sus `components/` y `hooks/`; lo
  compartido va en `components/`, `hooks/` y `utils/`.
- Router de datos (`createBrowserRouter`, rutas en `routes.jsx`), necesario
  para avisar antes de salir con cambios sin guardar (`useBlocker`).
- La petición y su estado viven en *hooks*; el estado de carga se deriva
  comparando claves, y una petición nueva cancela la anterior
  (`AbortController`).
- Lo que debe sobrevivir a una recarga va en la URL
  (`/manipulation?capture=<id>`, `/capture?project=<id>`) o en
  `localStorage` (borrador de la topología, posiciones, recorridos vistos,
  silencio de los sonidos).
- React Compiler memoriza los componentes; los recorridos guiados usan
  React Joyride. La guía de componentes es
  [COMPONENTS_GUIDE.md](../guides/COMPONENTS_GUIDE.md) y la de estilos,
  [STYLES_GUIDE.md](../guides/STYLES_GUIDE.md).

## 7. Estándares de calidad

Conforme a la metodología del proyecto, el desarrollo se alinea con:

- **ISO/IEC 25010**: calidad del producto de software.
- **ISO/IEC/IEEE 12207**: procesos del ciclo de vida del software.
- **ISO/IEC/IEEE 29119**: pruebas de software. El backend tiene pruebas
  automáticas con `pytest` (más de 570); las vistas se prueban en jsdom
  contra el backend real, y cada módulo contra GNS3 real.
- **ISO/IEC/IEEE 26511**: documentación técnica y de usuario (este
  documento, los de cada módulo, las guías y el README).

## 8. Documentos relacionados

| Documento | Contenido |
|---|---|
| [logic_structure.md](logic_structure.md) | Estructura de carpetas del backend y del frontend |
| [capture_module.md](capture_module.md) | Captura: GNS3, SSE, lector PCAP, filtro por protocolo |
| [database_module.md](database_module.md) | PCAP y MongoDB: documento, listado, apertura, borrado |
| [manipulation_module.md](manipulation_module.md) | Edición por capas, reglas de cada protocolo, PCAP derivado, descarga |
| [forwarding_module.md](forwarding_module.md) | Reenvío: Cloud temporal, inyector, ritmo |
| [topology_module.md](topology_module.md) | Lenguaje de topologías, validación, despliegue y diagrama |
| [../guides/](../guides/) | Guías de Docker, GNS3, Git, React, Python, estilos, componentes, topologías de captura y estudio de protocolos |
