# Módulo de base de datos: archivos PCAP e índice en MongoDB

Especificación de cómo se guardan, se listan, se abren y se borran las
capturas: cada una es un **archivo PCAP** en disco con un **documento** en
MongoDB que lo describe.

**Estado:** terminado. Lo usan Captura (crea capturas), Manipulación
(lista, abre, crea capturas derivadas, descarga y borra) e Inicio (las 5
más recientes). Conservar el PCAP si falla MongoDB y el borrado de capturas
entraron el 30 de diciembre de 2026 (`39c13a5`). La colección `settings` (conexión con GNS3, contraseña
cifrada) entró el 31 de diciembre de 2026 (`9e3c806`).

## 1. Decisiones de diseño

| # | Decisión |
|---|---|
| 1 | MongoDB **no guarda los paquetes**: es un índice de los archivos PCAP. El PCAP es el formato estándar (Wireshark, `tcpdump`) y se descarga byte por byte. |
| 2 | Una sola colección, `captures`, para las capturas **originales** y las **derivadas** (resultado de editar en Manipulación); las derivadas llevan campos de más (§4). |
| 3 | La estructura se valida en la aplicación con **Pydantic**, no en el motor. |
| 4 | Se usa el driver **asíncrono oficial** (`AsyncMongoClient` de PyMongo 4.19): una consulta no bloquea el *event loop* de FastAPI. |
| 5 | Primero se escribe el archivo y después el documento: un documento nunca apunta a un archivo que no existe. Al borrar, el orden es el inverso (§6.5). |
| 6 | Una segunda colección, `settings`, guarda la conexión con GNS3 con la contraseña **cifrada** con AES-256-GCM; la clave no está en MongoDB (§8). |

¿Por qué MongoDB y no una base relacional? El índice es pequeño y cabría
en cualquiera, pero un documento admite campos que solo tienen algunas
capturas (las derivadas) sin migraciones, y MongoDB era el gestor
comprometido en la propuesta del TT.

## 2. Conceptos de MongoDB que se usan

| Relacional | MongoDB | En ESCOMPack |
|---|---|---|
| Base de datos | Base de datos | `escompack` |
| Tabla | Colección | `captures` (y `settings`, §8) |
| Fila | Documento (tipo JSON, BSON en disco) | Una captura |
| Columna | Campo | `filename`, `protocol`… |
| Llave primaria | `_id` (`ObjectId`) | El ID de la captura |

La base y la colección se crean solas con el primer documento. `_id` es un
`ObjectId` de 12 bytes generado por el driver; no es serializable a JSON,
así que la API lo convierte a texto (24 caracteres hexadecimales) y lo
llama `id`. Recibir un ID de vuelta exige convertirlo con `ObjectId(...)`:
uno mal formado se responde como «La captura no existe» (404).

## 3. Conexión

```python
# app/core/database.py
from pymongo import AsyncMongoClient
from app.core.config import get_app_settings

client = AsyncMongoClient(get_app_settings().mongo_url)
database = client["escompack"]
capture_collection = database["captures"]
settings_collection = database["settings"]  # conexión con GNS3 (§8)
```

El cliente se crea una vez, al importar el módulo, y todo el backend
comparte `capture_collection`. El *lifespan* de `main.py` lo cierra al
apagar (`client.close()`). La URL sale de `ESCOMPACK_MONGO_URL`; por
omisión `mongodb://mongodb:27017`: en la red *bridge* de Docker Compose,
`mongodb` es el nombre del servicio.

`GET /health/db` hace `ping` al servidor y responde
`{"status": "ok", ...}` o `{"status": "error", "message": ...}`.

### 3.1 Docker

```yaml
mongodb:
  image: mongo:4.4
  ports: ["127.0.0.1:27017:27017"]   # solo desde este equipo: MongoDB no pide contraseña
  volumes: [mongo_data:/data/db]   # los documentos sobreviven a recrear el contenedor
```

Se fijó `mongo:4.4` porque MongoDB 5.0 en adelante exige instrucciones AVX
y la máquina virtual de VirtualBox del primer entorno de desarrollo no las
exponía. El entorno actual (Docker Desktop con WSL 2) no se ha probado con
una versión más nueva.

Los PCAP viven en `backend/captures/` (`ESCOMPACK_CAPTURES_DIR`), que está
dentro del volumen `./backend:/app`: también sobreviven y se ven desde el
equipo. No se suben a git.

## 4. El documento de una captura

```json
{
  "_id": ObjectId("6b33180eeacfc4c5b204f666"),
  "filename": "Capture_icmp_20261229_021632_44fd25b0.pcap",
  "filepath": "captures/Capture_icmp_20261229_021632_44fd25b0.pcap",
  "protocol": "icmp",
  "packet_count": 20,
  "captured_at": ISODate("2026-12-29T02:16:32Z")
}
```

