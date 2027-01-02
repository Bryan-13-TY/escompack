# 4.5 Módulos de manipulación y exportación

El módulo de manipulación es el centro didáctico de ESCOMPack. Permite
abrir una captura guardada, ver cada paquete separado en las cuatro capas
del modelo TCP/IP, cambiar el valor de sus campos y observar en el momento
qué consecuencias tiene el cambio en el resto del paquete. El resultado se
guarda como una captura nueva que se puede descargar (exportación) o
volver a inyectar en GNS3 (reenvío, sección 4.6).

Todos los ejemplos de esta sección son respuestas reales de la aplicación
sobre capturas hechas en GNS3.

## 4.5.1 Flujo general

```mermaid
flowchart LR
    A["Buscar capturas<br/>(protocolo, fecha)"] --> B["Abrir una captura"]
    B --> C["Elegir un paquete<br/>de la lista"]
    C --> D["Ver sus capas<br/>y campos"]
    D --> E["Cambiar un campo"]
    E --> F["Vista previa:<br/>paquete recalculado<br/>y problemas"]
    F --> E
    F --> G["Guardar"]
    G --> H[("Captura derivada<br/>(.pcap nuevo)")]
    H --> I["Descargar"]
    H --> J["Reenviar a GNS3"]
    B --> I
    B --> J
```

*Figura 4.5.1. Flujo de la manipulación.*

Una decisión de diseño atraviesa todo el módulo: **la captura original
nunca se modifica**. Cada «Guardar» crea un archivo nuevo, la *captura
derivada*, que recuerda de qué captura salió y qué paquetes cambiaron. Así
el estudiante puede experimentar sin perder la evidencia de lo que
realmente pasó por la red.

## 4.5.2 Elegir una captura

La vista abre con un filtro de capturas guardadas por protocolo y fecha.
Cada resultado tiene dos acciones: **Manipular**, que la abre, y
**Borrar**, que pide confirmación antes de borrarla (sección 4.3). La
captura abierta queda en la dirección de la página
(`/manipulation?capture=<id>`), así que recargar la página o compartir el
enlace abre la misma captura.

Los paquetes se listan de 20 en 20 con un resumen de cada uno, igual que
en la tabla de la captura:

```http
GET /api/manipulation/captures/6b32e166eacfc4c5b204f65f/packets?offset=0&limit=20
```

```json
{
  "capture_id": "6b32e166eacfc4c5b204f65f",
  "filename": "Capture_icmp_20261228_222319_a559ee0c.pcap",
  "protocol": "icmp",
  "total": 5,
  "offset": 0,
  "limit": 20,
  "packets": [
    {"number": 1, "source": "192.168.1.1", "destination": "192.168.1.2",
     "protocol": "icmp", "length": 98,
     "summary": "Ether / IP / ICMP 192.168.1.1 > 192.168.1.2 echo-request 0 / Raw"},
    {"number": 2, "source": "192.168.1.2", "destination": "192.168.1.1",
     "protocol": "icmp", "length": 98,
     "summary": "Ether / IP / ICMP 192.168.1.2 > 192.168.1.1 echo-reply 0 / Raw"}
  ]
}
```

## 4.5.3 Un paquete visto por capas

Al elegir un paquete, el servidor lo separa en las **cuatro capas del
modelo TCP/IP**. Cada capa contiene uno o más encabezados y cada
encabezado, sus campos. La Figura 4.5.2 muestra el paquete 1 de la captura
anterior, un *echo request* de 98 bytes.

```text
Bytes   0 ─ 13   14 ─ 33          34 ─ 41        42 ─ 97
       ┌────────┬─────────────────┬──────────────┬──────────────────────┐
       │Ethernet│      IPv4       │     ICMP     │        Datos         │
       │14 bytes│    20 bytes     │   8 bytes    │       56 bytes       │
       └────────┴─────────────────┴──────────────┴──────────────────────┘
Capa    Enlace   Internet          Internet       Aplicación
                                                  (Transporte: vacía)
```

