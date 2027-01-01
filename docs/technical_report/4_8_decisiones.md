# 4.8 Decisiones de diseño y limitaciones

Esta sección reúne las decisiones que dan forma a ESCOMPack y las
limitaciones del sistema completo. Las de cada módulo están al final de su
sección (4.3 a 4.7).

## 4.8.1 Cambios respecto al diseño anterior

El reporte anterior describía una primera versión con captura desde una
máquina virtual y WebSocket. Durante el desarrollo, ese diseño se cambió
en sus puntos centrales (Tabla 4.8.1).

| Aspecto | Diseño anterior | Diseño actual | Motivo del cambio |
|---|---|---|---|
| Origen del tráfico | Scapy capturaba en la tarjeta de red de una VM Linux, conectada a la topología con un nodo Cloud | GNS3 captura en el enlace elegido y entrega un flujo PCAP | Se puede escuchar cualquier enlace, sin preparar la red de una VM para cada topología |
| Filtro por protocolo | Filtros BPF compilados con libpcap | Se revisa cada paquete en el servidor | Ya no hay una tarjeta de red sobre la cual aplicar BPF. El criterio es el mismo (TCP incluye MSDP, IGMP incluye DVMRP) |
| Paquetes en vivo | WebSocket | Server-Sent Events (SSE) | En una captura solo el servidor envía datos; SSE es HTTP común y el navegador lo trae integrado |
| Detener la captura | Se revisaba al llegar el siguiente paquete | Inmediata | Con PIM podía tardar hasta 30 s |
| Red del contenedor del servidor | Modo *host*, con permisos `NET_ADMIN` y `NET_RAW` | Red *bridge* común, sin permisos especiales | Ya no captura directamente de una tarjeta de red |
| Estado de la captura | Un objeto compartido en memoria: una sola captura a la vez | Una sesión por captura, con su identificador | Varias capturas a la vez, una por enlace |
| Selección de captura en la manipulación | Pendiente; se proponía no exponer rutas | Se elige por identificador; la ruta nunca sale del servidor | Seguridad: el usuario no puede pedir un archivo arbitrario |
| Construcción de topologías | No existía | Módulo nuevo (sección 4.7) | Las topologías multicast eran el paso más lento de cada práctica |
| Instalación | Clonar el repositorio y ejecutar Docker Compose a mano | Paquete de instalación local: `.zip` con archivos de doble clic (sección 4.1.6) | El usuario final no necesita git ni conocer Docker Compose |
| Datos de la conexión con GNS3 | En el archivo `backend/.env`, escrito a mano | Formulario en la interfaz, con prueba de conexión; contraseña cifrada en MongoDB | Editar archivos era propenso a erratas y dejaba la contraseña en texto plano; la observación vino de un compañero del autor |

*Tabla 4.8.1. Del diseño anterior al actual.*

## 4.8.2 Decisiones principales

Cada decisión se presenta con las alternativas que se consideraron y su
consecuencia, es decir, lo que se gana y lo que se paga.

### Arquitectura y comunicación

