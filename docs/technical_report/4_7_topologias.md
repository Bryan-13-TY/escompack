# 4.7 Módulo de construcción de topologías

Para capturar PIM, DVMRP o MSDP hace falta una topología con routers
configurados para multicast. Armarla a mano en GNS3 implica colocar los
equipos, cablearlos y escribir la configuración de IOS de cada router: eso
toma tiempo y produce errores que no tienen que ver con el protocolo que
se quiere estudiar. Este módulo permite **describir la topología como
texto** y crearla en GNS3 ya cableada y configurada, lista para capturar.

## 4.7.1 Por qué un lenguaje

Se consideraron tres formas de construir una topología:

| Opción | Evaluación |
|---|---|
| Editor visual (arrastrar equipos y cables) | Repetiría lo que ya hace GNS3 y no resolvería la parte difícil: la configuración |
| **Lenguaje descriptivo** | El texto es breve, se puede revisar línea por línea, se valida antes de crear nada y se puede compartir |
| Delegar la creación a una IA | Útil para escribir la descripción, pero no se debe crear nada en GNS3 sin que el usuario lo revise |

*Tabla 4.7.1. Opciones consideradas.*

Se eligió el **lenguaje** como núcleo. La IA queda como una fase posterior
que **escribe el mismo lenguaje** (sección 4.7.10). Así, todo lo que
produzca pasa por la misma validación y el usuario lo revisa antes de
crearlo.

Además se decidió que:

- La topología se crea **cableada y configurada**: direcciones IP, OSPF,
  rutas estáticas y multicast (PIM, IGMP y MSDP).
- Cada creación produce un **proyecto nuevo** en GNS3; nunca se modifica un
  proyecto existente.
- Se permiten hasta **6 routers** (cada Cisco 7200 ocupa 512 MB de memoria
  en la GNS3 VM) y 40 equipos en total.

## 4.7.2 Equipos disponibles

Solo se pueden usar los equipos instalados en el GNS3 de la escuela:

| Palabra | Equipo en GNS3 | Puertos |
|---|---|---|
| `router` | Cisco 7200 con IOS 12.4 | `f0/0`, `f1/0`, `f1/1`, `f2/0`, `f2/1` (FastEthernet) |
| `switch` | Switch Ethernet de GNS3 | `e0` a `e7` |
| `hub` | Hub Ethernet de GNS3 | `e0` a `e7` |
| `pc` | PC virtual (VPCS) | `e0` |

*Tabla 4.7.2. Catálogo de equipos.*

Los puertos se pueden escribir en forma corta o larga, como en IOS: `f0/0`,
`fa0/0` o `FastEthernet0/0`.

## 4.7.3 El lenguaje

Una instrucción por línea, en cualquier orden. `#` inicia un comentario.
Las palabras clave no distinguen mayúsculas ni acentos (`topologia` y
`Topología` son iguales).

| Instrucción | Ejemplo | Qué hace |
|---|---|---|
| `topologia "Nombre"` | `topologia "Multicast"` | Nombre del proyecto en GNS3 |
| `router\|switch\|hub\|pc NOMBRES` | `pc PC1 PC2` | Declara equipos |
| `EQUIPO [PUERTO] -- EQUIPO [PUERTO]` | `R1 f0/0 -- SW1` | Un cable; sin puerto se usa el primero libre |
| `ip EQUIPO [PUERTO] DIR/PREFIJO [gw PUERTA]` | `ip PC1 192.168.1.1/24 gw 192.168.1.254` | Dirección de una interfaz y, en una PC, su puerta de enlace |
| `ruta ROUTER RED/PREFIJO via SALTO` | `ruta R1 0.0.0.0/0 via 10.0.12.2` | Ruta estática |
| `ROUTER ospf` | `R1 ospf` | OSPF (proceso 1, área 0) en todas sus interfaces con IP |
| `ROUTER multicast` | `R1 multicast` | Enrutamiento multicast y PIM en sus interfaces |
| `ROUTER igmp-join GRUPO` | `R2 igmp-join 239.1.1.1` | Une el router a un grupo multicast |
| `ROUTER msdp ROUTER` | `R1 msdp R2` | Sesión MSDP entre los dos routers (configura ambos) |

*Tabla 4.7.3. Instrucciones del lenguaje.*

