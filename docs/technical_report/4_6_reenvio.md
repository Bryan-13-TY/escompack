# 4.6 Módulo de reenvío

El módulo de reenvío cierra el ciclo de la aplicación. Una captura,
original o editada en la manipulación, se vuelve a meter en una topología
de GNS3 por un puerto libre de cualquier nodo. Así el estudiante puede
observar qué hace la red con un paquete que él mismo modificó: si un
router descarta un paquete con TTL 1, si una PC responde a un ARP con otra
IP o si un switch aprende una MAC falsa.

```mermaid
flowchart LR
    C["Captura<br/>(original o derivada)"] --> M["Manipulación:<br/>«Reenviar a GNS3»"]
    M --> D["Elegir proyecto, nodo,<br/>puerto libre, paquetes y ritmo"]
    D --> G["Las tramas entran<br/>por ese puerto"]
    G --> O["Observar el efecto:<br/>capturar en otro enlace,<br/>consolas de los equipos"]
```

*Figura 4.6.1. Uso del reenvío.*

## 4.6.1 El problema: GNS3 no permite inyectar tramas

GNS3 no tiene una función para «meter esta trama en este puerto». Lo más
cercano es el nodo **Cloud** con un puerto de tipo UDP: un túnel que recibe
datagramas UDP y entrega su contenido, una trama Ethernet completa, en el
enlace al que está conectado. El programa de GNS3 que atiende ese túnel
(uBridge) **solo acepta datagramas que vengan de una dirección y un puerto
de origen fijos**, los que se le indican al crear el Cloud.

Aquí aparece el problema. ESCOMPack corre en un contenedor de Docker
Desktop, y Docker **cambia el puerto de origen** de los datagramas UDP que
salen de un contenedor (traducción de direcciones, NAT). uBridge recibiría
las tramas desde un puerto inesperado y las descartaría.

La solución es un programa pequeño, el **inyector**, que corre fuera de
Docker, en WSL. El servidor le entrega las tramas por TCP y el inyector
las manda por UDP desde el puerto acordado (Figura 4.6.2).

```mermaid
flowchart LR
    subgraph DOCKER["Docker Desktop"]
        B["Servidor ESCOMPack"]
    end
    subgraph WSL["WSL 2"]
        I["Inyector<br/>127.0.0.1:8765"]
    end
    subgraph LOCAL["GNS3, servidor «local» (Windows)"]
        CL["Cloud temporal<br/>ESCOMPack-reenvio<br/>escucha UDP 20500"]
    end
    subgraph VM["GNS3 VM"]
        N["Nodo elegido<br/>(puerto libre)"]
    end
    B -->|"TCP: tramas con<br/>su longitud delante"| I
    I -->|"UDP desde 31500<br/>hacia 127.0.0.1:20500"| CL
    CL ===|"enlace temporal"| N
```

*Figura 4.6.2. Camino de las tramas.*

Detalles de esta ruta:

- **El Cloud se crea en el servidor «local» de GNS3,** en Windows, y no en
  la VM. WSL 2 en modo de red *mirrored* comparte la dirección `127.0.0.1`
  con Windows, pero no alcanza la red de la VM. GNS3 se encarga de unir el
  enlace entre el Cloud (en Windows) y el nodo de destino (en la VM).
- **Puertos fijos:** el Cloud escucha en el puerto UDP 20500 y el inyector
  envía siempre desde el 31500. Por eso solo puede haber **un reenvío a la
  vez**.
- **El Cloud es temporal:** se crea al empezar el reenvío y se borra al
  terminar, junto con su enlace. El proyecto del usuario queda como estaba.

## 4.6.2 El inyector

El inyector es un servidor TCP escrito solo con la biblioteca estándar de
Python. Se arranca con `make inyector`. Como TCP entrega un flujo de bytes
sin límites entre mensajes, cada mensaje va precedido de su longitud en 4
bytes (*length-prefixed framing*, la misma técnica del formato PCAP de la
sección 4.4.5).

```text
00 00 00 12  {"action": "ping"}                      ← ¿estás en marcha?
00 00 00 1a  {"ok": true, "version": 1}             → sí, versión 1 del protocolo

00 00 00 5a  {"action": "send", "target_host": "127.0.0.1",
              "target_port": 20500, "source_port": 31500}
00 00 00 0c  {"ok": true}                            → socket UDP abierto en 31500
00 00 00 62  <trama 1, 98 bytes>                     → un datagrama UDP
00 00 00 62  <trama 2, 98 bytes>                     → otro datagrama
   …
00 00 00 00  (mensaje vacío)                         ← fin del envío
00 00 00 17  {"ok": true, "sent": 5}
```

*Figura 4.6.3. Conversación entre el servidor y el inyector: cada mensaje
empieza con su longitud en 4 bytes, en hexadecimal (0x12 = 18 bytes).*

El inyector no decide nada: no conoce GNS3, ni las capturas, ni el ritmo.
Manda cada trama en el momento en que la recibe, así que el servidor
controla los tiempos. Su registro de un reenvío real:

```text
13:06:51 Inyector escuchando en 127.0.0.1:8765 (Ctrl+C para salir)
13:06:59 ('127.0.0.1', 54268): 5 tramas de :31500 a 127.0.0.1:20500
```

## 4.6.3 Elegir el destino

La ventana de reenvío muestra los nodos del proyecto con sus puertos
Ethernet, y cuáles están libres. Ejemplo real con la topología de la
sección 4.7, con solo las dos PC encendidas:

```http
GET /api/forwarding/projects/00c1f62b-…/targets
```

| Nodo | Tipo | Encendido | Puertos libres |
|---|---|---|---|
| PC1 | VPCS | Sí | ninguno (su único puerto va al switch) |
| PC2 | VPCS | Sí | ninguno |
| R1 | Cisco 7200 | No | FastEthernet1/1, 2/0 y 2/1 |
| R2 | Cisco 7200 | No | FastEthernet1/1, 2/0 y 2/1 |
| SW1 | Switch | Sí (siempre) | Ethernet2 a Ethernet7 |

*Tabla 4.6.1. Destinos posibles.*

Solo se puede reenviar a un **puerto libre de un nodo encendido**: el
Cloud necesita un puerto donde conectarse, y un nodo apagado descartaría
las tramas. La ventana muestra deshabilitados los nodos apagados, los que
no tienen puertos libres y los puertos ocupados.

También se elige **qué paquetes** se mandan (toda la captura o una
selección como `1-3, 7`) y **con qué ritmo**:

- **Tiempos originales:** las mismas pausas que hubo entre los paquetes al
  capturarlos, gracias a las marcas de tiempo del PCAP (sección 4.4.7).
- **Intervalo fijo:** de 0 a 60 000 ms entre un paquete y el siguiente.

## 4.6.4 Validación antes de empezar

Como en el despliegue de topologías, el servidor revisa **todo** antes de
responder y solo crea el Cloud si no hay ningún problema. Los mensajes de la
Tabla 4.6.2 son respuestas reales de la API sobre la captura ICMP de 5
paquetes.

| Revisión | Pedido | Respuesta |
|---|---|---|
| Selección: paquete existente | `1-3, 9` | 422 «La captura tiene 5 paquetes; «9» se sale de ese rango.» |
| Selección: rango bien escrito | `3-1` | 422 «El rango «3-1» está al revés; escríbelo como «1-3».» |
| Selección: solo números y rangos | `1, dos` | 422 ««dos» no es un número de paquete ni un rango como «1-3».» |
| Puerto libre | SW1 Ethernet1 | 409 «SW1 Ethernet1 ya tiene un enlace. Elige un puerto libre.» |
| Nodo encendido | R1 FastEthernet1/1 | 409 «Inicia «R1» en GNS3.» |
| Inyector en marcha | — | 503 «El inyector no está en ejecución. Arráncalo con «Inyector.bat» (paquete de instalación) o con «make inyector» en WSL y vuelve a intentarlo.» |
| Un reenvío a la vez | — | 409 «Ya hay un reenvío en curso. Espera a que termine o cancélalo.» |

*Tabla 4.6.2. Revisiones previas con sus mensajes reales.*

La interfaz revisa la selección mientras el usuario escribe, con los
mismos mensajes, y antes de mostrar el formulario consulta si el inyector
está en marcha. Si no lo está, muestra el comando para arrancarlo y un
botón «Comprobar de nuevo».

## 4.6.5 Un reenvío paso a paso

```mermaid
sequenceDiagram
    autonumber
    participant V as Interfaz
    participant A as Servidor
    participant G as GNS3
    participant I as Inyector
    V->>A: POST /api/forwarding/jobs
    A->>A: valida selección, destino e inyector
    A-->>V: 202 {state: "preparing"}
    A->>G: borra Clouds temporales que hayan quedado
    A->>G: crea el Cloud, lo enlaza al puerto y lo arranca
    A->>A: espera 1 s a que uBridge abra el puerto
    A->>I: abre el envío (puertos 31500 → 20500)
    loop cada trama, en su instante
        A->>I: trama
        I->>G: datagrama UDP → Cloud → enlace → nodo
    end
    A->>I: fin del envío
    A->>G: borra el Cloud (y con él, su enlace)
    A->>A: estado final: finished
    loop cada 500 ms mientras dura
        V->>A: GET /api/forwarding/jobs/current
    end
```

*Figura 4.6.4. Secuencia de un reenvío.*

```mermaid
stateDiagram-v2
    [*] --> Preparando: 202
    Preparando --> Enviando: Cloud listo
    Enviando --> Limpiando: se mandaron todas
    Preparando --> Limpiando: falla o se cancela
    Enviando --> Limpiando: falla o se cancela
    Limpiando --> Terminado: se borró el Cloud
    Limpiando --> Fallido
    Limpiando --> Cancelado
    Terminado --> [*]
    Fallido --> [*]
    Cancelado --> [*]
```

*Figura 4.6.5. Estados de un reenvío. «Limpiando» no es un estado visible:
el estado final solo se publica después de borrar el Cloud.*