*Figura 4.5.2. El paquete 1 dividido en encabezados y capas.*

| Capa | Encabezados posibles | Protocolos que se estudian ahí |
|---|---|---|
| Enlace | Ethernet, ARP | ARP |
| Internet | IPv4 (con sus opciones) y, después, ICMP, IGMP, DVMRP o PIM | ICMP, IGMP, DVMRP, PIM |
| Transporte | TCP (con sus opciones) o UDP | TCP, UDP |
| Aplicación | MSDP o datos | MSDP |

*Tabla 4.5.1. Qué encabezados aparecen en cada capa.*

ICMP, IGMP, DVMRP y PIM se muestran en la capa de Internet porque viajan
directamente sobre IP, sin un protocolo de transporte. Por eso, en el
ejemplo, la capa de transporte está vacía. Las cuatro capas siempre
aparecen, aunque alguna no tenga nada: así el estudiante ve que un ping no
usa la capa de transporte.

Cada campo trae su valor, su **tipo** (MAC, IPv4, entero, banderas o bytes
en hexadecimal) y su **modo**. Así se ven los campos reales de IPv4 de este
paquete:

| Campo | Valor | Modo | Por qué |
|---|---|---|---|
| Versión | 4 | Solo lectura | Cambiarla convertiría el paquete en otro protocolo |
| IHL | 5 | Automático | Depende de las opciones |
| DSCP/ECN (ToS) | 0 | Editable | |
| Longitud total | 84 | Automático | Depende del contenido |
| Identificación | 57702 | Editable | |
| Banderas | ninguna (RF, DF, MF) | Editable | |
| Offset de fragmento | 0 | Editable | |
| TTL | 64 | Editable | |
| Protocolo | 1 | Automático | Depende del encabezado siguiente |
| Checksum | 5615 (0x15EF) | Automático | Se calcula sobre el encabezado |
| IP origen | 192.168.1.1 | Editable | |
| IP destino | 192.168.1.2 | Editable | |

*Tabla 4.5.2. Campos de IPv4 del paquete 1.*

Cada campo llega a la interfaz con esta forma; por ejemplo, el TTL:

```json
{"key": "ttl", "label": "TTL", "kind": "uint", "mode": "editable",
 "value": 64, "consistent": true, "bits": 8}
```

`bits` es el ancho del campo, de modo que la interfaz sabe que el TTL
admite de 0 a 255 y avisa en cuanto se escribe un valor fuera de ese rango.
`consistent` indica si un campo automático tiene el valor que le
correspondería (sección 4.5.5).

## 4.5.4 Cambiar un campo

Un cambio se describe con el encabezado, el campo y el nuevo valor:

```json
{"header": "ipv4", "field": "ttl", "value": 5}
```

Con cada cambio, la interfaz pide una **vista previa**: el servidor aplica
los cambios del paquete, recalcula lo que haga falta, revisa el resultado y
lo devuelve, sin guardar nada. La respuesta trae el paquete resultante y
una lista de **problemas** de tres niveles (Tabla 4.5.3).

| Nivel | Significa | ¿Impide guardar? |
|---|---|---|
| Error | El valor no cabe en el campo o no se puede escribir. El paquete no se construye | Sí |
| Advertencia | El valor cabe, pero el paquete queda incoherente o es raro. Se aplica y se explica | No |
| Información | Explica una consecuencia del cambio, por ejemplo un checksum recalculado | No |

*Tabla 4.5.3. Niveles de los problemas.*

Las advertencias **no impiden guardar** a propósito: un objetivo del
módulo es que el estudiante pueda construir paquetes incoherentes y ver
qué hace la red con ellos. Los tres ejemplos siguientes son respuestas
reales sobre el paquete 1.

**Información: bajar el TTL de 64 a 5.**

