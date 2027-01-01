# 4.2 Interfaz de usuario

Esta sección describe lo que ve y usa el estudiante o el profesor: las
vistas, cómo se pasa de una a otra, la identidad visual y cómo la interfaz
informa y ayuda al usuario. El funcionamiento de cada módulo detrás de su
vista se explica en las secciones 4.4 a 4.7.

## 4.2.1 Principios de diseño

La interfaz se diseñó para una herramienta de aprendizaje, no para un
analizador profesional. Cinco principios guiaron las decisiones:

1. **Mostrar el paquete como se estudia.** Los campos se agrupan en las
   cuatro capas de la arquitectura TCP/IP y cada encabezado tiene su
   tarjeta, en lugar de una lista larga de campos.
2. **Explicar, no solo impedir.** Un valor que no cabe en su campo se
   rechaza, pero un paquete incoherente se acepta y se explica con una
   advertencia. Lo mismo ocurre con el texto de una topología: cada
   problema dice qué está mal y en qué línea.
3. **Ver el efecto antes de confirmarlo.** La edición de un paquete
   muestra una vista previa (campos recalculados y bytes cambiados) y la
   topología muestra su diagrama mientras se escribe.
4. **Nunca perder trabajo sin avisar.** Salir con cambios sin guardar,
   reemplazar un texto propio con una plantilla, borrar una captura o
   cerrar un proyecto piden confirmación.
5. **Ayuda dentro de la aplicación.** Cada vista de trabajo tiene un
   recorrido guiado y la topología sugerida para cada protocolo se
   consulta desde Inicio.

## 4.2.2 Vistas y navegación

La aplicación tiene cuatro vistas y una página para las direcciones que
no existen. Las funciones de exportar y reenviar no tienen vista propia:
se usan desde Manipulación, sobre la captura abierta.

| Ruta | Vista | Qué se hace en ella | Sección |
|---|---|---|---|
| `/home` | Inicio | Presentación, accesos, protocolos y capturas recientes | 4.2.3 |
| `/capture` | Captura | Elegir un enlace de GNS3 y capturar | 4.4 |
| `/manipulation?capture=<id>` | Manipulación | Buscar una captura, editar sus paquetes, guardar, descargar y reenviar | 4.5, 4.6 |
| `/topology` | Topologías | Describir una topología y crearla en GNS3 | 4.7 |
| cualquier otra | Página no encontrada | Regresar a Inicio | — |

*Tabla 4.2.1. Vistas de la aplicación.*

El encabezado, presente en todas las vistas, lleva el logotipo y el menú
(Inicio, Capturar, Manipular, Construir topología); en pantallas angostas
el menú se convierte en un menú desplegable. Además, algunas acciones
llevan de una vista a otra con el dato ya elegido, como muestra la
Figura 4.2.1.

```mermaid
flowchart LR
    H["Inicio"]
    C["Captura"]
    M["Manipulación"]
    T["Topologías"]
    TM(["Ventana «Topología»<br/>de un protocolo"])
    F(["Filtro de capturas"])
    R(["Ventana «Reenviar a GNS3»"])

    H -->|"Capturar"| C
    H -->|"Manipular"| M
    H -->|"Construir topología"| T
    H -->|"tarjeta de protocolo"| TM
    TM -->|"Crear con ESCOMPack<br/>(carga la plantilla)"| T
    TM -->|"Ir a capturar"| C
    T -->|"Ir a Captura<br/>(proyecto elegido)"| C
    M --- F
    F -->|"Manipular<br/>(captura en la URL)"| M
    M -->|"Abrir captura nueva<br/>(la derivada)"| M
    M --- R
```

*Figura 4.2.1. Navegación entre vistas. Los rectángulos redondeados son
ventanas dentro de una vista.*

La captura abierta en Manipulación forma parte de la dirección
(`?capture=<id>`): recargar la página o volver con el botón «Atrás» del
navegador la conserva, y la dirección puede guardarse como marcador.

