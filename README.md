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

**Aplicación web para capturar, consultar, modificar y reenviar paquetes de red de topologías simuladas en GNS3.**

</div>

<p align="center">
    <img src="frontend/src/assets/others/home.jpeg" alt="Vista principal de ESCOMPack">
</p>

## 📖 ¿Qué es ESCOMPack?

ESCOMPack es una herramienta de apoyo para la unidad de aprendizaje de **Redes de Computadoras** en ESCOM. Se conecta a un servidor de [GNS3](https://www.gns3.com/), captura el tráfico que circula por un enlace de la topología y lo muestra en el navegador en tiempo real, para que el alumno observe cómo se comportan los protocolos.

Después, el alumno puede abrir cualquier captura guardada, ver cada paquete campo por campo en las cuatro capas del modelo TCP/IP y modificarlo: la aplicación recalcula los campos automáticos (longitudes y checksums), explica qué cambios dejan el paquete incoherente y guarda el resultado en una captura nueva, sin tocar la original. Por último, puede reenviar la captura a un nodo de una topología de GNS3 y observar cómo reacciona la red.

Se desarrolla como Trabajo Terminal No. 2027-A020.

## ✨ Funciones

| Función | Descripción | Estado |
|---|---|---|
| Captura en tiempo real | Captura de 5 a 100 paquetes de un enlace de GNS3, filtrados por protocolo. El proyecto y el enlace se eligen en listas, e incluye un recorrido guiado | ✅ Disponible |
| Almacenamiento de capturas | Guarda cada captura en un archivo `.pcap`, que también se puede abrir en Wireshark | ✅ Disponible |
| Búsqueda de capturas | Muestra las capturas guardadas, de la más reciente a la más antigua, las filtra por protocolo y fecha, y permite borrarlas | ✅ Disponible |
| Manipulación de paquetes | Muestra cada paquete por capas, permite modificar sus campos con vista previa y validación, y guarda los cambios en una captura nueva. Incluye un recorrido guiado | ✅ Disponible |
| Exportación | Descarga el archivo `.pcap` de la captura abierta en Manipulación, para abrirlo en Wireshark | ✅ Disponible |
| Reenvío | Reenvía los paquetes de una captura (toda o una selección) a un puerto libre de un nodo de GNS3, con sus tiempos originales o a intervalo fijo | ✅ Disponible |
| Construcción de topologías | Describe una topología con un lenguaje sencillo y la crea en GNS3 en un proyecto nuevo, ya cableada y configurada, con un diagrama que se acomoda a mano. Incluye un recorrido guiado | ✅ Disponible |

**Protocolos soportados:** ARP, ICMP, IGMP, DVMRP, PIM, MSDP, TCP y UDP.

**Sonidos:** la aplicación suena al empezar y al completar una captura, al guardar una captura nueva y cuando algo de eso falla. El botón de la bocina, en el encabezado, los silencia, y el navegador recuerda la elección. Los sonidos son de [React Bits Sound Lab](https://reactbits.dev/tools/sound-lab), con [licencia MIT + Commons Clause](https://github.com/DavidHDev/react-bits/blob/main/LICENSE.md): se pueden usar dentro de la aplicación, pero no redistribuir por separado.

## ⚙️ ¿Cómo funciona la captura?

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

Hay dos formas:

- **Paquete de instalación local (Windows)**, para usar la aplicación: un
  `.zip` con archivos `.bat` de doble clic. Ver [abajo](#-paquete-de-instalación-local-windows).
- **Desde el repositorio**, para desarrollar: los pasos de esta sección
  (recarga del código al guardar).

### Requisitos

- [Docker](https://www.docker.com/) con Docker Compose.
- Un servidor de GNS3 2.x en ejecución, con un proyecto que tenga al menos un enlace Ethernet entre dos nodos. Si el proyecto está cerrado, la aplicación puede abrirlo.

### 1. Clonar el repositorio

```bash
git clone https://github.com/Bryan-13-TY/escompack.git
cd escompack
```

### 2. Configurar la conexión con GNS3

La conexión se configura **desde la aplicación**, después de levantarla
(paso 3): en Inicio, junto al indicador de GNS3, presiona **Configurar** y
escribe la URL, el usuario y la contraseña del servidor de GNS3.

- URL: `http://host.docker.internal:3080`. `host.docker.internal` es tu
  propia computadora vista desde Docker Desktop. Si usas Docker Engine en
  Linux o GNS3 está en otro equipo, escribe en su lugar la IP del servidor.
- Al guardar, ESCOMPack prueba la conexión. Si GNS3 rechaza el usuario o la
  contraseña, no se guarda nada; si GNS3 está cerrado, se guarda y te avisa.
- La contraseña se guarda **cifrada** (AES-256-GCM) en MongoDB. La clave de
  cifrado se crea sola en el volumen de Docker `escompack_secrets`, fuera
  del repositorio. La contraseña nunca vuelve al navegador.
- No hace falta reiniciar nada: el cambio se aplica al momento.

**¿Dónde encuentro el usuario y la contraseña?**

GNS3 protege su servidor con un usuario y una contraseña, que la aplicación de escritorio llena sola. GNS3 no los muestra en su interfaz; están en su archivo de configuración:

- En Windows: `%APPDATA%\GNS3\2.2\gns3_server.ini`, en la sección `[Server]`, como `user` y `password`.
- Para cambiarlos, edita esos dos valores con GNS3 cerrado y vuelve a abrirlo. Después escríbelos en **Configurar** (y en `gns3.mk`, si usas `make`).

Si el usuario o la contraseña son incorrectos, el indicador de Inicio muestra "GNS3 rechazó el usuario o la contraseña".

**Alternativa para desarrollo:** el archivo `backend/.env` (variables
`GNS3_URL`, `GNS3_USER` y `GNS3_PASSWORD`) sigue funcionando como valor
inicial. Lo guardado desde **Configurar** tiene prioridad sobre él.

> [!WARNING]
> Git ignora el archivo `.env`. No escribas contraseñas ni tokens en el README, el `Makefile` ni en ningún otro archivo que se suba al repositorio.

> [!NOTE]
> Los puertos de la aplicación (5173, 8000 y 27017) se publican solo en
> `127.0.0.1`: ESCOMPack se abre desde la misma computadora y no se ve
> desde otras redes.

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

Puedes abrir la aplicación en varias pestañas a la vez: por ejemplo, capturar en una mientras manipulas o reenvías en otra. Los límites los pone el servidor, no la pestaña: una sola captura por enlace, un reenvío a la vez y un despliegue de topología a la vez.

### 📦 Paquete de instalación local (Windows)

Quien desarrolla arma el `.zip` en **WSL**, desde la raíz del repositorio
(PowerShell no trae `make`):

```bash
make paquete     # crea dist/ESCOMPack-1.0.0.zip; otra versión: VERSION=1.0.1 make paquete
explorer.exe dist   # abre la carpeta en Windows para copiar el .zip
```

Quien lo instala no usa `make` ni abre una terminal: descomprime el `.zip`
en Windows y hace doble clic en los `.bat`, que ejecutan PowerShell por
debajo. WSL solo se usa para el reenvío, y `Inyector.bat` lo arranca solo.

El `.zip` lleva el código, no imágenes: `Instalar.bat` las construye en el
equipo la primera vez (internet unos minutos), sin cuentas ni registros de
imágenes. Solo entran archivos que git conoce; `.env`, `gns3.mk`, capturas,
pruebas y documentación se quedan fuera. Las instrucciones para quien lo
instala están en [`deploy/paquete/LEEME.txt`](deploy/paquete/LEEME.txt).

| Desarrollo (`docker-compose.yml`) | Paquete (`deploy/docker-compose.yml`) |
|---|---|
| Vite con recarga en `:5173`, API en `:8000`, MongoDB en `:27017` | nginx con la interfaz compilada en `127.0.0.1:8090`; la API y MongoDB no se publican |
| El código se monta desde la carpeta | El código va dentro de las imágenes |
| Backend como `root` | Backend con el usuario sin privilegios `escompack` |
| Capturas en `backend/captures/` | Capturas, base de datos y clave en volúmenes de Docker (`escompack-local_*`) |

`Instalar.bat`, `Iniciar.bat`, `Detener.bat`, `Inyector.bat`, `Estado.bat`,
`Exportar.bat`, `Actualizar.bat` y `Desinstalar.bat` llaman a
[`deploy/paquete/windows/escompack.ps1`](deploy/paquete/windows/escompack.ps1),
que revisa los requisitos (Docker Desktop, puerto libre, WSL con python3 y
red en modo *mirrored*) y explica qué hacer si falta algo.

Para actualizar, el usuario reemplaza la carpeta por la del `.zip` nuevo
(su versión está en `VERSION.txt`) y ejecuta `Actualizar.bat`: detiene la
versión anterior, reconstruye las imágenes, inicia y borra las imágenes
viejas. Los datos están en volúmenes, así que se conservan. Las imágenes no
llevan nombre fijo en el compose: Compose las nombra con el proyecto
(`escompack-local-backend`…), y una instalación de prueba con otro
`COMPOSE_PROJECT_NAME` nunca reemplaza las del usuario.

## 🖥️ Módulo de captura de paquetes

<p align="center">
    <img src="frontend/src/assets/others/package_capture.jpeg" alt="Vista de captura de paquetes de ESCOMPack">
</p>

### Primera captura

1. En GNS3, inicia los nodos de tu topología.
2. Abre http://localhost:5173/capture y elige tu proyecto en la lista. Si está cerrado, presiona **Abrir proyecto**.
3. Elige el enlace que quieres escuchar. Los enlaces que no se pueden capturar aparecen como "no disponible".
4. Elige el protocolo y el número de paquetes, de 5 a 100, y presiona **Empezar captura**.
5. Genera tráfico en la topología; por ejemplo, un `ping` entre dos equipos si elegiste ICMP. La [guía de topologías](docs/guides/CAPTURE_TOPOLOGIES_GUIDE.md) explica cómo generar el tráfico de cada protocolo.
6. Consulta la captura guardada en http://localhost:5173/manipulation.

La primera vez que abras la página de captura se inicia un recorrido guiado que explica cada parte. Puedes repetirlo con el botón **Recorrido guiado**.

### Configuración de GNS3

Al empezar una captura, ESCOMPack solo le pide a GNS3 que capture el enlace. La interfaz de GNS3 puede abrir Wireshark en ese momento por su cuenta. Para que no lo haga:

1. En GNS3, ve a **Edit > Preferences > Packet capture** y desmarca **Automatically start the packet capture application**.
2. Desde entonces, al capturar desde GNS3 (clic derecho en el enlace > **Start capture**), la casilla **Start capture visualization program** aparece desmarcada. Márcala solo si quieres ver esa captura en Wireshark.

Si capturaste antes en un enlace con Wireshark, detén esa captura en GNS3 (clic derecho en el enlace > **Stop capture**) antes de capturar el mismo enlace con ESCOMPack. Si no, aparece como "no disponible". Si en el menú del enlace sigue la opción **Stop Wireshark**, úsala para cerrarlo.

### Qué muestra la página

- **Configuración:** las listas de proyecto y enlace, con un botón ↻ para actualizarlas; el protocolo; el número de paquetes, y los botones **Empezar captura** y **Detener captura**. Empezar solo se habilita con un proyecto abierto y un enlace disponible.
- **Proceso de captura:** el estado (Sin captura, Capturando, Detenida o Terminada), el avance en porcentaje, los paquetes reunidos, el protocolo y el enlace.
- **Tabla de paquetes:** cada paquete llega en tiempo real con su número, longitud, protocolo, origen, destino y un resumen.

La captura termina sola al reunir los paquetes pedidos, o cuando presionas **Detener captura**. En los dos casos se guarda y aparece en la vista de manipulación. Si sales de la página a mitad de una captura, se detiene. Si MongoDB falla al registrarla, el archivo `.pcap` se conserva y el error dice su nombre, para abrirlo en Wireshark.

### Problemas frecuentes

| Mensaje | Qué hacer |
|---|---|
| No se pudo comunicar con GNS3 | Comprueba que GNS3 esté abierto y que la URL sea correcta en **Configurar** (Inicio). |
| GNS3 rechazó el usuario o la contraseña | Escribe los de `gns3_server.ini` en **Configurar** (Inicio). |
| Inicia los nodos en GNS3: … | Enciende en GNS3 los nodos que indica el mensaje y presiona ↻ junto a la lista de enlaces. |
| El enlace ya tiene una captura activa | Detén en GNS3 la captura de ese enlace, o elige otro enlace. |
| Este proyecto está cerrado | Presiona **Abrir proyecto**. |

### Endpoints

| Método | Ruta | Uso |
|---|---|---|
| `GET` | `/api/gns3/projects` | Lista los proyectos de GNS3 |
| `POST` | `/api/gns3/projects/{project_id}/open` | Abre un proyecto cerrado |
| `POST` | `/api/gns3/projects/{project_id}/close` | Detiene los nodos y cierra un proyecto (409 si hay una captura activa) |
| `GET` | `/api/gns3/projects/{project_id}/links` | Lista los enlaces e indica si se pueden capturar |
| `POST` | `/api/capture/start` | Inicia una captura y devuelve su `session_id` |
| `GET` | `/api/capture/{session_id}/stream` | Envía los paquetes en vivo (SSE) |
| `GET` | `/api/capture/{session_id}/status` | Devuelve el estado de la captura |
| `POST` | `/api/capture/{session_id}/stop` | Detiene la captura |
| `GET` | `/api/captures/` | Lista las capturas guardadas; acepta `protocol` y `captured_date` |

Los errores responden `{"detail": "<mensaje>"}`: 404 si el proyecto o el enlace no existen, 409 si la topología no permite capturar y 502 si GNS3 no responde. La documentación interactiva está en http://localhost:8000/docs.

## ✏️ Módulo de manipulación de paquetes

<p align="center">
    <img src="frontend/src/assets/others/package_manipulation.jpeg" alt="Vista de manipulación de paquetes de ESCOMPack">
</p>

### Primera manipulación

1. Abre http://localhost:5173/manipulation. Se abre el filtro de capturas guardadas, de la más reciente a la más antigua; puedes filtrarlas por protocolo y fecha.
2. Presiona **Manipular** en una captura. Su ID queda en la dirección (`/manipulation?capture=<id>`), así que puedes recargar la página o guardar el enlace.

   **Borrar**, junto a **Manipular**, borra la captura y su archivo `.pcap`, después de confirmar. Las capturas editadas a partir de ella se conservan. Si era la captura abierta, la vista se cierra. El filtro muestra las 100 capturas más recientes que coincidan; las más antiguas siguen guardadas y aparecen al filtrar por protocolo o fecha.
3. Elige un paquete en la lista de la izquierda y una capa en las pestañas: **Enlace**, **Internet**, **Transporte** o **Aplicación**.
4. Cambia los campos que quieras. Al dejar de escribir aparece la vista previa: los campos automáticos recalculados y los problemas que el cambio provoca.
5. Repite con otros paquetes y presiona **Guardar cambios**. Se crea una captura nueva con todos los paquetes; la original no cambia.
6. Presiona **Abrir captura nueva** y después **Descargar PCAP** para llevarte el archivo con tus cambios y abrirlo en Wireshark.

La primera vez que abras la página de manipulación se inicia un recorrido guiado: abre el filtro, te deja elegir una captura (o abre la primera con **Siguiente**) y recorre la vista por capas hasta el guardado. Puedes repetirlo con el botón **Recorrido guiado**.

### Qué muestra la página

- **Lista de paquetes:** de 20 en 20, con un lápiz en los paquetes modificados y una marca roja en los que tienen errores.
- **Paquete por capas:** cada encabezado (Ethernet, IPv4, TCP, una opción de PIM…) es una tarjeta con sus campos. Cada campo se edita según su tipo: direcciones MAC e IPv4, enteros (en decimal o `0x…`, con su rango), banderas y bytes en hexadecimal.
- **Campos automáticos:** las longitudes y los checksums se recalculan solos. Con **Fijar a mano** se puede escribir un valor propio, aunque deje el paquete incoherente; **Recalcular** lo deshace.
- **Problemas:** la vista previa los clasifica en tres niveles y resalta el campo afectado y la pestaña de su capa:

  | Nivel | Significa | ¿Impide guardar? |
  |---|---|---|
  | Error | El valor no cabe o no tiene el formato (IP mal escrita, puerto 70000) | Sí |
  | Advertencia | El paquete es válido pero incoherente o raro (TTL 0, MAC de origen multicast) | No |
  | Información | Datos para entender el cambio (por ejemplo, el checksum que se recalculó) | No |

- **Vista hexadecimal:** los bytes del paquete en filas de 16, coloreados por capa. Al pasar el ratón por una tarjeta se resaltan sus bytes, y los bytes que cambiaron respecto a la captura aparecen marcados.
- **Barra de guardado:** cuántos paquetes cambiaron, cuáles tienen errores (cada uno lleva a su paquete), **Descartar todo** y **Guardar cambios**. Al guardar se muestra la captura nueva con el botón **Abrir captura nueva**.
- **Descargar PCAP:** en el resumen de la captura, baja su archivo `.pcap` tal como está guardado. Los cambios sin guardar no van incluidos (la página lo avisa): para exportarlos, guarda los cambios, abre la captura nueva y descárgala.
- **Reenviar a GNS3:** junto a la descarga; ver [Módulo de reenvío](#-módulo-de-reenvío-a-gns3).

Si tienes cambios sin guardar y cierras o recargas la pestaña, eliges otra captura en el filtro o sales por los enlaces del encabezado o con **Atrás**, la aplicación pide confirmación.

### La captura nueva

- Contiene **todos** los paquetes de la original, con sus marcas de tiempo; solo cambian los que modificaste. Los demás conservan sus bytes exactos.
- Se llama como la original más `_edit_AAAAMMDD_HHMMSS_xxxx.pcap` y aparece primero en el filtro.
- Su registro en MongoDB guarda de qué captura viene (`source_capture_id`) y qué paquetes cambiaron (`modified_packets`). Si se borra la original, `source_capture_id` queda vacío y `source_filename` guarda el nombre de la original.
- También se puede abrir y modificar; cada guardado crea otra captura.

Los paquetes de IGMP, DVMRP, PIM y MSDP se editan directamente sobre sus bytes, porque Scapy no tiene capas para DVMRP ni MSDP y altera IGMP al reconstruirlo. Por eso no se pueden agregar ni quitar opciones, interfaces o mensajes, aunque sí se pueden forzar sus contadores y longitudes. La [documentación del módulo](docs/technical_documentation/manipulation_module.md) explica las reglas de cada protocolo.

### Endpoints

| Método | Ruta | Uso |
|---|---|---|
| `GET` | `/api/manipulation/captures/{id}/packets?offset=&limit=` | Una página de la lista de paquetes (20 por omisión, máximo 100) |
| `GET` | `/api/manipulation/captures/{id}/packets/{n}` | Un paquete por capas, con sus problemas |
| `POST` | `/api/manipulation/captures/{id}/packets/{n}/preview` | Aplica cambios sin guardar y devuelve el resultado |
| `POST` | `/api/manipulation/captures/{id}/save` | Crea la captura nueva (201) |
| `GET` | `/api/manipulation/captures/{id}/download` | Descarga el archivo `.pcap` de la captura |
| `DELETE` | `/api/manipulation/captures/{id}` | Borra la captura: su registro en MongoDB y su archivo `.pcap` |

Los paquetes se numeran desde 1. Un cambio es `{"header": "ipv4", "field": "ttl", "value": 5, "manual": false}`. Errores: 404 si la captura o el paquete no existen, 422 si algún cambio es inválido (con los errores de cada paquete; no se guarda nada) y 500 si el archivo de la captura está dañado.

## 📤 Módulo de reenvío a GNS3

Mete los paquetes de una captura guardada en un puerto libre de un nodo de GNS3. Las tramas entran por un nodo **Cloud temporal** que la aplicación crea, enlaza y borra al terminar.

```mermaid
flowchart LR
    B["Backend<br>(Docker)"] -->|"TCP 8765"| I["Inyector<br>(WSL)"]
    I -->|"UDP 31500 → 20500"| C["Cloud temporal<br>(GNS3 local)"]
    C -->|"enlace"| N["Nodo elegido"]
```

El inyector existe porque el Cloud solo acepta datagramas que vengan de un puerto UDP fijo, y Docker Desktop cambia el puerto de origen de lo que sale del contenedor. La [documentación del módulo](docs/technical_documentation/forwarding_module.md) explica el diseño.

### Requisitos

- WSL con red en modo *mirrored* (`networkingMode=mirrored` en `.wslconfig`), para que `127.0.0.1` de WSL sea el de Windows, donde corre el servidor `local` de GNS3.
- El inyector en ejecución en WSL, desde la raíz del repositorio:

  ```bash
  make inyector    # escucha en 127.0.0.1:8765; otro puerto: INJECTOR_PORT=9000 make inyector
  ```

- Si Windows bloquea el túnel, una regla del firewall que deje entrar UDP a `ubridge.exe` (PowerShell como administrador):

  ```powershell
  New-NetFirewallRule -DisplayName "ESCOMPack - uBridge UDP (GNS3)" `
    -Direction Inbound -Action Allow -Protocol UDP `
    -Program "C:\Program Files\GNS3\ubridge\ubridge.exe" -Profile Any
  ```

### Primer reenvío

1. En GNS3, deja un **puerto libre** en el nodo que recibirá las tramas (por ejemplo, un puerto sin usar de un switch) e inicia el nodo.
2. En Manipulación, abre una captura y presiona **Reenviar a GNS3** en su resumen.
3. Elige proyecto, nodo y puerto. Los nodos detenidos y los puertos ocupados aparecen deshabilitados.
4. Elige los paquetes (todos, o «Solo algunos» como `1-3, 7`) y el ritmo (tiempos originales o un intervalo fijo en milisegundos).
5. Presiona **Reenviar N paquetes** y observa el resultado en GNS3 o con Wireshark en otro enlace.

> [!TIP]
> Para ver los paquetes que reenvías sin salir de ESCOMPack, abre la aplicación en una segunda pestaña y captura en Captura un enlace por el que pasen (por ejemplo, el que une el nodo que los recibe con otro equipo). Empieza la captura antes de presionar **Reenviar**.

La ventana muestra el avance y permite cancelar. Cerrarla o recargar la página no detiene el reenvío: el botón del resumen sigue mostrando «Reenviando… X/N». Solo hay un reenvío a la vez.

> [!NOTE]
> Las tramas salen tal como están en la captura, con sus MAC e IP. Si reenvías a un switch el tráfico de dos equipos de su propia red, el switch aprende sus MAC en el puerto del Cloud y deja de entregarles tráfico. Para que un equipo responda, las IP de la captura deben ser las de la topología.

### Problemas frecuentes

| Mensaje | Qué hacer |
|---|---|
| El inyector no está en ejecución | Ejecuta `make inyector` en WSL y presiona **Comprobar de nuevo**. |
| Inicia «…» en GNS3 | Enciende el nodo y presiona ↻ junto a la lista de nodos. |
| … ya tiene un enlace | Elige un puerto libre. |
| Ya hay un reenvío en curso | Espera a que termine o cancélalo. |
| Solo se pueden reenviar capturas de enlaces Ethernet | La captura no es de un enlace Ethernet. |

### Endpoints

| Método | Ruta | Uso |
|---|---|---|
| `GET` | `/api/forwarding/projects/{project_id}/targets` | Nodos que pueden recibir y sus puertos Ethernet |
| `GET` | `/api/forwarding/injector` | Comprueba el inyector (503 si no responde) |
| `POST` | `/api/forwarding/jobs` | Lanza un reenvío (202) |
| `GET` | `/api/forwarding/jobs/current` | El reenvío en curso, o `null` |
| `GET` | `/api/forwarding/jobs/{job_id}` | Estado y avance de un reenvío |
| `POST` | `/api/forwarding/jobs/{job_id}/cancel` | Cancela un reenvío |

## 🧱 Módulo de construcción de topologías

Describe la topología con una instrucción por línea, en cualquier orden. Mientras escribes, la aplicación la valida, dibuja el diagrama, señala los problemas en su línea y muestra la configuración de cada equipo. Sin errores, **Crear en GNS3** la crea en un proyecto nuevo, con los cables y la configuración ya cargados; los proyectos que ya existen no se tocan.

**El router c7200 no viene con GNS3.** Si GNS3 no tiene la plantilla `c7200`, cada topología con routers muestra un error en **Problemas** y no se puede crear. Para agregarlo:

1. Pulsa **Router c7200**, junto al selector de plantillas, para descargar la imagen de IOS.
2. En GNS3, *Edit > Preferences > Dynamips > IOS routers > New*, elige la imagen y deja el nombre `c7200`.
3. El error se quita solo en unos segundos. El botón sigue disponible por si pierdes la imagen.

La imagen es software de Cisco y **no está en el repositorio**: quien arma el paquete la deja en `backend/descargas/` (ignorada por git, ver su `LEEME.md`) y `make paquete` la incluye. Sin ella, el botón aparece deshabilitado.

```
topologia "Dos LAN"
router R1
pc PC1 PC2
PC1 -- R1 f0/0
PC2 -- R1 f1/0
ip R1 f0/0 192.168.1.254/24
ip R1 f1/0 192.168.2.254/24
ip PC1 192.168.1.1/24 gw 192.168.1.254
ip PC2 192.168.2.1/24 gw 192.168.2.254
```

**Equipos:** `router` (c7200, hasta 6 por topología), `switch`, `hub` y `pc` (VPCS). **Configuración:** IP, puerta de enlace, rutas estáticas (`ruta`), OSPF (`R1 ospf`), multicast con PIM (`R1 multicast`), unión a grupos (`R1 igmp-join 239.1.1.1`) y MSDP (`R1 msdp R2`). La vista trae cinco plantillas y la referencia completa del lenguaje; la [documentación del módulo](docs/technical_documentation/topology_module.md) explica el diseño.

El panel **Diagrama** muestra cómo quedarán los equipos en GNS3; un clic en un equipo lleva a su línea. **Ampliar** (o un clic en el fondo del diagrama) abre una ventana donde se arrastran los equipos, se acerca o aleja el dibujo y se muestran u ocultan las IP; **Guardar** conserva esas posiciones junto con el texto y GNS3 las usa al crear el proyecto. En GNS3, cada enlace muestra el nombre de sus puertos (`f1/0`, `e0`) y una nota **Direcciones IP**, a la derecha del dibujo, reúne las direcciones agrupadas por red.

Al terminar, **Ir a Captura** abre la captura con el proyecto nuevo ya elegido. Cada router tarda alrededor de un minuto en cargar IOS: espera antes de capturar.

### Endpoints

| Método | Ruta | Uso |
|---|---|---|
| `GET` | `/api/topology-builder/catalog` | Equipos que se pueden declarar y sus puertos |
| `POST` | `/api/topology-builder/parse` | Analiza un texto: equipos, enlaces, problemas, posiciones y configuraciones |
| `POST` | `/api/topology-builder/deployments` | Crea la topología en GNS3 (202) |
| `GET` | `/api/topology-builder/deployments/current` | El despliegue en curso, o `null` |
| `GET` | `/api/topology-builder/deployments/{job_id}` | Estado y avance de un despliegue |
| `POST` | `/api/topology-builder/deployments/{job_id}/cancel` | Cancela un despliegue y borra el proyecto incompleto |
| `GET` | `/api/topology-builder/requirements` | Plantillas que le faltan a GNS3 (`null` si no responde) e imagen del c7200 disponible |
| `GET` | `/api/topology-builder/router-image` | Descarga la imagen de IOS del c7200 (404 si la instalación no la trae) |

## 🗂️ Estructura del proyecto

```
escompack/
├── backend/             # API en FastAPI
│   ├── app/
│   │   ├── api/         # Endpoints
│   │   ├── core/        # Configuración y conexión a MongoDB
│   │   ├── schemas/     # Datos de entrada y salida
│   │   └── services/    # Captura, análisis, almacenamiento, cliente de GNS3,
│   │                    # editor de paquetes (packet_editor/), reenvío
│   │                    # y constructor de topologías (topology_builder/)
│   ├── scripts/         # Inyector del reenvío y herramientas de diagnóstico
│   └── tests/           # Pruebas
├── frontend/            # Interfaz en React + Vite
│   └── src/
│       ├── components/  # Componentes reutilizables (y sounds/: sonidos de React Bits)
│       ├── hooks/       # Hooks compartidos
│       ├── pages/       # Vistas de la aplicación, cada una con sus components/ y hooks/
│       ├── styles/      # Estilos globales y tokens CSS
│       └── utils/       # Sonidos, recorridos guiados y utilidades
├── deploy/              # Paquete de instalación local (compose, scripts de Windows, LEEME)
├── docs/                # Guías y documentación técnica
└── docker-compose.yml   # Servicios: frontend, backend y MongoDB (desarrollo)
```

## 🧪 Pruebas

Con la aplicación en ejecución:

```bash
docker compose exec backend python -m pytest    # backend
cd frontend && npx eslint src && npm run build  # frontend: estilo y compilación
```

## 📚 Documentación

**Técnica**

- [Arquitectura general](docs/technical_documentation/general_architecture.md)
- [Módulo de captura](docs/technical_documentation/capture_module.md)
- [Módulo de base de datos](docs/technical_documentation/database_module.md)
- [Módulo de manipulación](docs/technical_documentation/manipulation_module.md)
- [Módulo de reenvío](docs/technical_documentation/forwarding_module.md)
- [Módulo de construcción de topologías](docs/technical_documentation/topology_module.md)
- Registro de cambios por día: `docs/cambios_AAAA-MM-DD.md` (el más reciente es [cambios_2026-12-26.md](docs/cambios_2026-12-26.md))

> [!NOTE]
> Los documentos de captura y de base de datos todavía describen la primera versión de la captura, que usaba WebSocket e interfaces de red locales. La versión actual usa la API de GNS3 y Server-Sent Events (SSE), como se explica en este README.

**Guías de comandos y estilos**

- [Docker](docs/guides/DOCKER_GUIDE.md)
- [Git](docs/guides/GIT_GUIDE.md)
- [GNS3](docs/guides/GNS3_GUIDE.md)
- [Topologías para capturar cada protocolo](docs/guides/CAPTURE_TOPOLOGIES_GUIDE.md)
- [Estudio de los protocolos: cada campo y cada validación](docs/guides/PROTOCOLS_STUDY_GUIDE.md)
- [Python](docs/guides/PYTHON_GUIDE.md)
- [React + Vite](docs/guides/REACT_GUIDE.md)
- [Estilos y tokens CSS](docs/guides/STYLES_GUIDE.md)
- [Componentes del frontend](docs/guides/COMPONENTS_GUIDE.md)