```json
{"valid": true,
 "issues": [{"severity": "info", "code": "auto_recalculated",
             "header": "ipv4", "field": "chksum",
             "message": "chksum de ipv4 se recalculó: 5615 → 20719."}]}
```

El checksum de IPv4 es el **checksum de Internet** (RFC 1071): la suma en
complemento a uno de las palabras de 16 bits del encabezado, negada. El TTL
comparte palabra con el campo Protocolo, así que la palabra pasó de
`0x4001` a `0x0501`. La RFC 1624 da la forma de actualizar el checksum sin
recalcularlo todo, y el resultado coincide con el de la aplicación:

```text
HC' = ~(~HC + ~m + m')
    = ~(~0x15EF + ~0x4001 + 0x0501)
    = ~(0xEA10 + 0xBFFE + 0x0501)      (suma en complemento a uno)
    = ~0xAF10
    = 0x50EF = 20719
```

**Advertencia: poner como destino la misma IP de origen.**

```json
{"valid": true,
 "issues": [
   {"severity": "warning", "code": "ip_src_equals_dst",
    "header": "ipv4", "field": "dst",
    "message": "La IP origen y la destino son iguales."},
   {"severity": "info", "code": "auto_recalculated",
    "header": "ipv4", "field": "chksum",
    "message": "chksum de ipv4 se recalculó: 5615 → 5616."}]}
```

El cambio se aplica. Solo cambia la última palabra de la dirección
(`0x0102` → `0x0101`), así que el checksum de IPv4 sube en uno. El de ICMP
**no cambia**, porque, a diferencia de TCP y UDP, ICMP no incluye las
direcciones IP en su checksum (no usa pseudoencabezado).

**Error: un TTL de 300.**

```json
{"valid": false,
 "issues": [{"severity": "error", "code": "invalid_value",
             "header": "ipv4", "field": "ttl",
             "message": "El valor debe estar entre 0 y 255."}],
 "packet": null}
```

El TTL mide 8 bits; 300 no se puede escribir. No se construye el paquete y
la interfaz sigue mostrando la última vista previa válida.

La Figura 4.5.3 resume lo que hace el servidor con cada vista previa.

```mermaid
flowchart TD
    A["Paquete de la captura<br/>+ lista de cambios"] --> B["Separar en encabezados<br/>y quitar el relleno de Ethernet"]
    B --> C{"¿Cada valor cabe<br/>en su campo?"}
    C -- No --> E["Devolver solo los errores<br/>(valid: false)"]
    C -- Sí --> D["Escribir los valores"]
    D --> F["Recalcular los campos automáticos<br/>que el usuario no fijó"]
    F --> G["Construir los bytes<br/>(relleno solo si el tamaño no cambió)"]
    G --> H["Revisar reglas de cada protocolo<br/>y coherencia entre capas"]
    H --> I["Devolver paquete, bytes<br/>y problemas (valid: true)"]
```

*Figura 4.5.3. Procesamiento de una vista previa.*

## 4.5.5 Campos automáticos y «Fijar a mano»

Los campos que dependen de otros (longitudes, checksums, el campo
Protocolo de IPv4, el EtherType, el *data offset* de TCP) son
**automáticos**: se recalculan solos y la interfaz los muestra ya
actualizados. Para estudiar qué hace un equipo con un paquete dañado, el
usuario puede pulsar **«Fijar a mano»** y escribir el valor que quiera. El
servidor lo respeta y marca el paquete como incoherente. Ejemplo real con
el checksum de IPv4 fijado en 4660 (0x1234):

```json
{"header": "ipv4", "field": "chksum", "value": 4660, "manual": true}
```

```json
{"valid": true,
 "issues": [{"severity": "warning", "code": "auto_inconsistent",
             "header": "ipv4", "field": "chksum",
             "message": "Checksum de IPv4 no es el valor que se calcularía; el paquete es incoherente."}]}
```

En la vista, el campo aparece con `consistent: false`. Si se reenvía este
paquete a GNS3, el router lo descartará por checksum inválido, y eso es
justamente lo que se quiere observar.

