# Módulo de manipulación de paquetes

Especificación del módulo que permite ver y modificar los paquetes de una
captura guardada por capas del modelo TCP/IP. Responde a la iteración 2 del
documento de reestructuración (motor de coherencia y edición de
parámetros).

**Estado:** diseño aprobado el 17 de diciembre de 2026; backend y frontend
terminados el 18 de diciembre. El motor de edición cubre Ethernet, ARP,
IPv4 (con sus opciones), ICMP, TCP (con sus opciones), UDP, IGMP, DVMRP,
PIM, MSDP y datos. Las opciones se editan, se agregan y se quitan desde
el 19 de diciembre; falta el parseo a fondo de PIM y DVMRP. Ver
[Avance](#avance).

## 1. Decisiones de diseño

| # | Decisión |
|---|---|
| 1 | Cada "Guardar cambios" crea **un PCAP derivado nuevo**, con el ID de la captura original. La captura original nunca se modifica. |
| 2 | Las **opciones** de IPv4 y TCP son editables, y se pueden quitar y agregar **al final** de la lista desde un catálogo con valores por omisión (decisiones del 19 de diciembre). |
| 3 | Los campos automáticos (checksums, longitudes…) se pueden **forzar a mano**; el paquete queda marcado como incoherente. |
| 4 | Los mensajes de **DVMRP y MSDP se parsean** campo por campo. |
| 5 | Orden de trabajo: backend primero (Ethernet, IPv4, ICMP), después los demás protocolos uno por uno. |

## 2. Representación por capas

Un paquete se entrega al frontend como cuatro capas; cada capa contiene
encabezados y cada encabezado, campos:

```
capa (link | internet | transport | application)
 └─ encabezado (ethernet, ipv4, icmp, tcp…)    offset y longitud en bytes
     └─ campo { key, label, kind, mode, value, consistent, choices, hint, bits }
```

| Capa | Encabezados | Protocolos |
|---|---|---|
| Enlace | Ethernet, ARP | ARP |
| Internet | IPv4 y, debajo, ICMP / IGMP / DVMRP / PIM | ICMP, IGMP, DVMRP, PIM |
| Transporte | TCP, UDP | TCP, UDP |
| Aplicación | MSDP o datos (`payload`) | MSDP |

Las cuatro capas siempre se devuelven, aunque alguna esté vacía.

**Tipos de campo (`kind`):** `mac`, `ipv4`, `uint` (con su ancho en bits en
`bits`, para que el frontend conozca el máximo antes de mandar el valor;
`null` en los demás tipos), `flags` (lista de nombres) y `hex`.

**Modo de un campo (`mode`):**

- `editable`: el usuario lo cambia y se conserva tal cual.
- `auto`: se recalcula solo. Para fijarlo, el cambio debe llevar
  `manual: true`.
- `readonly`: se muestra pero no se edita (p. ej. la versión de IP).

Un campo `auto` que Scapy no sabría calcular (p. ej. el EtherType de una
trama que no lleva IPv4) se trata como `editable`.

`consistent` es `false` en un campo `auto` cuyo valor no es el que se
calcularía, por ejemplo un checksum forzado.

## 3. Reglas de validación

Tres niveles; solo el primero bloquea:

| Nivel | Significa | Bloquea |
|---|---|---|
| `error` | El valor no cabe o no se puede escribir (IP mal escrita, puerto 70000, hex impar). No se construye el paquete. | Sí |
| `warning` | Es válido en bits pero el paquete es incoherente o raro. Se aplica y se explica. | No |
| `info` | Dato para entender el cambio, p. ej. "el checksum se recalculó". | No |

Cada problema trae `code`, `message`, `header` y `field`.

### 3.1 Reglas por encabezado

| Encabezado | Advertencias |
|---|---|
| Ethernet | MAC origen multicast o broadcast |
| IPv4 | TTL 0; IP origen multicast/broadcast; IP origen = destino; DF y MF a la vez; bit reservado activo; Router Alert con valor distinto de 0 |
| ICMP | tipo no asignado; código inexistente para el tipo |
| ARP | operación distinta de 1 y 2; tipos distintos de Ethernet/IPv4; MAC origen distinta de la de Ethernet o multicast; IP origen multicast/broadcast; solicitud que no va a broadcast; respuesta cuya MAC destino no es la de Ethernet |
| UDP | puerto destino 0; (informativo) checksum 0 = «sin checksum» |
| TCP | puerto 0; SYN+FIN; SYN+RST; MSS, escala de ventana o SACK permitido fuera de un SYN; escala de ventana mayor que 14. *Pendiente:* sin flags; ACK activo con ack = 0 |
| Opciones de IPv4 y TCP | tipo no asignado; longitud que no corresponde al tipo; opción truncada o sin byte de longitud; relleno distinto de cero después del fin de lista; opción repetida (salvo NOP) |
| IGMP | tipo no asignado; TTL distinto de 1; grupo no multicast; IP destino que no corresponde al tipo (consulta general → 224.0.0.1, informe → el grupo, Leave → 224.0.0.2, informe v3 → 224.0.0.22); longitud |
| DVMRP | código no asignado; Probe/Report no van a 224.0.1.4; Ask/Neighbors 2 a una IP multicast; vecinos declarados que no caben; bytes sobrantes |
| PIM | versión distinta de 2; tipo no asignado; Hello a una IP distinta de 224.0.0.13 o con TTL distinto de 1; opción con longitud inesperada, sin asignar o truncada |
| MSDP | tipo no asignado; longitud menor de 3; TLV truncado (¿viene partido?); Keepalive de longitud distinta de 3; Source-Active con n.º de entradas que no coincide o grupo no multicast |

### 3.2 Coherencia entre capas

| Relación | Regla | Estado |
|---|---|---|
| Campos automáticos | Cada campo `auto` coincide con el valor calculado (`auto_inconsistent`) | Hecho |
| IP multicast ↔ MAC multicast | `224.x.x.x` mapea a `01:00:5e:…` con los 23 bits bajos (RFC 1112) | Hecho |
| EtherType ↔ capa de Internet | `0x0800` IPv4, `0x0806` ARP | Hecho |
| `IP.proto` ↔ encabezado siguiente | 1 ICMP, 2 IGMP, 6 TCP, 17 UDP, 103 PIM | Parcial (ICMP, TCP y UDP se calculan; IGMP y PIM quedan editables) |
| Checksum TCP/UDP ↔ IP origen y destino | Cambiar una IP recalcula el checksum de transporte | Hecho |
| ARP: MAC origen ↔ Ethernet origen | Deberían ser iguales | Hecho |
| Puerto TCP 639 ↔ MSDP | Si cambia el puerto, la carga deja de interpretarse como MSDP | Hecho (la vista vuelve a «Datos») |

## 4. Campos editables por encabezado

| Encabezado | Editables | Automáticos |
|---|---|---|
| Ethernet | MAC destino, MAC origen | EtherType |
| ARP | operación, MAC y IP origen, MAC y IP destino | EtherType de la trama. Los tipos de hardware y protocolo y las longitudes son **solo lectura**: con otros valores Scapy reescribe las direcciones como texto y alteraría bytes que el usuario no tocó |
| IPv4 | ToS, ID, banderas (RF/DF/MF), offset de fragmento, TTL, IP origen, IP destino, **opciones** | IHL, longitud total, protocolo, checksum |
| ICMP | tipo, código, ID y secuencia (solo en eco), datos | checksum |
| IGMP | tipo, tiempo máximo de respuesta, grupo | checksum |
| DVMRP | código y campos de cada mensaje (§5.1) | checksum |
| PIM | tipo y opciones de Hello (§5.2) | checksum |
| TCP | puertos, seq, ack, 9 flags, ventana, urgent ptr, **opciones**, datos | data offset, checksum |
| UDP | puertos, datos | longitud, checksum |
| MSDP | mensajes TLV (§5.3) | longitud |
| Datos | contenido en hexadecimal | — |

Fuera del alcance: cambiar de protocolo (p. ej. TCP a UDP) y agregar o quitar
capas.

### 4.1 Opciones de IPv4 y TCP (`options.py`)

Las dos listas tienen el mismo formato: `0` (fin de lista) y `1` (NOP)
miden un byte; las demás llevan tipo, longitud (que incluye esos dos
bytes) y valor. Después del fin de lista, el resto es relleno en ceros.

Cada opción es una sección con su propia clave en la API (`ipv4_opt0`,
`tcp_opt3`…) y se muestra como un encabezado más de la capa, justo después
de IPv4 o de TCP. El relleno después del fin de lista es la sección
`ipv4_opt_pad` o `tcp_opt_pad`. Campos de cada opción: tipo y longitud
(editables, como en las opciones de PIM) y su valor:

- **TCP:** MSS; desplazamiento de la escala de ventana; SACK permitido (sin
  valor); bloques de SACK (bordes izquierdo y derecho); marcas de tiempo
  (TSval y TSecr). También se nombran User Timeout, TCP-AO, Multipath TCP
  y Fast Open, con su valor en hexadecimal.
- **IPv4:** Router Alert (valor de 16 bits; 0 = examinar el paquete). Record
  Route, Timestamp, Security, rutas de origen y Stream ID se nombran y su
  valor va en hexadecimal.

Una opción con una longitud que no es la de su formato, o desconocida,
muestra su valor en hexadecimal. Una longitud menor que 2 o que se sale de
la lista hace que el resto se tome como valor de esa opción (el parser
nunca se cicla).

Como en los mensajes de la §5, las opciones se editan **sobre sus bytes**:
se leen de la trama recibida y se vuelven a escribir tal cual, editadas o
no. Scapy no las vuelve a codificar porque las normaliza: no deja escribir
una longitud incoherente, cambia el relleno y descarta las que no conoce.
En IPv4 se entregan como un `Raw` dentro de la lista de opciones, y Scapy
calcula IHL y el checksum con ellas. Scapy no acepta bytes en las opciones
de TCP; se deja vacía esa lista, los bytes se ponen al inicio de la carga y
el *data offset* se escribe a partir de su tamaño (salvo que el usuario lo
haya fijado a mano). El segmento queda idéntico y Scapy calcula su
checksum.

#### Agregar y quitar opciones

Un cambio con `action` distinto de `set` cambia la estructura de la lista:

```json
{"header": "tcp_new0", "action": "add", "value": 8}
{"header": "tcp_opt3", "action": "remove"}
{"header": "tcp_new0", "field": "tsval", "value": 7}
```

- `add` agrega al final la opción de tipo `value` con sus valores por
  omisión. `header` es la clave que la identifica: `ipv4_new<n>` o
  `tcp_new<n>`, la elige el frontend. Catálogo (`OptionsSpec.addable`): en
  TCP, NOP, MSS (1460), escala de ventana (7), SACK permitido, SACK (un
  bloque en ceros) y marcas de tiempo (en ceros); en IPv4, NOP y Router
  Alert (0). La vista lo anuncia en `addable` del encabezado dueño, **sin
  las que el paquete ya trae**: cada opción va una sola vez (RFC 9293,
  7323, 2018 y 2113). NOP es relleno y el protocolo permite repetirla,
  pero tampoco se ofrece si ya está, para que agregar desde la interfaz
  nunca duplique una opción (decisión del autor, 2027-01-01); una lista con
  varias NOP sigue siendo válida. `addable` es `[]` cuando ya no queda
  ninguna (la interfaz deshabilita el select) y `null` en los encabezados
  sin lista de opciones. Como se calcula sobre la vista previa, cambia al
  agregar o quitar opciones. Agregar una que ya
  está es un error (`option_repeated`); repetirla cambiando el tipo de
  otra se aplica y se advierte (`<encabezado>_option_repeated`).
- `remove` quita una opción de la captura. El fin de lista y el relleno no
  se quitan (`option_not_removable`); la vista marca con `removable` lo que
  sí se puede quitar.
- **Claves estables.** Las opciones de la captura conservan su clave
  aunque se quiten otras (`tcp_opt3` sigue siendo las marcas de tiempo) y
  las nuevas usan la suya. Así los cambios de campo, que llegan en la misma
  lista, encuentran su opción, y el frontend compara con el valor original
  por clave. La vista resultante y sus problemas usan esas claves; el fin
  de lista que se agrega es `<encabezado>_opt_end`.
- **Orden.** Primero se aplican todas las altas y bajas, después los
  cambios de campo.
- **Lista rehecha.** Las opciones se juntan y, si no miden un múltiplo de
  4, se completa con un EOL y ceros. IHL y *data offset* se recalculan
  (son automáticos), y con ellos la longitud total y los checksums.
- Errores: opción fuera del catálogo (`option_not_addable`), clave nueva
  repetida (`duplicate_option`), clave que no existe (`header_missing`),
  más de 40 bytes de opciones (`options_too_long`) y lista mal formada
  (`options_malformed`): una opción con una longitud que no corresponde a
  lo que trae cambiaría de significado al moverse.

## 5. Mensajes parseados

IGMP, DVMRP, PIM y MSDP **no pasan por las capas de Scapy**: el motor los
interpreta directamente sobre sus bytes (módulo `messages.py`). Un mensaje
se describe como una lista de *secciones* (el encabezado, una opción, un
registro de interfaz…), cada una con *campos* ubicados por posición. Editar
un campo es sobrescribir sus bits; lo único que cambia en el paquete es lo
que el usuario tocó. Los motivos: Scapy no tiene capas para DVMRP ni MSDP,
y la versión 2.8 altera IGMP al reconstruirlo (agrega una opción Router
Alert que la trama no traía).

Los formatos se validaron con capturas reales de GNS3 (c7200, IOS 12.4) y
con la salida de `mrinfo`. Cada sección es un encabezado de la API
(`header`), por lo que las claves son dinámicas: `dvmrp_if0`, `pim_opt2`,
`msdp_tlv1`, `msdp_tlv0_e3`…

Lo que no se puede cambiar en una edición es la *estructura*: no se agregan
ni se quitan interfaces, opciones de PIM ni TLV (las opciones de IPv4 y TCP
sí, ver §4.1). Sí se pueden escribir longitudes y
contadores inconsistentes (el motor lo advierte), y el último campo de
bytes de cada mensaje (`data`) admite cambiar de tamaño.

### 5.1 IGMP (`igmp.py`)

Protocolo IP 2. v1/v2: tipo, tiempo máximo de respuesta, checksum y grupo.
v3: consulta con S, QRV, QQIC y fuentes; informe con registros de grupo.

### 5.2 DVMRP (`dvmrp.py`)

IGMP de tipo `0x13`. Código: 1 Probe, 2 Report, 3 Ask Neighbors,
4 Neighbors, 5 Ask Neighbors 2, 6 Neighbors 2, 7 Prune, 8 Graft, 9 Graft
Ack. Se interpretan a fondo los códigos 5 y 6 (los que genera `mrinfo`); los
demás muestran sus bytes.

```
13 06 779f | 00 4a 04 0c | 0a000c02 01 00 44 01 0a000c01
tipo código  reservado,     IP local, métrica, umbral, banderas,
checksum     capacidades,   n.º de vecinos, vecinos
             menor, mayor
```

| Dato | Evidencia |
|---|---|
| Capacidades `0x4a` = P + M + A | `mrinfo`: `[flags: PMA]` (P=`0x02`, M=`0x08`, A=`0x40`) |
| Versión 4 / 12 | `mrinfo`: `[version 12.4]` |
| Banderas de interfaz `0x44` = PIM + QUERIER | `mrinfo`: `[1/0/pim/querier]` |
| `L`, `G`, `S`, netmask, `TUNNEL`, `DOWN`… | Convención de mrouted; no se observaron |

### 5.3 PIM (`pim.py`)

Protocolo IP 103. Versión y tipo comparten un byte (nibbles). Se interpreta
Hello con sus opciones: Holdtime, LAN Prune Delay, DR Priority, Generation
ID y State Refresh Capable; una opción con longitud inesperada se muestra
como bytes. Los demás tipos muestran su cuerpo como bytes. El checksum
cubre todo el mensaje, salvo en el Register, donde solo cubre los primeros
8 bytes.

### 5.4 MSDP (`msdp.py`)

Segmentos TCP con puerto 639. Cada mensaje es un TLV: tipo (1 byte),
longitud (2 bytes, **incluye** la cabecera) y valor; un segmento puede traer
varios. Se interpretan Keepalive (`04 00 03`), Source-Active (con sus
entradas y el paquete encapsulado) y Notification; los demás, como bytes. El
flujo TCP no se reensambla: un TLV partido entre segmentos se muestra
truncado y se advierte. Las capturas reales solo contienen Keepalive; el
formato de Source-Active sigue la RFC 3618 y está probado con paquetes
sintéticos.

## 6. Flujo de manipulación

1. El usuario elige una captura en el filtro y pulsa **Manipular**.
2. La lista de paquetes se pagina (p. ej. 20 por página) para no congelar
   el navegador.
3. Al elegir un paquete se muestra por capas, con sus campos editables.
4. Cada edición se acumula como un cambio
   `{ header, field, value, manual }` en el frontend.
5. Con cada edición (con un retardo de unos 300 ms) el frontend pide una
   **vista previa**; el backend aplica los cambios, recalcula, valida y
   devuelve el paquete resultante y los problemas. No guarda nada.
6. **Guardar cambios** envía los cambios de todos los paquetes editados y
   el backend escribe un PCAP derivado con *todos* los paquetes de la
   captura original (los editados, ya modificados). Conserva la marca de
   tiempo de cada paquete y se indexa con el ID de la original.
7. Exportar y reenviar usan el PCAP derivado (módulos siguientes). Antes de
   reenviar se valida de nuevo y se pide confirmación si hay advertencias.

### 6.1 API

| Método y ruta | Qué hace |
|---|---|
| `GET /api/manipulation/captures/{id}/packets?offset=&limit=` | Lista de paquetes con un resumen |
| `GET /api/manipulation/captures/{id}/packets/{n}` | Un paquete por capas, con sus advertencias |
| `POST /api/manipulation/captures/{id}/packets/{n}/preview` | Aplica `changes` sin guardar |
| `POST /api/manipulation/captures/{id}/save` | Escribe el PCAP derivado (201) |
| `GET /api/manipulation/captures/{id}/download` | El archivo PCAP de la captura, byte por byte (`application/vnd.tcpdump.pcap`, `Content-Disposition: attachment`) |
| `DELETE /api/manipulation/captures/{id}` | Borra la captura (§6.3): `{id, filename, derived_updated}`; 404 si no existe |

Los paquetes se numeran **desde 1**, como en la tabla; `offset` cuenta desde
0 y la página es de 20 por omisión (máximo 100). Cuerpos:

```json
// preview
{"changes": [{"header": "ipv4", "field": "ttl", "value": 5, "manual": false}]}
// agregar y quitar opciones de IPv4 o TCP (§4.1)
{"changes": [{"header": "tcp_opt3", "action": "remove"},
             {"header": "tcp_new0", "action": "add", "value": 2}]}
// save: varios paquetes; cada número una sola vez
{"edits": [{"number": 1, "changes": [{"header": "ipv4", "field": "ttl", "value": 5}]}]}
```

Errores (todos con `detail` en español):

| Código | Cuándo |
|---|---|
| 404 | La captura no existe (id mal formado o ausente, su archivo ya no está o el índice apunta fuera de la carpeta de capturas) o el paquete no existe |
| 422 | `save` con algún cambio inválido (trae además `packets`: los errores por número de paquete; no se guarda nada), o sin ningún cambio efectivo, o PCAP que no es Ethernet |
| 500 | El archivo de la captura está corrupto o cortado |

La vista previa responde 200 aunque los cambios sean inválidos
(`valid: false`). Las advertencias nunca impiden guardar.

Respuesta de la vista previa:

```json
{
  "valid": true,
  "issues": [
    {"severity": "info", "code": "auto_recalculated", "header": "ipv4",
     "field": "chksum", "message": "chksum de ipv4 se recalculó: 26106 → 25850."}
  ],
  "packet": {"layers": [], "hex": "…"}
}
```

Con `valid: false` el cuerpo trae solo los errores y `packet: null`.

La descarga no lee ni reconstruye el archivo (`ManipulationService.file`):
entrega los bytes del disco, así que también sirve una captura que el
editor no puede abrir. El nombre es el del índice sin directorios.

### 6.2 PCAP derivado

Documento en MongoDB con los mismos campos que una captura, más:

- `source_capture_id`: ID de la captura de la que se partió (si se edita un
  derivado, es ese derivado). Solo cambia si se borra esa captura (§6.3).
- `modified_packets`: números (desde 1) de los paquetes que cambiaron en
  este guardado. Un paquete cuyo resultado queda idéntico no cuenta.

Nombre del archivo: el de la captura de origen más
`_edit_AAAAMMDD_HHMMSS_xxxx.pcap` (el sufijo anterior se quita antes de
agregar uno nuevo). `captured_at` es el momento de guardar, de modo que el
derivado aparece primero en el filtro, junto a las capturas; el listado
(`GET /api/captures/`) agrega `source_capture_id` y `modified_packets` a
estos documentos.

El archivo conserva el encabezado PCAP de la original (tipo de enlace,
precisión de las marcas de tiempo) y los bytes y la marca de tiempo de
cada paquete que no se editó; si no se edita nada, reescribir el PCAP da
el mismo archivo bit a bit. Si falla el índice, se borra el archivo
nuevo: la original sigue intacta y basta con volver a guardar. (Una
captura nueva hace lo contrario: `CaptureStorage` conserva el PCAP si
falla MongoDB, porque esos paquetes no se pueden volver a capturar, y el
error nombra el archivo.)

### 6.3 Borrado

«Borrar», junto a «Manipular» en el filtro, pide confirmación y llama a
`ManipulationService.delete`, en este orden:

1. Borra el documento: la captura deja de aparecer en la lista.
2. Actualiza las capturas derivadas de ella, que se conservan:
   `source_capture_id` pasa a `null` y `source_filename` guarda el nombre
   de la original (el listado lo devuelve).
3. Borra el archivo. Si ya no existía, no pasa nada; si no se puede
   borrar, queda en la carpeta y se registra en el log.

Así nunca queda un documento que apunte a un archivo borrado. Igual que
las demás operaciones, solo borra archivos de la carpeta de capturas. Un
reenvío en curso no se ve afectado: carga los paquetes en memoria antes
de empezar.

En la vista, la captura borrada sale de la lista sin volver a buscar y un
mensaje dice cuántas derivadas se conservan; un 404 (ya borrada, p. ej. en
otra pestaña) también la quita. Si era la captura abierta, la vista vuelve
a «Ninguna captura seleccionada» (la pregunta lo avisa, y también si tenía
cambios sin guardar).

## 7. Motor de edición

Código en `backend/app/services/packet_editor/`:

| Archivo | Contenido |
|---|---|
| `model.py` | Modelos: capas, encabezados, campos, cambios y problemas |
| `values.py` | Lectura y validación del valor de cada tipo de campo |
| `headers.py` | Catálogo de encabezados de Scapy (Ethernet, IPv4, ICMP, TCP, datos) y de mensajes por bytes |
| `messages.py` | Marco de los mensajes por bytes: `Slot`, `Section`, `MessageSpec`, checksum RFC 1071 |
| `options.py` | Opciones de IPv4 y TCP (`OptionsSpec`): parser, reglas y cómo se escriben en la capa de Scapy |
| `igmp.py`, `dvmrp.py`, `pim.py`, `msdp.py` | Parser y reglas de cada protocolo |
| `editor.py` | `PacketEditor`: `dissect`, `validate` y `apply` |

Alrededor del motor: `services/manipulation.py` (`ManipulationService`: lee la
captura, lista, prueba cambios y escribe el PCAP derivado),
`services/pcap_file.py` (lee y escribe PCAP completos),
`api/v1/routers/manipulation.py` y `schemas/manipulation.py`.

`PacketEditor.apply(raw, changes)`:

1. Diseca la trama con Scapy y le quita el relleno de Ethernet.
2. Valida y escribe cada cambio; si alguno es un error, devuelve solo los
   errores.
3. Borra los campos automáticos que el usuario no fijó, para que Scapy los
   calcule al construir.
4. Construye los bytes y devuelve el relleno solo si el tamaño no cambió.
5. Valida el resultado: reglas por encabezado y campos automáticos
   incoherentes.

La carga de TCP y UDP también se deja siempre como `Raw`, para que Scapy no
la reinterprete (p. ej. el puerto 53 como DNS) y la reconstruya alterada.
Si Scapy no puede construir un paquete con los valores pedidos, `apply`
devuelve el error `build_failed` en lugar de fallar.

Las opciones de IPv4 y TCP se leen de la trama antes de cambiar nada (su
zona depende del IHL o del *data offset* originales) y se escriben en la
capa después del paso 3, editadas o no (§4.1).

Los mensajes por bytes se editan aparte: sus cambios se escriben en un
`bytearray` de la carga, se recalcula su checksum (si el usuario no lo fijó)
y se vuelve a colocar en la carga. Al diseccionar, la carga de IGMP, DVMRP
y PIM se deja siempre como `Raw` para que Scapy no la reinterprete.

Para agregar un protocolo basado en Scapy se declara su `HeaderSpec` en
`headers.py`; para uno por bytes, su `MessageSpec` en un módulo propio. El
motor no cambia.

## 8. Pruebas

- **Fidelidad bit a bit:** reescribir un campo con su propio valor en cada
  paquete IP de `tests/data/captura_gns3.pcap` devuelve exactamente los
  mismos bytes.
- Valores válidos e inválidos por tipo de campo.
- Campos automáticos: recalculo, modo manual y marca de incoherencia.
- Relleno de Ethernet: se conserva o se descarta según el tamaño.
- Cada advertencia de §3.1 con un paquete que la provoca.
- Mensajes por bytes (`tests/test_packet_editor_messages.py`): los bytes de
  DVMRP, PIM y MSDP son los capturados; reescribir un campo con su valor
  conserva la trama; el checksum del mensaje y el de TCP se recalculan;
  mensajes truncados no rompen el parser; las reglas de §3.1 de cada
  protocolo. Las pruebas pasan con Scapy 2.7.0 (fijada en el proyecto) y
  con 2.8.
- Opciones (`tests/test_packet_editor_options.py`): SYN reales de VPCS y de
  un c7200, un FIN con marcas de tiempo y una trama con Router Alert. Cada
  opción es una sección con su posición; reescribir cada campo con su
  valor conserva la trama; editar otro campo de TCP conserva las opciones;
  editar la MSS cambia solo sus 2 bytes y el checksum; el *data offset*
  manual se respeta; las opciones sobreviven a la edición de MSDP; cada
  regla con un paquete que la provoca; opciones mal formadas no ciclan el
  parser. Agregar y quitar: catálogo y `removable` en la vista; claves
  estables al quitar; relleno y EOL rehechos; IHL, *data offset*, longitud
  y checksums recalculados; cambios de campo sobre una opción nueva; cada
  error de §4.1. Pasan con Scapy 2.7.0 y 2.8.
- Ancho en bits: todo campo `uint` trae `bits` y su valor cabe en él; los
  demás tipos no lo traen; el máximo se acepta y uno más es `invalid_value`.
- Frontend: no tiene pruebas automáticas en el repositorio. Se probó en el
  navegador y montando la pantalla en jsdom contra el backend real (ver
  `docs/cambios_2026-12-18.md`).

## 9. Frontend

Código en `frontend/src/pages/PackageManipulation/`. La captura elegida
vive en la URL (`/manipulation?capture=<id>`).

```
PackageManipulation        captura de la URL, filtro, confirmación al cambiar de captura, recorrido guiado
 ├─ ManipulationHeader     «Recorrido guiado» y «Buscar capturas»
 ├─ ManipulationModal      filtro de capturas guardadas
 ├─ ManipulationTour       Joyride controlado (pasos en tourSteps.js)
 └─ ManipulationWorkspace  (key = ID de la captura: cambiar de captura reinicia todo)
     ├─ SaveResult / SaveBar
     ├─ PacketList         20 paquetes por página, marcas de modificado y con errores
     └─ PacketEditor       pestañas por capa, barra de estado, «Ver hexadecimal»
         ├─ LayerTabs      patrón de pestañas de WAI-ARIA, punto de gravedad por capa
         ├─ HeaderCard → FieldRow → FieldInput | FieldValue
         ├─ IssueList
         └─ HexView
```

| Hook | Qué hace |
|---|---|
| `useApiGet` | GET que se repite al cambiar la URL y cancela la petición anterior (`AbortController`); conserva la respuesta anterior para no parpadear |
| `usePacketEdits` | Cambios por número de paquete. Volver al valor original quita el cambio, salvo que fije a mano un campo automático. También agrega, quita y restaura opciones de IPv4 y TCP (`#option` en la clave del cambio) |
| `usePacketPreview` | Pide la vista previa 300 ms después de la última edición (*debounce*) con todos los cambios del paquete; recuerda la última vista válida y qué paquetes tienen errores |
| `useSaveCapture` | `POST .../save`; si responde 422, devuelve los paquetes rechazados (`packets`) |
| `useDownloadCapture` | `GET .../download` con axios (`responseType: 'blob'`) y un enlace temporal con `download`; así un error del servidor se muestra en la vista en lugar de descargarse como JSON |
| `useLeaveConfirmation` | Con cambios sin guardar, detiene con `useBlocker` toda navegación a otra vista o a otra captura y pregunta con `window.confirm` |
| `useManipulationTour` | Recorrido guiado: se inicia solo la primera vez (`escompack.manipulationTourSeen` en `localStorage`) y después con «Recorrido guiado»; lleva el paso (`stepIndex`) y decide cuándo se ve el filtro |

Cómo se muestra un paquete:

- Sin cambios, el de la captura. Con cambios, el de la vista previa (campos
  automáticos ya recalculados); si la vista previa tiene errores, la última
  válida, para que la estructura no salte.
- Cada campo según su `kind`: texto para `mac`, `ipv4` y `uint` (decimal o
  `0x…`; con `bits` se valida el rango al instante), chips para `flags` y
  área de texto para `hex`. Un campo `auto` se muestra recalculado y se
  vuelve editable con «Fijar a mano» (`manual: true`).
- Los problemas se ubican por `header` y `field`: borde del campo, punto en
  la pestaña de su capa y la lista de problemas.
- En una capa con dos encabezados o más (p. ej. TCP y sus seis opciones)
  las tarjetas son plegables, con «Expandir todo» y «Contraer todo».
  Empiezan abiertos el primer encabezado de la capa y los que tienen
  cambios, errores o advertencias. Cerrada, una tarjeta resume sus campos,
  cambios y problemas; sus campos se ocultan sin desmontarse. Lo que el
  usuario abre o cierra se olvida al cambiar de paquete (`HeaderList` se
  monta con el número del paquete como `key`).
- Cada opción de IPv4 o TCP que se puede quitar tiene «Quitar»; las
  agregadas llevan la marca «nueva». Debajo de la última opción,
  `OptionControls` ofrece el catálogo («Agregar al final») y la lista de
  opciones quitadas con «Restaurar».
- La vista hexadecimal colorea cada byte por la capa del encabezado que lo
  contiene (el más chico si dos se enciman), usando `offset` y `length`, y
  marca los bytes distintos de la captura original.

Al guardar, los cambios se quitan de la vista (ya están en el derivado) y se
ofrece abrirlo. «Descargar PCAP», en el resumen de la captura, baja el
archivo guardado; con cambios sin guardar descarga igual y avisa que no van
incluidos (el aviso se quita al guardar o descartar). «Reenviar a GNS3»,
a su lado, abre la ventana del reenvío (ver
[forwarding_module.md](forwarding_module.md)); mientras hay uno en curso
el botón muestra «Reenviando… X/N». Con cambios sin guardar se pide confirmación:

- al cerrar o recargar la pestaña (`beforeunload`, en el workspace);
- al elegir otra captura en el filtro;
- al salir por los enlaces del header o con «Atrás» y «Adelante» del
  navegador, y al cambiar `?capture=` en la URL (`useLeaveConfirmation`).

### 9.1 Recorrido guiado

Nueve pasos con React Joyride, desde el filtro hasta la vista por capas:
bienvenida, «Buscar capturas», formulario del filtro, resultados, lista de
paquetes, pestañas de capa, tarjetas de encabezados, vista hexadecimal (y
problemas) y guardado. Cada paso señala un elemento con
`data-tour="manipulation-..."`.

Como cruza dos pantallas, es un recorrido **controlado** (`stepIndex`):

- Mientras corre, el recorrido decide si se ve el filtro: solo en sus pasos
  del formulario y de los resultados (`FILTER_STEPS`). Al terminar o
  saltarlo, el filtro vuelve a lo que estaba (abierto si no hay captura).
- En los resultados, «Manipular» abre la captura elegida y el recorrido
  sigue en el área de trabajo (`captureOpened`); «Siguiente» abre la
  primera de los resultados (el filtro las reporta con
  `onResultsChange`). Sin capturas, «Siguiente» termina el recorrido. Si
  hay cambios sin guardar y el usuario no quiere descartarlos, sigue con
  la captura abierta.
- Los pasos del área de trabajo esperan hasta 5 s a que la captura y el
  paquete carguen (`targetWaitTimeout`); un elemento que no aparece se
  salta en la misma dirección.
- Esc termina el recorrido (en el filtro, también cierra la ventana).

La ventana de cada paso (`components/TourTooltip.jsx`), las opciones de
Joyride (`utils/tourConfig.js`) y la marca de «ya visto»
(`utils/tourStorage.js`) son las mismas que usa el recorrido de captura.

### 9.2 Router de datos

`useBlocker` solo funciona con un router de datos, por eso `App.jsx` usa
`createBrowserRouter` con las rutas de `src/routes.jsx`. Elegir otra
captura en el filtro ya pregunta por su cuenta y navega con el estado
`{ leaveConfirmed: true }`, para no preguntar dos veces. Cambiar otro
parámetro de la URL sin cambiar de captura no pregunta.

## Avance

| Parte | Estado |
|---|---|
| Motor: Ethernet, IPv4, ICMP, datos | Hecho (41 pruebas) |
| TCP, UDP y ARP (encabezados) | Hecho (18 pruebas de ARP y UDP) |
| IGMP v1/v2/v3, DVMRP (códigos 5 y 6), PIM Hello, MSDP (Keepalive, SA, Notification) | Hecho (82 pruebas) |
| Endpoints de la §6.1 y guardado del PCAP derivado | Hecho (40 pruebas) |
| Ancho en bits de los enteros (`bits`) | Hecho (14 pruebas) |
| PIM (Join/Prune, Assert, Register…) y DVMRP (Probe, Report, Prune, Graft) a fondo | Pendiente (hoy, como bytes; faltan capturas) |
| Opciones de IPv4 y TCP: ver y editar las que trae el paquete | Hecho (29 pruebas) |
| Opciones de IPv4 y TCP: agregar y quitar | Hecho (22 pruebas) |
| Frontend: lista, vista por capas, edición con vista previa, guardado y vista hexadecimal (§9) | Hecho |
| Recorrido guiado del filtro a la vista por capas (§9.1) | Hecho |
| Descarga del PCAP de una captura (§6.1) | Hecho (9 pruebas) |
| Reenvío a GNS3 desde el resumen de la captura | Hecho; módulo aparte: [forwarding_module.md](forwarding_module.md) |