| Decisión | Alternativas consideradas | Por qué | Consecuencia |
|---|---|---|---|
| MVC con la Vista y el Modelo en procesos separados que se comunican por una API REST | Aplicación de servidor que genera las páginas | La lógica de redes queda aislada y se prueba sin interfaz | Hay que mantener el contrato de la API entre los dos lados |
| El Modelo no sabe que existe HTTP | Lógica dentro de las rutas de la API | Más de 570 pruebas automáticas corren sin servidor, sin GNS3 y sin MongoDB | Cada error de dominio se traduce a un código HTTP en un solo lugar |
| SSE para la captura; consulta cada 500 ms para trabajos largos | WebSocket para todo | Cada mecanismo se ajusta a su interacción (sección 4.1.3). La consulta periódica permite retomar un trabajo después de recargar la página | Una petición cada 500 ms mientras dura un reenvío o un despliegue |
| Validar todo **antes** de responder 202 | Responder de inmediato y reportar los errores durante el trabajo | El usuario recibe el error al instante y no se crea nada en GNS3 si el pedido no es válido | Algunas revisiones se repiten al inicio del trabajo, porque GNS3 pudo cambiar |
| Limpiar **antes** de publicar el estado final | Publicar el estado y limpiar después | Cuando la interfaz dice «Cancelado; no quedó nada en GNS3», es cierto, y un reenvío nuevo nunca choca con el Cloud anterior | Cancelar tarda lo que tarda el borrado |
| Todo asíncrono; el disco en hilos aparte | Servidor con un hilo por petición | Una captura que espera paquetes no bloquea el resto de la API | El código asíncrono exige cuidado al cancelar tareas |
| Puertos publicados solo en `127.0.0.1` | Publicarlos en todas las interfaces de red | MongoDB no pide contraseña y la aplicación no tiene cuentas | Solo se abre desde el mismo equipo (sección 4.1.5) |
| El paquete de instalación lleva el código y construye las imágenes en el equipo | Publicar las imágenes en un registro; entregarlas exportadas en archivos | Sin cuentas ni registros externos, y un `.zip` de unos 15 MB | La primera instalación necesita internet y tarda unos minutos (sección 4.1.6) |
| En el paquete, nginx sirve la interfaz compilada y solo se publica su puerto | Usar el servidor de desarrollo de Vite | Carga más rápida, sin herramientas de desarrollo en la imagen; la API y MongoDB quedan sin puerto fuera de Docker | nginx debe dejar pasar los Server-Sent Events sin búfer |
| Scripts en PowerShell llamados desde archivos `.bat` | Solo `.bat`; un instalador `.exe` | PowerShell revisa requisitos y da mensajes claros; el `.bat` evita pelear con la política de ejecución | Hay que cuidar la compatibilidad con Windows PowerShell 5.1 |

*Tabla 4.8.2. Decisiones de arquitectura.*

### Datos

| Decisión | Alternativas consideradas | Por qué | Consecuencia |
|---|---|---|---|
| Paquetes en archivos PCAP; MongoDB solo como índice | Guardar los paquetes en la base de datos | Formato estándar: se abre en Wireshark y se descarga sin conversión | Dos sistemas que mantener alineados (sección 4.3.6) |
| La captura original nunca se modifica; cada guardado crea una derivada | Sobrescribir la captura | Se conserva la evidencia de lo que pasó por la red, y se puede comparar | Las capturas forman un árbol que puede crecer |
| Orden de escritura: archivo y después documento; borrado en orden inverso | Sin un orden definido | Ningún documento apunta a un archivo inexistente | Puede quedar un archivo sin documento, que no estorba |
| Si falla MongoDB, la captura nueva conserva su archivo | Borrar el archivo para dejar todo limpio | Esos paquetes no se pueden volver a capturar | La captura no aparece en la lista; se abre con Wireshark |
| Contraseña de GNS3 cifrada con AES-256-GCM; la clave, en un volumen de Docker que se crea solo | Texto plano en `.env`; clave escrita por el usuario o por el instalador | Cifrado autenticado: detecta alteraciones. El usuario nunca maneja la clave | Si se borra el volumen de la clave, hay que volver a escribir la contraseña (sección 4.3.7) |

*Tabla 4.8.3. Decisiones sobre los datos.*

### Manipulación de paquetes

| Decisión | Alternativas consideradas | Por qué | Consecuencia |
|---|---|---|---|
| Tres niveles de problema; solo el error bloquea | Rechazar todo paquete incoherente | El objetivo didáctico incluye construir paquetes incorrectos y ver qué hace la red con ellos | El usuario puede guardar y reenviar paquetes inválidos a propósito |
| Campos automáticos que se pueden fijar a mano | Campos calculados siempre, o siempre manuales | Por omisión el paquete queda coherente, pero se puede romper a propósito | El paquete queda marcado como incoherente |
| Fidelidad: lo que no se toca no cambia | Reconstruir el paquete completo con Scapy | El estudiante solo ve los cambios que hizo (sección 4.5.9) | Opciones y mensajes multicast se editan sobre sus bytes, con más código propio |
| IGMP, DVMRP, PIM y MSDP editados sobre sus bytes | Usar las capas de Scapy | Scapy no tiene DVMRP ni MSDP y altera IGMP al reconstruirlo | Cada formato se validó a mano contra capturas reales y `mrinfo` |
| Scapy fijado en la versión 2.7.0 | Usar siempre la más reciente | La 2.8 disecciona IGMP de otra forma | Las pruebas del editor se corren también con la 2.8 para detectar el cambio |
| Vista previa en el servidor | Calcular checksums y longitudes en el navegador | Una sola implementación de las reglas, la misma que guarda | Una petición por cambio, cada 300 ms como máximo |

