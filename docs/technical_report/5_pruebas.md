# V. Pruebas y resultados

Este capítulo describe cómo se verificó ESCOMPack y qué resultados se
obtuvieron. Las pruebas siguen la norma ISO/IEC/IEEE 29119 en su
organización por niveles: de las piezas aisladas al sistema completo
funcionando contra GNS3 real.

## 5.1 Estrategia

```mermaid
flowchart BT
    U["<b>Unitarias</b><br/>reglas de cada protocolo, lector PCAP,<br/>lenguaje de topologías"]
    I["<b>Integración</b><br/>servicios completos con GNS3,<br/>MongoDB e inyector simulados"]
    A["<b>API</b><br/>peticiones HTTP y flujos SSE<br/>de punta a punta en el servidor"]
    V["<b>Interfaz</b><br/>vistas montadas en un navegador simulado<br/>contra el servidor real"]
    G["<b>Sistema</b><br/>contra GNS3 real:<br/>capturas, reenvíos y topologías"]
    P["<b>Aceptación</b><br/>el autor en el navegador"]
    U --> I --> A --> V --> G --> P
```

*Figura 5.1. Niveles de prueba, de lo más aislado (abajo) a lo más
completo (arriba).*

| Nivel | Qué se comprueba | Cómo | Cuándo |
|---|---|---|---|
| Unitarias, integración y API | Lógica, servicios y API | 642 pruebas automáticas con pytest | Con cada cambio |
| Interfaz | Cada vista y su comportamiento | Scripts que montan la vista en jsdom contra el servidor real | Al terminar cada vista |
| Sistema | Que todo funcione con GNS3 | Capturas, reenvíos y despliegues reales | Al terminar cada módulo |
| Aceptación | Que cumpla lo esperado | El autor usa cada función en el navegador antes de confirmarla | Antes de cada commit |

*Tabla 5.1. Niveles de prueba.*

Antes de dar por terminado cualquier cambio se ejecutan cuatro revisiones
automáticas. Este es su resultado al cierre de este reporte:

| Revisión | Herramienta | Resultado |
|---|---|---|
| Pruebas del servidor | pytest | 642 aprobadas, 0 fallidas, en 5.5 s |
| Errores de programación en Python (nombres sin definir, importaciones sin uso) | pyflakes | Sin observaciones |
| Reglas de React y JavaScript | ESLint | Sin observaciones |
| Compilación de la interfaz | Vite | 310 módulos compilados en 10.1 s |

*Tabla 5.2. Revisiones automáticas al 1 de enero de 2027.*

## 5.2 Pruebas automáticas del servidor

### Cobertura por módulo

| Módulo | Pruebas | Qué cubren |
|---|---|---|
| Captura | 81 | Lector del flujo PCAP, identificación de cada protocolo, sesión de captura, una captura por enlace, condiciones para capturar, API y flujo SSE |
| Almacenamiento | 6 | Listado y filtros, derivadas cuya original se borró (el guardado y el borrado se cuentan en sus módulos) |
| Manipulación | 268 | Cada tipo de campo, cada regla de advertencia, campos automáticos, opciones de IPv4 y TCP, IGMP, DVMRP, PIM y MSDP, fidelidad, guardado, descarga y borrado |
| Reenvío | 64 | Selección, plan de tiempos, destinos, protocolo del inyector con sockets reales, cancelación y limpieza del Cloud |
| Construcción de topologías | 172 | Cada instrucción del lenguaje, cada regla de validación, configuraciones generadas, posiciones, despliegue y limpieza ante fallas |
| Conexión con GNS3 | 33 | Cifrado AES-256-GCM (ida y vuelta, nonce distinto en cada cifrado, datos alterados, otra clave), permisos de la clave, prueba de conexión (401, otro servicio, otra versión, sin respuesta), guardado, arranque con la clave perdida o sin MongoDB, y que la API nunca devuelva la contraseña |
| Paquete de instalación | 18 | Qué archivos entran en el `.zip` y cuáles no (`.env`, pruebas, cachés, capturas), BOM del script de PowerShell y fin de línea de Windows en los `.bat` |
| **Total** | **642** | |