Igual que en el despliegue, el estado final se fija **después** de borrar
el Cloud. Si se publicara antes, el usuario podría lanzar otro reenvío
mientras el puerto 20500 sigue ocupado por el Cloud anterior. Si GNS3 no
deja borrarlo, el reenvío termina con un aviso y el siguiente lo borra
antes de empezar.

### Ejemplo real

Se reenvió completa la captura ICMP de 5 paquetes al puerto libre Ethernet2
de SW1, con los tiempos originales. Las marcas de tiempo de la captura,
relativas al primer paquete, eran:

| Paquete | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Instante (s) | 0.000 | 0.000 | 1.002 | 1.003 | 2.004 |

El servidor calcula el instante de cada trama a partir de ese plan y
estima la duración en 2.004 s. La interfaz consultó el avance cada 500 ms:

| Hora | Estado | Enviados |
|---|---|---|
| 13:06:53.9 | `preparing` (respuesta 202) | 0 de 5 |
| 13:06:57.9 | `sending` | 2 de 5 |
| 13:06:59.1 | `sending` | 4 de 5 |
| 13:06:59.6 | `sending` | 5 de 5 (borrando el Cloud) |
| 13:07:00.4 | `finished` | 5 de 5 |

*Tabla 4.6.3. Avance real de un reenvío.*

La preparación tomó unos 4 s: crear el Cloud, enlazarlo, arrancarlo y
esperar a que uBridge abra su puerto. El envío respetó el plan de 2 s.
Al terminar, el proyecto volvió a tener solo sus 5 nodos: el Cloud y su
enlace ya no existían.

**Precisión del ritmo.** Cada trama tiene un instante absoluto medido con
un reloj monótono desde el inicio del envío. El servidor no espera «la
pausa entre una trama y la siguiente», sino «hasta el instante de esta
trama». Así los pequeños retrasos de cada envío no se acumulan. En las
pruebas contra GNS3 real, la diferencia con el plan fue de alrededor de
1 ms.

## 4.6.6 Lo que hay que saber al reenviar

Las tramas salen **tal como están en la captura**: con sus MAC, sus IP y
sus checksums. Para el estudio es lo correcto, porque se ve exactamente lo
que se editó. Pero tiene consecuencias que conviene conocer:

- **Suplantación de MAC en un switch.** Si una captura entre PC1 y PC2 se
  reenvía a un switch de una topología con esas mismas PC, el switch
  aprende sus MAC en el puerto del Cloud y deja de entregarles su tráfico
  real hasta que la entrada expira. Las VPCS de GNS3 repiten sus MAC entre
  proyectos, así que esto ocurre aunque la captura sea de otro proyecto.
  Con un hub, o reenviando solo las tramas de un sentido, no pasa. Es,
  además, una forma práctica de mostrar en clase cómo funciona la tabla de
  direcciones de un switch.
- **Para que un equipo responda,** las IP de la captura deben ser las de la
  topología de destino. La manipulación sirve justamente para adaptarlas.
- **Un checksum incorrecto** se reenvía incorrecto: es la forma de
  observar que un router descarta el paquete. VPCS no revisa el checksum
  de IPv4, y Wireshark tampoco lo valida si no se activa en sus
  preferencias.

Para ver el efecto, se puede capturar al mismo tiempo en otro enlace desde
ESCOMPack (en otra pestaña) o revisar la consola de los equipos.

## 4.6.7 La ventana de reenvío

> **[Captura de pantalla: ventana de reenvío con el formulario]**
>
> **[Captura de pantalla: avance de un reenvío]**

Se abre con «Reenviar a GNS3» en el resumen de la captura, junto a
«Descargar PCAP». Tiene dos vistas:

- **Formulario:** estado del inyector, proyecto (con «Abrir proyecto» si
  está cerrado), nodo y puerto con un botón para recargar, paquetes y
  ritmo, y el botón «Reenviar N paquetes». Si hay cambios sin guardar,
  avisa que no van incluidos.
- **Avance:** captura, destino, duración prevista, estado, barra y
  «X de N paquetes», con «Cancelar reenvío».

Cerrar la ventana o recargar la página **no detiene** el reenvío: al
volver, la interfaz pregunta por el reenvío en curso y retoma la barra. El
botón del resumen muestra «Reenviando… X/N» mientras dura.

## 4.6.8 Limitaciones

| Limitación | Motivo |
|---|---|
| Hace falta arrancar el inyector a mano (`make inyector`) | Docker Desktop cambia el puerto de origen de los datagramas UDP; el inyector debe correr fuera de Docker |
| Un reenvío a la vez | El túnel usa puertos fijos |
| Solo a puertos libres | El Cloud necesita un puerto donde conectarse; para reenviar a un puerto ocupado hay que quitar su enlace en GNS3 |
| Solo capturas Ethernet | Todas las de ESCOMPack lo son |
| La preparación tarda unos segundos | Crear y arrancar el Cloud y esperar a que uBridge abra el puerto |
| En la máquina de desarrollo se agregó una regla del firewall de Windows para uBridge | No se ha comprobado si es indispensable; `LEEME.txt` del paquete de instalación (sección 4.1.6) explica cómo agregarla si Windows bloquea el tráfico |

*Tabla 4.6.4. Limitaciones del reenvío.*