*Tabla 4.8.4. Decisiones de la manipulación.*

### Integración con GNS3

| Decisión | Alternativas consideradas | Por qué | Consecuencia |
|---|---|---|---|
| Usar solo la API REST de GNS3 | Leer o modificar los archivos de proyecto de GNS3 | Es la interfaz pública y estable; funciona con GNS3 abierto | Lo que la API no ofrece, como inyectar tramas, requiere un rodeo |
| Reenvío por un Cloud temporal y un inyector externo | Inyectar desde el contenedor | Docker cambia el puerto de origen UDP (sección 4.6.1) | El inyector se arranca a mano en WSL |
| Topologías descritas con un lenguaje | Editor visual; IA que crea directamente | Lo difícil es la configuración, no el dibujo; el texto se valida antes de crear nada | Hay que aprender un lenguaje pequeño (con plantillas y referencia en pantalla) |
| Cada despliegue crea un proyecto nuevo | Modificar un proyecto existente | Nunca se pierde el trabajo del usuario en GNS3 | Proyectos acumulados que el usuario borra en GNS3 |
| La IA escribirá el mismo lenguaje y nunca desplegará | Que la IA cree la topología | Todo pasa por la misma validación y el usuario revisa | Fase pendiente (sección 4.7.10) |
| Al guardar la conexión, rechazar si GNS3 responde 401, pero guardar si no responde | Guardar siempre, o nunca sin conexión | Un 401 es un error seguro; GNS3 cerrado no lo es, y se puede configurar antes de abrirlo | El usuario ve un aviso y pulsa «Reintentar» al abrir GNS3 |

*Tabla 4.8.5. Decisiones de la integración con GNS3.*

## 4.8.3 Limitaciones del sistema

| Limitación | Consecuencia | Sección |
|---|---|---|
| Aplicación local para un solo usuario, sin cuentas ni contraseñas | Solo se abre desde el mismo equipo (puertos en `127.0.0.1`); cada estudiante la instala en el suyo | 4.1.5 |
| La clave de cifrado vive en el mismo equipo que la base de datos | El cifrado protege la contraseña de GNS3 de quien copie la base de datos, no de quien controle el equipo | 4.3.7 |
| Depende de GNS3 2.2 con su GNS3 VM, de Docker Desktop y de WSL 2 | Está pensada para Windows, el entorno del laboratorio | 4.1.4 |
| El reenvío requiere arrancar el inyector a mano | Un paso más antes de reenviar (`Inyector.bat` en el paquete) | 4.6, 4.1.6 |
| La primera instalación construye las imágenes en el equipo | Necesita internet unos minutos | 4.1.6 |
| Captura de 5 a 100 paquetes, solo en enlaces Ethernet | Suficiente para revisar paquete por paquete | 4.4.9 |
| PIM (salvo *Hello*) y DVMRP (salvo *Neighbors 2*) se muestran como bytes | Faltan capturas reales de los demás mensajes para validar su formato | 4.5.13 |
| MSDP no reensambla TCP | Un mensaje partido se muestra truncado y se advierte | 4.5.13 |
| Topologías de hasta 6 routers y 40 equipos, con los equipos del catálogo | Límite de memoria de la GNS3 VM | 4.7.11 |
| Un reenvío y un despliegue a la vez | Puertos fijos del túnel; capacidad de la GNS3 VM | 4.6.8, 4.7.8 |
| El asistente con IA no está construido | El lenguaje se escribe a mano o desde una plantilla | 4.7.10 |

*Tabla 4.8.6. Limitaciones del sistema.*

## 4.8.4 Trabajo futuro

- **Asistente con IA** para escribir topologías (sección 4.7.10).
- **Interpretar a fondo** los demás mensajes de PIM (*Join/Prune*,
  *Assert*, *Register*) y de DVMRP (*Probe*, *Report*, *Prune*, *Graft*)
  cuando se cuente con capturas reales.
- **Reensamblar TCP** para mostrar completos los mensajes MSDP partidos.
- **Eliminar el inyector manual**, por ejemplo con un servicio que arranque
  junto con la aplicación.