*Tabla 5.3. Pruebas automáticas por módulo.*

La manipulación concentra casi la mitad de las pruebas. Es el módulo con
más reglas (una por cada advertencia de cada protocolo) y en el que un
error pasaría inadvertido: un byte alterado en un paquete no produce
ningún mensaje.

### Técnicas empleadas

**Dobles de prueba en lugar de servicios reales.** Cada servicio declara lo
mínimo que necesita de GNS3, de MongoDB o del inyector. En las pruebas, esa
necesidad la cubre un objeto falso en memoria que registra cada llamada y
puede fallar a propósito en cualquier paso. Por eso las 642 pruebas corren
en segundos sin GNS3, sin MongoDB y sin red. Así se comprueban casos
difíciles de provocar en la realidad, por ejemplo: «GNS3 falla al crear el
tercer enlace de una topología; ¿se borra el proyecto incompleto?».

**Capturas reales como datos de prueba.** Las reglas de los protocolos se
prueban con paquetes capturados en GNS3, no solo con paquetes inventados:
un SYN real con seis opciones, mensajes DVMRP de `mrinfo`, *Hello* de PIM
y *Keepalive* de MSDP reales.

**Fidelidad bit a bit.** En cada paquete de una captura real de GNS3 se
reescribe cada campo con su propio valor, y la prueba exige que los bytes
resultantes sean **idénticos** a los originales. Es la prueba que protege
contra la reconstrucción de Scapy: por ejemplo, si la carga de un paquete
UDP al puerto 53 se dejara interpretar, Scapy la trataría como DNS y la
volvería a codificar a su manera. Por eso las cargas se dejan siempre sin
interpretar.

**Fragmentación del flujo.** El lector PCAP se prueba entregándole un flujo
completo de una vez y el mismo flujo **byte por byte**; los paquetes
resultantes deben ser iguales. Así se verifica que un paquete partido
entre fragmentos se reconstruye bien (sección 4.4.5).

**Dos versiones de Scapy.** Las pruebas del editor de paquetes se corren
con la versión fijada (2.7.0) y con la 2.8. La 2.8 se comporta distinto:
disecciona IGMP con su propia capa y, al reconstruirlo, agrega una opción
*Router Alert* que la trama no traía. Correr las pruebas con ambas asegura
que el editor no dependa de esas diferencias (sección 4.5.8).

**Concurrencia y cancelación.** Se prueban las carreras entre tareas: una
orden de detener que llega sin tráfico, una cancelación que llega mientras
se borra el Cloud o el proyecto, y un segundo reenvío pedido mientras otro
limpia.

## 5.3 Pruebas de la interfaz

La interfaz no tiene pruebas automáticas dentro del repositorio. Cada
vista se verificó con scripts que la montan en **jsdom**, una
implementación de un navegador en Node.js. Los scripts interactúan con la
vista como lo haría un usuario (escribir, hacer clic, arrastrar, pulsar
Esc) contra el servidor real con datos reales.

| Script | Comprobaciones | Qué verifica |
|---|---|---|
| Recorrido guiado de manipulación | 49 | Los nueve pasos, del filtro a la vista por capas, con y sin capturas |
| Recorrido guiado de captura y casos sin capturas | 13 | Pasos, cierre con Esc, estado vacío |
| Descarga de una captura | 17 | Archivo descargado idéntico al del servidor; aviso con cambios sin guardar |
| Reenvío | 27 | Formulario, selección, avance y cancelación, contra GNS3 y el inyector |
| Vista de topologías | 37 | Análisis al escribir, ir a la línea de un problema, plantillas y un despliegue real hasta «Ir a Captura» |
| Diagrama ampliado | 39 | Arrastrar equipos, zoom, mostrar IP, guardar posiciones y acomodo automático |
| Recorrido guiado de topologías | 14 | Los ocho pasos, con texto vacío, con errores y sin errores |
| Conexión con GNS3 | 25 | La ventana carga la conexión sin la contraseña; usuario falso, otro servicio y URL mal escrita se rechazan sin guardar nada; aviso si GNS3 no responde; cierre con Esc; indicador de credenciales rechazadas |

