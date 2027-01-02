# Módulo de construcción de topologías

Especificación del módulo que crea topologías de GNS3 a partir de un
**lenguaje descriptivo**: el alumno escribe la red como texto, la aplicación
la valida, la dibuja y la crea en GNS3 cableada y configurada.

**Estado:** diseño aprobado el 24 de diciembre de 2026. Están terminadas
la fase 1 (lenguaje, validación, configuraciones, disposición y
`POST /parse`), la fase 2 (despliegue en GNS3, probado contra GNS3 real) y
la fase 3 (la vista `/topology`). Falta la IA. Ver [Avance](#avance).

## 1. Decisiones de diseño

El profesor propuso tres formas: un editor visual, un lenguaje descriptivo
o delegar la creación a una IA, siempre limitadas a los equipos instalados
en GNS3.

| # | Decisión |
|---|---|
| 1 | Núcleo: **lenguaje descriptivo** con vista previa del diagrama. Un editor visual repetiría lo que ya hace GNS3. |
| 2 | La **IA** llega después y **escribe el mismo lenguaje**: el alumno revisa el texto y lo despliega. Nunca crea nada por su cuenta, y la validación garantiza que solo use los equipos instalados. |
| 3 | La topología se crea **cableada y configurada**: IP, OSPF, rutas estáticas y multicast (PIM, IGMP, MSDP). |
| 4 | Cada despliegue crea un **proyecto nuevo** en GNS3. |
| 5 | Hasta **6 routers** por topología (`ESCOMPACK_TOPOLOGY_MAX_ROUTERS`): cada c7200 ocupa 512 MB en la GNS3 VM. Hasta 40 equipos en total. |
| 6 | El analizador vive solo en el backend; el frontend lo consulta mientras el alumno escribe, como la vista previa de Manipulación. |

## 2. Equipos (`catalog.py`)

| Palabra | Plantilla de GNS3 | Puertos |
|---|---|---|
| `router` | `c7200` (IOS 12.4, en la VM) | `f0/0`, `f1/0`, `f1/1`, `f2/0`, `f2/1` (C7200-IO-FE en la ranura 0, PA-2FE-TX en las ranuras 1 y 2) |
| `switch` | Ethernet switch | `e0` … `e7` |
| `hub` | Ethernet hub | `e0` … `e7` |
| `pc` | VPCS | `e0` |

Un puerto se puede escribir corto o largo: `f0/0`, `fa0/0` o
`FastEthernet0/0`; `e3`, `eth3` o `Ethernet3`. Cada puerto guarda el
adaptador y el número con que GNS3 lo identifica en un enlace.

## 3. El lenguaje (`parser.py`)

Una instrucción por línea, en cualquier orden; `#` empieza un comentario.
Las palabras clave no distinguen mayúsculas ni acentos. Los nombres de los
equipos empiezan con letra, usan letras, números, `-` o `_` (hasta 20) y no
pueden ser palabras del lenguaje. Se comparan sin distinguir mayúsculas.

| Instrucción | Ejemplo | Qué hace |
|---|---|---|
| `topologia "Nombre"` | `topologia "Multicast"` | Nombre del proyecto (opcional, una vez) |
| `router\|switch\|hub\|pc NOMBRE…` | `pc PC1 PC2` | Declara equipos |
| `EQUIPO [PUERTO] -- EQUIPO [PUERTO]` | `R1 f0/0 -- SW1` | Un cable; sin puerto se usa el primero libre |
| `ip EQUIPO [PUERTO] DIR/PREFIJO [gw PUERTA]` | `ip PC1 192.168.1.1/24 gw 192.168.1.254` | IP de una interfaz; el puerto es obligatorio en un router, y `gw` solo vale en una PC |
| `ruta ROUTER RED/PREFIJO via SALTO` | `ruta R1 0.0.0.0/0 via 10.0.12.2` | Ruta estática |
| `ROUTER ospf` | `R1 ospf` | OSPF (proceso 1, área 0) en todas sus interfaces con IP |
| `ROUTER multicast` | `R1 multicast` | `ip multicast-routing` y PIM *sparse-dense* en sus interfaces con IP |
| `ROUTER igmp-join GRUPO [PUERTO]` | `R2 igmp-join 239.1.1.1` | Une el router a un grupo (por omisión, desde su primera interfaz con IP) |
| `ROUTER msdp ROUTER` | `R1 msdp R2` | Pares MSDP; configura **los dos** routers |

Ejemplo completo:

```
topologia "Multicast con dos LAN"

router R1
router R2
switch SW1
pc PC1
pc PC2

R1 f0/0 -- R2 f0/0
R1 f1/0 -- SW1 e0
PC1 e0  -- SW1 e1
R2 f1/0 -- PC2 e0

ip R1 f0/0 10.0.12.1/24
ip R2 f0/0 10.0.12.2/24
ip R1 f1/0 192.168.1.254/24
ip R2 f1/0 192.168.2.254/24
ip PC1 192.168.1.1/24 gw 192.168.1.254
ip PC2 192.168.2.1/24 gw 192.168.2.254

R1 ospf
R2 ospf
R1 multicast
R2 multicast
R2 igmp-join 239.1.1.1
R1 msdp R2
```

Una línea mal formada se reporta y se salta; las demás se siguen leyendo,
para mostrar todos los problemas a la vez. Si una palabra parece una errata
se sugiere la correcta («¿Quisiste decir «router»?», con `difflib`).

## 4. Validación (`validator.py`)

Mismos tres niveles que Manipulación: **error** (no se puede crear),
**advertencia** (se crea, pero algo no funcionará como se espera) e
**información**. Cada problema lleva su línea.

Pasos, en orden:

1. **Equipos:** nombres únicos y límites de routers y de equipos.
2. **Enlaces:** equipos declarados, nada de un equipo consigo mismo, puertos
   que existen y que no están ocupados. Primero se reservan los puertos
   escritos y después se asignan los omitidos, para que un enlace sin
   puerto no le quite el suyo a otro que sí lo escribió más abajo.
3. **Segmentos** (dominios de difusión), con **union-find (conjuntos
   disjuntos)**: un switch o hub une todo lo que tiene conectado; un router
   o una PC termina el segmento en cada interfaz. Si un enlace entre
   switches o hubs une dos partes que ya estaban unidas, **cierra un ciclo**
   y es error, porque los switches de GNS3 no corren STP.
4. **Direcciones:**
   - prefijo de /1 a /30;
   - ni la dirección de red ni la de difusión;
   - nada multicast ni reservado (0/8, 127/8, 240/4);
   - sin IP repetidas;
   - en cada segmento, una sola red;
   - las interfaces de un router no se enciman (IOS las rechaza);
   - la misma red en dos segmentos es advertencia;
   - la puerta de enlace de una PC: dentro de su red y distinta de su IP.
     Si ningún router del segmento la tiene, es advertencia.
   - una PC sin IP es advertencia, con una instrucción sugerida
     (`_Suggestions`): la red del segmento si alguna interfaz ya tiene IP
     y la primera dirección libre; si ninguna tiene, la primera
     `192.168.n.0/24` que no se encime con las de la topología (y la `.1`
     para el router del segmento, si tampoco tiene). Puerta de enlace: la
     IP del router del segmento. Lo sugerido se reserva (sin repetidos).
     Al quitar la única IP de un segmento, la sugerencia cambia de red: es
     lo esperado, ya no queda referencia.
5. **Funciones:**
   - solo en routers;
   - la red de una ruta sin bits de equipo, y el siguiente salto en una red
     conectada;
   - grupos IGMP entre 224.0.0.0 y 239.255.255.255, sin 224.0.0.x;
   - MSDP exige `multicast` en ambos routers y una red compartida.
6. **Alcance:** si hay más de una red, cada router debe conocerlas todas,
   ya sea porque está conectado a ellas, por una ruta estática o por OSPF.
   Con OSPF, un router llega a las redes de los routers OSPF que alcanza
   por vecinos que comparten un segmento (búsqueda en anchura). Si falta
   alguna red, es advertencia; una PC sin `gw` es información.

## 5. Configuraciones (`configs.py`)

Solo se generan si no hay errores.

- **Router:** *startup-config* de IOS con `hostname`, `no ip domain-lookup`,
  las interfaces conectadas o con IP (`no shutdown`), OSPF (`network … area 0`
  con *wildcard*), `ip route`, `ip msdp peer … connect-source …` y
  `privilege level 15` y `logging synchronous` en la consola (entra directo
  en `R1#`, el modo privilegiado). Con `multicast`, cada interfaz con IP
  lleva los comandos de la guía de captura: `ip pim sparse-dense-mode`,
  `ip pim query-interval 1`, `ip igmp query-interval 10` e
  `ip igmp query-max-response-time 5`.
- **VPCS:** `set pcname PC1` e `ip 192.168.1.1/24 192.168.1.254`.
- Switches y hubs no llevan configuración.

## 6. Disposición (`layout.py`)

Algoritmo **dirigido por fuerzas de Fruchterman-Reingold**:
- los equipos se repelen (k²/d) y los enlaces los atraen (d²/k);
- una temperatura que baja limita cuánto se mueve cada equipo;
- una gravedad débil mantiene juntas las partes sueltas.

Es **determinista**: los equipos parten de un círculo en el orden en que se
declararon y no hay números aleatorios. La distancia ideal entre dos equipos
enlazados es de 170 px. Las coordenadas (píxeles de GNS3, con el origen en
el centro) sirven igual para la vista previa y para GNS3. Con 40 equipos,
el análisis completo tarda alrededor de 0.3 s.

**Equipos fijos** (`place(topology, fixed)`): los que el alumno acomodó en
el diagrama ampliado llegan como `positions` y no se mueven; siguen
empujando y atrayendo a los demás, pero no reciben fuerza. Los libres
parten de un círculo alrededor del centroide de los fijos y la gravedad
tira hacia ese centroide. Con algún equipo fijo no se recentra el dibujo.
Los nombres que no existen se ignoran.

## 7. API (`/api/topology-builder`)

| Método y ruta | Qué hace |
|---|---|
| `POST /parse` | Analiza `{"text": "...", "positions": {"R1": {"x": 0, "y": 0}}}` (texto de hasta 20 000 caracteres; `positions` es opcional: hasta 100 equipos, coordenadas de ±20 000). No toca GNS3 |
| `GET /catalog` | Equipos que se pueden declarar, sus puertos y `max_routers` |
| `GET /requirements` | `missing_templates`: plantillas del catálogo que GNS3 no tiene (`TopologyDeployService.missing_templates`; `null` si GNS3 no responde) y `router_image`: `{filename, size}` de la imagen del c7200, o `null` |
| `GET /router-image` | Descarga la imagen de IOS del c7200 (`FileResponse`); 404 si la instalación no la trae |

**Router c7200 (2027-01-01).** GNS3 no trae el c7200: el usuario crea su
plantilla (*Dynamips > IOS routers*) con una imagen de IOS y el nombre
`c7200`. `services/router_image.py` busca esa imagen en
`ESCOMPACK_ROUTER_IMAGE_DIR` (`descargas`, es decir `backend/descargas/`):
el primer archivo cuyo nombre empieza con `c7200`. La imagen es software de
Cisco: la carpeta está en `.gitignore` (salvo su `LEEME.md`) y
`deploy/build_package.py` la agrega al `.zip` a propósito; el compose del
paquete la monta de solo lectura en `/app/descargas`. `/parse` sigue sin
tocar GNS3: el frontend combina su análisis con `/requirements`
(`requirements.js`).

La respuesta de `parse` (`AnalysisOut`) incluye:
- `name` y `ok`;
- `issues`: `severity`, `message` y `line`;
- `devices`: `name`, `kind`, `template`, `line`, `x`, `y`, `interfaces`
  (`port`, `long_name`, `linked`, `address`, `igmp_groups`), `gateway`,
  `ospf`, `multicast` y `config`;
- `links`: `a`, `b` y `line`;
- `segments`: `network` y `members`.

Un texto con errores responde 200 con `ok: false`; solo un texto demasiado
largo o unas posiciones fuera de rango responden 422. `POST /deployments`
acepta las mismas `positions`. Las funciones son síncronas (cálculo puro), así que
FastAPI las corre en su grupo de hilos sin bloquear el resto de la API.

## 8. Despliegue en GNS3 (`services/topology_deploy.py`)

`TopologyDeployService` sigue el mismo patrón que el reenvío: valida todo
antes de responder, trabaja en segundo plano y deja el estado final hasta
después de limpiar.

**Antes de responder (202):**
1. Vuelve a analizar el texto en el servidor; si tiene errores responde 422
   con el primero («La topología tiene 2 errores (el primero, en la línea
   9: …)»).
2. Busca en GNS3 la plantilla de cada tipo de equipo **que se usa** (409 si
   falta).
3. Elige el nombre del proyecto: el de `topologia` o «Topología ESCOMPack».
   Cambia por «-» los caracteres que GNS3 no admite en una carpeta y agrega
   « (2)», « (3)»… si ya existe.

**En segundo plano**, con avance por pasos (`done` de `total`: nodos,
configuraciones, enlaces, nota y arranque):

| Estado | Qué hace |
|---|---|
| `creating` | Crea el proyecto con `show_interface_labels` (GNS3 lo deja abierto); cada nodo desde su plantilla (`POST /projects/{id}/templates/{template}` con `name`, `x`, `y` y `compute_id`); escribe su configuración, crea los enlaces con el adaptador y el puerto del catálogo y, si alguien tiene IP, la nota de direcciones |
| `starting` | `POST /projects/{id}/nodes/start` (si `start_nodes`, que es lo predeterminado) |
| `finished` / `failed` / `cancelled` | Si falla o se cancela, borra el proyecto (detener nodos → cerrar → borrar) y **después** fija el estado. Si no se puede borrar, queda `warning` para borrarlo a mano |

- **Dónde va la configuración:** la *startup-config* del router en
  `configs/i<dynamips_id>_startup-config.cfg` (el `dynamips_id` viene en
  las propiedades del nodo creado), y el script de la VPCS en
  `startup.vpc`. Las dos se escriben con
  `POST /projects/{id}/nodes/{node}/files/<ruta>`.
- **Etiquetas de interfaz:** el proyecto se crea con
  `show_interface_labels: true` (*Show/Hide interface labels* de la barra
  de GNS3) y cada extremo de un enlace lleva `label` con el nombre del
  lenguaje (`f1/0`, `e0`) y el estilo por defecto de GNS3. Sin `label`, el
  controlador escribiría `adaptador/puerto` (`1/0`). No se manda `x`/`y`:
  la interfaz de GNS3 deja la etiqueta en su posición por defecto.
- **Nota de direcciones** (`topology_builder/note.py`): un *drawing*
  (`POST /projects/{id}/drawings` con `svg`, `x`, `y`, `z`), como *Add note*
  de GNS3: un SVG con un `<text>` (TypeWriter, 10, negrita) con el título
  «Direcciones IP» y las interfaces con IP **agrupadas por red**: cada red
  va tras una línea vacía y abre con `Red 192.168.1.0/24` y debajo, con sangría, una línea por
  interfaz en columnas alineadas en toda la nota (equipo, puerto, IP sin
  prefijo y `gw` de las PC). Redes e interfaces van en el orden en que se
  declararon los equipos. Va
  130 px a la derecha del equipo más a la derecha, a la altura del más alto.
  Sin ninguna IP no se crea.
- **`compute_id`:** el de la plantilla si lo fija (el c7200 está en `vm`);
  si no, `ESCOMPACK_TOPOLOGY_COMPUTE_ID` (`vm`), porque switch, hub y VPCS
  son integrados y no fijan uno.
- **Un despliegue a la vez** (409 si hay otro). Cancelar no interrumpe el
  borrado del proyecto. Al apagar el backend se cancela el que esté en
  curso.

API:

| Método y ruta | Qué hace |
|---|---|
| `POST /deployments` | `{"text": "...", "start_nodes": true}` → 202 con el despliegue |
| `GET /deployments/current` | El despliegue en curso, o `null` |
| `GET /deployments/{id}` | Estado: `project_name`, `project_id`, `state`, `step`, `done`, `total`, `error`, `warning`, `created_at`, `finished_at` |
| `POST /deployments/{id}/cancel` | Cancela y responde cuando ya se borró el proyecto incompleto |

Errores: 422 si el texto tiene errores; 409 si falta una plantilla o ya
hay un despliegue; 404 si el despliegue no existe; 502 si GNS3 no responde.

**Probado contra GNS3 real** con el ejemplo de la §3 (2 routers, un switch
y 2 PC):
- se creó y arrancó en 3.9 s;
- tras el arranque de IOS, R2 mostró OSPF en FULL con R1, la ruta
  192.168.1.0/24 aprendida por OSPF, el vecino PIM, la sesión MSDP **Up** y
  el grupo 239.1.1.1;
- PC1 alcanzó a PC2 a través de los dos routers (TTL 62);
- cancelar a mitad de la creación borró el proyecto.

## 9. Frontend (`frontend/src/pages/TopologyBuilder/`)

```
TopologyBuilder            las dos columnas de paneles (CapturePanel: header con icono y título)
 ├─ TopologyHeader         «Módulo de Construcción de topologías», plantillas, «Router c7200» y «Recorrido guiado»
 ├─ TopologyEditor         texto con números de línea y marcas por gravedad
 ├─ BuilderIssues          problemas; cada uno lleva a su línea
 ├─ LanguageHelp           referencia del lenguaje, plegada
 ├─ TopologyPreview        diagrama del panel (TopologyCanvas) y «Ampliar»
 │   └─ TopologyDiagramModal  ventana ampliada: arrastrar equipos, zoom, IP, guardar
 ├─ DeployPanel            «Crear en GNS3», avance, cancelar, «Ir a Captura»
 ├─ DeviceConfigs          configuración de cada equipo (solo sin errores)
 └─ TopologyTour           recorrido guiado (Joyride)
```

| Hook o módulo | Qué hace |
|---|---|
| `useTopologyDraft` | El texto, guardado en `localStorage` (`escompack.topologyDraft`): sobrevive a recargar o salir, así que no se pide confirmación al irse. La primera vez empieza con la plantilla «Dos VPCS» |
| `useTopologyPositions` | Equipos acomodados a mano, `{nombre: {x, y}}`, en `localStorage` (`escompack.topologyPositions`). Se mandan con el texto a `/parse` y a `/deployments`; cambiar de plantilla los borra |
| `diagramGeometry.js` | Medidas de la píldora (Kode Mono es monoespaciada: ancho = caracteres × 0.6 em), distancia del centro a su borde para las etiquetas de puerto, `viewBox` del dibujo, red de cada segmento y paso de la pantalla al lienzo (regla de tres con el `viewBox`) |
| `draft.js` | Lee y escribe ese borrador y las posiciones. `loadTemplateAsDraft(key)` deja una plantilla como borrador (con la misma confirmación que el selector) para abrir `/topology` ya cargada: lo usa la ventana de topología de cada protocolo en Inicio |
| `useTopologyAnalysis` | `POST /parse` 300 ms después de la última tecla (*debounce*), cancelando la petición anterior. Guarda la respuesta con su texto y deriva `isCurrent`; mientras llega la nueva, conserva la anterior (el diagrama se atenúa) |
| `useTopologyTour` | Como `useCaptureTour`: arranca solo la primera vez (`escompack.topologyTourSeen`) y después con «Recorrido guiado». Al empezar (`tour:start`) la vista carga la plantilla predeterminada si el texto está vacío, para que haya problemas, diagrama y configuración que mostrar; un texto propio no se toca. El paso de configuración se quita si el texto tiene errores (ese panel no existe) |
| `useDeployJob` | Igual que `useForwardJob`: retoma el despliegue en curso (`/deployments/current`), sondea cada 500 ms con una petición a la vez, lanza y cancela; suena al terminar o fallar |
| `templates.js` | Cinco plantillas: las dos topologías de la guía de captura ya configuradas, dos LAN con OSPF, tres PC en un hub y rutas estáticas. `isReplaceable` decide si reemplazar un texto pide confirmación (no la pide si está vacío o es una plantilla sin cambios) |
| `issues.js` | Cuenta los problemas por gravedad para el resumen |
| `useBuilderRequirements` | `GET /requirements` al montarse, al volver a la ventana y cada 5 s mientras falte una plantilla o GNS3 no responda; con todo en orden deja de preguntar |
| `requirements.js` | `withMissingTemplates(analysis, missing)`: agrega un error por cada plantilla que falta y que el texto usa (en la línea del primer equipo que la usa) y pone `ok: false`, así «Crear en GNS3» se bloquea. La configuración de cada equipo se sigue mostrando con el análisis del texto |

- **Editor:** área de texto sin dependencias. Las líneas no se ajustan
  (`wrap='off'`) para que cada número quede a la altura de su línea, y el
  margen se desplaza con el texto. Expone `focusLine(n)` por `ref`: lo usan
  la lista de problemas y el diagrama (clic en un equipo → su declaración).
- **Diagrama (`TopologyCanvas`):** cada equipo es una píldora con su icono
  y su nombre (el borde indica el tipo) y sus IP debajo; el puerto va en
  cada extremo de un enlace, justo afuera de la píldora, y la red de cada
  segmento una sola vez. En el panel se escala para caber; las posiciones
  son las que tendrán los nodos en GNS3. Clic en un equipo → su línea;
  clic en el fondo o «Ampliar» → ventana ampliada.
- **Ventana ampliada (`TopologyDiagramModal`):** en pantallas grandes se
  extiende a los lados (hasta 1600 px) con el alto de las demás ventanas;
  en celular ocupa toda la pantalla. Los equipos se arrastran (*pointer
  events* con captura del puntero; la parte visible se congela mientras se
  arrastra) o se mueven con las flechas (10 px; Mayús, 50). Casilla
  «Mostrar IP de las interfaces», desmarcada al abrir la vista, que vale
  también para el panel (el estado vive en `TopologyBuilder`), zoom de 25 % a 300 % con scroll en los dos
  ejes (el porcentaje ajusta el dibujo a la ventana). «Guardar» fija la
  posición de **todos** los equipos tal como se ven y solo se habilita con
  cambios; «Acomodo automático» borra lo guardado. Cerrar con cambios sin
  guardar pide confirmación y los descarta. Solo se mueven equipos: puertos,
  redes e IP se recolocan solos (la nota de GNS3 ya lista las direcciones).
- **«Crear en GNS3»:** solo se habilita si el análisis es del texto actual
  y no tiene errores. Al terminar, «Ir a Captura» navega a
  `/capture?project=<id>`: Captura (`useTopology(initialProjectId)`) deja
  elegido ese proyecto y carga sus enlaces.
- **Desde Inicio:** la ventana de topología de cada protocolo (las tarjetas
  de protocolos) muestra también el código de ESCOMPack de su topología:
  las claves de `CAPTURE_TOPOLOGIES` (`vpcs`, `routers`) son las de las
  plantillas. «Crear con ESCOMPack» la deja como borrador y abre
  `/topology`.

## 10. Pruebas

`backend/tests/test_topology_builder.py` cubre:
- el catálogo y las formas de escribir un puerto;
- la sintaxis de cada instrucción, con sus errores y sugerencias;
- union-find;
- cada regla de validación;
- las configuraciones generadas (la de R2 del ejemplo, línea por línea,
  contra la guía de captura);
- que la disposición sea determinista;
- los dos endpoints.

`backend/tests/test_topology_deploy.py` cubre, con un GNS3 falso que
registra cada llamada y puede fallar o esperar en cualquiera:
- el nombre del proyecto;
- el orden completo de las llamadas;
- las plantillas y el `compute_id`;
- los errores antes de crear;
- el borrado del proyecto tras un fallo en cada paso;
- la cancelación, incluida la que llega durante el borrado;
- la API.

La vista se probó en jsdom contra el backend real (37 comprobaciones):
- análisis de la plantilla inicial, errores al escribir y marcas en el
  margen;
- ir a la línea desde un problema y desde el diagrama;
- plantillas, con y sin confirmación;
- un despliegue real hasta «Ir a Captura», con el proyecto ya elegido y su
  enlace listado.

## Avance

| Fase | Estado |
|---|---|
| 1. Lenguaje, validación, configuraciones, disposición y `POST /parse` | Hecho (120 pruebas) |
| 2. Despliegue en GNS3 (proyecto, nodos, configs, enlaces, inicio; borrado si falla) | Hecho (28 pruebas, más 1 del cliente de GNS3) |
| 3. Frontend en `/topology`: editor, vista previa, plantillas y despliegue | Hecho (37 comprobaciones en jsdom, con un despliegue real) |
| 4. IA que escribe el lenguaje | Especificada en [topology_ai_module.md](topology_ai_module.md); falta decidir proveedor, clave y quién calcula las IP |
