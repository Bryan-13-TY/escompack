# 3.4 Metodología del desarrollo — iteraciones como se ejecutaron

Este archivo **reescribe la parte «Iteraciones del desarrollo del sistema»
de la sección 3.4.1** del reporte anterior. Los dos primeros párrafos
(3.4 y la explicación del modelo en espiral en 3.4.1) se conservan sin
cambios. El texto de abajo va a continuación de ellos, en lugar de las
iteraciones planeadas.

Fuentes: el historial de git del repositorio (julio de 2026 a enero de
2027), los documentos de cambios de `docs/cambios_*.md` y las decisiones
del autor registradas en el proyecto.

> **Por revisar antes de pegar:** el reporte anterior marcaba cada
> iteración con el periodo (TT1 o TT2). Aquí cada iteración lleva sus
> fechas reales; agregar la etiqueta TT1 o TT2 según el calendario
> oficial de cada periodo.

---

## Texto para pegar

### Iteraciones del desarrollo del sistema

El desarrollo siguió el modelo en espiral descrito arriba. Cada módulo
pasó por una o más vueltas. Cada vuelta tuvo cuatro fases:

1. **Determinar objetivos:** qué debía lograr.
2. **Análisis de riesgos:** qué podía fallar y cómo se mitigó.
3. **Desarrollo y validación:** los entregables y cómo se probaron.
4. **Planificación:** qué se decidió para la siguiente vuelta.

El análisis de riesgos cambió el rumbo varias veces. La captura pasó de la
tarjeta de red a la API de GNS3. El envío de paquetes en vivo pasó de
WebSocket a Server-Sent Events. El reenvío pasó de la tarjeta de red a un
túnel hacia la topología. Además, durante el desarrollo se agregaron tres
vueltas que no estaban en el plan:
- la construcción de topologías;
- la conexión con GNS3 configurable;
- el paquete de instalación.

La Tabla 3.4.1 resume las vueltas y la Figura 3.4.1 las ubica en el tiempo.

| Módulo | Iteración | Periodo | Resultado |
|---|---|---|---|
| Interfaz inicial | 1. Bienvenida y navegación | Jul. 2026 | Página de inicio, rutas, API base y contenedores |
| Interfaz inicial | 2. Homogeneización visual | Sep. a dic. 2026 | Vistas divididas en componentes, tema oscuro único, estilos y efectos unificados, recorridos guiados |
| Captura | 1. Captura desde la tarjeta de red | Jul. a ago. 2026 | Captura con Scapy y envío en vivo por WebSocket; iniciar y detener |
| Captura | 2. Persistencia y filtro | Sep. a oct. 2026 | Archivo PCAP e índice en MongoDB; filtro por protocolo y fecha |
| Captura | 3. Captura desde GNS3 | Nov. a dic. 2026 | Captura por la API de GNS3, Server-Sent Events y los ocho protocolos probados |
| Manipulación | 1. Disección, edición y guardado | 18 dic. 2026 | Vista por capas, edición con vista previa, vista hexadecimal y PCAP derivado |
| Manipulación | 2. Opciones y experiencia de uso | 19 y 20 dic. 2026 | Opciones de IPv4 y TCP, aviso de cambios sin guardar y recorrido guiado |
| Exportación | 1. Descarga del PCAP | 21 dic. 2026 | Descarga byte por byte, validada en Wireshark |
| Reenvío | 1. Reenvío a la topología | 22 y 23 dic. 2026 | Nodo Cloud temporal e inyector; toda la captura o una selección |
| Topologías | 1. Lenguaje, despliegue y vista | 25 y 26 dic. 2026 | Lenguaje descriptivo, validación, configuración y creación en GNS3 |
| Topologías | 2. Diagrama y guía | 27 al 31 dic. 2026 | Diagrama editable, etiquetas de puertos, nota de IP y recorrido guiado |
| Topologías | 3. Requisitos del router | 1 ene. 2027 | Descarga de la imagen del c7200 y aviso si GNS3 no la tiene |
| Conexión con GNS3 | 1. Conexión configurable y segura | 31 dic. 2026 | Formulario y contraseña cifrada |
| Liberación | 1. Paquete de instalación | 1 ene. 2027 | `.zip` para Windows, nginx, instalación y actualización con doble clic |