*Tabla 5.4. Verificación de la interfaz en jsdom.*

## 5.4 Pruebas contra GNS3 real

### Captura de los ocho protocolos

Cada protocolo se capturó con las topologías de la guía de capturas. La
Tabla 5.5 resume las
capturas originales guardadas en el equipo de desarrollo: cada paquete se
volvió a analizar con la aplicación para comprobar que se identifica como
el protocolo con el que se capturó.

| Protocolo | Capturas | Paquetes | Identificados correctamente | Ejemplo |
|---|---|---|---|---|
| ARP | 5 | 53 | 53 (100 %) | `ARP who has 192.168.1.50 says 192.168.1.1` |
| ICMP | 16 | 540 | 540 (100 %) | `echo-request` de 192.168.1.1 a 192.168.1.2 |
| IGMP | 2 | 20 | 20 (100 %) | Consulta general a 224.0.0.1 |
| DVMRP | 1 | 10 | 10 (100 %) | *Ask Neighbors 2* y *Neighbors 2* de `mrinfo` |
| PIM | 2 | 20 | 20 (100 %) | *Hello* a 224.0.0.13 |
| MSDP | 4 | 50 | 50 (100 %) | *Keepalive* al puerto TCP 639 |
| TCP | 4 | 40 | 40 (100 %) | SYN hacia el puerto 80 |
| UDP | 3 | 30 | 30 (100 %) | Datagramas hacia el puerto 5000 |
| **Total** | **37** | **763** | **763 (100 %)** | |

*Tabla 5.5. Capturas reales por protocolo.*

En particular, ninguna captura de TCP clasificó un paquete MSDP como TCP,
ni una de IGMP clasificó un DVMRP como IGMP. Por eso la columna
«Protocolo» de la tabla siempre muestra el protocolo más específico.

### Manipulación

- **Fidelidad sobre una captura real:** reescribir cada campo con su propio
  valor devuelve los mismos bytes (sección 5.2).
- **Formato de DVMRP:** los campos interpretados coinciden con la salida de
  `mrinfo` en el router: capacidades P, M y A, versión 12.4, banderas PIM y
  QUERIER (sección 4.5.8).
- **Checksums:** los valores recalculados por la aplicación coinciden con
  el cálculo manual de la RFC 1624 (sección 4.5.4).

### Reenvío

| Prueba | Resultado |
|---|---|
| Tramas recibidas en GNS3 comparadas con las de la captura | Idénticas, byte por byte |
| Ritmo con intervalo fijo y con tiempos originales | Diferencia de alrededor de 1 ms con el plan |
| Reenvío de 5 paquetes ICMP a un switch (31 de diciembre de 2026) | 202 → preparación de unos 4 s → envío en los 2.004 s previstos → `finished`; el Cloud temporal quedó borrado |
| Cancelar a la mitad | Se detuvo el envío y se borró el Cloud |
| Inyector apagado | 503 con el comando para arrancarlo |

*Tabla 5.6. Pruebas del reenvío contra GNS3 real.*

### Construcción de topologías

Se desplegó el ejemplo de la sección 4.7 (dos routers, un switch y dos
PC, con OSPF, multicast y MSDP) y después se revisaron los routers desde
su consola:

