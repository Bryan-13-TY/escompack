# 4.3 Modelo de datos

ESCOMPack guarda dos cosas: los **paquetes** de cada captura y la
**información para encontrarla** (protocolo, fecha, número de paquetes y
de qué captura salió). Cada una va en un lugar distinto. Además guarda los
datos de la **conexión con GNS3**, con la contraseña cifrada (sección 4.3.7).

## 4.3.1 Archivos PCAP e índice en MongoDB

```mermaid
flowchart LR
    subgraph DISCO["Carpeta de capturas (disco)"]
        F1[/"Capture_icmp_20261228_222319_a559ee0c.pcap<br/>5 paquetes, bytes exactos"/]
        F2[/"Capture_tcp_20261228_034545_43561179.pcap"/]
    end
    subgraph MONGO["MongoDB: colección captures"]
        D1["documento<br/>protocolo, fecha, paquetes,<br/>nombre y ruta del archivo"]
        D2["documento"]
    end
    D1 -->|"apunta a"| F1
    D2 -->|"apunta a"| F2
    W["Wireshark"] -.->|"abre directamente"| F1
```

*Figura 4.3.1. Cada captura es un archivo PCAP y un documento que lo describe.*

- **Los paquetes viven en archivos PCAP**, el formato estándar de captura.
  Así cada captura se abre directamente en Wireshark o tcpdump, se descarga
  tal cual y conserva los bytes exactos y las marcas de tiempo de cada
  paquete. Guardarlos en la base de datos obligaría a convertirlos de ida y
  vuelta, y cada conversión es una oportunidad de alterar un byte.
- **MongoDB funciona como índice**: un documento por archivo, con lo
  necesario para buscarlo y abrirlo. La base de datos no contiene ningún
  paquete.

**Por qué MongoDB.** El índice es pequeño y cabría en cualquier gestor.
MongoDB se eligió porque un documento admite campos que solo tienen algunas
capturas (las derivadas, sección 4.3.3) sin modificar un esquema, y era el
gestor comprometido en la propuesta del Trabajo Terminal. La estructura de
cada documento se valida en la aplicación antes de escribirlo, no en el
motor de la base de datos.

## 4.3.2 El documento de una captura

Las capturas ocupan una sola colección, `captures`. Este es el documento real de la captura
ICMP usada en las secciones 4.4 y 4.5:

```json
{
  "_id": ObjectId("6b32e166eacfc4c5b204f65f"),
  "filename": "Capture_icmp_20261228_222319_a559ee0c.pcap",
  "filepath": "captures/Capture_icmp_20261228_222319_a559ee0c.pcap",
  "protocol": "icmp",
  "packet_count": 5,
  "captured_at": ISODate("2026-12-28T22:23:19.139Z")
}
```

| Campo | Qué es |
|---|---|
| `_id` | Identificador que genera MongoDB (12 bytes). La API lo entrega como texto de 24 caracteres hexadecimales con el nombre `id` |
| `filename` | Nombre del archivo: protocolo, fecha y hora (UTC) y 8 caracteres de la sesión de captura |
| `filepath` | Ruta del archivo. Solo la usa el servidor; la API nunca la entrega |
| `protocol` | Protocolo elegido al capturar: uno de los ocho |
| `packet_count` | Número de paquetes del archivo (1 a 100) |
| `captured_at` | Inicio de la captura en UTC; en una derivada, el momento de guardarla. Ordena la lista |

*Tabla 4.3.1. Campos del documento.*

La ruta del archivo nunca sale del servidor. La interfaz solo maneja el
`id`, y es el servidor quien decide qué archivo abre. Así un usuario no
puede pedir un archivo arbitrario del equipo cambiando una ruta en la
petición.

## 4.3.3 Capturas derivadas

Al guardar cambios en el módulo de manipulación se crea una **captura
derivada**: un archivo nuevo con su propio documento en la misma
colección. Su documento agrega dos campos que la enlazan con su origen:

```json
{
  "_id": ObjectId("6b36…"),
  "filename": "Capture_icmp_20261228_222319_a559ee0c_edit_20261231_101500_3f2a.pcap",
  "filepath": "captures/Capture_icmp_20261228_222319_a559ee0c_edit_20261231_101500_3f2a.pcap",
  "protocol": "icmp",
  "packet_count": 5,
  "captured_at": ISODate("2026-12-31T10:15:00.412Z"),
  "source_capture_id": "6b32e166eacfc4c5b204f65f",
  "modified_packets": [1, 3]
}
```

| Campo | Qué es |
|---|---|
| `source_capture_id` | `id` de la captura que se editó |
| `modified_packets` | Números de los paquetes que cambiaron en ese guardado |
| `source_filename` | Solo aparece si se borra la captura de origen: su nombre, para saber de dónde salió |

*Tabla 4.3.2. Campos adicionales de una captura derivada.*

Una derivada también se puede editar, y el resultado apunta a esa
derivada. Las capturas forman así un **árbol**, con la original como raíz
(Figura 4.3.2).

```mermaid
erDiagram
    CAPTURA ||--o{ CAPTURA : "se deriva de"
    CAPTURA ||--|| ARCHIVO_PCAP : "describe"
    CAPTURA {
        ObjectId _id
        string filename
        string filepath
        string protocol
        int packet_count
        date captured_at
        string source_capture_id "solo derivadas"
        int_array modified_packets "solo derivadas"
        string source_filename "solo si se borró el origen"
    }
    ARCHIVO_PCAP {
        bytes encabezado_global
        bytes paquetes
    }
```

*Figura 4.3.2. Modelo de datos: una colección con una relación consigo misma.*

```mermaid
flowchart TD
    O["Captura original<br/>Capture_icmp_…_a559ee0c.pcap"]
    O --> D1["Derivada 1<br/>…_edit_…_3f2a.pcap<br/>cambió el TTL del paquete 1"]
    O --> D2["Derivada 2<br/>…_edit_…_9c41.pcap<br/>forzó un checksum"]
    D1 --> D3["Derivada de la derivada<br/>…_edit_…_b7e0.pcap<br/>cambió también la IP destino"]
```

*Figura 4.3.3. Ejemplo de árbol de capturas.*

Al nombre de una derivada se le agrega `_edit_` más la fecha y la hora del
guardado, y se quita el sufijo `_edit_` anterior si lo había. Así el nombre
no crece con cada edición, pero siempre conserva el de la captura original.

## 4.3.4 Ciclo de vida de una captura

```mermaid
stateDiagram-v2
    [*] --> ArchivoEscrito: termina la captura o se guarda una edición
    ArchivoEscrito --> Registrada: se inserta el documento
    ArchivoEscrito --> SoloArchivo: falla MongoDB (captura nueva)
    ArchivoEscrito --> [*]: falla MongoDB (derivada: se borra el archivo)
    Registrada --> Registrada: se abre, se descarga, se reenvía o se deriva
    Registrada --> Borrada: «Borrar»
    SoloArchivo --> [*]: se abre con Wireshark desde la carpeta
    Borrada --> [*]
```

*Figura 4.3.4. Estados de una captura.*

El orden de las operaciones está pensado para que **ningún documento apunte
a un archivo que no existe**:

- **Al guardar,** primero se escribe el archivo y después el documento.
- **Si falla MongoDB al guardar una captura nueva,** el archivo se conserva,
  porque esos paquetes no se pueden volver a capturar, y el mensaje de
  error dice su nombre (sección 4.4.7).
- **Si falla al guardar una derivada,** el archivo nuevo se borra: la
  original sigue intacta y basta con volver a guardar.
- **Al borrar,** el orden es el inverso: primero el documento y después el
  archivo.

## 4.3.5 Operaciones

### Buscar

El filtro de la vista de manipulación busca por protocolo, por fecha o por
ambos. El servidor construye la consulta solo con lo que recibió:

| Petición | Consulta en MongoDB |
|---|---|
| `GET /api/captures/` | `{}` (todas) |
| `GET /api/captures/?protocol=icmp` | `{"protocol": "icmp"}` |
| `GET /api/captures/?captured_date=2026-12-28` | `{"captured_at": {"$gte": 2026-12-28 00:00:00, "$lt": 2026-12-28 23:59:59.999999}}` |
| `GET /api/captures/?protocol=icmp&captured_date=2026-12-28` | Las dos condiciones a la vez |