*Tabla 3.4.1. Iteraciones del desarrollo.*

```mermaid
gantt
    title Iteraciones del desarrollo de ESCOMPack
    dateFormat YYYY-MM-DD
    axisFormat %b %Y
    section Interfaz inicial
    1. Bienvenida y navegación        :2026-07-19, 2026-07-31
    2. Homogeneización visual         :2026-09-11, 2026-12-31
    section Captura
    1. Tarjeta de red y WebSocket     :2026-07-27, 2026-08-31
    2. Persistencia y filtro          :2026-09-07, 2026-10-16
    3. API de GNS3 y SSE              :2026-11-06, 2026-12-16
    section Manipulación y exportación
    Manipulación 1 y 2                :2026-12-18, 2026-12-20
    Exportación                       :2026-12-21, 2026-12-21
    section Reenvío
    Reenvío a la topología            :2026-12-22, 2026-12-23
    section Topologías
    1. Lenguaje, despliegue y vista   :2026-12-25, 2026-12-26
    2. Diagrama y guía                :2026-12-27, 2026-12-31
    3. Requisitos del router          :2027-01-01, 2027-01-01
    section Conexión y liberación
    Conexión con GNS3                 :2026-12-31, 2026-12-31
    Paquete de instalación            :2027-01-01, 2027-01-01
```

*Figura 3.4.1. Iteraciones en el tiempo.*

---

### Interfaz inicial de la aplicación web

#### Iteración 1: Panel de bienvenida y enrutamiento del usuario (julio de 2026)

**Determinar objetivos**

- Dar un acceso directo a la captura y a la manipulación de paquetes.
- Establecer la navegación entre los módulos y la base del backend.

**Análisis de riesgos**

- Que cada integrante tuviera un entorno distinto y la aplicación solo
  funcionara en una computadora. Se mitigó con contenedores de Docker para
  el frontend y el backend desde el inicio, y con guías de Git, Python y
  React para el equipo.

**Desarrollo y validación (entregables)**

- Backend: proyecto FastAPI con su primer *endpoint*.
- Frontend: proyecto React con Vite, la página de bienvenida y React
  Router para los flujos de captura y manipulación.
- Infraestructura: Dockerfile del frontend y del backend y un archivo de
  Docker Compose para levantar todo con un comando.

**Planificación**

- Con la navegación lista, la siguiente vuelta fue la captura, el riesgo
  técnico principal del proyecto.

#### Iteración 2: Homogeneización visual y experiencia de uso (septiembre a diciembre de 2026)

**Determinar objetivos**

- Que todas las pantallas compartieran estilo y fueran fáciles de entender
  para un alumno que las usa por primera vez.

**Análisis de riesgos**

- **Mantener dos temas duplicaba el costo de cada pantalla nueva.** Además,
  un compañero señaló que cambiar de oscuro a claro cansaba la vista. Se retiró el tema claro el 12 de noviembre de 2026
  (decisión D1 de las correcciones).
- **Con cada vista nueva, los estilos podían divergir.** Se mitigó con
  variables de diseño (*tokens* de CSS) y nombres de clases BEM, ambos
  documentados en una guía de estilos.

**Desarrollo y validación (entregables)**

- Vistas divididas en componentes reutilizables y un panel común para las
  vistas de trabajo.
- Encabezado flotante, estado de la conexión con GNS3 y capturas recientes
  en la portada.
- Recorridos guiados en Captura, Manipulación y Topologías.
- Sonidos en los momentos clave de la captura, que se pueden silenciar.
- Efectos de *hover*, foco y clic unificados en toda la interfaz. La última
  revisión se hizo el 1 de enero de 2027, con los formularios de reenvío y
  de opciones.
- Validado por el autor en el navegador, pantalla por pantalla.

**Planificación**

- La interfaz se siguió ajustando junto con cada módulo nuevo.

---

### Módulo de captura de paquetes