El ejemplo que se usa en el resto de la sección describe dos redes locales
unidas por dos routers, con OSPF, multicast y MSDP:

```text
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

Son 26 líneas. La topología resultante (Figura 4.7.1) tiene tres redes.

```mermaid
flowchart LR
    PC1["PC1<br/>192.168.1.1"] ---|"e0 — e1"| SW1["SW1"]
    SW1 ---|"e0 — f1/0"| R1["R1<br/>OSPF · PIM"]
    R1 ---|"f0/0 — f0/0<br/>10.0.12.0/24<br/>sesión MSDP"| R2["R2<br/>OSPF · PIM<br/>grupo 239.1.1.1"]
    R2 ---|"f1/0 — e0"| PC2["PC2<br/>192.168.2.1"]
    subgraph L1["192.168.1.0/24"]
        PC1
        SW1
    end
    subgraph L2["192.168.2.0/24"]
        PC2
    end
```

*Figura 4.7.1. La topología del ejemplo.*

## 4.7.4 Del texto a GNS3

```mermaid
flowchart LR
    T["Texto"] --> P["Lectura<br/>línea por línea"]
    P --> V["Validación"]
    V --> C["Configuraciones<br/>de IOS y VPCS"]
    V --> L["Posición de<br/>cada equipo"]
    C --> R["Resultado del análisis"]
    L --> R
    V --> R
    R --> UI["Diagrama, problemas y<br/>configuraciones en pantalla"]
    R -->|"sin errores y<br/>«Crear en GNS3»"| D["Despliegue<br/>en segundo plano"]
    D --> G[("Proyecto nuevo<br/>en GNS3")]