## 4.5.6 Coherencia entre capas

Además de las reglas de cada encabezado, el servidor revisa que las capas
concuerden entre sí (Tabla 4.5.4).

| Relación | Regla |
|---|---|
| IP multicast ↔ MAC multicast | Una IP 224.0.0.0/4 debe ir a la MAC `01:00:5e` seguida de sus 23 bits bajos (RFC 1112) |
| EtherType ↔ capa de Internet | 0x0800 para IPv4, 0x0806 para ARP |
| Protocolo de IPv4 ↔ encabezado siguiente | 1 ICMP, 2 IGMP, 6 TCP, 17 UDP, 103 PIM |
| Checksum de TCP y UDP ↔ direcciones IP | Cambiar una IP recalcula el checksum de transporte (pseudoencabezado) |
| ARP ↔ Ethernet | La MAC de origen de ARP debe ser la de la trama |
| IGMP ↔ IP destino | Cada tipo de mensaje tiene su destino: consulta general → 224.0.0.1, *Leave* → 224.0.0.2, informe v3 → 224.0.0.22 |
| Puerto TCP 639 ↔ MSDP | Si cambia el puerto, la carga deja de interpretarse como MSDP |

*Tabla 4.5.4. Reglas de coherencia entre capas.*

Ejemplo real: en una consulta general de IGMP (de R1 a 224.0.0.1) se
cambia la IP destino a 224.0.0.5, el grupo de los routers OSPF.

```json
{"valid": true,
 "issues": [
   {"severity": "warning", "code": "mac_ip_multicast_mismatch",
    "header": "ethernet", "field": "dst",
    "message": "La IP destino 224.0.0.5 es multicast: su MAC debería ser 01:00:5e:00:00:05."},
   {"severity": "warning", "code": "igmp_dst_mismatch",
    "header": "ipv4", "field": "dst",
    "message": "Una consulta general se envía a 224.0.0.1."},
   {"severity": "info", "code": "auto_recalculated",
    "header": "ipv4", "field": "chksum",
    "message": "chksum de ipv4 se recalculó: 49843 → 49839."}]}
```

Un solo cambio en la capa de Internet produce una advertencia en la capa
de enlace (la MAC ya no corresponde) y otra en el propio IGMP (ese destino
no es el de una consulta general). Cada advertencia se marca en su campo, y
la pestaña de cada capa muestra un punto del color de su problema más
grave.

## 4.5.7 Opciones de IPv4 y TCP

Las opciones son la parte variable de los encabezados IPv4 y TCP. Cada
opción aparece como un encabezado más, con sus propios campos. Ejemplo
real: el SYN con el que un cliente abre una conexión HTTP lleva seis
opciones.

| Clave | Opción | Bytes | Campos |
|---|---|---|---|
| `tcp_opt0` | Tamaño máximo de segmento (MSS) | 4 | tipo 2, longitud 4, MSS 1460 |
| `tcp_opt1` | Sin operación (NOP) | 1 | tipo 1 |
| `tcp_opt2` | Sin operación (NOP) | 1 | tipo 1 |
| `tcp_opt3` | Marcas de tiempo | 10 | tipo 8, longitud 10, TSval, TSecr |
| `tcp_opt4` | Sin operación (NOP) | 1 | tipo 1 |
| `tcp_opt5` | Escala de ventana | 3 | tipo 3, longitud 3, desplazamiento 1 |

*Tabla 4.5.5. Opciones del SYN real (20 bytes; data offset = 10 palabras).*

Se pueden editar, **quitar** y **agregar al final** desde un catálogo:

- en TCP: NOP, MSS, escala de ventana, SACK permitido, SACK y marcas de
  tiempo;
- en IPv4: NOP y *Router Alert*.