#### Iteración 1: Prototipo de captura y validación de permisos (julio a agosto de 2026)

**Determinar objetivos**

- Capturar paquetes en tiempo real y mostrarlos en la interfaz.

**Análisis de riesgos**

- **Scapy necesita privilegios de administrador para leer la tarjeta de
  red.** Se probó la captura en una máquina virtual con Ubuntu y se dieron
  al contenedor los permisos de red necesarios.
- **Detener la captura sin bloquear el servidor.** Se resolvió con una
  captura en segundo plano que se puede detener desde la interfaz.

**Desarrollo y validación (entregables)**

- Backend: *endpoints* para configurar la captura y un WebSocket para
  transmitir cada paquete.
- Frontend: vista de captura con el número de paquetes, el protocolo, la
  tabla en vivo y los botones de iniciar y detener.
- La aplicación se ajustó para correr en la máquina virtual.

**Planificación**

- Guardar lo capturado y poder buscarlo después.

#### Iteración 2: Persistencia y filtro de capturas (septiembre a octubre de 2026)

**Determinar objetivos**

- Guardar cada captura en un archivo PCAP y registrarla en MongoDB.
- Buscar las capturas guardadas por protocolo y fecha.

**Análisis de riesgos**

- **Insertar cada paquete como documento JSON en tiempo real podía saturar
  la base de datos.** Se cambió el diseño: los bytes van al archivo PCAP y
  MongoDB guarda un solo documento por captura (el índice).
- **La versión reciente de MongoDB no arrancaba en equipos sin
  instrucciones AVX.** Se fijó MongoDB 4.4.
- **El controlador asíncrono Motor quedó obsoleto.** Se migró a PyMongo
  Async (16 de octubre de 2026).

**Desarrollo y validación (entregables)**

- Contenedor de MongoDB, guardado del archivo PCAP y del índice, y filtro
  de capturas con su ventana en Manipulación.
- Pruebas del filtro y del formato de los resultados.

**Planificación**

- El análisis de riesgos de esta vuelta expuso un problema de fondo:
  capturar en la tarjeta de red exigía privilegios y una máquina virtual
  aparte, mientras que las topologías del curso viven en GNS3. Se decidió
  replantear la captura.

#### Iteración 3: Captura desde GNS3 con Server-Sent Events (noviembre a diciembre de 2026)

**Determinar objetivos**

- Capturar el tráfico de **cualquier enlace** de una topología de GNS3,
  sin privilegios de administrador.
- Probar los ocho protocolos del proyecto.

**Análisis de riesgos**

- **Depender de la tarjeta de red y de permisos de administrador.** Se
  eliminó: GNS3 ya copia el tráfico de cada enlace y lo entrega por su
  API como un flujo PCAP. La aplicación solo necesita hablar HTTP con
  GNS3. El entorno pasó de la máquina virtual a WSL con Ubuntu.
- **El flujo llega en fragmentos que no coinciden con los paquetes.** Se
  escribió un lector incremental de PCAP que junta bytes hasta tener cada
  paquete completo.
- **WebSocket era bidireccional, pero solo hacía falta enviar del servidor
  al navegador.** Se cambió a Server-Sent Events, que es más simple y usa
  HTTP normal.

**Desarrollo y validación (entregables)**

- Cliente asíncrono de la API de GNS3, lector incremental, identificación
  de protocolo y sesiones de captura con sus eventos en vivo.
- Elección del proyecto y del enlace de GNS3, recorrido guiado y guía de
  topologías para generar el tráfico de cada protocolo.
- Probado contra GNS3 real con ARP, ICMP, IGMP, DVMRP, PIM, MSDP, TCP y
  UDP.

**Planificación**

- Con capturas reales disponibles, siguió la manipulación.
- El filtro tuvo un ajuste posterior (30 de diciembre de 2026): se pueden
  borrar capturas, y el archivo PCAP se conserva si falla MongoDB.

---

### Módulo de manipulación de paquetes

#### Iteración 1: Disección por capas, edición y guardado (18 de diciembre de 2026)

**Determinar objetivos**