| Campo | Qué es |
|---|---|
| `filename` | Nombre del archivo; con él se descarga |
| `filepath` | Ruta del archivo. Solo la usa el backend: la API nunca la devuelve |
| `protocol` | Protocolo elegido al capturar (texto, uno de los ocho de `Protocols`) |
| `packet_count` | Paquetes del archivo (1 a 100) |
| `captured_at` | Inicio de la captura (UTC); en una derivada, el momento de guardarla. Ordena la lista |

Una **derivada** agrega:

| Campo | Qué es |
|---|---|
| `source_capture_id` | ID (texto) de la captura que se editó; si se editó una derivada, es esa derivada. Pasa a `null` si se borra la de origen |
| `modified_packets` | Números (desde 1) de los paquetes que cambiaron en ese guardado |
| `source_filename` | Solo después de borrar la de origen: su nombre, para saber de dónde salió |

Nombres de archivo:

- original: `Capture_<protocolo>_<AAAAMMDD>_<HHMMSS>_<8 hex del ID de sesión>.pcap`;
- derivada: el de su origen (sin un sufijo `_edit_` anterior) más
  `_edit_<AAAAMMDD>_<HHMMSS>_<4 hex>.pcap`.

Los esquemas son `CaptureIndex` (lo que escribe Captura; `packet_count`
de 1 a 100, `protocol` como `Protocols`) y `CaptureIndexResponse` (lo que
devuelve el listado: `id` en lugar de `_id`, sin `filepath`, con los campos
de las derivadas opcionales). Los dos reutilizan el `Enum` `Protocols` de
la petición de captura.

## 5. Quién escribe y quién lee

| Operación | Dónde | Qué hace en MongoDB |
|---|---|---|
| Guardar una captura | `CaptureStorage.save` (Captura) | `insert_one` |
| Listar y filtrar | `GET /api/captures/` (`routers/captures_index.py`) | `find(query).sort("captured_at", -1)` |
| Abrir, descargar, reenviar | `ManipulationService._locate` | `find_one({"_id": ...})` |
| Guardar una derivada | `ManipulationService._write_derived` | `insert_one` |
| Borrar | `ManipulationService.delete` | `delete_one` y `update_many` |

## 6. Operaciones

### 6.1 Guardar una captura

`CaptureStorage.save` (llamado al terminar una sesión con al menos un
paquete):

1. Escribe el PCAP con `wrpcap` de Scapy, en un hilo (`asyncio.to_thread`),
   creando la carpeta si falta.
2. Valida el documento con `CaptureIndex` e inserta `model_dump()`, con
   `protocol` como texto.
3. Si la inserción falla, **el PCAP se conserva** y se lanza
   `CaptureIndexError`, cuyo mensaje nombra el archivo: esos paquetes no se
   pueden volver a capturar y así al menos se abren en Wireshark. La
   captura no aparecerá en la lista (no tiene documento).

### 6.2 Listar y filtrar

`GET /api/captures/?protocol=&captured_date=&limit=` arma la consulta solo
con lo que llegó:

| Petición | Consulta |
|---|---|
| `/api/captures/` | `{}` (todas) |
| `?protocol=tcp` | `{"protocol": "tcp"}` |
| `?captured_date=2026-12-29` | `{"captured_at": {"$gte": 2026-12-29 00:00, "$lt": 2026-12-29 23:59:59.999999}}` |
| las dos | ambas condiciones (MongoDB las une con un `AND` implícito) |

La fecha se filtra por **rango** (`$gte` y `$lt`) porque `captured_at`
guarda también la hora: compararla por igualdad casi nunca coincidiría.

El cursor se **ordena antes de limitar** (de la más reciente a la más
antigua) y se materializa con `to_list(length=limit)`; `limit` va de 1 a
100 (100 por omisión). Inicio pide `limit=5`. El filtro de Manipulación
muestra las 100 más recientes que coincidan: las más antiguas siguen
guardadas y aparecen al filtrar por protocolo o fecha.

La colección no tiene índices propios (solo el de `_id`): con cientos de
documentos, ordenar en memoria es inmediato. Si creciera mucho, convendría
un índice en `captured_at` (y uno compuesto con `protocol`).

### 6.3 Abrir una captura

`ManipulationService._locate(capture_id)`:

1. Convierte el texto a `ObjectId` (si no se puede: 404).
2. `find_one({"_id": ...})` (si no hay documento: 404).
3. Comprueba que `filepath` quede **dentro de la carpeta de capturas**
   (`resolve()` + `is_relative_to`). Un documento que apuntara a otro lugar
   se trata como inexistente: ni se lee, ni se descarga, ni se borra.

Si el archivo ya no existe, se responde «El archivo de la captura ya no
existe en el servidor» (404); si está dañado, 500.

### 6.4 Guardar una derivada