Solo se ofrecen las que el paquete aún no trae, porque cada una debe
aparecer una sola vez (RFC 9293, 7323, 2018 y 2113). NOP sirve de relleno
y el protocolo permite repetirla, pero tampoco se ofrece si ya está, para
que agregar desde la interfaz nunca duplique una opción. Cuando ya no queda
ninguna por agregar, la lista y su botón se deshabilitan, y vuelven a
habilitarse al quitar una opción.

Ejemplo real: quitar las marcas de tiempo.

```json
{"header": "tcp_opt3", "action": "remove"}
```

```json
{"valid": true,
 "issues": [
   {"severity": "info", "code": "auto_recalculated", "message": "len de ipv4 se recalculó: 60 → 52."},
   {"severity": "info", "code": "auto_recalculated", "message": "chksum de ipv4 se recalculó: 16675 → 16683."},
   {"severity": "info", "code": "auto_recalculated", "message": "dataofs de tcp se recalculó: 10 → 8."},
   {"severity": "info", "code": "auto_recalculated", "message": "chksum de tcp se recalculó: 3401 → 50708."}]}
```

Las opciones restantes miden 10 bytes. Como el encabezado TCP debe medir
un múltiplo de 4 bytes, se agrega un **fin de lista** (EOL) y un byte de
relleno, y el encabezado queda en 32 bytes (8 palabras). Un solo cambio en
la capa de transporte modifica cuatro campos automáticos en dos capas, y la
respuesta los explica todos.

Las opciones conservan su clave aunque se quiten otras: `tcp_opt5` sigue
siendo la escala de ventana. Así, si en la misma vista previa se edita
también un campo de la escala de ventana, el cambio encuentra su opción
aunque haya cambiado de posición.

## 4.5.8 Protocolos editados sobre sus bytes

Ethernet, ARP, IPv4, ICMP, TCP y UDP se manejan con la biblioteca Scapy.
**IGMP, DVMRP, PIM y MSDP** se interpretan y editan directamente sobre sus
bytes, por dos motivos:

- Scapy no tiene capas para DVMRP ni MSDP;
- al reconstruir IGMP, algunas versiones de Scapy agregan a IPv4 una opción
  *Router Alert* que la trama original no traía.

Cada mensaje se describe como una lista de **secciones** (el encabezado,
cada interfaz, cada opción o cada mensaje TLV), y cada campo, por su
posición en bytes. Editar un campo es sobrescribir sus bits: lo demás no se
toca. Si el usuario no lo fija a mano, el checksum del mensaje se recalcula
con el mismo algoritmo de la RFC 1071.

**Ejemplo real: DVMRP *Neighbors 2*.** Es la respuesta de un router a la
herramienta `mrinfo`, que pregunta a un router por sus interfaces y
vecinos multicast. La aplicación la muestra así:

| Sección | Campo | Valor |
|---|---|---|
| DVMRP | Tipo (IGMP) | 19 (0x13) |
| | Código DVMRP | 6 (*Neighbors 2*) |
| | Checksum | 30623 (automático) |
| | Capacidades | PRUNE, MTRACE, A |
| | Versión | 12.4 |
| Interfaz 1 | IP local | 10.0.12.2 |
| | Métrica / umbral TTL | 1 / 0 |
| | Banderas | PIM, QUERIER |
| | Número de vecinos | 1 |
| | Vecino 1 | 10.0.12.1 |

*Tabla 4.5.6. Un mensaje DVMRP real, por secciones.*

Como no hay una especificación de RFC vigente para estos mensajes, el
formato se validó comparando capturas reales con lo que imprime `mrinfo`
en el router:

- capacidades `0x4a` = P + M + A (`[flags: PMA]`);
- versión `12.4` (la del IOS del Cisco 7200);
- banderas de interfaz `0x44` = PIM + QUERIER (`[1/0/pim/querier]`).