- Ver cada paquete de una captura separado en las cuatro capas del modelo
  TCP/IP.
- Editar sus campos con una vista previa.
- Guardar el resultado sin modificar la captura original.

**Análisis de riesgos**

- **Que la reconstrucción con Scapy cambiara bytes que el usuario no
  tocó.** Se definió la regla de fidelidad: editar un campo con su propio
  valor devuelve los mismos bytes. Se probó con una captura real de GNS3.
- **Las versiones de Scapy disecan distinto.** La 2.8 interpreta IGMP a su
  manera y agrega una opción que la trama no traía. Se fijó Scapy 2.7.0, e
  IGMP, DVMRP, PIM y MSDP se editan directamente sobre sus bytes.
- **Si el usuario cambia una longitud o un checksum, el paquete queda
  incoherente.** El plan original era bloquear esos paquetes. Se cambió
  (decisión D2): solo se rechaza lo que no se puede construir; lo
  incoherente se advierte y se permite, porque observar cómo reacciona la
  red es parte del objetivo didáctico. Los campos automáticos se recalculan
  solos y se pueden fijar a mano.

**Desarrollo y validación (entregables)**

- Motor de edición: disección, validación con errores, advertencias e
  información, y aplicación de los cambios.
- Vista por capas, edición con vista previa, vista hexadecimal y guardado
  como captura derivada.
- Pruebas automáticas por protocolo, con la captura real.

**Planificación**

- Faltaban las opciones de IPv4 y TCP, y evitar que el usuario perdiera
  cambios sin querer.

#### Iteración 2: Opciones y experiencia de uso (19 y 20 de diciembre de 2026)

**Determinar objetivos**

- Editar, quitar y agregar opciones de IPv4 y TCP.
- Avisar de los cambios sin guardar y guiar al usuario nuevo.

**Análisis de riesgos**

- **Scapy normaliza las opciones al recodificarlas y no acepta bytes en
  las de TCP.** Se leen y escriben siempre como bytes, y la longitud del
  encabezado se calcula a mano.
- **Un paquete con muchos encabezados era difícil de recorrer.** Las capas
  con dos o más encabezados se muestran en tarjetas plegables.

**Desarrollo y validación (entregables)**

- Opciones de IPv4 y TCP, aviso al salir, tarjetas plegables, recorrido
  guiado y guía de estudio de los protocolos.
- Ajuste posterior (1 de enero de 2027): la lista de opciones ya no ofrece
  una que el paquete ya trae, y se deshabilita cuando no queda ninguna.

**Planificación**

- Exportar y reenviar lo que se modifica.
- Quedó aplazado, por falta de capturas reales, el análisis a fondo de los
  mensajes de PIM y DVMRP.

---

### Módulo de exportación de paquetes

#### Iteración 1: Descarga del PCAP y compatibilidad con Wireshark (21 de diciembre de 2026)

**Determinar objetivos**

- Descargar cualquier captura, original o modificada, como un archivo PCAP
  que Wireshark abra sin errores.

**Análisis de riesgos**

- **Reconstruir el archivo podía corromperlo.** Se descarta reconstruir:
  como la captura derivada ya es un PCAP escrito sin tocar los bytes de los
  paquetes, la exportación entrega el archivo **byte por byte**.
- **Exportar paquetes sueltos duplicaba lo que ya hace el guardado.** Se
  exporta la captura completa (decisión D3). Para exportar solo algunos
  paquetes, se guarda una captura derivada con ellos.

**Desarrollo y validación (entregables)**

- Botón «Descargar PCAP» en Manipulación, con aviso si hay cambios sin
  guardar.
- Comprobado que el archivo descargado es idéntico al del servidor.
- El autor abrió en Wireshark una captura derivada de ARP.

**Planificación**

- Con la exportación lista, faltaba devolver los paquetes a la red.

---

### Módulo de reenvío de paquetes

#### Iteración 1: Reenvío a la topología de GNS3 (22 y 23 de diciembre de 2026)

**Determinar objetivos**

- Reenviar una captura completa o una selección de sus paquetes a un nodo
  de la topología, con sus tiempos originales o con un intervalo fijo.