| Comprobación | Cómo se comprueba (en R2 o PC1) | Resultado |
|---|---|---|
| Proyecto creado y nodos arrancados | — | 3.9 s |
| Adyacencia OSPF | `show ip ospf neighbor` | R1 en estado FULL |
| Ruta aprendida | `show ip route` | 192.168.1.0/24 por OSPF |
| Vecino PIM | `show ip pim neighbor` | 10.0.12.1 |
| Sesión MSDP | `show ip msdp summary` | Estado *Up* |
| Grupo multicast | `show ip igmp groups` | 239.1.1.1 |
| Conectividad de extremo a extremo | `ping 192.168.2.1` desde PC1 | Respuesta con TTL 62 (dos saltos) |
| Cancelar a la mitad | — | El proyecto incompleto se borró |

*Tabla 5.7. Verificación de una topología creada por ESCOMPack.*

Además, cada una de las topologías de los ocho protocolos se creó con
«Crear con ESCOMPack» y se usó para capturar su protocolo.

## 5.5 Pruebas del paquete de instalación

El paquete (sección 4.1.6) se armó, se descomprimió en una carpeta de
Windows y se ejecutó su script con Windows PowerShell 5.1, la versión que
trae Windows 11, como lo hacen los `.bat`. Se usó otro nombre de proyecto
de Docker para no mezclarlo con la instalación de desarrollo, y al final se
desinstaló.

| Prueba | Resultado |
|---|---|
| Instalación desde cero | Imágenes construidas; la aplicación respondió en `http://localhost:8090` |
| Rutas de la interfaz servidas por nginx (`/`, `/capture`, `/manipulation?capture=…`) | 200 con la aplicación; React Router resuelve la vista |
| Puertos publicados | Solo `127.0.0.1:8090`; la API y MongoDB, sin puerto fuera de Docker |
| Cabeceras de seguridad | `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy` en cada respuesta |
| Server-Sent Events a través de nginx (servidor de prueba que emite un evento por segundo) | Cada evento llegó al segundo, sin retención en búfer |
| Guardar una conexión (datos de prueba, GNS3 inalcanzable) | La clave de cifrado la creó el usuario sin privilegios, con permisos 0600 |
| Detener e iniciar de nuevo | La conexión guardada se conservó |
| `Inyector.bat` | Arrancó el inyector en WSL y el servidor del paquete lo alcanzó |
| Puerto ocupado por otro programa | Mensaje con el nombre del programa y cómo cambiar el puerto; no se inició nada |
| `Exportar.bat` | Copió los PCAP a una carpeta con fecha y hora |
| Actualizar de la 1.0.0 a la 1.0.1 (carpeta reemplazada, `Actualizar.bat`) | Mostró la versión nueva, reconstruyó, la aplicación respondió con la conexión guardada y no quedaron imágenes viejas |
| `Desinstalar.bat` con BORRAR | Se quitaron contenedores, imágenes y volúmenes del paquete; los de desarrollo quedaron intactos |

*Tabla 5.8. Pruebas del paquete de instalación en Windows.*

Después, el autor instaló el paquete en su equipo con `Instalar.bat` y
usó con él, contra GNS3 real, los cinco módulos: capturar, manipular,
construir una topología, reenviar y exportar. Todos funcionaron sin
problemas. Quedaron sin probar los casos de Docker Desktop cerrado y de WSL
sin el modo *mirrored*, que solo muestran un mensaje.

## 5.6 Pruebas de aceptación

Cada función se probó en el navegador por el autor antes de confirmarse en
el repositorio. En la construcción de topologías, por ejemplo, se probaron:

- las cinco plantillas y la topología de cada protocolo desde la página de
  inicio;
- el diagrama ampliado (arrastrar, zoom, IP, guardar);
- el recorrido guiado en sus tres casos: texto vacío, con errores y sin
  errores;
- «Cerrar proyecto» en la vista de captura, con una topología recién
  creada;
- el borrado de capturas con derivadas;
- la conexión con GNS3 desde el formulario: el autor guardó sus datos, comprobó la conexión y borró el archivo `.env`.
- el paquete de instalación local: capturar, manipular, construir,
  reenviar y exportar con la aplicación instalada desde el `.zip`.