```

*Figura 4.7.2. Del texto a la topología creada.*

El análisis (lectura, validación, configuración y posición) se ejecuta en
el servidor **mientras el usuario escribe**: la interfaz lo pide 300 ms
después de la última tecla. No toca GNS3, así que se puede experimentar
sin crear nada. Solo el botón «Crear en GNS3» inicia el despliegue.

## 4.7.5 Lectura y validación

### Lectura

Cada línea se interpreta por separado. Una línea mal escrita se reporta y
se salta, y las demás se siguen leyendo, de modo que el usuario ve todos
los problemas a la vez y no uno por uno. Si una palabra parece una errata,
se sugiere la correcta comparándola con las palabras del lenguaje:

| Línea | Mensaje |
|---|---|
| `ruoter R1` | No entiendo «ruoter». ¿Quisiste decir «router»? |

### Validación

Los problemas tienen los mismos tres niveles que en la manipulación:
**error** (no se puede crear), **advertencia** (se puede crear, pero algo
no funcionará como se espera) e **información**. Cada problema indica su
línea, y al hacer clic en él el editor salta a esa línea. Todos los
mensajes de la Tabla 4.7.4 son reales, producidos por la aplicación
sobre variantes del ejemplo.

| Regla | Nivel | Mensaje real |
|---|---|---|
| Un puerto solo admite un cable | Error | El puerto f0/0 de «R1» ya está conectado (línea 6). |
| Sin ciclos entre switches | Error | Este enlace cierra un ciclo entre switches o hubs. En GNS3 no corren STP, así que las tramas de difusión darían vueltas sin fin; quita un enlace del ciclo. |
| Una red por segmento | Error | PC1 e0 (192.168.10.1/24) comparte segmento con R1 f1/0 (192.168.1.254/24) pero está en otra red. Usa una IP de 192.168.1.0/24. |
| Ni red ni difusión | Error | 192.168.2.255 es la dirección de difusión de 192.168.2.0/24; usa una entre 192.168.2.1 y 192.168.2.254. |
| Sin IP repetidas | Error | La IP 192.168.2.254 ya es de R2 f1/0 (línea 15). |
| Puerta de enlace en la red de la PC | Error | La puerta de enlace 192.168.1.254 no es un equipo de la red 192.168.10.0/24 de PC1 e0. |
| MSDP requiere multicast | Error | MSDP une dominios multicast: agrega «R1 multicast» y «R2 multicast». |
| Cada router llega a todas las redes | Advertencia | «R1» no tiene ruta hacia 192.168.2.0/24. Agrega «R1 ospf» (también en los demás routers) o una «ruta». |
| PC sin IP | Advertencia | «PC1» no tiene IP; agrégala con «ip PC1 192.168.1.1/24 gw 192.168.1.254». |
| PC sin puerta de enlace | Información | «PC1» no tiene «gw»: solo llega a equipos de 192.168.10.0/24. |

*Tabla 4.7.4. Reglas de validación con sus mensajes.*

Tres de estas reglas necesitan algo más que revisar una línea:

**Segmentos (dominios de difusión).** Para saber qué interfaces comparten
red hay que agruparlas por segmento: un switch o un hub une todo lo que
tiene conectado, mientras que un router o una PC terminan el segmento en
cada interfaz. Los segmentos se calculan con la estructura **union-find**
(conjuntos disjuntos): cada cable une dos conjuntos. En el ejemplo:

| Segmento | Interfaces | Red |
|---|---|---|
| 1 | R1 f0/0, R2 f0/0 | 10.0.12.0/24 |
| 2 | R1 f1/0, PC1 e0 (a través de SW1) | 192.168.1.0/24 |
| 3 | R2 f1/0, PC2 e0 | 192.168.2.0/24 |

*Tabla 4.7.5. Segmentos del ejemplo.*

**Ciclos entre switches.** La misma estructura detecta los ciclos: si un
cable entre switches une dos partes que ya estaban en el mismo conjunto,
cierra un ciclo. Es un error porque los switches de GNS3 no ejecutan STP, y
un *broadcast* (por ejemplo, una solicitud ARP) circularía sin fin.

**Alcance.** Si hay más de una red, cada router debe conocerlas todas: por
estar conectado a ellas, por una ruta estática o por OSPF. Para OSPF se
recorren los routers vecinos, es decir, los que comparten un segmento y
también tienen OSPF, con una **búsqueda en anchura (BFS)**: un router
aprende las redes de todos los routers OSPF que alcanza por esa cadena de
vecinos. Si falta alguna red, la advertencia dice cuál y cómo resolverlo.
Es una advertencia y no un error, porque una topología sin rutas también
es válida para estudiar, por ejemplo, qué pasa con un ping que no tiene
ruta de regreso.

**Sugerencia de IP para una PC.** Cuando a una PC le falta su dirección,
la advertencia propone una instrucción completa que se puede copiar. La
sugerencia depende de lo que ya se sabe del segmento de la PC:

1. Si alguna interfaz del segmento ya tiene IP, se usa **la red de ese
   segmento** y la primera dirección libre en ella; la puerta de enlace es
   la IP del router del segmento.
2. Si **ninguna** interfaz del segmento tiene IP, no hay una red de
   referencia. Entonces se propone la primera red `192.168.n.0/24` que no
   se encime con las demás redes de la topología. Si en el segmento hay un
   router sin IP, se le propone la `.1` y la PC la usa como puerta de
   enlace.

Dos PC sin IP nunca reciben la misma dirección, ni dos segmentos la misma
red. En el ejemplo, si se borra la línea de PC1, la sugerencia usa la red
de R1 f1/0:

> «PC1» no tiene IP; agrégala con «ip PC1 192.168.1.1/24 gw 192.168.1.254».

Si además se borra la IP de R1 f1/0, el segmento se queda sin referencia
y la sugerencia propone una red nueva, con la IP del router incluida (en
este caso vuelve a salir 192.168.1.0/24 porque quedó libre):

> «PC1» no tiene IP; agrégala con «ip PC1 192.168.1.2/24 gw 192.168.1.1»
> (y al router, «ip R1 f1/0 192.168.1.1/24»).

Es decir, la sugerencia toma en cuenta la red solo mientras alguna
interfaz del segmento la declare.

## 4.7.6 Configuración generada

Si no hay errores, se genera la configuración de cada router (la
*startup-config* de IOS) y de cada PC. Esta es la configuración real de R2
del ejemplo:

```text
! Configuración generada por ESCOMPack
hostname R2
!
no ip domain-lookup
ip multicast-routing                         ← R2 multicast
!
interface FastEthernet0/0
 ip address 10.0.12.2 255.255.255.0          ← ip R2 f0/0 10.0.12.2/24
 ip pim sparse-dense-mode                    ← PIM en cada interfaz con IP
 ip pim query-interval 1                     ← Hello de PIM cada segundo
 ip igmp query-interval 10                   ← consulta IGMP cada 10 s
 ip igmp query-max-response-time 5
 ip igmp join-group 239.1.1.1                ← R2 igmp-join 239.1.1.1
 no shutdown