**Análisis de riesgos**

- **Un paquete mal formado enviado por la tarjeta física podía afectar la
  red local.** Se descartó la tarjeta física: los paquetes solo entran a
  la topología de GNS3, por un nodo Cloud temporal que se crea y se borra
  en cada reenvío.
- **Riesgo encontrado al probar: GNS3 solo acepta los datagramas del túnel
  desde un origen exacto, y Docker Desktop cambia el puerto de origen.** Se
  agregó un programa pequeño, el inyector, que corre en WSL fuera de Docker
  y envía los datagramas. El backend le pasa las tramas por TCP, con su
  longitud al inicio de cada una (*length-prefixed framing*).
- **Dejar nodos basura en el proyecto del usuario.** Al terminar o fallar,
  el Cloud se borra antes de informar el resultado.

**Desarrollo y validación (entregables)**

- Servicio de reenvío que valida todo antes de aceptar y trabaja en
  segundo plano, inyector y ventana de reenvío con su progreso.
- Probado contra GNS3 real: los paquetes llegaron al nodo elegido.

**Planificación**

- Con captura, manipulación, exportación y reenvío terminados, se abordó
  el módulo nuevo de construcción de topologías.

---

### Módulo de construcción de topologías (nuevo)

Este módulo no estaba en el plan original. Se agregó al retirarse el tema
claro, como nuevo objetivo específico 14. Automatiza lo que en las pruebas
se hacía a mano: armar y configurar en GNS3 las topologías de los ocho
protocolos.

#### Iteración 1: Lenguaje, despliegue y vista (25 y 26 de diciembre de 2026)

**Determinar objetivos**

- Describir una topología con un lenguaje sencillo, validarla mientras se
  escribe y crearla en GNS3 cableada y configurada.

**Análisis de riesgos**

- **Se evaluó que una IA creara la topología directamente.** No había
  forma de garantizar que usara solo los equipos instalados. Se decidió
  construir primero el lenguaje y su validación; la IA llegará después y
  escribirá ese mismo lenguaje.
- **Un despliegue a medias dejaría un proyecto roto.** Siempre se crea un
  proyecto nuevo. Si algo falla, se borra completo antes de informar.
- **Un editor visual repetiría lo que ya hace GNS3.** Por eso el núcleo es
  el texto, y el diagrama se genera a partir de él.

**Desarrollo y validación (entregables)**

- Lenguaje con sugerencias de corrección.
- Validación de segmentos, redes, alcance y reglas de multicast.
- Configuración de IOS y de VPCS, y disposición automática del diagrama.
- Despliegue en segundo plano y vista con plantillas.
- Probado contra GNS3 real, revisando vecinos OSPF, PIM y MSDP en los
  routers.

**Planificación**

- Mejorar el diagrama y la guía para el usuario nuevo.

#### Iteración 2: Diagrama editable y recorrido guiado (27 al 31 de diciembre de 2026)

**Determinar objetivos**

- Acomodar los equipos a mano, ver en GNS3 los puertos y las direcciones, y
  guiar al usuario.

**Análisis de riesgos**

- **Agregar RIPv2 complicaba el lenguaje, los temporizadores, el alcance,
  la mezcla con OSPF y las capturas de UDP.** El autor lo evaluó y lo
  descartó.
- **La consola de los routers pedía entrar a modo privilegiado para cada
  comando de verificación.** La configuración generada ya entra en él.

**Desarrollo y validación (entregables)**

- Ventana ampliada del diagrama con arrastre, zoom y guardado de
  posiciones.
- Etiquetas de puertos y una nota con las direcciones IP en el proyecto de
  GNS3.
- Recorrido guiado y «Crear con ESCOMPack» desde la topología de cada
  protocolo.
- Sugerencia de una IP libre para una PC sin dirección.
- Aprobado por el autor en el navegador el 30 de diciembre de 2026.

**Planificación**

- Revisar qué necesita un equipo recién instalado para usar el módulo.

#### Iteración 3: Requisitos del router (1 de enero de 2027)