*Tabla 4.3.3. Del filtro a la consulta.*

La fecha se busca **por rango** y no por igualdad, porque `captured_at`
guarda también la hora. La búsqueda real de ICMP del 28 de diciembre de
2026 devuelve dos capturas, de la más reciente a la más antigua:

| Archivo | Hora (UTC) | Paquetes |
|---|---|---|
| Capture_icmp_20261228_222319_a559ee0c.pcap | 22:23:19 | 5 |
| Capture_icmp_20261228_030046_5e8dcf1b.pcap | 03:00:46 | 50 |

Una fecha imposible, como `2026-13-01`, se rechaza con 422 antes de
consultar la base de datos. Cada búsqueda devuelve como máximo las 100
capturas más recientes que coincidan. Las más antiguas siguen guardadas y
aparecen al afinar el filtro. La página de inicio usa la misma consulta
para mostrar las 5 más recientes.

### Abrir

Para abrir, descargar o reenviar una captura, el servidor:

1. convierte el `id` recibido al identificador de MongoDB (uno mal formado
   se responde como «La captura no existe», 404);
2. busca el documento;
3. comprueba que su ruta quede **dentro de la carpeta de capturas**. Un
   documento que apuntara a otro lugar se trata como inexistente: no se
   lee, no se descarga y no se borra.

### Borrar

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant V as Interfaz
    participant A as Servidor
    participant M as MongoDB
    participant F as Carpeta de capturas
    U->>V: «Borrar» y confirma
    V->>A: DELETE /api/manipulation/captures/{id}
    A->>M: busca el documento
    A->>M: borra el documento
    A->>M: a sus derivadas: source_capture_id = null, source_filename = nombre
    A->>F: borra el archivo
    A-->>V: {id, filename, derived_updated}
    V-->>U: la quita de la lista y avisa cuántas derivadas se conservan