!
interface FastEthernet1/0
 ip address 192.168.2.254 255.255.255.0
 ip pim sparse-dense-mode
 ip pim query-interval 1
 ip igmp query-interval 10
 ip igmp query-max-response-time 5
 no shutdown
!
router ospf 1                                ← R2 ospf
 network 10.0.12.0 0.0.0.255 area 0          ← máscara comodín de cada red
 network 192.168.2.0 0.0.0.255 area 0
!
ip msdp peer 10.0.12.1 connect-source FastEthernet0/0   ← R1 msdp R2
!
line con 0
 privilege level 15                          ← la consola entra en R2#
 logging synchronous
!
end
```

Algunos detalles de la configuración:

- **Temporizadores cortos.** Por omisión, IOS manda un *Hello* de PIM cada
  30 s y una consulta IGMP cada 60 s. La configuración los reduce para
  que, al capturar, los mensajes aparezcan en segundos. Son los mismos
  valores que recomienda la guía de capturas del proyecto.
- **MSDP en ambos routers.** La línea `R1 msdp R2` genera la sesión en R1
  y en R2, cada uno apuntando a la IP del otro en la red que comparten.
- **Consola en modo privilegiado.** Con `privilege level 15`, el usuario
  abre la consola y ya puede ejecutar `show ip pim neighbor` o
  `show ip msdp summary` sin escribir `enable`.

La configuración de una PC virtual es más simple:

```text
set pcname PC1
ip 192.168.1.1/24 192.168.1.254
```

La vista muestra todas las configuraciones, para que el estudiante pueda
leerlas y relacionarlas con lo que escribió.

## 4.7.7 Posición de los equipos

Para que el diagrama de la vista previa y el proyecto de GNS3 se vean
iguales, el servidor calcula la posición de cada equipo con el algoritmo
**dirigido por fuerzas de Fruchterman-Reingold**:

- todos los equipos se repelen entre sí;
- cada cable atrae a los dos equipos que une;
- una «temperatura» que baja en cada iteración limita cuánto se mueven,
  hasta que el dibujo se estabiliza.

La distancia ideal entre dos equipos conectados es de 170 píxeles. El
algoritmo es **determinista**: los equipos parten de un círculo en el
orden en que se declararon y no se usan números aleatorios, así que el
mismo texto produce siempre el mismo dibujo. Posiciones reales del
ejemplo, en píxeles de GNS3:

| Equipo | x | y |
|---|---|---|
| PC1 | −451 | 45 |
| SW1 | −241 | 24 |
| R1 | 1 | 0 |
| R2 | 240 | −24 |
| PC2 | 451 | −45 |

*Tabla 4.7.6. Posiciones calculadas: los equipos quedan en línea, en el
orden de la cadena de cables.*

Si el usuario prefiere otro acomodo, puede arrastrar los equipos en el
diagrama ampliado y guardarlo. Esos equipos quedan fijos y el algoritmo
acomoda solo los demás a su alrededor.

## 4.7.8 Despliegue en GNS3

Crear la topología toma varios pasos, cada uno una petición a la API de
GNS3. Por eso se ejecuta en segundo plano, con el mismo esquema que el
reenvío: la API valida todo, responde **202** y la interfaz consulta el
avance cada 500 ms (sección 4.1.3).

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant V as Interfaz
    participant A as Servidor
    participant G as GNS3
    U->>V: «Crear en GNS3»
    V->>A: POST /api/topology-builder/deployments {text}
    A->>A: vuelve a analizar el texto
    A->>G: ¿existen las plantillas c7200, switch y VPCS?
    A->>G: lista de proyectos (para no repetir el nombre)
    A-->>V: 202 {state: "creating", total: 15}
    A->>G: crea el proyecto
    loop cada equipo
        A->>G: crea el nodo desde su plantilla, en su posición
        A->>G: escribe su configuración
    end
    loop cada cable
        A->>G: crea el enlace entre los dos puertos
    end
    A->>G: agrega la nota «Direcciones IP»
    A->>G: arranca todos los nodos
    loop cada 500 ms
        V->>A: GET .../deployments/current
        A-->>V: {state, step, done, total}
    end
    V-->>U: «Topología creada» + «Ir a Captura»
```