**Determinar objetivos**

- Que un usuario sin el router c7200 instalado en GNS3 sepa qué le falta y
  pueda conseguirlo.

**Análisis de riesgos**

- **GNS3 no trae el router c7200, y sin él fallaría la creación de casi
  todas las plantillas.** La vista avisa en Problemas y bloquea «Crear en
  GNS3» hasta que GNS3 tenga la plantilla.
- **La imagen de Cisco tiene licencia y no debe publicarse en el
  repositorio.** Queda fuera de git, pero se incluye en el paquete de
  instalación.

**Desarrollo y validación (entregables)**

- Botón para descargar la imagen y revisión periódica de las plantillas
  que faltan.
- Probado por el autor quitando y volviendo a agregar la plantilla en
  GNS3.

**Planificación**

- Fase 4: una IA que escriba el lenguaje a partir de una descripción. Se
  dejó especificada; falta elegir el proveedor.

---

### Conexión con GNS3 (nuevo)

#### Iteración 1: Conexión configurable y segura (31 de diciembre de 2026)

**Determinar objetivos**

- Configurar la dirección, el usuario y la contraseña de GNS3 desde la
  aplicación, sin editar archivos.

**Análisis de riesgos**

- **La contraseña vivía en texto plano en un archivo de configuración.**
  Se guarda en MongoDB cifrada con AES-256-GCM. La clave se genera sola en
  un volumen aparte, y la API nunca devuelve la contraseña.
- **Se podían guardar datos equivocados.** Antes de guardar se prueba la
  conexión: si GNS3 los rechaza, no se guardan.
- **Los puertos de la aplicación estaban abiertos a toda la red local.**
  Ahora se publican solo en la propia computadora (`127.0.0.1`).

**Desarrollo y validación (entregables)**

- Formulario «Configurar» en Inicio, servicio de conexión con la prueba
  previa y cifrado.
- El autor guardó sus datos desde el formulario y retiró el archivo de
  configuración.

**Planificación**

- Con esto, la aplicación ya no necesitaba archivos de configuración, lo
  que hizo posible un paquete de instalación.

---

### Liberación: paquete de instalación (nuevo)

#### Iteración 1: Instalación y actualización en Windows (1 de enero de 2027)

**Determinar objetivos**

- Que un alumno instale y use ESCOMPack en Windows con doble clic, sin
  conocer Docker ni la línea de comandos.
- Poder actualizar a una versión nueva sin perder datos.

**Análisis de riesgos**

- **Publicar imágenes en un registro agregaba cuentas y costos.** El
  `.zip` lleva el código y las imágenes se construyen en el equipo.
- **Riesgos encontrados al probar:**
  - el puerto previsto ya lo usaba un servicio de Windows y Docker no
    avisaba. Se cambió de puerto y se revisa antes de iniciar;
  - PowerShell 5.1 detenía el script ante cualquier mensaje de error.
    Ahora se revisa el código de salida de cada programa;
  - las imágenes tenían un nombre fijo, y una instalación de prueba
    reemplazó las del autor. Ahora toman el nombre del proyecto.
- **Exponer la API.** Solo se publica nginx, que sirve la interfaz y pasa
  las peticiones a la API. El backend corre con un usuario sin
  privilegios.

**Desarrollo y validación (entregables)**

- Generador del `.zip` y configuración de contenedores para producción.
- Archivos `.bat` para instalar, iniciar, detener, el inyector, estado,
  exportar, actualizar y desinstalar, con su guía de uso.
- Probado en Windows PowerShell 5.1 (Tabla 5.8).
- El autor instaló el paquete y usó los cinco módulos contra GNS3 real, y
  después lo actualizó con `Actualizar.bat`.

**Planificación (cierre del proyecto)**

- Documentación técnica y reporte al día (capítulos IV y V, anexo A y
  estas correcciones).
- Quedan como trabajo futuro:
  - la fase 4 de topologías;
  - el análisis a fondo de PIM y DVMRP;
  - dos medidas más de seguridad en nginx: límite de peticiones y
    `Content-Security-Policy`.