| Protocolo | Qué se interpreta | Ejemplos de advertencias |
|---|---|---|
| IGMP v1, v2 y v3 | Tipo, tiempo de respuesta, grupo, fuentes y registros | TTL distinto de 1, grupo que no es multicast, destino que no corresponde al tipo |
| DVMRP | Encabezado de todos los códigos; a fondo *Ask Neighbors 2* y *Neighbors 2* | *Probe* o *Report* que no van a 224.0.1.4, vecinos declarados que no caben |
| PIM | Versión y tipo; *Hello* con sus opciones (Holdtime, DR Priority, Generation ID…) | *Hello* que no va a 224.0.0.13 o con TTL distinto de 1 |
| MSDP | Mensajes TLV: *Keepalive*, *Source-Active* y *Notification* | Longitud menor de 3, TLV partido entre segmentos, número de entradas que no coincide |

*Tabla 4.5.7. Protocolos editados sobre sus bytes.*

Lo que no se permite es cambiar la **estructura** de estos mensajes:
agregar o quitar interfaces, opciones de PIM o mensajes TLV. Sí se pueden
escribir contadores y longitudes que no coincidan con el contenido, y la
aplicación lo advierte.

## 4.5.9 Fidelidad: lo que no se toca no cambia

Un editor de paquetes que reconstruye todo el paquete al guardarlo puede
alterar bytes que el usuario nunca tocó: normalizar opciones, reinterpretar
una carga UDP como DNS o descartar el relleno. En una herramienta para
estudiar protocolos eso es inaceptable, porque el estudiante vería cambios
que no hizo. Por eso el motor sigue tres reglas:

1. **Editar un campo con su propio valor devuelve exactamente los mismos
   bytes.** Una prueba automática lo comprueba campo por campo en todos los
   paquetes de una captura real de GNS3.
2. **El relleno de Ethernet no es parte de los datos.** Una trama Ethernet
   mide al menos 60 bytes (sin contar el FCS); las más cortas se completan
   con ceros. Una consulta IGMP real mide 42 bytes y viaja con 18 bytes de
   relleno. El motor separa ese
   relleno usando la longitud total de IPv4 y solo lo vuelve a poner si el
   paquete conserva su tamaño.
3. **Las opciones y los mensajes por bytes se copian tal cual** y solo se
   modifica lo editado.

## 4.5.10 Guardar: la captura derivada

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant V as Interfaz
    participant A as Servidor
    participant D as Disco y MongoDB
    U->>V: Cambia el TTL del paquete 1
    Note over V: espera 300 ms sin más cambios
    V->>A: POST .../packets/1/preview {changes}
    A-->>V: paquete recalculado + problemas
    U->>V: Cambia la IP destino del paquete 3
    V->>A: POST .../packets/3/preview {changes}
    A-->>V: paquete recalculado + problemas
    U->>V: Guardar
    V->>A: POST .../save {edits: paquetes 1 y 3}
    A->>A: vuelve a validar todos los cambios
    alt algún error
        A-->>V: 422 + errores por paquete
    else sin errores
        A->>D: escribe el .pcap derivado y su documento
        A-->>V: 201 captura derivada
        V-->>U: «Abrir captura nueva»
    end