*Figura 4.7.3. Secuencia del despliegue.*

Durante el despliegue, la interfaz muestra el paso actual, por ejemplo
«Configurando R2…» o «Conectando R1 f0/0 con R2 f0/0…», y una barra de
avance. En el ejemplo hay 15 pasos: 5 equipos, 4 configuraciones (los
switches no llevan), 4 cables, la nota y el arranque.

```mermaid
stateDiagram-v2
    [*] --> Creando: 202
    Creando --> Arrancando: nodos, configuraciones, cables y nota listos
    Arrancando --> Terminado
    Creando --> Limpiando: falla o el usuario cancela
    Arrancando --> Limpiando: falla o el usuario cancela
    Limpiando --> Fallido: «No se pudo crear la topología.»
    Limpiando --> Cancelado: «Cancelado; no quedó nada en GNS3.»
    Terminado --> [*]
    Fallido --> [*]
    Cancelado --> [*]
```

*Figura 4.7.4. Estados de un despliegue.*

**Nunca queda un proyecto a medias.** Si algo falla o el usuario cancela,
el servidor detiene los nodos, cierra y borra el proyecto incompleto, y
**solo después** marca el despliegue como fallido o cancelado. Así, cuando
la interfaz dice «Cancelado; no quedó nada en GNS3», es cierto. Si el
borrado mismo fallara, el aviso lo dice para que el usuario borre el
proyecto a mano.

Otros detalles del despliegue:

- **Configuración antes de arrancar.** La configuración del router se
  escribe como su *startup-config* (IOS la carga de su NVRAM al encender)
  y la de la PC como su script de inicio. Por eso los equipos arrancan ya
  configurados, sin escribir comandos en sus consolas.
- **Etiquetas de puertos y nota de direcciones.** Cada cable muestra en
  GNS3 el nombre de sus puertos (`f1/0`, `e0`), y una nota a la derecha
  del dibujo lista las direcciones IP agrupadas por red. El estudiante ve
  la topología en GNS3 igual que en ESCOMPack.
- **Nombre del proyecto.** Si ya existe un proyecto con ese nombre, se
  agrega « (2)», « (3)», etc. Nunca se modifica un proyecto existente.
- **Un despliegue a la vez,** para no saturar la GNS3 VM.

**Resultado contra GNS3 real** con el ejemplo de esta sección:

- el proyecto se creó y arrancó en 3.9 s;
- después del arranque de IOS, R2 mostró la adyacencia OSPF con R1 en
  estado FULL, la red 192.168.1.0/24 aprendida por OSPF, el vecino PIM, la
  sesión MSDP en estado *Up* y el grupo 239.1.1.1;
- PC1 alcanzó a PC2 a través de los dos routers, con TTL 62 (64 menos dos
  saltos);
- cancelar a mitad de la creación borró el proyecto.

## 4.7.9 La vista de topologías

> **[Captura de pantalla: vista de Topologías con el ejemplo cargado]**
>
> **[Captura de pantalla: diagrama ampliado]**

La vista tiene dos columnas:

- **Izquierda:** el editor de texto, con números de línea coloreados según
  el problema más grave de cada línea; la lista de problemas (cada uno
  lleva a su línea) y una referencia plegable del lenguaje.
- **Derecha:** el diagrama, con el botón «Crear en GNS3» y su avance, y
  las configuraciones generadas (solo si no hay errores).

El diagrama muestra cada equipo con su icono y su nombre, el puerto en cada
extremo de los cables y la red de cada segmento. Al hacer clic en un
equipo, el editor salta a su declaración. El diagrama ampliado permite
arrastrar los equipos, hacer zoom y mostrar las IP de las interfaces.

Para empezar rápido hay cinco **plantillas**:

| Plantilla | Para estudiar |
|---|---|
| Dos VPCS | ARP, ICMP, TCP y UDP entre dos PC conectadas directamente |
| Dos routers con multicast | PIM, IGMP, MSDP y DVMRP entre dos c7200 |
| Dos LAN con OSPF | Dos redes unidas por dos routers con OSPF y multicast |
| Tres PC en un hub | Un hub repite cada trama por todos sus puertos: se ve todo el tráfico |
| Rutas estáticas | Tres routers en línea, unidos con rutas estáticas en lugar de OSPF |

*Tabla 4.7.7. Plantillas.*

Las dos primeras son las topologías que la guía de capturas usa para los
ocho protocolos. En la página de inicio, la tarjeta de cada protocolo
muestra su topología con el botón «Crear con ESCOMPack», que abre esta
vista con la plantilla ya cargada.

El texto se guarda en el navegador mientras se escribe, así que no se
pierde al cambiar de vista o recargar. Al terminar un despliegue, **«Ir a
Captura»** abre la vista de captura con el proyecto nuevo ya elegido y
sus enlaces listados. Un recorrido guiado de nueve pasos explica la vista la primera vez.

**El router c7200.** GNS3 no trae el router Cisco 7200: cada usuario crea
su plantilla con una imagen de IOS. Como la imagen es software de Cisco,
no se publica en el repositorio; el paquete de instalación local la lleva
y la vista la ofrece en el botón **«Router c7200»**, junto al selector de
plantillas. Mientras GNS3 no tenga la plantilla `c7200`, cada topología
con routers muestra este error en Problemas y no se puede crear:

> No cuentas con el router c7200 en GNS3: descárgalo con el botón junto al
> selector de plantillas y agrégalo en GNS3 (Edit > Preferences > Dynamips
> > IOS routers) con el nombre c7200. Este error se quita solo al
> agregarlo.

El análisis del texto no consulta GNS3, porque se repite en cada pausa al
escribir. La vista pregunta aparte qué plantillas faltan (al abrirse, al
volver a la ventana y cada 5 s mientras falte alguna) y suma el error a
los del texto. Así, en cuanto el usuario agrega el router, el error
desaparece sin recargar. El botón sigue disponible después, por si se
pierde la imagen.

## 4.7.10 Fase siguiente: asistente con IA

Queda especificada, pero no construida, una fase en la que el usuario
describe la topología en lenguaje natural («dos redes locales unidas por
dos routers con OSPF, y que R2 se una al grupo 239.1.1.1») y una IA
escribe el texto en el lenguaje del módulo.

```mermaid
flowchart LR
    U["Descripción en<br/>lenguaje natural"] --> S["Servidor"]
    S -->|"descripción + referencia del lenguaje<br/>+ catálogo + plantillas"| M["Modelo de IA"]
    M -->|"texto en el lenguaje"| A["Análisis y validación<br/>(los mismos de 4.7.5)"]
    A -->|"con errores<br/>(2 o 3 vueltas)"| M
    A -->|"sin errores"| B["Borrador en el editor"]
    B -->|"el usuario revisa"| C["«Crear en GNS3»"]
```

*Figura 4.7.5. Diseño del asistente con IA.*

- La IA **nunca crea nada en GNS3**: su resultado queda como borrador en el
  editor y el usuario decide si lo despliega.
- Como escribe el mismo lenguaje, todo lo que produce pasa por la misma
  validación, que garantiza que solo use los equipos instalados.
- Los errores de validación se le devuelven al modelo para que corrija su
  texto, con un máximo de 2 o 3 vueltas.
- Quedan por decidir el proveedor del modelo y quién asigna las
  direcciones IP: el modelo o el servidor, repartiendo subredes
  automáticamente.

## 4.7.11 Limitaciones

| Limitación | Motivo |
|---|---|
| Hasta 6 routers y 40 equipos | Memoria de la GNS3 VM: cada Cisco 7200 ocupa 512 MB |
| Solo los cuatro equipos del catálogo | Son los instalados en GNS3; el catálogo se amplía agregando un equipo y sus puertos |
| OSPF solo en el área 0 | Cubre los casos de la unidad de aprendizaje |
| Sin RIP | Se evaluó y se descartó: complicaba el lenguaje y la validación, y sus mensajes UDP se mezclarían con las capturas de UDP |
| No se modifica un proyecto ya creado | Para cambiarlo, se edita el texto y se crea uno nuevo |

*Tabla 4.7.8. Limitaciones del módulo.*