## 4.2.3 Inicio

Inicio presenta la aplicación y lleva a las demás vistas. De arriba
abajo tiene:

- **Portada.** El nombre, una frase sobre el propósito, los botones
  «Capturar» y «Manipular», y un indicador de la conexión con GNS3
  (se consulta cada 30 segundos y se puede reintentar). Si GNS3 no
  responde, o rechaza el usuario o la contraseña, el usuario lo sabe antes
  de entrar a capturar. Junto al indicador, **Configurar** abre la ventana
  «Conexión con GNS3» (URL, usuario y contraseña; sección 4.1.5).
- **Operaciones.** Tres tarjetas: Capturar paquetes, Manipular paquetes y
  Construir topología.
- **Protocolos.** Una tarjeta por cada uno de los ocho protocolos, con su
  capa y una descripción breve. Su botón «Topología» abre una ventana con
  la topología mínima que genera ese protocolo: el diagrama con el enlace
  que hay que capturar, la configuración de los equipos, el comando que
  genera el tráfico y la descripción en el lenguaje de topologías, con el
  botón «Crear con ESCOMPack».
- **Capturas recientes.** Las cinco últimas, con su protocolo, fecha y
  número de paquetes.
- **Desarrolladores** y el pie de página, con los medios de contacto y un
  formulario para reportar problemas que abre el correo del usuario.

> **[Captura de pantalla: Inicio, portada y operaciones]**

> **[Captura de pantalla: ventana «Topología» de un protocolo]**

## 4.2.4 Vistas de trabajo

Captura, Manipulación y Topologías comparten una misma estructura: un
título con el botón «Recorrido guiado» y, debajo, **paneles** con un
encabezado (icono, título y, a la derecha, un indicador como un contador
o un estado). El fondo es una cuadrícula de puntos que reacciona al
puntero, más discreta que la de Inicio para no distraer del trabajo.

| Vista | Paneles | Ventanas |
|---|---|---|
| Captura | Formulario (proyecto, enlace, protocolo, número de paquetes); Proceso de captura (estado y barra de avance); tabla de paquetes (número, longitud, protocolo, origen, destino y resumen) | — |
| Manipulación | Resumen de la captura (con «Descargar PCAP» y «Reenviar a GNS3»); lista de paquetes de 20 en 20; editor por capas; barra de guardado | Filtro de capturas; Reenviar a GNS3 |
| Topologías | Columna izquierda: Texto, Problemas, Referencia del lenguaje. Columna derecha: Diagrama, Crear en GNS3, Configuración | Diagrama ampliado |

*Tabla 4.2.2. Paneles y ventanas de las vistas de trabajo.*

**El editor de paquetes**, la pieza central de Manipulación, se organiza
así:

- **Pestañas de capa** (enlace, internet, transporte, aplicación). Una
  pestaña con problemas lleva un punto de color.
- **Tarjetas de encabezado.** Si la capa tiene dos o más, se pueden
  plegar; una tarjeta cerrada resume cuántos campos tiene, cuántos se
  modificaron y si hay problemas.
- **Cada campo** se muestra según su tipo: texto para direcciones y
  números, botones para banderas (cada bandera se activa o desactiva con
  un clic) y área de texto para datos en hexadecimal. Junto al valor
  aparece su significado cuando lo tiene (por ejemplo, el tipo 17
  de IGMP muestra «Membership Query» y la opción 2 de TCP, «Tamaño
  máximo de segmento (MSS)»). Los campos automáticos, como longitudes y checksums,
  muestran «Fijar a mano»; los de solo lectura no tienen control.
- **Barra de estado** de la vista previa: número de cambios,
  «Calculando…», errores y «Restablecer».
- **Lista de problemas**, separada en errores, advertencias e
  información.
- **Vista hexadecimal**, como la de Wireshark, coloreada por capa y con
  los bytes cambiados marcados.

> **[Captura de pantalla: Captura terminada, con la tabla de paquetes]**