## 5.7 Defectos encontrados y corregidos

Las pruebas contra GNS3 real y en el navegador encontraron defectos que
las pruebas automáticas no podían detectar, porque dependían del entorno.
Cada uno quedó corregido o documentado.

| Defecto | Dónde se detectó | Corrección |
|---|---|---|
| Scapy 2.8 agregaba una opción *Router Alert* al reconstruir IGMP | Pruebas con dos versiones de Scapy | IGMP, DVMRP y PIM se editan sobre sus bytes; Scapy se fijó en 2.7.0 |
| El relleno de Ethernet se trataba como datos del paquete | Fidelidad sobre captura real | Se separa con la longitud total de IPv4 y solo se repone si el tamaño no cambia |
| Scapy reescribía como texto las direcciones de ARP si cambiaban sus tipos o longitudes | Desarrollo del editor | Tipos y longitudes de ARP quedaron como solo lectura |
| En el diseño anterior, detener una captura de PIM tardaba hasta 30 s | GNS3 real | La captura espera a la vez el siguiente fragmento y la orden de detener |
| GNS3 abría Wireshark cada vez que ESCOMPack capturaba | GNS3 real | Es una preferencia de GNS3; se documentó cómo desactivarla |
| Las consolas de los routers pedían `enable` para cada comando de verificación | GNS3 real | La configuración generada entra directo en modo privilegiado |
| Docker cambiaba el puerto de origen de los datagramas del reenvío | GNS3 real | Inyector fuera de Docker (sección 4.6.1) |
| La vista de captura dejaba de mostrarse al elegir cierto proyecto | Navegador | Acceso seguro a datos que aún no habían llegado |
| Los puertos de la aplicación y de MongoDB se publicaban en todas las interfaces de red | Revisión de seguridad al diseñar el formulario de conexión | Se publican solo en `127.0.0.1` |
| Sin datos guardados ni `.env`, la URL por omisión (`localhost`) no llegaba a GNS3 desde Docker | Revisión con el autor | Por omisión, `http://host.docker.internal:3080` |
| El puerto 8080, pensado para el paquete, ya lo usaba un servicio de Windows, y Docker Desktop no avisó: la página nunca abría | Prueba del paquete en Windows | Puerto 8090 y revisión del puerto antes de iniciar |
| Las imágenes del paquete tenían nombre fijo: una instalación de prueba con otro nombre de proyecto reemplazó las de la instalación del autor | Prueba de la actualización en Windows | Las imágenes toman el nombre del proyecto de Docker Compose |
| Windows PowerShell 5.1 detenía el script cuando Docker escribía un error, antes de mostrar el mensaje para el usuario | Revisión del script del paquete | El script revisa el código de salida de cada programa y explica el problema |

*Tabla 5.9. Defectos encontrados por las pruebas.*

## 5.8 Conclusión de las pruebas

- Las **642 pruebas automáticas** pasan y cubren cada regla de cada
  protocolo, cada instrucción del lenguaje de topologías y los casos de
  falla de cada trabajo en segundo plano.
- Los **ocho protocolos** se capturaron en GNS3 real y el 100 % de los 763
  paquetes se identificó correctamente.
- La manipulación conserva **byte por byte** lo que el usuario no tocó, y
  sus checksums coinciden con el cálculo manual.
- El reenvío entrega en GNS3 tramas **idénticas** a las de la captura, con
  una diferencia de ritmo de alrededor de 1 ms.
- Una topología creada por ESCOMPack **funciona sin configuración
  adicional**: OSPF, PIM, MSDP y la conectividad de extremo a extremo se
  verificaron en los equipos.
- El **paquete de instalación** se instaló, se usó y se desinstaló en
  Windows con sus propios scripts, y solo expone la interfaz en
  `127.0.0.1`.
