# 📦 ESCOMPack

<p align="center">
    <picture>
        <img src="frontend/src/assets/others/icon-v2.png" alt="Logo de ESCOMPack" width="100">
    </picture>
</p>

<div align="center">

![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![MongoDB](https://img.shields.io/badge/MongoDB-47A248?style=for-the-badge&logo=mongodb&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=for-the-badge&logo=html5&logoColor=white)
![CSS3](https://img.shields.io/badge/CSS3-1572B6?style=for-the-badge&logo=css3&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-FCC624?style=for-the-badge&logo=linux&logoColor=black)
![GNS3](https://img.shields.io/badge/GNS3-183F55?style=for-the-badge&logo=gns3&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)

**Aplicación web para capturar, filtrar y consultar paquetes de red de topologías simuladas en GNS3.**

</div>

<p align="center">
    <img src="frontend/src/assets/others/main_page.png" alt="Vista principal de ESCOMPack">
</p>

## 📖 ¿Qué es ESCOMPack?

ESCOMPack es una herramienta de apoyo para la unidad de aprendizaje de **Redes de Computadoras** en ESCOM. Se conecta a un servidor de [GNS3](https://www.gns3.com/), captura el tráfico que circula por un enlace de la topología y lo muestra en el navegador en tiempo real, para que el alumno observe cómo se comportan los protocolos.

Se desarrolla como Trabajo Terminal No. 2027-A020.

## ✨ Funciones

| Función | Descripción | Estado |
|---|---|---|
| Captura en tiempo real | Captura de 5 a 100 paquetes de un enlace de GNS3, filtrados por protocolo. El proyecto y el enlace se eligen en listas, e incluye un recorrido guiado | ✅ Disponible |
| Almacenamiento de capturas | Guarda cada captura en un archivo `.pcap`, que también se puede abrir en Wireshark | ✅ Disponible |
| Búsqueda de capturas | Muestra las capturas guardadas, de la más reciente a la más antigua, y las filtra por protocolo y fecha | ✅ Disponible |
| Manipulación de paquetes | Modifica los paquetes de una captura guardada | 🚧 En desarrollo |
| Exportación y reenvío | Exporta los paquetes modificados y los reenvía a una red de GNS3 | 🚧 En desarrollo |
| Construcción de topologías | Diseña topologías de GNS3 desde la aplicación | 🚧 En desarrollo |

**Protocolos soportados:** ARP, ICMP, IGMP, DVMRP, PIM, MSDP, TCP y UDP.

## ⚙️ ¿Cómo funciona?

```mermaid
flowchart LR
    U["Navegador<br>React + Vite"] -->|"Inicia o detiene la captura"| B["Backend<br>FastAPI + Scapy"]
    B -->|"Paquetes en vivo (SSE)"| U
    B <-->|"API v2"| G["Servidor GNS3"]
    B -->|"Guarda los paquetes"| P[("Archivos .pcap")]
    B -->|"Guarda los datos de la captura"| M[("MongoDB")]
```

1. El usuario elige el proyecto y el enlace de GNS3, el protocolo y el número de paquetes.
2. El backend comprueba que el proyecto esté abierto, que los nodos del enlace estén encendidos y que el enlace no se esté capturando ya. Después inicia la captura en ese enlace mediante la API de GNS3.
3. Scapy analiza cada paquete y el backend envía al navegador los que coinciden con el protocolo.
4. La captura termina al reunir los paquetes solicitados o cuando el usuario la detiene.
5. Los paquetes se guardan en un archivo `.pcap` y sus datos (protocolo, fecha y cantidad) en MongoDB, para poder buscarlos después.

## 🚀 Instalación

### Requisitos

- [Docker](https://www.docker.com/) con Docker Compose.
- Un servidor de GNS3 2.x en ejecución, con un proyecto que tenga al menos un enlace Ethernet entre dos nodos. Si el proyecto está cerrado, la aplicación puede abrirlo.

### 1. Clonar el repositorio

```bash
git clone https://github.com/Bryan-13-TY/escompack.git
cd escompack
```

### 2. Configurar la conexión con GNS3

Crea el archivo `backend/.env` con los datos de tu servidor:

```env
GNS3_URL=http://host.docker.internal:3080
GNS3_USER=tu_usuario
GNS3_PASSWORD=tu_contraseña
```

`host.docker.internal` es tu propia computadora vista desde Docker Desktop. Si usas Docker Engine en Linux o GNS3 está en otro equipo, escribe en su lugar la IP del servidor de GNS3.

**¿Dónde encuentro el usuario y la contraseña?**

GNS3 protege su servidor con un usuario y una contraseña, que la aplicación de escritorio llena sola. Para verlos:

- En GNS3, abre **Edit → Preferences → Server**. En la pestaña **Main server**, la opción **Protect server with password** muestra el usuario y la contraseña. Puedes copiarlos o cambiarlos ahí; si los cambias, reinicia GNS3.
- En Windows también están en `%APPDATA%\GNS3\2.2\gns3_server.ini`, en la sección `[Server]`, como `user` y `password`.

Si el usuario o la contraseña son incorrectos, la aplicación muestra "No se pudo comunicar con GNS3".

> [!WARNING]
> Git ignora el archivo `.env`. No escribas contraseñas ni tokens en el README, el `Makefile` ni en ningún otro archivo que se suba al repositorio.

### 3. Levantar la aplicación

```bash
docker compose up -d --build
```

| Servicio | Dirección |
|---|---|
| Aplicación | http://localhost:5173 |
| API | http://localhost:8000 |
| Documentación interactiva de la API | http://localhost:8000/docs |

Para detenerla, ejecuta `docker compose down`.

## 🖥️ Módulo de captura de paquetes

### Primera captura

1. En GNS3, inicia los nodos de tu topología.
2. Abre http://localhost:5173/capture y elige tu proyecto en la lista. Si está cerrado, presiona **Abrir proyecto**.
3. Elige el enlace que quieres escuchar. Los enlaces que no se pueden capturar aparecen como "no disponible".
4. Elige el protocolo y el número de paquetes, de 5 a 100, y presiona **Empezar captura**.
5. Genera tráfico en la topología; por ejemplo, un `ping` entre dos equipos si elegiste ICMP. La [guía de topologías](docs/guides/CAPTURE_TOPOLOGIES_GUIDE.md) explica cómo generar el tráfico de cada protocolo.
6. Consulta la captura guardada en http://localhost:5173/manipulation.

La primera vez que abras la página de captura se inicia un recorrido guiado que explica cada parte. Puedes repetirlo con el botón **Recorrido guiado**.

### Qué muestra la página

- **Configuración:** las listas de proyecto y enlace, con un botón ↻ para actualizarlas; el protocolo; el número de paquetes, y los botones **Empezar captura** y **Detener captura**. Empezar solo se habilita con un proyecto abierto y un enlace disponible.
- **Proceso de captura:** el estado (Sin captura, Capturando, Detenida o Terminada), el avance en porcentaje, los paquetes reunidos, el protocolo y el enlace.
- **Tabla de paquetes:** cada paquete llega en tiempo real con su número, longitud, protocolo, origen, destino y un resumen.

La captura termina sola al reunir los paquetes pedidos, o cuando presionas **Detener captura**. En los dos casos se guarda y aparece en la vista de manipulación. Si sales de la página a mitad de una captura, se detiene.

### Problemas frecuentes

| Mensaje | Qué hacer |
|---|---|
| No se pudo comunicar con GNS3 | Comprueba que GNS3 esté abierto y que `GNS3_URL`, `GNS3_USER` y `GNS3_PASSWORD` sean correctos en `backend/.env`. Después reinicia el backend con `docker compose restart backend`. |
| Inicia los nodos en GNS3: … | Enciende en GNS3 los nodos que indica el mensaje y presiona ↻ junto a la lista de enlaces. |
| El enlace ya tiene una captura activa | Detén en GNS3 la captura de ese enlace, o elige otro enlace. |
| Este proyecto está cerrado | Presiona **Abrir proyecto**. |

### Endpoints

| Método | Ruta | Uso |
|---|---|---|
| `GET` | `/api/gns3/projects` | Lista los proyectos de GNS3 |
| `POST` | `/api/gns3/projects/{project_id}/open` | Abre un proyecto cerrado |
| `GET` | `/api/gns3/projects/{project_id}/links` | Lista los enlaces e indica si se pueden capturar |
| `POST` | `/api/capture/start` | Inicia una captura y devuelve su `session_id` |
| `GET` | `/api/capture/{session_id}/stream` | Envía los paquetes en vivo (SSE) |
| `GET` | `/api/capture/{session_id}/status` | Devuelve el estado de la captura |
| `POST` | `/api/capture/{session_id}/stop` | Detiene la captura |
| `GET` | `/api/captures/` | Lista las capturas guardadas; acepta `protocol` y `captured_date` |

Los errores responden `{"detail": "<mensaje>"}`: 404 si el proyecto o el enlace no existen, 409 si la topología no permite capturar y 502 si GNS3 no responde. La documentación interactiva está en http://localhost:8000/docs.

## 🗂️ Estructura del proyecto

```
escompack/
├── backend/             # API en FastAPI
│   ├── app/
│   │   ├── api/         # Endpoints
│   │   ├── core/        # Configuración y conexión a MongoDB
│   │   ├── schemas/     # Datos de entrada y salida
│   │   └── services/    # Captura, análisis, almacenamiento y cliente de GNS3
│   └── tests/           # Pruebas
├── frontend/            # Interfaz en React + Vite
│   └── src/
│       ├── components/  # Componentes reutilizables
│       ├── pages/       # Vistas de la aplicación
│       └── styles/      # Estilos globales y tokens CSS
├── docs/                # Guías y documentación técnica
└── docker-compose.yml   # Servicios: frontend, backend y MongoDB
```

## 🧪 Pruebas

Con la aplicación en ejecución:

```bash
docker compose exec backend python -m pytest
```

## 📚 Documentación

**Técnica**

- [Arquitectura general](docs/technical_documentation/general_architecture.md)
- [Módulo de captura](docs/technical_documentation/capture_module.md)
- [Módulo de base de datos](docs/technical_documentation/database_module.md)

> [!NOTE]
> Estos documentos todavía describen la primera versión de la captura, que usaba WebSocket e interfaces de red locales. La versión actual usa la API de GNS3 y Server-Sent Events (SSE), como se explica en este README.

**Guías de comandos y estilos**

- [Docker](docs/guides/DOCKER_GUIDE.md)
- [Git](docs/guides/GIT_GUIDE.md)
- [GNS3](docs/guides/GNS3_GUIDE.md)
- [Topologías para capturar cada protocolo](docs/guides/CAPTURE_TOPOLOGIES_GUIDE.md)
- [Python](docs/guides/PYTHON_GUIDE.md)
- [React + Vite](docs/guides/REACT_GUIDE.md)
- [Estilos y tokens CSS](docs/guides/STYLES_GUIDE.md)