> **[Captura de pantalla: editor por capas con una advertencia]**

> **[Captura de pantalla: Topologías con el ejemplo de la sección 4.7]**

## 4.2.5 Identidad visual

**Nombre.** ESCOMPack combina el nombre de la escuela, ESCOM, con
*pack*, de *packet* (paquete). En el encabezado, «ESCOM» y «Pack» se
escriben en colores distintos.

**Logotipo.** Tres capas apiladas que representan el paquete, sus datos
y su encabezado, en alusión al encapsulamiento, el concepto central del
proyecto.

**Tema.** La aplicación usa un solo tema, oscuro. El tema claro que
describía el reporte anterior se retiró durante el desarrollo
(sección 4.2.9).

**Paleta.** Los colores se definen una sola vez como variables de CSS
(*design tokens*) y los componentes usan su **función** (fondo de panel,
borde, acción de peligro) y no el color directo. Así, cambiar un tono
cambia toda la aplicación de forma coherente.

| Función | Color | Uso |
|---|---|---|
| Fondo de barras | `#0a1018` | Encabezado, pie y extremos de las ventanas |
| Fondo de la vista | `#0c131d` | Fondo general |
| Fondo de panel | `#111926` | Tarjetas, paneles y formularios |
| Fondo elevado | `#172234` | Campos y filas sobre un panel |
| Resaltado y borde | `#1e2c44` | Elemento al pasar el puntero; bordes |
| Color de marca | `#0080d0` | Botones, iconos y texto resaltado |
| Borde de marca | `#3db5ff` | Elemento con el foco del teclado |
| Texto | `#dedede` | Texto normal y títulos |
| Confirmar | `#018301` | Iniciar una captura, guardar |
| Peligro y error | `#de0606` | Detener, borrar, errores |
| Advertencia | `#e0a100` | Valores válidos pero incoherentes |

*Tabla 4.2.3. Paleta de color.*

Los fondos van por capas: cada elemento usa un tono más claro que el que
lo contiene (vista → panel → campo), lo que da profundidad sin usar
sombras. Los tres niveles de un problema (error, advertencia e
información) usan siempre los mismos colores en las tres vistas de
trabajo.

**Tipografía.** Una sola fuente, Kode Mono, monoespaciada. Además de
dar a la aplicación un aspecto de terminal, alinea los caracteres en las
direcciones, los valores hexadecimales, el texto de las topologías y las
configuraciones de IOS.

**Iconos de protocolos.** Cada protocolo tiene un icono cuadrado, usado
en sus tarjetas de Inicio y en los selectores de protocolo de Captura y
del filtro.

| Protocolo | Glifo | Idea que representa |
|---|---|---|
| ARP | Signo de interrogación entre dos nodos | Qué dirección física corresponde a una dirección IP |
| ICMP | Ondas concéntricas | Eco, como el de un *ping* |
| IGMP | Un nodo conectado a otros tres | Pertenencia a un grupo multicast |
| DVMRP | Árbol con flechas hacia afuera | Ruteo multicast por vector de distancia |
| PIM | Nodo central con seis ramas | Árboles de distribución multicast |
| MSDP | Dos nubes unidas por una línea punteada | Descubrimiento de fuentes entre dominios |
| TCP | Dos flechas opuestas | Conexión con intercambio en ambos sentidos |
| UDP | Una sola flecha | Envío sin confirmación |

*Tabla 4.2.4. Iconos de protocolos.*

**Movimiento.** Los fondos animados (ondas en Inicio, cuadrícula de
puntos en las vistas de trabajo) y las transiciones son discretos: los
controles cambian de borde al pasar el puntero y al recibir el foco, y
los botones cambian de fondo en medio segundo. Si el sistema operativo
pide reducir el movimiento, los fondos se detienen.

## 4.2.6 Componentes reutilizables

La interfaz se construye con componentes de React. Los que usan varias
vistas son:

| Componente | Función |
|---|---|
| Encabezado | Logotipo, menú de vistas (desplegable en pantallas angostas) y botón para silenciar los sonidos |
| Panel | Contenedor de las vistas de trabajo: icono, título e indicador opcional |
| Botón | Botón con un **rol** (iniciar, detener, guardar, borrar, navegar…) que decide su icono y su color |
| Selector de protocolo | Grupo de opciones con el icono de cada protocolo; solo una puede estar elegida. Lo usan Captura y el filtro |
| Bloque de comandos | Texto en monoespaciada con botón «Copiar»: configuraciones de IOS y el comando del inyector |
| Tarjeta de operación y de protocolo | Accesos y descripción de los protocolos en Inicio |
| Ventana de topología | Topología sugerida de cada protocolo |
| Estado de GNS3 | Si el servidor se comunica con GNS3 o si GNS3 rechazó el usuario o la contraseña, con «Reintentar» y «Configurar» |
| Ventana de conexión con GNS3 | URL, usuario y contraseña, con «Probar y guardar». La contraseña guardada no se muestra: aparece «Contraseña guardada (cifrada)» con «Cambiar» |
| Ventana del recorrido guiado | Título, texto, avance y botones de cada paso |
| Botón para cerrar | La X de todas las ventanas, que recibe el foco al abrirlas |

*Tabla 4.2.5. Componentes compartidos.*

## 4.2.7 Retroalimentación al usuario

La interfaz responde a cada acción con un mensaje visible. Los mensajes
de error del servidor se muestran tal cual, en español (sección 4.1.2),
porque explican qué hacer: «Inicia los nodos en GNS3: R1.» es más útil
que «Error 409».

| Situación | Respuesta de la interfaz |
|---|---|
| GNS3 no responde | Indicador en Inicio; en Captura, el mensaje de error del servidor |
| GNS3 rechaza el usuario o la contraseña | El indicador lo dice y **Configurar** lleva a la ventana de conexión |
| Guardar la conexión con GNS3 | «Conectado a GNS3 2.2.63.»; si GNS3 no responde, se guarda con aviso; si rechaza los datos, el motivo y «No se guardó nada.» |
| El proyecto está cerrado | Aviso con el botón «Abrir proyecto» |
| Captura en curso | La tabla crece con cada paquete y la barra avanza; suena un aviso al iniciar |
| Captura terminada o detenida | El indicador cambia a «Terminada» o «Detenida» y suena un aviso |
| Se perdió la conexión con el servidor durante la captura | Mensaje «Se perdió la conexión con el servidor.» |
| Filtro aún sin usar, o sin resultados | Mensajes distintos: invitar a buscar no es lo mismo que «no se encontraron capturas» |
| No hay capturas guardadas | Aviso con un botón para ir a Captura |
| Campo editado | Vista previa en 300 ms: campos recalculados, bytes marcados y problemas |
| Valor que no cabe | Error junto al campo; el paquete se marca en la lista y no se puede guardar |
| Paquete incoherente | Advertencia con su explicación; sí se puede guardar y reenviar |
| Guardado | La captura nueva, con «Abrir captura nueva»; o la lista de paquetes rechazados |
| Descargar con cambios sin guardar | Aviso de que los cambios no van incluidos |
| Inyector apagado | En la ventana de reenvío, el estado y el comando para iniciarlo |
| Reenvío o creación de topología en curso | Etapa, avance y «Cancelar»; se retoma al recargar la página |
| Texto de topología con problemas | Margen de números coloreado por gravedad y lista de problemas; clic en uno lleva a su línea |

*Tabla 4.2.6. Retroalimentación al usuario.*

**Sonidos.** Cuatro sonidos breves acompañan a los momentos
importantes: inicio y fin de una captura, captura guardada y error.
Siempre van junto con un mensaje visible, nunca en su lugar, y se pueden
silenciar desde el encabezado (la preferencia se recuerda).

