# Guía de estudio de los protocolos de ESCOMPack

Esta guía explica, protocolo por protocolo, **qué significa cada campo** que
muestra la vista de Manipulación y **por qué** la aplicación da cada
advertencia. Sirve para estudiar los encabezados y para defender las
decisiones de la aplicación.

Cada protocolo tiene el mismo orden:

1. **Para qué sirve** y en qué norma (RFC) se define.
2. **Dónde viaja:** qué lo identifica dentro del paquete.
3. **Encabezado:** el dibujo de sus bits, como en las RFC.
4. **Campos en ESCOMPack:** cada campo con su nombre en la aplicación, su
   tamaño, qué significa y si se puede editar.
5. **Validaciones:** qué revisa la aplicación y por qué.
6. **Ejemplo real:** un paquete capturado en las topologías de la
   [guía de topologías](CAPTURE_TOPOLOGIES_GUIDE.md), byte por byte.

Los valores en hexadecimal llevan el prefijo `0x` (`0x0800`) o se escriben
como bytes separados (`08 00`). Todos los campos de varios bytes van en
**orden de red** (*big-endian*): el byte más significativo primero.

## Índice

- [1. Conceptos generales](#1-conceptos-generales)
- [2. Ethernet II](#2-ethernet-ii)
- [3. ARP](#3-arp)
- [4. IPv4](#4-ipv4)
- [5. ICMP](#5-icmp)
- [6. IGMP](#6-igmp)
- [7. DVMRP](#7-dvmrp)
- [8. PIM](#8-pim)
- [9. TCP](#9-tcp)
- [10. UDP](#10-udp)
- [11. MSDP](#11-msdp)
- [12. Datos](#12-datos)
- [13. Coherencia entre capas](#13-coherencia-entre-capas)
- [14. Preguntas para la defensa](#14-preguntas-para-la-defensa)

---

## 1. Conceptos generales

### 1.1 Modelo TCP/IP y encapsulamiento

Cada capa agrega su encabezado delante de los datos de la capa de arriba.
El receptor los quita en orden inverso. ESCOMPack muestra un paquete
dividido en las cuatro capas del modelo TCP/IP:

| Capa | Unidad | Encabezados en ESCOMPack | Qué resuelve |
|---|---|---|---|
| Enlace | Trama | Ethernet, ARP | Entregar dentro de la misma red física, por dirección MAC |
| Internet | Paquete (datagrama) | IPv4 y, encima, ICMP, IGMP, DVMRP o PIM | Llevar el paquete de una red a otra, por dirección IP |
| Transporte | Segmento (TCP) o datagrama (UDP) | TCP, UDP | Comunicar procesos, por número de puerto |
| Aplicación | Mensaje | MSDP o datos | Lo que intercambian las aplicaciones |

ICMP, IGMP, DVMRP y PIM viajan **directamente sobre IP**, sin TCP ni UDP.
Por eso la aplicación los coloca en la capa de **Internet**: son protocolos
de control de la propia capa de red. MSDP, en cambio, viaja sobre TCP y por
eso está en **Aplicación**.

Cada capa indica qué protocolo lleva encima:

```
Ethernet ── EtherType ──► 0x0800 IPv4 · 0x0806 ARP
IPv4 ────── Protocolo ──► 1 ICMP · 2 IGMP (y DVMRP) · 6 TCP · 17 UDP · 103 PIM
TCP/UDP ─── Puerto ─────► 639 MSDP · otros = datos
IGMP ────── Tipo ───────► 0x13 = DVMRP
```

### 1.2 Cómo representa ESCOMPack un paquete

```
capa (enlace | internet | transporte | aplicación)
 └─ encabezado (Ethernet, IPv4, una opción de PIM…)   posición y tamaño en bytes
     └─ campo { tipo, modo, valor, coherente, nombre del valor, bits }
```

**Tipo de campo** (decide cómo se escribe):

| Tipo | Ejemplo | Cómo se escribe |
|---|---|---|
| MAC | `ca:01:08:f8:00:00` | Seis pares hexadecimales |
| IPv4 | `10.0.12.1` | Cuatro números de 0 a 255 |
| Entero (`uint`) | TTL `64` | Decimal o `0x…`, entre 0 y 2<sup>bits</sup> − 1 |
| Banderas | `DF`, `SYN` | Se activan y desactivan |
| Hexadecimal | `08 09 0a 0b` | Bytes; los espacios se ignoran |

**Modo del campo** (qué puede hacer el usuario):

| Modo | Significa | Ejemplos |
|---|---|---|
| Editable | El usuario lo cambia y se conserva tal cual | TTL, direcciones, puertos |
| Automático | Se calcula a partir del resto del paquete. Se puede **fijar a mano**, y entonces el paquete queda marcado como incoherente | Longitudes, checksums, EtherType, IHL |
| Solo lectura | Se muestra pero no se edita | Versión de IP, tipos de ARP |

**Niveles de problema:**

| Nivel | Significa | ¿Impide guardar? | Ejemplo |
|---|---|---|---|
| Error | El valor no cabe en el campo o no tiene el formato. No se puede construir el paquete | Sí | IP `300.1.1.1`, TTL `256` |
| Advertencia | El paquete se puede construir, pero es incoherente o raro. Se aplica y se explica | No | TTL 0, MAC de origen broadcast |
| Información | Explica qué hizo la aplicación | No | «chksum de ipv4 se recalculó: 48664 → 47640» |

> **Idea clave para la defensa:** un error es algo que **no se puede
> escribir** en los bits del campo. Una advertencia es algo que **sí se
> puede escribir** pero que un equipo real descartaría o trataría de forma
> especial. ESCOMPack deja mandar paquetes incoherentes a propósito porque
> es una herramienta para aprender: ver qué pasa con un paquete mal formado
> también enseña.

### 1.3 El checksum de Internet (RFC 1071)

IPv4, ICMP, IGMP, DVMRP, PIM, TCP y UDP usan el mismo algoritmo para
detectar errores:

1. Se divide el encabezado (o el mensaje) en palabras de 16 bits. El campo
   del checksum se toma como `0000`.
2. Se suman todas las palabras en **complemento a uno**: el acarreo que
   pasa de 16 bits se vuelve a sumar abajo.
3. El checksum es el **complemento a uno** del resultado (se invierten
   todos los bits).

El receptor suma todo, incluido el checksum, y debe obtener `0xffff`.

**Ejemplo con un IGMP real** (`11 32 eecd 00000000`, una consulta
general):

```
  0x1132   tipo y tiempo máximo de respuesta
+ 0x0000   checksum (se toma como 0)
+ 0x0000   grupo, primera mitad
+ 0x0000   grupo, segunda mitad
= 0x1132
complemento a uno: ~0x1132 = 0xeecd   ← el checksum capturado
```

**Ejemplo con la cabecera IPv4 de ese paquete**
(`45c0 001c 05df 0000 0102 ____ 0a00 0c01 e000 0001`):

```
45c0 + 001c + 05df + 0000 + 0102 + 0a00 + 0c01 + e000 + 0001 = 0x142bf
el acarreo (0x1) se suma abajo:  0x42bf + 0x1 = 0x42c0
complemento a uno: ~0x42c0 = 0xbd3f   ← el checksum capturado
```

Qué cubre cada checksum:

| Protocolo | Cubre |
|---|---|
| IPv4 | Solo la cabecera IP (no los datos) |
| ICMP, IGMP, DVMRP | Todo el mensaje |
| PIM | Todo el mensaje, salvo en el Register, donde solo los primeros 8 bytes |
| TCP, UDP | Un **pseudo-encabezado** (IP origen, IP destino, protocolo y longitud) más todo el segmento |

Por el pseudo-encabezado, **cambiar una IP cambia el checksum de TCP o de
UDP**, aunque esos encabezados no tengan campos de IP. ESCOMPack lo
recalcula y lo informa.

### 1.4 Direcciones multicast y su MAC (RFC 1112)

Las IP de **224.0.0.0 a 239.255.255.255** (clase D) son multicast: un
paquete llega a todos los miembros de un grupo. En Ethernet, la MAC destino
de un paquete multicast se calcula así:

```
MAC = 01:00:5e + los 23 bits más bajos de la IP
224.0.0.13  →  bits bajos 0.0.13  →  01:00:5e:00:00:0d
239.1.1.1   →  bits bajos 1.1.1   →  01:00:5e:01:01:01
```

Solo caben 23 bits porque la IEEE asignó a la IANA medio bloque de
direcciones (`01:00:5e:00:00:00` a `01:00:5e:7f:ff:ff`). Se pierden 5 bits
de la IP, así que **32 grupos distintos comparten la misma MAC**.

Direcciones multicast que aparecen en la guía:

| Dirección | Quién la escucha |
|---|---|
| 224.0.0.1 | Todos los equipos de la red (consulta general de IGMP) |
| 224.0.0.2 | Todos los routers (IGMP Leave) |
| 224.0.0.13 | Todos los routers PIM (Hello) |
| 224.0.0.22 | Routers que entienden IGMPv3 (Report v3) |
| 224.0.1.4 | Routers DVMRP (Probe y Report) |

Las direcciones **224.0.0.x** son de enlace local: un router nunca las
reenvía. Por eso los protocolos que las usan mandan sus paquetes con
**TTL 1**.

### 1.5 Relleno de Ethernet

Una trama Ethernet mide al menos **64 bytes** con su FCS (60 sin él). Si
los datos son más cortos, la tarjeta agrega **relleno** (bytes en cero).
El relleno **no** forma parte del paquete IP: la longitud total de IP dice
dónde termina el paquete de verdad.

ESCOMPack quita el relleno antes de editar y solo lo vuelve a poner si el
paquete conservó su tamaño. En la vista hexadecimal el relleno sale gris,
sin encabezado.

---

## 2. Ethernet II

**Para qué sirve:** entregar una trama a otro equipo de la **misma red
física**, por su dirección MAC. Norma: IEEE 802.3 (formato Ethernet II, o
DIX).

**Dónde viaja:** es lo primero de la trama. En la aplicación está en la
capa de **Enlace**.

```
 0               6              12     14
+---------------+---------------+------+------------------------------
| MAC destino   | MAC origen    | Tipo | datos (46 a 1500 bytes) ...
|   6 bytes     |   6 bytes     |  2   |
+---------------+---------------+------+------------------------------
```

| Campo en la app | Tamaño | Qué significa | Modo |
|---|---|---|---|
| MAC destino | 48 bits | A quién va la trama. `ff:ff:ff:ff:ff:ff` es broadcast; si el primer byte es impar (bit I/G = 1), es multicast | Editable |
| MAC origen | 48 bits | Quién la manda. Siempre es una MAC individual (unicast) | Editable |
| EtherType | 16 bits | Qué protocolo va dentro: `0x0800` IPv4, `0x0806` ARP | Automático; editable si la trama no lleva IPv4 ni ARP |

**Validaciones**

| Código | Qué revisa | Por qué |
|---|---|---|
| `eth_src_multicast` | La MAC origen es multicast o broadcast | Una tarjeta de red tiene una sola MAC individual; nunca envía desde una dirección de grupo |

Las validaciones que relacionan la MAC con la IP están en
[Coherencia entre capas](#13-coherencia-entre-capas).

**Ejemplo real** (eco ICMP entre las VPCS PC1 y PC2):

```
00 50 79 66 68 01 | 00 50 79 66 68 00 | 08 00
MAC destino (PC2)   MAC origen (PC1)    IPv4
```

`00:50:79` es el prefijo que usa VPCS para sus MAC virtuales; `ca:01:…` y
`ca:02:…` son las MAC de los routers c7200 en GNS3.

---

## 3. ARP

**Para qué sirve:** averiguar la **MAC** que corresponde a una **IP** de la
misma red. Sin ARP, IP no sabría a qué MAC mandar la trama. Norma:
RFC 826.

**Dónde viaja:** directamente dentro de Ethernet, con EtherType `0x0806`
(no usa IP). En la aplicación está en la capa de **Enlace**.

Flujo: PC1 pregunta por **broadcast** «¿quién tiene 10.0.0.3?» (solicitud,
operación 1). El dueño contesta **solo a PC1** con su MAC (respuesta,
operación 2).

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-------------------------------+-------------------------------+
|       Tipo de hardware        |       Tipo de protocolo       |
+---------------+---------------+-------------------------------+
| Long. de MAC  | Long. de IP   |           Operación           |
+---------------+---------------+-------------------------------+
|               MAC origen (6 bytes) ...                        |
+                               +-------------------------------+
|                               |   IP origen (4 bytes) ...     |
+-------------------------------+-------------------------------+
|   ... IP origen               |   MAC destino (6 bytes) ...   |
+-------------------------------+                               +
|                                                               |
+---------------------------------------------------------------+
|                    IP destino (4 bytes)                       |
+---------------------------------------------------------------+
```

| Campo en la app | Tamaño | Qué significa | Modo |
|---|---|---|---|
| Tipo de hardware | 16 bits | Tipo de red: 1 = Ethernet | Solo lectura |
| Tipo de protocolo | 16 bits | Qué dirección se resuelve: `0x0800` = IPv4 | Solo lectura |
| Longitud de MAC | 8 bits | Bytes de la dirección de hardware: 6 | Solo lectura |
| Longitud de IP | 8 bits | Bytes de la dirección de protocolo: 4 | Solo lectura |
| Operación | 16 bits | 1 = solicitud, 2 = respuesta | Editable |
| MAC origen | 48 bits | MAC de quien manda el mensaje ARP | Editable |
| IP origen | 32 bits | IP de quien lo manda | Editable |
| MAC destino | 48 bits | En una solicitud se desconoce (suele ir en ceros); en una respuesta, la MAC de quien preguntó | Editable |
| IP destino | 32 bits | La IP por la que se pregunta, o la de quien preguntó | Editable |

> **¿Por qué los cuatro primeros son solo lectura?** Las longitudes dicen
> cuántos bytes miden las direcciones. Si cambiaran, Scapy ya no sabría
> leer las direcciones como MAC e IP y las reescribiría como texto,
> alterando bytes que el usuario no tocó.

**Validaciones**

| Código | Qué revisa | Por qué |
|---|---|---|
| `arp_unknown_op` | La operación no es 1 ni 2 | Son las únicas de ARP; otros valores son de RARP u otros usos |
| `arp_unsupported_types` | Tipos distintos de Ethernet (1) e IPv4 (`0x0800`) | La aplicación solo interpreta ARP sobre Ethernet para IPv4 |
| `arp_mac_mismatch` | La MAC origen de ARP no es la MAC origen de Ethernet | Normalmente el equipo pone su propia MAC en los dos sitios; si no coinciden, es típico de un ataque de suplantación (ARP *spoofing*) |
| `arp_hwsrc_multicast` | La MAC origen de ARP es multicast o broadcast | Nadie tiene una MAC de grupo como dirección propia |
| `arp_psrc_not_unicast` | La IP origen es multicast o broadcast | Igual: no puede ser la dirección de un equipo |
| `arp_request_not_broadcast` | Una solicitud no va a `ff:ff:ff:ff:ff:ff` en Ethernet | Quien pregunta no conoce la MAC del otro; por eso pregunta a todos |
| `arp_reply_dst_mismatch` | En una respuesta, la MAC destino de ARP no es la MAC destino de Ethernet | La respuesta va dirigida a quien preguntó, en las dos capas |

**Ejemplo real** (PC1 pregunta por 10.0.0.3):

```
ff ff ff ff ff ff | 00 50 79 66 68 00 | 08 06      Ethernet: a broadcast, ARP
00 01 | 08 00 | 06 | 04 | 00 01                    Ethernet, IPv4, 6, 4, solicitud
00 50 79 66 68 00 | 0a 00 00 01                    MAC e IP de PC1 (10.0.0.1)
ff ff ff ff ff ff | 0a 00 00 03                    MAC desconocida, IP buscada (10.0.0.3)
00 00 00 …                                         relleno de Ethernet
```

VPCS pone la MAC destino de ARP en `ff:ff:ff:ff:ff:ff` en vez de ceros;
la RFC no exige un valor, así que no se advierte.

---

## 4. IPv4

**Para qué sirve:** llevar un paquete de una red a otra a través de
routers, con direcciones IP. No garantiza la entrega ni el orden. Norma:
RFC 791.

**Dónde viaja:** dentro de Ethernet con EtherType `0x0800`. En la
aplicación está en la capa de **Internet**.

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-------+-------+-----------+---+-------------------------------+
|Versión|  IHL  |   DSCP    |ECN|        Longitud total         |
+-------+-------+-----------+---+-----+-------------------------+
|        Identificación         |R|D|M|   Offset de fragmento   |
+---------------+---------------+-----+-------------------------+
|      TTL      |   Protocolo   |           Checksum            |
+---------------+---------------+-------------------------------+
|                          IP origen                            |
+---------------------------------------------------------------+
|                          IP destino                           |
+---------------------------------------------------------------+
|                   Opciones (si IHL > 5) ...                   |
+---------------------------------------------------------------+
```

| Campo en la app | Tamaño | Qué significa | Modo |
|---|---|---|---|
| Versión | 4 bits | Siempre 4 | Solo lectura |
| IHL | 4 bits | Largo de la cabecera en **palabras de 32 bits**: 5 = 20 bytes sin opciones, máximo 15 = 60 bytes | Automático |
| DSCP/ECN (ToS) | 8 bits | Prioridad del paquete. Los 6 bits altos (DSCP) clasifican el tráfico; los 2 bajos (ECN) avisan de congestión. `0xc0` = DSCP 48 (CS6, «control de red»), el que usan los routers para sus protocolos | Editable |
| Longitud total | 16 bits | Bytes del paquete IP completo (cabecera + datos). Máximo 65 535 | Automático |
| Identificación | 16 bits | Número del paquete original; todos los fragmentos de un paquete llevan el mismo | Editable |
| Banderas | 3 bits | **RF** reservado (debe ser 0); **DF** «no fragmentar»; **MF** «hay más fragmentos» | Editable |
| Offset de fragmento | 13 bits | Posición del fragmento dentro del original, en **unidades de 8 bytes** | Editable |
| TTL | 8 bits | Saltos que le quedan. Cada router resta 1; en 0 se descarta y se avisa con ICMP *Time Exceeded*. Evita que un paquete dé vueltas para siempre | Editable |
| Protocolo | 8 bits | Qué va dentro: 1 ICMP, 2 IGMP, 6 TCP, 17 UDP, 103 PIM | Automático para ICMP, TCP y UDP; editable para IGMP y PIM |
| Checksum | 16 bits | Checksum RFC 1071 de **la cabecera**. Cada router lo recalcula porque cambia el TTL | Automático |
| IP origen | 32 bits | Quién manda el paquete | Editable |
| IP destino | 32 bits | A quién va | Editable |

> **¿Por qué «Protocolo» es editable en IGMP y PIM?** ESCOMPack edita IGMP
> y PIM sobre sus bytes, sin capa de Scapy, así que Scapy no sabe deducir
> el número de protocolo a partir de lo que va dentro. Un campo automático
> que no se puede calcular se trata como editable.

### Opciones de IPv4

Si IHL es mayor que 5, entre el byte 20 y el final de la cabecera van
**opciones**: hasta 40 bytes. Casi no se usan, salvo **Router Alert**
(RFC 2113). Esta opción le pide a cada router del camino que examine el
paquete aunque no vaya dirigido a él. La llevan los mensajes que el router
debe procesar al pasar, como los de IGMPv2/v3 y RSVP.

Formato (es el mismo que el de las opciones de TCP):

```
Fin de lista (EOL) y NOP:  [tipo]                    1 byte
Las demás:                 [tipo][longitud][valor…]  la longitud incluye tipo y longitud
```

Después de un EOL, lo que queda hasta el final de la cabecera es relleno en
ceros, porque la cabecera mide un múltiplo de 4 bytes. El byte de tipo de
IPv4 junta tres cosas: el bit «copiar en cada fragmento», la clase
(2 bits) y el número (5 bits). Por eso Router Alert es el 148
(`1 00 10100`): se copia en los fragmentos, clase 0 (control) y número 20.

En ESCOMPack cada opción es un encabezado más de la capa de Internet
(«Opción 1: Router Alert»), justo después de IPv4:

| Campo en la app | Tamaño | Qué significa | Modo |
|---|---|---|---|
| Tipo | 8 bits | Qué opción es: 0 EOL, 1 NOP, 7 Record Route, 68 Timestamp, 131 y 137 rutas de origen, 148 Router Alert… | Editable |
| Longitud (con tipo y longitud) | 8 bits | Bytes de la opción completa. Router Alert mide 4 | Editable |
| Valor (0 = examinar el paquete) | 16 bits | Solo en Router Alert. 0 es el único valor definido | Editable |
| Valor (hex) | Variable | El valor de las demás opciones, en bytes | Editable (mismo tamaño) |

Las opciones se editan sobre sus bytes. También se pueden quitar, y
agregar al final un NOP o un Router Alert (cada uno solo si la lista no lo
trae). Al cambiar la lista, la
aplicación la completa con un EOL y ceros hasta un múltiplo de 4 bytes y
recalcula IHL, la longitud total y el checksum. Por ejemplo, agregar un
Router Alert a un paquete sin opciones deja IHL en 6 (24 bytes).

**Validaciones**

| Código | Qué revisa | Por qué |
|---|---|---|
| `ip_ttl_zero` | TTL 0 | El primer router lo descarta: el paquete no sale de la red |
| `ip_src_not_unicast` | IP origen multicast o broadcast | Un paquete siempre sale de **un** equipo; un grupo no puede ser origen |
| `ip_src_equals_dst` | Origen igual a destino | El paquete no sale del equipo (o es un intento de ataque *LAND*) |
| `ip_df_and_mf` | DF y MF a la vez | Contradictorias: «no me fragmentes» y «soy un fragmento con más detrás» |
| `ip_reserved_flag` | Bit RF activado | La RFC 791 lo reserva y debe ser 0. (La RFC 3514, de broma del 1 de abril, lo llama *evil bit*) |
| `auto_inconsistent` | Un campo automático fijado a mano no coincide con el que se calcularía | El receptor descartaría el paquete (checksum incorrecto) o lo leería mal (longitud) |
| `ip_router_alert_value` | Router Alert con un valor distinto de 0 | La RFC 2113 solo define el 0; los demás están reservados |
| `ipv4_unknown_option` | Tipo de opción que la IANA no tiene asignado | Un router no sabría interpretarla |
| `ipv4_option_length` | Una opción de tamaño fijo con otra longitud (Router Alert ≠ 4) | El receptor leería mal el valor y las opciones siguientes |
| `ipv4_option_truncated` | La longitud se sale de la cabecera, es menor que 2 o falta el byte de longitud | La lista está mal formada; la opción no termina donde dice |
| `ipv4_option_padding` | Bytes distintos de cero después del fin de lista | El relleno debe ir en ceros |
| `ipv4_option_repeated` | Una opción que ya está en la lista (salvo NOP) | Cada opción va una sola vez; si se repite, cada sistema la interpreta a su manera |

**Ejemplo real** (eco ICMP de PC1 a PC2):

```
45 | 00 | 00 54 | f5 43 | 00 00 | 40 | 01 | 71 63 | 0a 00 00 01 | 0a 00 00 02
│    │    │       │       │       │    │    │       │             └ destino 10.0.0.2
│    │    │       │       │       │    │    │       └ origen 10.0.0.1
│    │    │       │       │       │    │    └ checksum
│    │    │       │       │       │    └ protocolo 1 = ICMP
│    │    │       │       │       └ TTL 64
│    │    │       │       └ sin banderas ni fragmento
│    │    │       └ identificación 0xf543
│    │    └ longitud total 84 bytes (20 de cabecera + 64 de ICMP)
│    └ ToS 0 (tráfico normal)
└ versión 4, IHL 5 (20 bytes)
```

---

## 5. ICMP

**Para qué sirve:** mensajes de **control y error** de la capa de red:
avisar que un destino no se alcanza, que el TTL se agotó, o comprobar si un
equipo responde (`ping`). Norma: RFC 792.

**Dónde viaja:** sobre IPv4, protocolo 1. En la aplicación está en la capa
de **Internet**.

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+---------------+---------------+-------------------------------+
|     Tipo      |    Código     |           Checksum            |
+---------------+---------------+-------------------------------+
|         Identificador         |           Secuencia           |   ← solo en eco
+-------------------------------+-------------------------------+
|                          Datos ...                            |
+---------------------------------------------------------------+
```

| Campo en la app | Tamaño | Qué significa | Modo |
|---|---|---|---|
| Tipo | 8 bits | Clase de mensaje (tabla de abajo) | Editable |
| Código | 8 bits | Detalle dentro del tipo; por ejemplo, en *Destination Unreachable*, 1 = host inalcanzable, 3 = puerto inalcanzable | Editable |
| Checksum | 16 bits | RFC 1071 de todo el mensaje ICMP | Automático |
| Identificador | 16 bits | Distingue a qué `ping` pertenece la respuesta (suele ser el número de proceso) | Editable; solo en eco |
| Secuencia | 16 bits | Número de cada petición del mismo `ping`: 1, 2, 3… | Editable; solo en eco |

Tipos más comunes:

| Tipo | Nombre | Uso |
|---|---|---|
| 0 | Echo Reply | Respuesta de `ping` |
| 3 | Destination Unreachable | No se pudo entregar (códigos 0 a 15) |
| 5 | Redirect | Un router indica una ruta mejor |
| 8 | Echo Request | Petición de `ping` |
| 11 | Time Exceeded | El TTL llegó a 0 (código 0); lo usa `traceroute` |

La respuesta de eco copia el identificador, la secuencia y los datos de la
petición: así el emisor reconoce a qué petición responde y mide el tiempo.

**Validaciones**

| Código | Qué revisa | Por qué |
|---|---|---|
| `icmp_unknown_type` | El tipo no está asignado o está en desuso | La IANA define los tipos válidos; uno desconocido se descarta |
| `icmp_unknown_code` | El código no existe para ese tipo | Cada tipo tiene sus propios códigos; por ejemplo, el eco solo tiene el 0 |

**Ejemplo real** (petición de `ping` de PC1):

```
08 | 00 | dc 15 | 43 f5 | 00 01 | 08 09 0a 0b … 3f
│    │    │       │       │       └ 56 bytes de datos (VPCS manda 0x08, 0x09, …)
│    │    │       │       └ secuencia 1
│    │    │       └ identificador 0x43f5
│    │    └ checksum
│    └ código 0
└ tipo 8 = Echo Request
```

---

## 6. IGMP

**Para qué sirve:** que los equipos le digan al router de su red a qué
**grupos multicast** quieren pertenecer, y que el router pregunte
periódicamente quién sigue interesado. Normas: RFC 1112 (v1), RFC 2236 (v2)
y RFC 3376 (v3).

**Dónde viaja:** sobre IPv4, protocolo 2, siempre con **TTL 1** (no sale de
la red local). En la aplicación está en la capa de **Internet**.

ESCOMPack edita IGMP **directamente sobre sus bytes**: Scapy 2.8 lo
reconstruye agregando una opción IP *Router Alert* que la trama original no
traía, y eso cambiaría bytes que el usuario no tocó.

### Formato de v1 y v2 (8 bytes)

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+---------------+---------------+-------------------------------+
|     Tipo      | T. máx. resp. |           Checksum            |
+---------------+---------------+-------------------------------+
|                      Dirección de grupo                       |
+---------------------------------------------------------------+
```

| Campo en la app | Tamaño | Qué significa | Modo |
|---|---|---|---|
| Tipo | 8 bits | `0x11` Membership Query, `0x12` Report v1, `0x16` Report v2, `0x17` Leave Group, `0x22` Report v3 | Editable |
| Tiempo máx. de respuesta (1/10 s) | 8 bits | Solo en consultas: cuánto puede esperar un equipo antes de responder, en décimas de segundo. Los equipos esperan un tiempo aleatorio para no responder todos a la vez | Editable |
| Checksum | 16 bits | RFC 1071 de todo el mensaje | Automático |
| Dirección de grupo | 32 bits | El grupo del que se habla. En una **consulta general** va en 0.0.0.0 (se pregunta por todos los grupos) | Editable |

Quién manda qué y a dónde:

| Mensaje | Lo manda | IP destino |
|---|---|---|
| Consulta general (Query, grupo 0.0.0.0) | El router | 224.0.0.1 (todos los equipos) |
| Consulta de un grupo | El router | El grupo |
| Report v1/v2 («me uno») | El equipo | El grupo |
| Leave Group («me salgo», v2) | El equipo | 224.0.0.2 (todos los routers) |
| Report v3 | El equipo | 224.0.0.22 |

### Formato de v3

Una **consulta v3** (12 bytes o más) agrega, después del grupo:

| Campo en la app | Tamaño | Qué significa |
|---|---|---|
| Reservado | 4 bits | En 0 |
| Suprimir procesamiento del router (S) | 1 bit | Los routers que la oyen no actualizan sus temporizadores |
| QRV | 3 bits | *Querier's Robustness Variable*: cuántas veces se repiten los mensajes por si se pierden |
| QQIC | 8 bits | *Querier's Query Interval Code*: cada cuánto consulta el router |
| Número de fuentes | 16 bits | Cuántas IP de fuentes siguen |
| Fuente 1, 2… | 32 bits c/u | Las fuentes por las que se pregunta (IGMPv3 permite elegir de qué fuente recibir) |

Un **Report v3** (`0x22`) lleva un número de registros; cada uno es una
sección «Registro de grupo»:

| Campo en la app | Tamaño | Qué significa |
|---|---|---|
| Tipo de registro | 8 bits | 1 MODE_IS_INCLUDE, 2 MODE_IS_EXCLUDE, 3 CHANGE_TO_INCLUDE, 4 CHANGE_TO_EXCLUDE, 5 ALLOW_NEW_SOURCES, 6 BLOCK_OLD_SOURCES |
| Longitud de datos aux. (palabras) | 8 bits | Datos extra al final, en palabras de 32 bits |
| Número de fuentes | 16 bits | Cuántas fuentes siguen |
| Dirección de grupo | 32 bits | El grupo del registro |
| Fuente 1, 2… | 32 bits c/u | Las fuentes incluidas o excluidas |

**Validaciones**

| Código | Qué revisa | Por qué |
|---|---|---|
| `igmp_unknown_type` | El tipo no es uno de los cinco | No es un mensaje IGMP válido |
| `igmp_ttl_not_one` | TTL distinto de 1 | IGMP solo habla con la red local; con TTL 1 ningún router lo reenvía |
| `igmp_group_not_multicast` | El grupo no es una dirección 224–239 | IGMP solo trata de grupos multicast (salvo el 0.0.0.0 de la consulta general) |
| `igmp_dst_mismatch` | La IP destino no corresponde al mensaje (tabla de arriba) | Cada mensaje tiene su destino fijo; si no, los demás no lo escuchan |
| `igmp_length` | Una consulta no mide 8 bytes (v1/v2) ni 12 o más (v3); otro mensaje no mide 8 | El tamaño es lo que distingue la versión de la consulta |
| `igmp_truncated` | Menos de 4 bytes | No alcanza para el tipo y el checksum |

**Ejemplo real** (consulta general de R1):

```
Ethernet: 01 00 5e 00 00 01   ← MAC multicast de 224.0.0.1
IPv4:     TTL 01, protocolo 02, destino e0 00 00 01 (224.0.0.1), ToS c0
IGMP:     11 | 32 | ee cd | 00 00 00 00
          │    │    │       └ grupo 0.0.0.0 = consulta general
          │    │    └ checksum (ver §1.3)
          │    └ 0x32 = 50 décimas = 5 segundos
          └ Membership Query
```

Mide 8 bytes y su tiempo máximo de respuesta no es 0, así que es una
consulta **v2** (en v1 ese byte va en 0; en v3 el mensaje mide 12 bytes o
más).

---

## 7. DVMRP

**Para qué sirve:** protocolo de **enrutamiento multicast** de vector de
distancia, el primero que se usó (en la red experimental MBone). Construye
árboles de distribución por inundación y poda. Normas: RFC 1075 y el
borrador de la versión 3.

**Dónde viaja:** dentro de **IGMP de tipo `0x13`** (protocolo IP 2). En la
aplicación está en la capa de **Internet**. Scapy no tiene capa para
DVMRP, así que se edita sobre sus bytes.

En la topología lo genera el comando `mrinfo`: R1 pregunta a R2 por sus
vecinos multicast (*Ask Neighbors 2*) y R2 responde (*Neighbors 2*).

### Encabezado (8 bytes)

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+---------------+---------------+-------------------------------+
|  Tipo (0x13)  |    Código     |           Checksum            |
+---------------+---------------+---------------+---------------+
|   Reservado   |  Capacidades  | Versión menor | Versión mayor |
+---------------+---------------+---------------+---------------+
```

| Campo en la app | Tamaño | Qué significa |
|---|---|---|
| Tipo (IGMP) | 8 bits | Siempre `0x13`: así IGMP sabe que es DVMRP |
| Código DVMRP | 8 bits | 1 Probe, 2 Report, 3 Ask Neighbors, 4 Neighbors, 5 Ask Neighbors 2, 6 Neighbors 2, 7 Prune, 8 Graft, 9 Graft Ack |
| Checksum | 16 bits | RFC 1071 de todo el mensaje (automático) |
| Capacidades | 8 bits (banderas) | Qué sabe hacer el router: LEAF, PRUNE, GENID, MTRACE, SNMP, NETMASK y A |
| Versión menor / mayor | 8 bits c/u | Versión del software. En los c7200: mayor 12 y menor 4 = IOS 12.4 |

Las capacidades se verificaron comparando los bytes con la salida de
`mrinfo`: `0x4a` = PRUNE (`0x02`) + MTRACE (`0x08`) + A (`0x40`), que
`mrinfo` muestra como `flags: PMA`.

### Bloques de interfaz de un *Neighbors 2*

Cada interfaz del router que responde es una sección «Interfaz N»:

| Campo en la app | Tamaño | Qué significa |
|---|---|---|
| IP local de la interfaz | 32 bits | La IP del router en esa interfaz |
| Métrica | 8 bits | Costo de la interfaz para el vector de distancia |
| Umbral TTL | 8 bits | TTL mínimo que debe tener un paquete multicast para salir por ahí (limita el alcance) |
| Banderas de interfaz | 8 bits | TUNNEL, SRCRT, PIM, DOWN, DISABLED, QUERIER, LEAF. En la topología: `0x44` = PIM + QUERIER (`mrinfo` muestra `pim/querier`) |
| Número de vecinos | 8 bits | Cuántas IP de vecinos siguen |
| Vecino 1, 2… | 32 bits c/u | Las IP de los routers vecinos por esa interfaz |

Los códigos que no son 5 ni 6 se muestran como bytes: no hay capturas
reales de ellos para validar su formato.

**Validaciones**

| Código | Qué revisa | Por qué |
|---|---|---|
| `dvmrp_unknown_code` | Código fuera de 1–9 | No es un mensaje DVMRP |
| `dvmrp_dst_mismatch` | Probe o Report no van a 224.0.1.4 | Es el grupo de todos los routers DVMRP |
| `dvmrp_dst_multicast` | Ask Neighbors 2 o Neighbors 2 van a una IP multicast | Son una pregunta y una respuesta entre **dos** routers: van en unicast |
| `dvmrp_ask_has_body` | Ask Neighbors 2 trae algo después de los 8 bytes | La pregunta no lleva datos |
| `dvmrp_neighbors_truncated` | Una interfaz declara más vecinos de los que trae | El contador no coincide con los datos |
| `dvmrp_trailing_data` | Sobran bytes después de la última interfaz | El mensaje tiene datos que no forman una interfaz |
| `dvmrp_truncated` | Menos de 8 bytes | No alcanza para el encabezado |

**Ejemplo real** (R1 pregunta a R2 con `mrinfo`):

```
IPv4:  10.0.12.1 → 10.0.12.2 (unicast), protocolo 02
DVMRP: 13 | 05 | e8 e4 | 00 | 0a | 04 | 0c
       │    │    │       │    │    │    └ versión mayor 12
       │    │    │       │    │    └ versión menor 4
       │    │    │       │    └ capacidades 0x0a = PRUNE + MTRACE
       │    │    │       └ reservado
       │    │    └ checksum
       │    └ código 5 = Ask Neighbors 2
       └ IGMP tipo 0x13 = DVMRP
```

---

## 8. PIM

**Para qué sirve:** **enrutamiento multicast independiente del protocolo**
de unicast: usa la tabla de rutas que ya existe (de OSPF, RIP, estáticas)
para construir los árboles multicast. Tiene dos modos: **denso**
(inunda y poda, RFC 3973) y **disperso** (los receptores se unen a un punto
de encuentro, el RP, RFC 7761).

**Dónde viaja:** sobre IPv4, protocolo 103. En la aplicación está en la
capa de **Internet**. Se edita sobre sus bytes.

Los routers PIM se descubren mandando **Hello** periódicos a 224.0.0.13
con TTL 1. Es lo que se captura en la topología de los dos c7200.

### Encabezado (4 bytes)

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-------+-------+---------------+-------------------------------+
|Versión| Tipo  |   Reservado   |           Checksum            |
+-------+-------+---------------+-------------------------------+
```

| Campo en la app | Tamaño | Qué significa |
|---|---|---|
| Versión | 4 bits | Siempre 2 |
| Tipo | 4 bits | 0 Hello, 1 Register, 2 Register-Stop, 3 Join/Prune, 4 Bootstrap, 5 Assert, 6 Graft, 7 Graft-Ack, 8 Candidate-RP-Advertisement, 9 State Refresh |
| Reservado | 8 bits | En 0 |
| Checksum | 16 bits | RFC 1071 de todo el mensaje; en un Register, solo de los primeros 8 bytes (automático) |

### Opciones del Hello

Después del encabezado, un Hello lleva una lista de opciones TLV (tipo,
longitud y valor). Cada una es una sección «Opción N»:

| Campo en la app | Tamaño | Qué significa |
|---|---|---|
| Tipo de opción | 16 bits | Qué opción es (tabla de abajo) |
| Longitud del valor | 16 bits | Bytes del valor (sin contar estos 4 de cabecera) |

| Opción | Tipo | Valor | Qué significa |
|---|---|---|---|
| Holdtime | 1 | 2 bytes | Segundos que los vecinos deben recordar a este router sin recibir otro Hello. 65 535 = nunca expira; 0 = «me voy» |
| LAN Prune Delay | 2 | 4 bytes | Bit T (supresión de Join), retardo de propagación e intervalo de anulación, en milisegundos |
| DR Priority | 19 | 4 bytes | Prioridad para elegir al **router designado** (DR) de la red; gana el mayor y, si empatan, la IP mayor |
| Generation ID | 20 | 4 bytes | Número aleatorio que cambia cuando el router se reinicia; así los vecinos detectan el reinicio |
| State Refresh Capable | 21 | 4 bytes | En modo denso: versión e intervalo de los mensajes State Refresh |

**Validaciones**

| Código | Qué revisa | Por qué |
|---|---|---|
| `pim_version` | Versión distinta de 2 | PIMv1 viajaba dentro de IGMP; este formato es solo de la versión 2 |
| `pim_unknown_type` | Tipo fuera de 0–9 | No es un mensaje PIM |
| `pim_hello_dst` | Un Hello no va a 224.0.0.13 | Es el grupo de todos los routers PIM |
| `pim_hello_ttl` | Un Hello con TTL distinto de 1 | El Hello solo es para los vecinos directos |
| `pim_option_truncated` | Una opción declara más bytes de los que trae | La longitud no coincide con los datos |
| `pim_option_length` | Una opción conocida con una longitud distinta de la suya | Por ejemplo, Holdtime siempre mide 2 bytes |
| `pim_unknown_option` | Tipo de opción no asignado | El router no sabría interpretarla |
| `pim_trailing_data` | Sobran bytes después de la última opción | No forman una opción completa |
| `pim_truncated` | Menos de 4 bytes | No alcanza para el encabezado |

**Ejemplo real** (Hello de R2):

```
Ethernet: 01 00 5e 00 00 0d          ← MAC multicast de 224.0.0.13
IPv4:     TTL 01, protocolo 0x67 (103), destino 224.0.0.13
PIM:      20 | 00 | b7 8a            versión 2, tipo 0 = Hello, checksum
          00 01  00 02  00 03        Holdtime: 3 s
          00 14  00 04  cc 3c 5a e9  Generation ID
          00 13  00 04  00 00 00 01  DR Priority: 1
          00 15  00 04  01 00 00 00  State Refresh Capable: versión 1
```

---

## 9. TCP

**Para qué sirve:** transporte **confiable y ordenado** entre dos procesos:
establece una conexión, numera cada byte, confirma lo recibido,
retransmite lo perdido y controla el flujo. Norma: RFC 9293 (antes RFC 793).

**Dónde viaja:** sobre IPv4, protocolo 6. En la aplicación está en la capa
de **Transporte**.

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-------------------------------+-------------------------------+
|        Puerto origen          |        Puerto destino         |
+-------------------------------+-------------------------------+
|                      Número de secuencia                      |
+---------------------------------------------------------------+
|                    Número de confirmación                     |
+-------+-------+-+-+-+-+-+-+-+-+-------------------------------+
| Long. | Res.  |C|E|U|A|P|R|S|F|            Ventana            |
+-------+-------+-+-+-+-+-+-+-+-+-------------------------------+
|           Checksum            |        Puntero urgente        |
+-------------------------------+-------------------------------+
|                    Opciones (si Long. > 5) ...                |
+---------------------------------------------------------------+
```

| Campo en la app | Tamaño | Qué significa | Modo |
|---|---|---|---|
| Puerto origen | 16 bits | Proceso que envía. El cliente suele usar un puerto efímero (alto, al azar) | Editable |
| Puerto destino | 16 bits | Servicio al que se conecta: 80 HTTP, 639 MSDP… | Editable |
| Número de secuencia | 32 bits | Número del primer byte de datos de este segmento. En el SYN es el **número inicial** (ISN), elegido al azar | Editable |
| Número de confirmación | 32 bits | Con ACK: el siguiente byte que se espera recibir (todo lo anterior llegó) | Editable |
| Longitud del encabezado (palabras) | 4 bits | *Data offset*: largo del encabezado en palabras de 32 bits; 5 = 20 bytes sin opciones | Automático |
| Banderas | 8 bits | Ver tabla de abajo | Editable |
| Ventana | 16 bits | Bytes que el receptor puede aceptar todavía (control de flujo) | Editable |
| Checksum | 16 bits | RFC 1071 del pseudo-encabezado más todo el segmento | Automático |
| Puntero urgente | 16 bits | Con URG: dónde terminan los datos urgentes | Editable |

| Bandera | Significa |
|---|---|
| SYN | Sincronizar: abrir la conexión |
| ACK | El número de confirmación es válido |
| FIN | El emisor terminó de mandar datos (cierre ordenado) |
| RST | Reiniciar: cortar la conexión de golpe |
| PSH | Entregar ya a la aplicación, sin esperar a juntar más |
| URG | Hay datos urgentes (ver puntero urgente) |
| ECE, CWR | Notificación explícita de congestión (ECN, RFC 3168) |

**Saludo de tres vías** (lo que se ve al abrir una conexión, por ejemplo la
de MSDP):

```
Cliente                         Servidor
   │── SYN       seq=x ────────────►│
   │◄─ SYN+ACK   seq=y, ack=x+1 ────│
   │── ACK       ack=y+1 ──────────►│
```

### Opciones de TCP

Si el *data offset* es mayor que 5, después de los 20 bytes fijos van las
**opciones** (hasta 40 bytes), con el mismo formato que las de IPv4: EOL y
NOP miden un byte, las demás llevan tipo, longitud (con esos dos bytes) y
valor. El **NOP** sirve para alinear la opción siguiente a 4 bytes; por eso
aparece entre las demás.

| Opción | Tipo | Longitud | Qué negocia o informa |
|---|---|---|---|
| MSS | 2 | 4 | El segmento más grande que el emisor acepta recibir (sin encabezados). En Ethernet suele ser 1460 = 1500 − 20 (IP) − 20 (TCP). Solo va en el SYN |
| Escala de ventana | 3 | 3 | Desplazamiento *n*: la ventana real es la del encabezado × 2<sup>n</sup>, para pasar de 64 KiB. Máximo 14. Solo va en el SYN (RFC 7323) |
| SACK permitido | 4 | 2 | «Acepto confirmaciones selectivas». Solo va en el SYN (RFC 2018) |
| SACK | 5 | 10, 18, 26 o 34 | De 1 a 4 bloques (borde izquierdo y derecho) de datos que llegaron fuera de orden; así se retransmite solo lo que falta |
| Marcas de tiempo | 8 | 10 | TSval (reloj del emisor) y TSecr (el TSval del otro, como eco): miden el tiempo de ida y vuelta y evitan confundir números de secuencia viejos (RFC 7323) |

En ESCOMPack cada opción es un encabezado más de la capa de Transporte
(«Opción 1: Tamaño máximo de segmento (MSS)»), después de TCP. Sus campos
son el tipo, la longitud y el valor con su propio nombre: «MSS (bytes)»,
«Desplazamiento (ventana × 2^n)», los bordes de cada bloque de SACK, o TSval
y TSecr. Las demás opciones muestran su valor en hexadecimal. Se pueden
editar sus campos, incluso forzar una longitud incoherente.

También se pueden quitar opciones y agregar al final NOP, MSS (1460), escala
de ventana (7), SACK permitido, SACK o marcas de tiempo, que después se
editan como las demás. El catálogo solo ofrece las que el segmento todavía
no trae (NOP incluida, aunque el protocolo permita repetirla), porque cada opción va una sola vez. La lista se completa con un EOL y ceros hasta un
múltiplo de 4 bytes, sin pasar de 40, y se recalculan el *data offset*, la
longitud total de IP y los checksums. Por ejemplo, quitar las marcas de
tiempo del SYN de abajo deja 10 bytes de opciones: se agregan un EOL y un
cero, y el *data offset* baja de 10 a 8 palabras.

**Validaciones**

| Código | Qué revisa | Por qué |
|---|---|---|
| `tcp_port_zero` | Puerto origen o destino 0 | El puerto 0 está reservado; ningún servicio lo usa |
| `tcp_syn_fin` | SYN y FIN a la vez | Abrir y cerrar a la vez no existe en TCP; se usa en escaneos para identificar sistemas |
| `tcp_syn_rst` | SYN y RST a la vez | Abrir y cortar a la vez es contradictorio |
| `tcp_option_needs_syn` | MSS, escala de ventana o SACK permitido en un segmento sin SYN | Se negocian al abrir la conexión; después el receptor los ignora |
| `tcp_wscale_too_big` | Escala de ventana mayor que 14 | La RFC 7323 la limita a 14 (ventana de hasta 1 GiB); un valor mayor se toma como 14 |
| `tcp_unknown_option` | Tipo de opción no asignado | El receptor la salta usando su longitud, sin entenderla |
| `tcp_option_length` | Opción de formato fijo con otra longitud (por ejemplo, MSS ≠ 4) | El receptor leería mal el valor y las opciones siguientes |
| `tcp_option_truncated` | La longitud se sale del encabezado, es menor que 2 o falta el byte de longitud | La lista está mal formada |
| `tcp_option_padding` | Bytes distintos de cero después del fin de lista | El relleno debe ir en ceros |
| `tcp_option_repeated` | Una opción que ya está en la lista (salvo NOP) | MSS, escala, SACK y marcas de tiempo van una sola vez por segmento; NOP sí se repite porque solo alinea |

**Ejemplo real** (PC1 abre una conexión al puerto 80 de PC2):

```
73 f7 | 00 50 | 06 66 12 ed | 00 00 00 00 | a0 | 02 | 0b 68 | 0d 49 | 00 00 | opciones…
│       │       │             │             │    │    │       │       └ puntero urgente
│       │       │             │             │    │    │       └ checksum
│       │       │             │             │    │    └ ventana 2920
│       │       │             │             │    └ SYN
│       │       │             │             └ longitud 10 palabras = 40 bytes (20 de opciones)
│       │       │             └ confirmación 0 (todavía no hay ACK)
│       │       └ número de secuencia inicial
│       └ puerto destino 80
└ puerto origen 29687 (efímero)
```

Las opciones de este SYN ocupan los 20 bytes que siguen:

```
02 04 05 b4                    MSS = 1460
01 | 01                        NOP, NOP (alinean la siguiente a 4 bytes)
08 0a 6b 22 25 97 00 00 00 00  marcas de tiempo: TSval 1797399959, TSecr 0 (aún no hay eco)
01                             NOP
03 03 01                       escala de ventana: desplazamiento 1 (ventana × 2)
```

En la aplicación aparecen como seis encabezados, «Opción 1» a «Opción 6».
Si se cambia la MSS a 536 solo cambian 4 bytes: los 2 de la MSS y los 2
del checksum de TCP.

---

## 10. UDP

**Para qué sirve:** transporte **sin conexión**: cada datagrama viaja solo,
sin confirmación, orden ni retransmisión. Es más simple y rápido que TCP;
lo usan DNS, DHCP, streaming y juegos. Norma: RFC 768.

**Dónde viaja:** sobre IPv4, protocolo 17. En la aplicación está en la
capa de **Transporte**.

```
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-------------------------------+-------------------------------+
|        Puerto origen          |        Puerto destino         |
+-------------------------------+-------------------------------+
|           Longitud            |           Checksum            |
+-------------------------------+-------------------------------+
|                          Datos ...                            |
+---------------------------------------------------------------+
```

| Campo en la app | Tamaño | Qué significa | Modo |
|---|---|---|---|
| Puerto origen | 16 bits | Proceso que envía; puede ser 0 si no espera respuesta | Editable |
| Puerto destino | 16 bits | Servicio de destino | Editable |
| Longitud | 16 bits | Bytes del datagrama UDP: 8 de encabezado + datos | Automático |
| Checksum | 16 bits | RFC 1071 del pseudo-encabezado más todo el datagrama. En IPv4 es **opcional**: 0 significa «sin checksum» | Automático |

Si el checksum calculado da 0, se transmite como `0xffff` (en complemento a
uno son el mismo valor), para no confundirlo con «sin checksum».

**Validaciones**

| Código | Nivel | Qué revisa | Por qué |
|---|---|---|---|
| `udp_dport_zero` | Advertencia | Puerto destino 0 | Reservado; nadie escucha en él |
| `udp_checksum_disabled` | Información | Checksum 0 | Explica que 0 significa «sin checksum». Si el paquete se edita, ESCOMPack lo recalcula |

**Ejemplo real** (VPCS manda un datagrama al puerto 5000):

```
a7 2f | 13 88 | 00 40 | 95 2a | datos…
│       │       │       └ checksum
│       │       └ longitud 64 (8 + 56 de datos)
│       └ puerto destino 5000
└ puerto origen 42799
```

---

## 11. MSDP

**Para qué sirve:** que los **puntos de encuentro (RP)** de PIM disperso
de distintos dominios se avisen de qué **fuentes multicast** están activas.
Así un receptor de un dominio puede recibir de una fuente de otro. Norma:
RFC 3618.

**Dónde viaja:** sobre **TCP, puerto 639**. Los dos routers abren una
sesión TCP y la mantienen. En la aplicación está en la capa de
**Aplicación**. Scapy no tiene capa para MSDP, así que se edita sobre sus
bytes.

Cada mensaje es un **TLV**: tipo (1 byte), longitud (2 bytes) y valor. La
longitud **incluye** los 3 bytes de la cabecera. Un segmento TCP puede
llevar varios TLV; cada uno es una sección «TLV N».

```
 0                   1                   2
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3
+---------------+-------------------------------+--------------
|     Tipo      |   Longitud (incluye los 3)    | Valor ...
+---------------+-------------------------------+--------------
```

| Tipo | Mensaje | Qué hace |
|---|---|---|
| 1 | Source-Active (SA) | «Estas fuentes están mandando a estos grupos» |
| 2, 3 | SA Request / Response | Pedir y recibir la lista de fuentes activas |
| 4 | Keepalive | Mantener viva la sesión cuando no hay otros mensajes. Mide exactamente 3 bytes |
| 5 | Notification | Avisar de un error antes de cerrar la sesión |
| 6, 7 | Traceroute | En desuso |

| Campo en la app | Tamaño | Qué significa |
|---|---|---|
| Tipo | 8 bits | Tipo de mensaje (tabla de arriba) |
| Longitud (incluye la cabecera) | 16 bits | Bytes del TLV completo |
| Número de entradas | 8 bits | Solo SA: cuántas parejas (fuente, grupo) trae |
| Dirección del RP | 32 bits | Solo SA: el RP que originó el aviso |
| Bit O, código de error, subcódigo | 1 + 7 + 8 bits | Solo Notification: si se debe abrir la sesión de nuevo, y qué error fue |

Cada **entrada SA** es una sección «Entrada SA N» de 12 bytes:

| Campo en la app | Tamaño | Qué significa |
|---|---|---|
| Reservado | 24 bits | En 0 |
| Longitud del prefijo de la fuente | 8 bits | Siempre 32 (una sola fuente) |
| Dirección de grupo | 32 bits | El grupo multicast |
| Dirección de la fuente | 32 bits | Quién manda a ese grupo |

**MSDP no reensambla TCP.** Si un TLV llega partido entre dos segmentos,
la aplicación lo muestra truncado y lo advierte. Para reensamblar habría
que juntar los segmentos de la sesión en orden (con sus números de
secuencia), y cada paquete se edita por separado.

**Validaciones**

| Código | Qué revisa | Por qué |
|---|---|---|
| `msdp_unknown_type` | Tipo no asignado | No es un mensaje MSDP |
| `msdp_length_short` | Longitud menor que 3 | La longitud incluye la cabecera, así que nunca baja de 3 |
| `msdp_tlv_truncated` | El TLV declara más bytes de los que trae el segmento | Probablemente sigue en el siguiente segmento TCP |
| `msdp_keepalive_length` | Keepalive con longitud distinta de 3 | El Keepalive no lleva valor |
| `msdp_sa_count_mismatch` | SA con un número de entradas distinto de las que trae | El contador no coincide con los datos |
| `msdp_sa_group_not_multicast` | Grupo de una entrada SA que no es multicast | MSDP solo anuncia grupos multicast |
| `msdp_sa_truncated` | SA sin el número de entradas ni el RP | Incompleto |
| `msdp_trailing_data` | Bytes que no forman un TLV completo | Sobran datos |

Si se cambia el puerto TCP y ya no es 639, la carga deja de leerse como
MSDP y pasa a mostrarse como [Datos](#12-datos).

**Ejemplo real** (Keepalive de R2 a R1):

```
TCP:  puerto origen 639 (027f) → 55910, banderas 0x18 = PSH + ACK
MSDP: 04 | 00 03
      │    └ longitud 3 (solo la cabecera)
      └ tipo 4 = Keepalive
Después: 00 00 00 = relleno de Ethernet (la trama mide 60 bytes)
```

La longitud total de IP es 43 = 20 (IP) + 20 (TCP) + 3 (MSDP). Por eso los
tres ceros del final son relleno y no parte del mensaje.

Source-Active no se ve en la topología de dos routers (hace falta una
fuente multicast activa en un dominio); su formato se probó con paquetes
sintéticos según la RFC 3618.

---

## 12. Datos

Lo que va después del último encabezado que la aplicación sabe
interpretar: los datos de un `ping`, de un datagrama UDP o de un segmento
TCP que no es MSDP. Está en la capa de **Aplicación**.

| Campo en la app | Qué significa | Modo |
|---|---|---|
| Datos (hex) | Los bytes de la carga | Editable; puede cambiar de tamaño |

Al cambiar su tamaño, ESCOMPack recalcula la longitud total de IP, la
longitud de UDP y los checksums que la cubren.

---

## 13. Coherencia entre capas

Algunos campos dependen de otros de **otra capa**. La aplicación los
mantiene coherentes o avisa:

| Relación | Regla | Qué hace la app |
|---|---|---|
| EtherType ↔ capa de Internet | `0x0800` si lleva IPv4, `0x0806` si lleva ARP | Lo calcula (automático) |
| Protocolo de IP ↔ encabezado siguiente | 1 ICMP, 2 IGMP, 6 TCP, 17 UDP, 103 PIM | Lo calcula en ICMP, TCP y UDP |
| Longitud total de IP ↔ tamaño del paquete | Cabecera + todo lo que va dentro | La recalcula al cambiar el tamaño |
| IP destino multicast ↔ MAC destino | La MAC debe ser `01:00:5e` + 23 bits bajos de la IP | Advierte `mac_ip_multicast_mismatch` |
| MAC destino multicast ↔ IP destino | Una MAC `01:00:5e…` con IP destino unicast no tiene sentido | Advierte `mac_multicast_ip_unicast` |
| IP origen/destino ↔ checksum de TCP o UDP | El checksum cubre el pseudo-encabezado con las IP | Lo recalcula e informa |
| MAC origen de ARP ↔ MAC origen de Ethernet | Deberían ser iguales | Advierte `arp_mac_mismatch` |
| Destino de IGMP, PIM y DVMRP ↔ tipo de mensaje | Cada mensaje tiene su dirección y su TTL | Advierte (ver cada protocolo) |
| Puerto TCP 639 ↔ MSDP | Solo el puerto 639 lleva MSDP | Si cambia el puerto, la carga se muestra como datos |

Ejemplo para la presentación: si en un Hello de PIM se cambia la IP destino
a 10.0.12.9, aparecen dos advertencias. Una dice que el Hello debe ir a
224.0.0.13. La otra, que la MAC destino sigue siendo multicast
(`01:00:5e:00:00:0d`) con una IP unicast. Además, el checksum de IP se
recalcula.

---

## 14. Preguntas para la defensa

**¿Por qué se crea una captura nueva en vez de modificar la original?**
Para no perder la evidencia: la original queda tal como se capturó y se
puede comparar con la modificada. Además, se puede editar una captura
derivada otra vez; cada guardado crea otra, y cada una registra de cuál
viene (`source_capture_id`) y qué paquetes cambiaron (`modified_packets`).

**¿Por qué se permite guardar paquetes incoherentes?**
Porque es una herramienta didáctica: reenviar un paquete con TTL 0, un
checksum incorrecto o un SYN+FIN y ver cómo reacciona la red es parte del
aprendizaje. Solo se bloquea lo que **físicamente no cabe** en los bits
del campo (errores). Lo demás se aplica y se explica (advertencias).

**¿Cómo se decide si algo es error o advertencia?**
Error: el valor no se puede escribir en el campo (un TTL de 300 no cabe en
8 bits; `10.0.0` no es una IP). Advertencia: se puede escribir, pero un
equipo real descartaría el paquete o lo trataría de forma especial (según
la RFC del protocolo).

**¿Por qué algunos campos son automáticos?**
Porque dependen del resto del paquete: si el usuario cambia los datos, la
longitud y el checksum tienen que cambiar o el receptor lo descartaría.
Se pueden **fijar a mano** precisamente para estudiar qué pasa cuando no
coinciden; entonces la aplicación lo marca como incoherente.

**¿Por qué IGMP, DVMRP, PIM y MSDP se editan sobre los bytes y no con
Scapy?**
Scapy no tiene capas para DVMRP ni MSDP. Para IGMP sí, pero la versión 2.8
le agrega al reconstruirlo una opción *Router Alert* que la trama original
no traía. Editar sobre los bytes garantiza que **solo cambia lo que el
usuario tocó**. La desventaja es que no se pueden agregar ni quitar
opciones de PIM ni TLV, aunque sí forzar sus contadores y longitudes. (Las
opciones de IPv4 y TCP sí se agregan y se quitan: su formato es simple y la
aplicación rehace la lista.)

**¿Por qué las opciones de IPv4 y TCP también se editan sobre los bytes?**
Por la misma razón. Scapy sabe leerlas, pero al volver a codificarlas las
normaliza: calcula la longitud él mismo (no se podría forzar una
incoherente), cambia el relleno y descarta las que no conoce. ESCOMPack lee
las opciones de la trama recibida y las vuelve a escribir tal cual, con
solo los bytes que el usuario cambió.

**¿Cómo se garantiza que editar no altere bytes que no se tocaron?**
Con pruebas de **fidelidad**: se reescribe cada campo con su propio valor
en paquetes reales capturados en GNS3 y el resultado debe ser idéntico,
byte por byte. Además, los paquetes que no se editaron se copian al PCAP
nuevo sin volver a construirlos.

**¿Qué pasa con el relleno de Ethernet?**
No es parte del paquete IP. Se quita antes de editar (si no, se sumaría a
la longitud total de IP) y se vuelve a agregar solo si el paquete
conserva su tamaño.

**¿Por qué la vista previa espera 300 ms?**
Para no mandar una petición por cada tecla. Es la técnica de *debounce*:
cada edición reinicia la espera, y la petición anterior se cancela para
no mostrar nunca un resultado viejo.

**¿Qué es el checksum y por qué cambia al editar?**
Es la suma en complemento a uno de las palabras de 16 bits (RFC 1071).
Cambia si cambia cualquier byte que cubre. En TCP y UDP cubre también las
IP (pseudo-encabezado), por eso cambiar una IP cambia el checksum de
transporte. Ver el ejemplo de [§1.3](#13-el-checksum-de-internet-rfc-1071).

**¿Por qué los protocolos multicast usan TTL 1?**
Porque hablan con los vecinos directos (224.0.0.x es de enlace local y
ningún router la reenvía). Con TTL 1, el primer router descarta el
paquete en vez de reenviarlo.

**¿Por qué 32 grupos multicast comparten una MAC?**
Porque solo se copian los 23 bits bajos de la IP a la MAC
(`01:00:5e` + 23 bits); los 5 bits restantes de la parte variable del
grupo se pierden. La tarjeta de red deja pasar los 32 y la capa IP filtra
el grupo correcto.

**¿Qué limitaciones tiene hoy la manipulación?**
Las opciones de IPv4 y TCP solo se agregan al final y desde un catálogo;
PIM (salvo Hello) y DVMRP
(salvo Ask Neighbors 2 y Neighbors 2) se muestran como bytes, porque no
hay capturas reales de esos mensajes para validar su formato; MSDP no
reensambla TCP; y no se pueden agregar ni quitar encabezados ni cambiar
un protocolo por otro.