Igual que §6.1 (archivo y después documento), pero si la inserción falla
**se borra el archivo nuevo**: la original sigue intacta y basta con volver
a guardar. El archivo se abre en modo exclusivo (`xb`) para no pisar otro.

### 6.5 Borrar

`DELETE /api/manipulation/captures/{id}` → `ManipulationService.delete`:

1. `_locate` (404 si no existe; nunca toca archivos fuera de la carpeta).
2. `delete_one({"_id": ...})`: la captura deja de aparecer en la lista.
3. `update_many({"source_capture_id": id}, {"$set": {"source_capture_id": null, "source_filename": <nombre>}})`:
   las derivadas de ella **se conservan** y dejan de apuntar a un ID que ya
   no existe.
4. Borra el archivo (`unlink(missing_ok=True)`, en un hilo). Si no se
   puede, queda en la carpeta y solo se registra en el log.

Responde `{id, filename, derived_updated}`. El orden evita el peor caso
(un documento que apunta a un archivo borrado): si algo falla a la mitad,
a lo sumo queda un archivo sin documento.

Un reenvío en curso no se ve afectado: carga los paquetes en memoria antes
de empezar.

## 7. Consistencia entre archivos y documentos

| Situación | Qué pasa |
|---|---|
| Falla MongoDB al guardar una captura | Archivo sin documento: se conserva a propósito y el error lo nombra |
| Falla MongoDB al guardar una derivada | Se borra el archivo nuevo |
| Falla el borrado del archivo | Archivo sin documento; queda en el log |
| Alguien borra un PCAP a mano | El documento sigue en la lista; abrirlo responde 404 y «Borrar» lo quita |
| Documento con `filepath` fuera de la carpeta | Se trata como inexistente |

No hay una tarea que reconcilie archivos sin documento: son raros, no
estorban y se pueden abrir con Wireshark desde `backend/captures/`.

## 8. La colección `settings`: conexión con GNS3

Un solo documento, escrito por `Gns3ConnectionService`
(`services/gns3_connection.py`) al guardar desde la ventana «Conexión con
GNS3» y leído al arrancar (`load_saved`):

```json
{
  "_id": "gns3",
  "url": "http://host.docker.internal:3080",
  "user": "admin",
  "password": {"nonce": BinData(…), "ciphertext": BinData(…)},
  "updated_at": ISODate("2027-01-01T02:56:37.516Z")
}
```

- `password` es `null` si GNS3 no pide autenticación (usuario vacío).
- Cifrado **AES-256-GCM** (`core/secret_box.py`, biblioteca
  `cryptography`): `nonce` de 12 bytes aleatorios en **cada** cifrado
  (repetirlo con la misma clave rompe GCM); `ciphertext` incluye la
  etiqueta de 16 bytes; datos asociados `escompack/gns3.password`, así que
  el texto cifrado no se descifra en otro campo.
- La clave (32 bytes) se crea la primera vez que hace falta, con
  `O_CREAT | O_EXCL` y permisos `0600`, en `ESCOMPACK_SECRET_KEY_FILE`
  (por omisión `/var/lib/escompack/secret.key`, volumen
  `escompack_secrets`). Fuera del repositorio y de la base de datos.
- Se escribe con `replace_one(..., upsert=True)` solo **después** de que
  `GET /v2/version` respondiera (o de que GNS3 no respondiera en absoluto):
  un 401, otro servicio o una versión distinta de 2.2 no guardan nada.
- Si al arrancar la contraseña no se descifra (`InvalidTag`: otra clave o
  datos alterados) o MongoDB no responde, se sigue con `GNS3_*` y
  `GET /api/gns3/connection` lo avisa en `notice`.
- La API nunca devuelve la contraseña: `Gns3ConnectionOut` solo trae
  `password_set`.

## 9. Pruebas

| Archivo (`backend/tests/`) | Qué prueba |
|---|---|
| `test_capture_storage.py` | Escribe el PCAP y su documento (protocolo como texto); sin paquetes no escribe nada; si MongoDB falla, el PCAP se conserva y el error lo nombra |
| `test_captures_index_router.py` | `id` en lugar de `_id`, sin `filepath`; filtro por protocolo; orden de la más reciente a la más antigua; `limit` (y 422 fuera de 1–100); derivada cuya original se borró |
| `test_manipulation.py` | Abrir (ID mal formado, inexistente, archivo borrado o dañado, ruta fuera de la carpeta), derivadas y su documento, y el borrado: documento y archivo, derivadas actualizadas, borrar una derivada no toca la original, archivo ya borrado o que no se puede borrar, nunca fuera de la carpeta |

Las pruebas usan colecciones falsas en memoria con las mismas operaciones
(`insert_one`, `find_one`, `find`, `delete_one`, `update_many`); no
necesitan un MongoDB en marcha.
