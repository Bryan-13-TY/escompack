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
| Captura en tiempo real | Captura de 5 a 100 paquetes de un enlace de GNS3, filtrados por protocolo | ✅ Disponible |
| Almacenamiento de capturas | Guarda cada captura en un archivo `.pcap`, que también se puede abrir en Wireshark | ✅ Disponible |
| Búsqueda de capturas | Filtra las capturas guardadas por protocolo y fecha | ✅ Disponible |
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

1. El usuario indica el proyecto y el enlace de GNS3, el número de paquetes y el protocolo.
2. El backend inicia la captura en ese enlace mediante la API de GNS3.
3. Scapy analiza cada paquete y el backend envía al navegador los que coinciden con el protocolo.
4. La captura termina al reunir los paquetes solicitados o cuando el usuario la detiene.
5. Los paquetes se guardan en un archivo `.pcap` y sus datos (protocolo, fecha y cantidad) en MongoDB, para poder buscarlos después.

## 🚀 Instalación

### Requisitos

- [Docker](https://www.docker.com/) con Docker Compose.
- Un servidor de GNS3 2.x en ejecución, con un proyecto abierto que tenga al menos un enlace Ethernet.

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

## 🖥️ Primera captura

1. En GNS3, inicia los nodos de tu topología.
2. Abre http://localhost:5173/capture y elige tu proyecto en la lista. Si está cerrado, presiona **Abrir proyecto**.
3. Elige el enlace que quieres escuchar. Los enlaces que no se pueden capturar aparecen como "no disponible".
4. Elige el protocolo y el número de paquetes, y presiona **Empezar captura**.
5. Genera tráfico en la topología; por ejemplo, un `ping` entre dos equipos si elegiste ICMP.
6. Consulta la captura guardada en http://localhost:5173/manipulation.

La primera vez que abras la página de captura se inicia un recorrido guiado; puedes repetirlo con el botón **Recorrido guiado**.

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
- [Python](docs/guides/PYTHON_GUIDE.md)
- [React + Vite](docs/guides/REACT_GUIDE.md)
- [Estilos y tokens CSS](docs/guides/STYLES_GUIDE.md)