```

*Figura 4.3.5. Borrado de una captura.*

**Las derivadas no se borran con su original:** cada una es una captura
completa y válida. Dejan de apuntar a un identificador que ya no existe y
guardan el nombre de su origen. Este es un documento real de una derivada
cuya original se borró:

```json
{
  "_id": ObjectId("6b35ea479d0f0cf4314a9fa4"),
  "filename": "Capture_icmp_20261229_020919_82d03c83_edit_20261231_053815_f1e5.pcap",
  "protocol": "icmp",
  "packet_count": 10,
  "captured_at": ISODate("2026-12-31T05:38:15.839Z"),
  "source_capture_id": null,
  "modified_packets": [1],
  "source_filename": "Capture_icmp_20261229_020919_82d03c83.pcap"
}
```

## 4.3.6 Consistencia entre archivos y documentos

Archivo y documento se escriben en dos sistemas distintos, así que una
falla entre los dos pasos puede dejarlos desalineados. La Tabla 4.3.4
muestra cada caso y su resultado.

| Situación | Resultado |
|---|---|
| Falla MongoDB al guardar una captura | Queda un archivo sin documento, a propósito; el mensaje dice su nombre |
| Falla MongoDB al guardar una derivada | Se borra el archivo nuevo; no queda nada |
| No se puede borrar el archivo al borrar una captura | Queda un archivo sin documento y se registra en la bitácora del servidor |
| Alguien borra un archivo a mano | El documento sigue en la lista; al abrirlo se informa «El archivo de la captura ya no existe en el servidor», y «Borrar» quita el documento |
| Un documento apunta fuera de la carpeta | Se trata como inexistente |

*Tabla 4.3.4. Casos de inconsistencia.*

El peor caso posible, un documento que apunta a un archivo borrado, nunca
lo produce la aplicación. Solo ocurre si alguien borra archivos a mano, y
aun así se resuelve desde la interfaz. Un archivo sin documento no estorba:
no aparece en la lista y se puede abrir con Wireshark desde la carpeta.

## 4.3.7 Datos de la conexión con GNS3

La URL, el usuario y la contraseña del servidor de GNS3 se capturan en la
interfaz (sección 4.1.5) y se guardan en una segunda colección,
`settings`, con un solo documento. Esta es su estructura real; los bytes
cifrados no se muestran:

```json
{
  "_id": "gns3",
  "url": "http://host.docker.internal:3080",
  "user": "admin",
  "password": {
    "nonce": BinData(…),
    "ciphertext": BinData(…)
  },
  "updated_at": ISODate("2027-01-01T02:56:37.516Z")
}
```

| Campo | Contenido |
|---|---|
| `_id` | Siempre `"gns3"`: solo hay una conexión |
| `url`, `user` | En claro: no son secretos y se muestran en el formulario |
| `password.nonce` | 12 bytes aleatorios, distintos en cada guardado |
| `password.ciphertext` | La contraseña cifrada, seguida de la etiqueta de autenticación de 16 bytes |
| `password` | Todo el campo es `null` si GNS3 no pide usuario ni contraseña |
| `updated_at` | Cuándo se guardó (UTC) |

*Tabla 4.3.5. Documento de la conexión con GNS3.*

**Cifrado: AES-256-GCM.** La contraseña se cifra con AES (*Advanced
Encryption Standard*) de 256 bits en modo GCM (*Galois/Counter Mode*,
NIST SP 800-38D). Es un cifrado **autenticado**: además de ocultar el
texto, agrega una etiqueta de 16 bytes que delata cualquier cambio. Si
alguien altera un solo bit del documento, la contraseña no se descifra en
lugar de dar un valor equivocado. Tres detalles de la implementación:

- **Un nonce nuevo en cada cifrado.** GCM exige no repetir nunca un nonce
  con la misma clave; por eso se generan 12 bytes aleatorios cada vez que
  se guarda. Guardar dos veces la misma contraseña produce textos cifrados
  distintos.
- **Datos asociados.** El cifrado se liga a la etiqueta
  `escompack/gns3.password`, que no se cifra pero sí se autentica: el texto
  cifrado no sirve si se copia a otro campo.
- **La clave no está en MongoDB.** Son 32 bytes aleatorios que el servidor
  genera la primera vez que se guarda la conexión, en un archivo con
  permisos de lectura solo para su dueño (`0600`) dentro del volumen de
  Docker `escompack_secrets`, fuera del repositorio y de la base de datos.
  El usuario nunca la ve ni la escribe.

**Al arrancar**, el servidor lee este documento y lo usa en lugar de las
variables de entorno, que quedan solo como valor inicial para desarrollo.
Si la contraseña no se puede descifrar (por ejemplo, porque se borró el
volumen de la clave), el servidor arranca de todos modos, sigue con las
variables de entorno o los valores por omisión y la interfaz avisa que hay
que volver a escribir los datos.

## 4.3.8 Limitaciones

| Limitación | Motivo |
|---|---|
| La colección no tiene índices propios (solo el del identificador) | Con unas decenas o cientos de capturas, ordenar en memoria es inmediato. Si creciera mucho, convendría un índice en `captured_at` |
| Una búsqueda devuelve como máximo 100 capturas | Ninguna lista de la interfaz necesita más; las demás aparecen al afinar el filtro |
| No hay una tarea que reconcilie archivos sin documento | Son raros, no estorban y se pueden abrir con Wireshark |
| MongoDB 4.4 | Las versiones 5.0 y posteriores exigen instrucciones AVX del procesador, que la máquina virtual del primer entorno de desarrollo no exponía |
| MongoDB no pide usuario ni contraseña | La aplicación se instala en un solo equipo para uso local; su puerto solo se publica en `127.0.0.1` (sección 4.1.5) |
| La clave de cifrado está en el mismo equipo que la base de datos | Protege la contraseña de quien lea o copie la base de datos, no de quien controle el equipo. Como referencia, GNS3 guarda esa misma contraseña en texto plano en su archivo de configuración |

*Tabla 4.3.6. Limitaciones del modelo de datos.*