```

*Figura 4.5.4. Vista previa y guardado.*

La interfaz espera 300 ms después del último cambio antes de pedir la
vista previa, para no mandar una petición por cada tecla. Al guardar, envía
los cambios de **todos** los paquetes editados:

```json
{"edits": [
  {"number": 1, "changes": [{"header": "ipv4", "field": "ttl", "value": 5}]},
  {"number": 3, "changes": [{"header": "ipv4", "field": "dst", "value": "192.168.1.3"}]}
]}
```

El servidor vuelve a validar todo, porque no confía en que la interfaz lo
haya hecho. Si un paquete tiene un error, responde 422 con los errores de
cada paquete, para marcarlos en la lista, y no guarda nada. Si no hay
errores, escribe un archivo nuevo con **todos** los paquetes de la
captura, los editados ya modificados, y responde:

```json
{
  "id": "6b36…",
  "filename": "Capture_icmp_20261228_222319_a559ee0c_edit_20261231_101500_3f2a.pcap",
  "protocol": "icmp",
  "packet_count": 5,
  "captured_at": "2026-12-31T10:15:00.412000",
  "source_capture_id": "6b32e166eacfc4c5b204f65f",
  "modified_packets": [1, 3]
}
```

- El nombre es el de la original más `_edit_` y la fecha y hora del
  guardado.
- `source_capture_id` enlaza con la captura de origen, y
  `modified_packets` dice qué paquetes cambiaron. Un paquete cuyo
  resultado quedó idéntico no cuenta.
- Los paquetes no editados conservan sus bytes y su marca de tiempo. Si se
  guardara sin cambios efectivos, el archivo sería idéntico bit a bit a la
  original; por eso un guardado sin cambios se rechaza.

## 4.5.11 La vista de manipulación

> **[Captura de pantalla: lista de paquetes y editor por capas]**
>
> **[Captura de pantalla: vista hexadecimal con bytes modificados]**

- **Lista de paquetes** (20 por página), con marcas para los modificados y
  para los que tienen errores.
- **Pestañas por capa:** enlace, Internet, transporte y aplicación. Cada
  pestaña lleva un punto del color del problema más grave de esa capa.
- **Tarjetas de encabezado:** cuando una capa tiene varios encabezados
  (por ejemplo TCP con seis opciones), las tarjetas se pueden plegar. Una
  tarjeta cerrada resume sus cambios y problemas.
- **Campos:** cada uno con el control que le corresponde: texto para
  direcciones y números (en decimal o `0x…`), un botón por bandera y
  un área de texto para los datos en hexadecimal. Los automáticos muestran
  «Fijar a mano».
- **Vista hexadecimal:** los bytes del paquete coloreados según la capa a
  la que pertenecen, con los bytes modificados resaltados. Es el puente
  entre los campos y lo que realmente viaja por el cable.
- **Barra de guardado:** guardar o descartar los cambios.

Si hay cambios sin guardar, la aplicación pide confirmación antes de salir
de la vista, de cambiar de captura o de cerrar la pestaña. Un recorrido
guiado de nueve pasos, del filtro a la vista por capas, se muestra la
primera vez.

## 4.5.12 Exportación

El resumen de la captura abierta tiene el botón **«Descargar PCAP»**:

```http
GET /api/manipulation/captures/6b32e166eacfc4c5b204f65f/download
```

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.tcpdump.pcap
Content-Disposition: attachment; filename="Capture_icmp_20261228_222319_a559ee0c.pcap"
```

El servidor entrega el archivo **tal como está en el disco**, sin leerlo ni
reconstruirlo, así que se descarga incluso una captura que el editor no
pudiera interpretar. El archivo se abre directamente en Wireshark para
compararlo con lo que muestra ESCOMPack.

Si hay cambios sin guardar, la descarga funciona igual pero avisa que esos
cambios no van incluidos: para exportarlos hay que guardarlos primero, y
después descargar la captura derivada.

## 4.5.13 Limitaciones

| Limitación | Motivo |
|---|---|
| No se cambia de protocolo (por ejemplo, de TCP a UDP) ni se agregan o quitan capas | Sería construir otro paquete, no manipular uno capturado |
| PIM (salvo *Hello*) y DVMRP (salvo *Ask Neighbors 2* y *Neighbors 2*) se muestran como bytes | No se han podido obtener capturas reales de los demás mensajes para validar el formato |
| MSDP no reensambla TCP | Un mensaje partido entre dos segmentos se muestra truncado y se advierte |
| *Source-Active* de MSDP solo se probó con paquetes sintéticos | Las topologías de prueba no generan ese mensaje |
| Solo se agregan opciones al final de la lista | Insertar en medio cambiaría las posiciones de las demás; agregar al final cubre los casos de estudio |

*Tabla 4.5.8. Limitaciones de la manipulación.*