**Confirmaciones.** Antes de una acción que no se puede deshacer o que
descarta trabajo, la aplicación pregunta:

- salir de Manipulación, o cambiar de captura, con cambios sin guardar;
- descartar los cambios de todos los paquetes modificados;
- borrar una captura (se avisa que también se borra su archivo y, si es
  la captura abierta, que se cerrará);
- cerrar un proyecto de GNS3 (se detienen sus nodos);
- reemplazar con una plantilla un texto de topología escrito por el
  usuario;
- cerrar el diagrama ampliado con posiciones sin guardar.

El texto de la topología y las posiciones de sus equipos se guardan en
el navegador mientras se escriben, por lo que salir de Topologías no
pierde nada y no pide confirmación.

## 4.2.8 Ayuda integrada y accesibilidad

**Recorridos guiados.** Cada vista de trabajo tiene un recorrido que
señala sus partes una por una, con un texto breve. Se inicia solo la
primera vez que el usuario entra a la vista y después desde el botón
«Recorrido guiado».

| Vista | Pasos | Qué recorre |
|---|---|---|
| Captura | 7 | Proyecto, enlace, protocolo, número de paquetes, iniciar y detener, avance |
| Manipulación | 9 | Del filtro de capturas a la vista por capas: abre el filtro, elige una captura y muestra la lista y el editor |
| Topologías | 8 | Plantillas, texto, referencia, problemas, diagrama, creación y configuración. Si el texto está vacío, carga una plantilla para tener qué mostrar |

*Tabla 4.2.7. Recorridos guiados.*

El de Manipulación avanza con el usuario: abre el filtro, espera a que
elija una captura y continúa en el editor.

**Accesibilidad.** Sin ser un objetivo del proyecto, se siguieron
prácticas que facilitan el uso con teclado y con lectores de pantalla:

- Las pestañas de capa y las tarjetas plegables siguen los patrones de
  pestañas y acordeón de WAI-ARIA (*Web Accessibility Initiative –
  Accessible Rich Internet Applications*).
- Las ventanas reciben el foco al abrirse, no dejan salir el foco con
  Tab mientras están abiertas y se cierran con Esc.
- En el diagrama ampliado, los equipos también se mueven con las
  flechas del teclado.
- Todo control con el foco del teclado lleva un borde visible.

**Tamaños de pantalla.** La aplicación está pensada para una computadora,
donde corre GNS3. Las vistas se reacomodan en pantallas más angostas (por
ejemplo, las dos columnas de Topologías pasan a una), y el menú se vuelve
desplegable.

## 4.2.9 Cambios respecto al diseño anterior

| Diseño anterior | Diseño final | Motivo |
|---|---|---|
| Inicio con dos accesos (captura y manipulación) | Tres accesos, ventana de topología por protocolo y capturas recientes | Se agregó el módulo de topologías y se buscó que el usuario supiera cómo generar cada protocolo |
| Rutas propias para exportar y reenviar (`/manipulation/export`, `/manipulation/forwarding`) | Ambas son acciones dentro de Manipulación | Las dos actúan sobre la captura abierta en Manipulación |
| Tema claro y oscuro | Solo oscuro | Se retiró en noviembre de 2026: un compañero señaló que el cambio de oscuro a claro cansaba la vista, y mantener los estilos de los dos temas se complicó conforme creció la aplicación |
| Paleta definida color por color | Colores por función (*design tokens*) | Un cambio de tono se aplica en toda la aplicación |
| Sin ayuda en la aplicación | Recorridos guiados y topologías sugeridas | La herramienta se usa sin manual |

*Tabla 4.2.8. Cambios en la interfaz respecto al reporte anterior.*

## 4.2.10 Limitaciones

- Un solo tema (oscuro).
- No se diseñó para teléfonos: el uso previsto es en la computadora
  donde corre GNS3.
- Sin cuentas de usuario: las capturas son las mismas para todos los que
  usen la aplicación en ese equipo.
- La interfaz está solo en español.
