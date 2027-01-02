# 🧩 Guía de componentes del frontend

Lista de todos los componentes de React de ESCOMPack: para qué sirve cada
uno, dónde está y quién lo usa. Al final están los hooks y los archivos de
apoyo de cada vista.

Estado: 25 de diciembre de 2026 (módulos de Captura, Manipulación con
reenvío, y Construcción de topologías hasta la fase 3).

## Contenido

1. [Cómo está organizado](#1-cómo-está-organizado)
2. [Mapa de vistas](#2-mapa-de-vistas)
3. [Componentes compartidos](#3-componentes-compartidos-srccomponents)
4. [Inicio](#4-inicio-srcpageshome)
5. [Captura de paquetes](#5-captura-de-paquetes-srcpagespackagecapture)
6. [Manipulación de paquetes](#6-manipulación-de-paquetes-srcpagespackagemanipulation)
7. [Construcción de topologías](#7-construcción-de-topologías-srcpagestopologybuilder)
8. [Página 404](#8-página-404)
9. [Componentes internos](#9-componentes-internos-no-exportados)
10. [Hooks y archivos de apoyo](#10-hooks-y-archivos-de-apoyo)
11. [Cómo agregar un componente](#11-cómo-agregar-un-componente)

---

## 1. Cómo está organizado

```
frontend/src/
├── main.jsx, App.jsx, routes.jsx   arranque y rutas
├── components/                     componentes que usan varias vistas
│   ├── Header/                     header de la aplicación (con sus propios components/ y hooks/)
│   └── sounds/                     sonidos de React Bits (no editar)
├── hooks/                          hooks que usan varias vistas
├── utils/                          funciones sin React (sonidos, recorridos, capturas)
├── constants.js                    protocolos, topologías de ejemplo, roles de botones, desarrolladores
└── pages/                          una carpeta por vista
    └── <Vista>/
        ├── <Vista>.jsx, .css       la vista
        ├── index.js                exporta la vista con nombre
        ├── components/             componentes solo de esta vista
        └── hooks/                  hooks solo de esta vista
```

Convenciones:

- **Un componente por archivo**, con su `.css` al lado y clases BEM
  (`bloque__elemento--modificador`) que empiezan con el nombre del
  componente.
- **Documentación** con JSDoc sobre la función y `propTypes` al final.
- **Alias de importación** (`vite.config.js`): `@components`, `@pages`,
  `@constants`, `@assets`, `@/` (= `src/`).
- Las **vistas** se importan desde el `index.js` de su carpeta:
  `import { PackageCapture } from '@pages/PackageCapture'`.
- Un archivo `.jsx` solo exporta componentes (regla de ESLint
  `react-refresh/only-export-components`). Por eso las funciones de apoyo
  van en archivos `.js` aparte.

---

## 2. Mapa de vistas

Las rutas están en `src/routes.jsx`. `App.jsx` las monta con
`createBrowserRouter`.

| Ruta | Vista | Componente raíz |
|---|---|---|
| `/` | redirige a `/home` | — |
| `/home` | Inicio | `pages/Home/Home.jsx` |
| `/capture` (`?project=<id>`) | Captura de paquetes | `pages/PackageCapture/PackageCapture.jsx` |
| `/manipulation` (`?capture=<id>`) | Manipulación (incluye exportar y reenviar) | `pages/PackageManipulation/PackageManipulation.jsx` |
| `/topology` | Construcción de topologías | `pages/TopologyBuilder/TopologyBuilder.jsx` |
| cualquier otra | Página 404 | `pages/NotFound.jsx` |

Composición general (sin los componentes de cada panel):

```
App
└─ RouterProvider (routes.jsx)
   ├─ Home ─────────────── Header, HomeHeader, HomeOperationCards, HomeProtocolCards,
   │                       HomeRecentCaptures, HomeDevelopers, Footer
   ├─ PackageCapture ───── DotGrid, Header, CaptureHeader, CaptureForm, CaptureProgress,
   │                       PacketsTable, CaptureTour
   ├─ PackageManipulation  DotGrid, Header, ManipulationHeader, ManipulationModal,
   │                       ManipulationNotice | ManipulationWorkspace, ManipulationTour
   ├─ TopologyBuilder ──── DotGrid, Header, TopologyHeader, TopologyEditor, BuilderIssues,
   │                       LanguageHelp, TopologyPreview (TopologyCanvas,
   │                       TopologyDiagramModal), DeployPanel, DeviceConfigs, TopologyTour
   └─ NotFound ─────────── LetterGlitch, Button
```

---

## 3. Componentes compartidos (`src/components/`)

### Estructura de las vistas

| Componente | Archivo | Uso | Se usa en |
|---|---|---|---|
| `Header` | `components/Header/Header.jsx` | Header flotante de la aplicación, con el menú y el botón de sonido | Home, Captura, Manipulación, Topologías |
| `HeaderMain` | `components/Header/components/HeaderMain.jsx` | Menú principal: enlaces a las vistas y `SoundToggle` | `Header` |
| `HamburguerMenu` | `components/Header/components/HamburguerMenu.jsx` | Menú hamburguesa para pantallas angostas (hook `useHamburguerMenu`) | `HeaderMain` |
| `SoundToggle` | `components/Header/components/SoundToggle.jsx` | Silencia o activa los sonidos; al activarlos suena uno para comprobar el volumen | `HeaderMain` |
| `Footer` | `components/Footer.jsx` | Pie de página con redes y el formulario de reporte. Captura, Manipulación y Topologías no lo llevan | Home |
| `CapturePanel` | `components/CapturePanel.jsx` | **Panel con header**: icono, título e `indicator` opcional a la derecha. Es el panel de las vistas de trabajo; conserva el nombre de cuando solo lo usaba Captura | `CaptureForm`, `CaptureProgress`, `PacketsTable`, `PacketList`, `PacketEditor`, `TopologyBuilder` |

Uso de `CapturePanel`:

```jsx
import CapturePanel from '@components/CapturePanel';

<CapturePanel title='Diagrama' icon={faDiagramProject} indicator={<span>…</span>}>
    …contenido…
</CapturePanel>
```

### Fondos animados (WebGL)

Se colocan en un contenedor `position: fixed` detrás del contenido.

| Componente | Archivo | Uso | Se usa en |
|---|---|---|---|
| `DotGrid` | `components/DotGrid.jsx` | Cuadrícula de puntos que reacciona al ratón (`baseColor`, `activeColor`, `fade`) | Captura, Manipulación, Topologías |
| `Silk` | `components/Silk.jsx` | Ondas de seda (`color`, `sheenColor`, `speed`, `scale`, `depth`, `noiseIntensity`, `intro`…) | `HomeHeader` |
| `LetterGlitch` | `components/LetterGlitch.jsx` | Letras que cambian como en una terminal (`glitchColors`, `glitchAmount`, `speed`, `flow`) | `NotFound` |

### Controles

| Componente | Archivo | Uso | Se usa en |
|---|---|---|---|
| `Button` | `components/Button.jsx` | Botón de la aplicación. `rol` elige el icono y el estilo (roles en `ROLE_CONFIGS` de `constants.js`); también `position`, `animation`, `disable`, `background_color` | Casi todas las vistas (más de 20 archivos) |
| `ModalCloseButton` | `components/ModalCloseButton.jsx` | Botón X para cerrar una ventana modal; acepta `ref` para darle el foco | `TopologyModal`, `FilterModalHeader`, `ForwardDialog`, `Gns3ConnectionDialog` |
| `ProtocolInput` | `components/ProtocolInput.jsx` | Opción seleccionable con el icono de un protocolo (`isSelected`, `onSelect`) | `CaptureForm`, `FilterForm` |
| `CommandBlock` | `components/CommandBlock.jsx` | Bloque de comandos con botón «Copiar» (`code`, `label`) | `TopologyModal`, `ForwardForm`, `DeviceConfigs` |

### Tarjetas y ventanas

| Componente | Archivo | Uso | Se usa en |
|---|---|---|---|
| `OperationCard` | `components/OperationCard.jsx` | Tarjeta de una función principal (`icon`, `title`, `description`, `pageLink`, `note`; `comingSoon` la desactiva) | `HomeOperationCards` |
| `ProtocolCard` | `components/ProtocolCard.jsx` | Tarjeta de un protocolo: acrónimo, capa, descripción y botón «Topología» | `HomeProtocolCards` |
| `TopologyModal` | `components/TopologyModal.jsx` | Ventana con la topología de ejemplo de un protocolo: diagrama, configuración, comando que genera el tráfico y su código de ESCOMPack con «Crear con ESCOMPack» (abre Construir topología con la plantilla) | `HomeProtocolCards` |
| `TopologyDiagram` | `components/TopologyDiagram.jsx` | Dibuja los dos equipos de la topología de ejemplo y resalta el enlace a capturar | `TopologyModal` |
| `DeveloperCard` | `components/DeveloperCard.jsx` | Tarjeta de un desarrollador (foto o icono, rol, redes) | `HomeDevelopers` |
| `SocialLinks` | `components/SocialLinks.jsx` | Iconos de correo, LinkedIn y GitHub; solo muestra los que recibe | `Footer`, `DeveloperCard` |
| `ReportForm` | `components/ReportForm.jsx` | Formulario para reportar un problema; abre el correo del usuario con el reporte escrito (no usa el backend) | `Footer` |

### Estado y recorridos

| Componente | Archivo | Uso | Se usa en |
|---|---|---|---|
| `Gns3Status` | `components/Gns3Status.jsx` | Indica si el backend se comunica con GNS3 (o si GNS3 rechazó el usuario o la contraseña), ofrece reintentar y «Configurar» (hook `useGns3Status`) | `HomeHeader` |
| `Gns3ConnectionDialog` | `components/Gns3ConnectionDialog.jsx` | Ventana «Conexión con GNS3»: URL, usuario y contraseña; «Probar y guardar». La contraseña nunca vuelve del backend: se muestra «Contraseña guardada» con «Cambiar» (hook `useGns3Connection`) | `Gns3Status` |
| `TourTooltip` | `components/TourTooltip.jsx` | Ventana de cada paso de los recorridos guiados (Joyride le pasa sus botones) | `CaptureTour`, `ManipulationTour`, `TopologyTour` |

> `components/sounds/` no tiene componentes: son los sonidos de React Bits
> que usa `utils/sounds.js`. No se editan y se conserva su aviso de licencia.

---

## 4. Inicio (`src/pages/Home/`)

| Componente | Archivo | Uso |
|---|---|---|
| `Home` | `Home.jsx` | Vista principal: junta las secciones de abajo, con `Header` y `Footer` |
| `HomeHeader` | `components/HomeHeader.jsx` | Portada con el fondo `Silk`, la presentación y `Gns3Status` |
| `HomeOperationCards` | `components/HomeOperationCards.jsx` | Las tres `OperationCard`: Capturar, Manipular y Construir topología |
| `HomeProtocolCards` | `components/HomeProtocolCards.jsx` | Una `ProtocolCard` por protocolo (`PROTOCOL_CARDS`); abre su `TopologyModal` |
| `HomeRecentCaptures` | `components/HomeRecentCaptures.jsx` | Las 5 capturas más recientes (hook `useRecentCaptures`), con «Empezar a capturar» y «Ver todas las capturas» |
| `HomeDevelopers` | `components/HomeDevelopers.jsx` | Sección con las `DeveloperCard` del equipo |

---

## 5. Captura de paquetes (`src/pages/PackageCapture/`)

| Componente | Archivo | Uso |
|---|---|---|
| `PackageCapture` | `PackageCapture.jsx` | Vista de Captura. Lee `?project=<id>` para dejar elegido un proyecto (lo usa «Ir a Captura» de Topologías) |
| `CaptureHeader` | `components/CaptureHeader.jsx` | «Módulo de Captura de paquetes» y el botón «Recorrido guiado» |
| `CaptureForm` | `components/CaptureForm.jsx` | Formulario: proyecto y enlace (`TopologySelector`), protocolo (`ProtocolInput`), cantidad, iniciar y detener |
| `TopologySelector` | `components/TopologySelector.jsx` | Selectores de proyecto y enlace de GNS3 con sus avisos: «Abrir proyecto» si está cerrado y «Cerrar proyecto» (con confirmación) si está abierto; su estado viene de `useTopology` |
| `CaptureProgress` | `components/CaptureProgress.jsx` | Estado de la captura y barra de avance |
| `PacketsTable` | `components/PacketsTable.jsx` | Tabla de los paquetes que llegan en tiempo real |
| `CaptureTour` | `components/CaptureTour.jsx` | Recorrido guiado de la vista (Joyride) |

---

## 6. Manipulación de paquetes (`src/pages/PackageManipulation/`)

La vista también contiene la **exportación** («Descargar PCAP») y el
**reenvío** a GNS3.

### Vista y estructura

| Componente | Archivo | Uso |
|---|---|---|
| `PackageManipulation` | `PackageManipulation.jsx` | Vista de Manipulación. La captura vive en la URL (`?capture=<id>`); confirma antes de salir o cambiar de captura con cambios sin guardar |
| `ManipulationHeader` | `components/ManipulationHeader.jsx` | «Módulo de Manipulación de paquetes», «Recorrido guiado» y «Buscar capturas» |
| `ManipulationNotice` | `components/ManipulationNotice.jsx` | Aviso cuando no hay captura elegida o no se pudo cargar |
| `ManipulationWorkspace` | `components/ManipulationWorkspace.jsx` | Área de trabajo de una captura: resumen, lista, editor, guardado, descarga y reenvío. Se monta con `key={captureId}` |
| `ManipulationTour` | `components/ManipulationTour.jsx` | Recorrido guiado controlado (9 pasos), del filtro a la vista por capas |

### Filtro de capturas (`components/ManipulationModal/`)

| Componente | Archivo | Uso |
|---|---|---|
| `ManipulationModal` | `ManipulationModal.jsx` | Ventana del filtro (se cierra con X, «Cerrar», Esc o clic fuera). Internamente la función se llama `FilterModal` |
| `FilterModalHeader` | `components/FilterModalHeader.jsx` | Título de la ventana y `ModalCloseButton` |
| `FilterForm` | `components/FilterForm.jsx` | Protocolo (`ProtocolInput`) y fecha |
| `FilterLabel` | `components/FilterLabel.jsx` | Resumen del resultado: cuántas capturas, de qué protocolo y fecha |
| `FilterResults` | `components/FilterResults.jsx` | Una captura encontrada, con «Manipular» y «Borrar» |
| `FilterNoResults` | `components/FilterNoResults.jsx` | Aviso cuando nada coincide o aún no hay capturas |
| `FilterModalFooter` | `components/FilterModalFooter.jsx` | Botón «Cerrar» |

### Lista y editor de paquetes

| Componente | Archivo | Uso |
|---|---|---|
| `PacketList` | `components/PacketList.jsx` | Página de 20 paquetes con paginación; marca los modificados (lápiz) y los que tienen errores |
| `PacketEditor` | `components/PacketEditor/PacketEditor.jsx` | Editor por las cuatro capas TCP/IP: pestañas, tarjetas, estado de la vista previa, problemas y vista hexadecimal |
| `LayerTabs` | `components/PacketEditor/components/LayerTabs.jsx` | Pestañas de las capas (patrón *tabs* de WAI-ARIA), con un punto si la capa tiene problemas |
| `HeaderCard` | `components/PacketEditor/components/HeaderCard.jsx` | Tarjeta de un encabezado con sus campos; plegable (acordeón WAI-ARIA), «Quitar» y marca «nueva» para opciones |
| `FieldRow` | `components/PacketEditor/components/FieldRow.jsx` | Un campo: solo lectura, automático («Fijar»/«Recalcular») o editable |
| `FieldInput` | `components/PacketEditor/components/FieldInput.jsx` | Control según el tipo: chips para banderas, área de texto para hex, texto para MAC/IPv4/enteros |
| `FieldValue` | `components/PacketEditor/components/FieldValue.jsx` | Muestra un valor según su tipo, con su nombre (`hint`) si lo hay |
| `OptionControls` | `components/PacketEditor/components/OptionControls.jsx` | Agregar opciones de IPv4/TCP al final y «Restaurar» las quitadas |
| `IssueList` | `components/PacketEditor/components/IssueList.jsx` | Errores, advertencias e información del paquete |
| `HexView` | `components/PacketEditor/components/HexView.jsx` | Volcado hexadecimal estilo Wireshark, coloreado por capa, con los bytes cambiados marcados |

### Guardado

| Componente | Archivo | Uso |
|---|---|---|
| `SaveBar` | `components/SaveBar.jsx` | Paquetes con cambios y con errores, «Descartar todo» y «Guardar cambios» |
| `SaveResult` | `components/SaveResult.jsx` | Resultado de guardar: la captura derivada y «Abrir captura nueva» |

### Reenvío a GNS3 (`components/ForwardDialog/`)

| Componente | Archivo | Uso |
|---|---|---|
| `ForwardDialog` | `ForwardDialog.jsx` | Ventana «Reenviar a GNS3»: el formulario o el avance, según haya reenvío en curso |
| `ForwardForm` | `ForwardForm.jsx` | Estado del inyector, destino (proyecto, nodo, puerto), paquetes y ritmo |
| `ForwardProgress` | `ForwardProgress.jsx` | Avance del reenvío, «Cancelar reenvío», «Cerrar» y resultado |

---

## 7. Construcción de topologías (`src/pages/TopologyBuilder/`)

| Componente | Archivo | Uso |
|---|---|---|
| `TopologyBuilder` | `TopologyBuilder.jsx` | Vista de Topologías: dos columnas de `CapturePanel` (Texto, Problemas, Referencia │ Diagrama, Crear en GNS3, Configuración) |
| `TopologyHeader` | `components/TopologyHeader.jsx` | «Módulo de Construcción de topologías», el selector de plantillas, «Router c7200» (descarga la imagen de IOS; deshabilitado si la instalación no la trae) y el botón «Recorrido guiado» |
| `TopologyEditor` | `components/TopologyEditor.jsx` | Área de texto con números de línea y marcas por gravedad; expone `focusLine(n)` por `ref` |
| `BuilderIssues` | `components/BuilderIssues.jsx` | Problemas del texto; cada uno con línea lleva a ella en el editor |
| `LanguageHelp` | `components/LanguageHelp.jsx` | Referencia del lenguaje (instrucciones y equipos), plegable con `<details>` |
| `TopologyPreview` | `components/TopologyPreview.jsx` | Diagrama del panel con las posiciones del backend; clic en un equipo lleva a su declaración; «Ampliar» o clic en el fondo abre la ventana ampliada |
| `TopologyCanvas` | `components/TopologyCanvas.jsx` | El dibujo SVG que comparten el panel y la ventana: equipos como píldoras (icono y nombre), IP opcionales, puertos y redes |
| `TopologyDiagramModal` | `components/TopologyDiagramModal.jsx` | Ventana ampliada: arrastrar equipos (ratón, dedo o flechas), zoom, casilla de IP, «Acomodo automático» y «Guardar»; pregunta antes de descartar cambios |
| `DeployPanel` | `components/DeployPanel.jsx` | «Crear en GNS3»: arrancar nodos, avance, «Cancelar», «Ir a Captura» y «Preparar otra» |
| `DeviceConfigs` | `components/DeviceConfigs.jsx` | Configuración de cada equipo (IOS o VPCS) con `CommandBlock`; solo si no hay errores |
| `TopologyTour` | `components/TopologyTour.jsx` | Recorrido guiado de la vista (Joyride, 9 pasos; sin el de configuración si el texto tiene errores) |

Cómo se comunican: `TopologyBuilder` guarda una `ref` al editor y pasa
`focusLine` como `onSelectLine` a `BuilderIssues` y `TopologyPreview`.

---

## 8. Página 404

| Componente | Archivo | Uso |
|---|---|---|
| `NotFound` | `pages/NotFound.jsx` | Página para rutas inexistentes, con el fondo `LetterGlitch` y un botón a Inicio |

---

## 9. Componentes internos (no exportados)

Están dentro del archivo de otro componente porque solo él los usa.

| Componente | Dentro de | Uso |
|---|---|---|
| `HeaderList` | `PacketEditor.jsx` | Lista de tarjetas de una capa; las vuelve plegables si hay 2 o más. Se monta con `key={packet.number}` |
| `PreviewStatus` | `PacketEditor.jsx` | Barra de estado de la vista previa: cambios, «Calculando…», errores y «Restablecer» |
| `CardSummary` | `HeaderCard.jsx` | Resumen de una tarjeta cerrada: campos, modificados y problemas |
| `InjectorStatus` | `ForwardForm.jsx` | Si el inyector de WSL está en marcha, con el comando para iniciarlo |
| `TargetFields` | `ForwardForm.jsx` | Selectores de proyecto, nodo y puerto del reenvío |
| `RefreshButton` | `ForwardForm.jsx` | Botón pequeño para volver a consultar |
| `RecentCapture` | `HomeRecentCaptures.jsx` | Una captura de la lista de recientes |

---

## 10. Hooks y archivos de apoyo

### Compartidos

| Archivo | Para qué |
|---|---|
| `hooks/useGns3Status.js` | `GET /api/gns3/status` al montarse, cada 30 s y con `recheck`; `rejected` si GNS3 rechazó el usuario o la contraseña |
| `hooks/useGns3Connection.js` | `GET`/`PUT /api/gns3/connection`: conexión actual (sin contraseña) y guardar con prueba |
| `hooks/useModalBehavior.js` | Ventanas modales: bloquea el scroll, maneja el foco (Tab no sale de la ventana) y cierra con Esc |
| `components/Header/hooks/useHamburguerMenu.js` | Abre y cierra el menú hamburguesa |
| `utils/sounds.js` | `playAppSound(...)` y el silencio guardado en `localStorage` |
| `utils/tourConfig.js`, `utils/tourStorage.js` | Opciones y textos de Joyride; marca de «recorrido ya visto» |
| `utils/captures.js` | `formatCapturedAt` y `formatPacketTime`: fechas y horas de capturas y paquetes |
| `constants.js` | `PROTOCOLS`, `PROTOCOL_CARDS`, `CAPTURE_TOPOLOGIES`, `ROLE_CONFIGS`, `DEVELOPERS`, `BACKGROUND`, `ANIMATION_CONFIGS`… |

### Por vista

| Vista | Archivo | Para qué |
|---|---|---|
| Inicio | `pages/Home/hooks/useRecentCaptures.js` | Las 5 capturas más recientes |
| Captura | `pages/PackageCapture/hooks/useTopology.js` | Proyectos y enlaces de GNS3; abre y cierra el proyecto elegido; acepta un proyecto inicial |
| Captura | `pages/PackageCapture/hooks/usePackageCapture.js` | Inicia la captura y recibe los paquetes por SSE |
| Captura | `pages/PackageCapture/hooks/useCaptureTour.js` | Recorrido guiado de Captura |
| Manipulación | `hooks/usePackageManipulation.js` | Filtro de capturas guardadas; borra una captura y la quita de la lista |
| Manipulación | `hooks/useApiGet.js` | GET cancelable y `describeApiError` |
| Manipulación | `hooks/usePacketEdits.js` | Cambios por paquete, altas y bajas de opciones |
| Manipulación | `hooks/usePacketPreview.js` | Vista previa con *debounce* de 300 ms |
| Manipulación | `hooks/useSaveCapture.js` | Guarda el PCAP derivado |
| Manipulación | `hooks/useDownloadCapture.js` | Descarga el PCAP |
| Manipulación | `hooks/useLeaveConfirmation.js` | Confirma antes de salir con cambios sin guardar |
| Manipulación | `hooks/useManipulationTour.js` | Recorrido guiado controlado |
| Manipulación | `hooks/useForwardJob.js`, `useForwardTargets.js`, `useInjectorStatus.js` | Reenvío: trabajo en curso, destino e inyector |
| Manipulación | `fieldValues.js`, `layers.js`, `forwardSelection.js`, `tourSteps.js` | Valores de campos, capas, selección de paquetes y pasos del recorrido |
| Topologías | `hooks/useTopologyDraft.js` | Texto del editor guardado en `localStorage` |
| Topologías | `hooks/useTopologyAnalysis.js` | `POST /parse` (texto y posiciones) con *debounce* de 300 ms |
| Topologías | `hooks/useTopologyPositions.js` | Equipos acomodados a mano, guardados en `localStorage` |
| Topologías | `diagramGeometry.js` | Medidas de la píldora, `viewBox` y paso de la pantalla al lienzo |
| Topologías | `hooks/useDeployJob.js` | Despliegue en GNS3: en curso, avance, cancelar |
| Topologías | `hooks/useTopologyTour.js` | Recorrido guiado; al empezar avisa a la vista, que carga una plantilla si el texto está vacío |
| Topologías | `draft.js` | Lee y escribe el borrador y las posiciones; `loadTemplateAsDraft` (lo usa `TopologyModal`) carga una plantilla como borrador |
| Topologías | `templates.js`, `issues.js` | Plantillas (`findTemplate`, `isReplaceable`) y conteo de problemas |
| Topologías | `hooks/useBuilderRequirements.js`, `requirements.js` | Plantillas que le faltan a GNS3 (se vuelve a preguntar cada 5 s mientras falte una) e imagen del c7200; `withMissingTemplates` agrega el error a Problemas |

(Las rutas de Manipulación y Topologías son relativas a la carpeta de su
vista.)

---

## 11. Cómo agregar un componente

1. Si lo usa **una sola vista**, va en `pages/<Vista>/components/`; si lo
   usan varias, en `src/components/`.
2. Crea `Nombre.jsx` y `Nombre.css`; las clases empiezan con
   `nombre-en-kebab__…`. Usa las variables de `styles/tokens/` (`--space-*`,
   `--color-*`, `--radius-*`) en lugar de valores sueltos.
3. Documenta la función con JSDoc (qué muestra, cada `@param`) y declara
   sus `propTypes`.
4. Para un panel de una vista de trabajo usa `CapturePanel`; para el
   título de un módulo, copia el patrón de `CaptureHeader` /
   `ManipulationHeader` / `TopologyHeader`.
5. Comprueba con `npx eslint src` y `npm run build` desde `frontend/`.
6. Agrégalo a esta guía.
