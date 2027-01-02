# Construcción de topologías, fase 4: IA que escribe el lenguaje

Especificación para construir la fase 4 del módulo de topologías. Las fases
1 a 3 están en [topology_module.md](topology_module.md); léela antes. Este
documento **no** describe código que exista todavía: es el plan acordado con
el autor el 2027-01-01, con las decisiones que faltan marcadas como
**abiertas**.

## 1. Qué se quiere

El alumno describe en español la topología que necesita («dos LAN unidas
por dos routers con OSPF, y que R2 se una al grupo 239.1.1.1») y la IA
escribe el **texto en el lenguaje de topologías**. El texto llega al editor
como un borrador: el alumno lo revisa, lo corrige si quiere y lo despliega
con «Crear en GNS3», igual que si lo hubiera escrito él.

## 2. Decisiones

### 2.1 Tomadas

| # | Decisión | Por qué |
|---|---|---|
| 1 | La IA **escribe el mismo lenguaje**; no genera configuraciones ni llamadas a GNS3 | El lenguaje ya se valida, se dibuja y se despliega. La IA solo sustituye al teclado |
| 2 | La IA **nunca despliega**. Su texto queda como borrador en el editor | El alumno aprende el lenguaje al leerlo y decide qué se crea |
| 3 | El backend valida la respuesta con `analyze` y, si hay errores, se los devuelve al modelo para que corrija: **hasta 3 vueltas** | `analyze` ya da los problemas con su línea y una sugerencia; es la retroalimentación que el modelo necesita |
| 4 | Se mantienen los límites del módulo: solo los equipos del catálogo, hasta `ESCOMPACK_TOPOLOGY_MAX_ROUTERS` routers y 40 equipos | Los aplica `analyze`, así que la IA no los puede saltar |
| 5 | La fase 4 solo se **especifica** antes del 2027-01-02; no se construye | El autor todavía no tiene proveedor |

### 2.2 Abiertas (las decide el autor)

**A. Proveedor del modelo.** El diseño no depende de uno: todo pasa por una
interfaz (sección 5.1), y cambiar de proveedor es escribir un adaptador. Hay
dos familias:

| Opción | A favor | En contra |
|---|---|---|
| API en la nube (cualquier proveedor con API de chat) | Modelos más capaces: menos vueltas de corrección | Requiere clave, internet y tiene costo por uso |
| Modelo local (por ejemplo, con un servidor compatible con la API de OpenAI en el equipo) | Sin costo ni clave; funciona sin internet | Necesita una computadora con memoria y GPU suficientes; un modelo pequeño se equivoca más con un lenguaje que no conoce |

Recomendación: empezar con una API en la nube, porque el lenguaje es nuevo
para cualquier modelo y uno más capaz lo aprende mejor del *prompt*. Dejar
el adaptador compatible con OpenAI para que un servidor local sea solo otra
URL.

**B. Dónde vive la clave.** El paquete de instalación no lleva `.env`
(sección 4.1.6 del reporte), así que `backend/.env` solo serviría en
desarrollo.

| Opción | Cómo |
|---|---|
| Recomendada | Un formulario «Configurar IA», como el de GNS3: la clave se guarda en MongoDB (`settings`, `_id: "ai"`) cifrada con `core/secret_box.py` (AES-256-GCM, la misma clave del volumen `secrets`), con otros datos asociados: `escompack/ai.api_key`. La API nunca la devuelve. Al guardar se prueba con una petición mínima al proveedor (401 → 422 y no se guarda) |
| Alternativa | Variables `ESCOMPACK_AI_PROVIDER`, `ESCOMPACK_AI_MODEL`, `ESCOMPACK_AI_API_KEY` en `.env` (desarrollo) o en el compose del paquete. Más simple, pero el usuario del paquete tendría que editar un archivo |

Se pueden tener las dos, como en GNS3: lo guardado gana a las variables.

**C. Quién calcula las IP.**

| Opción | Cómo | Riesgo |
|---|---|---|
| Recomendada: el modelo escribe las líneas `ip` | El *prompt* explica el plan de direcciones (una red por segmento, la puerta de enlace es el router); `analyze` detecta IP repetidas, fuera de red o faltantes y el modelo corrige | Alguna vuelta de corrección más |
| El modelo da solo la estructura y el backend reparte las subredes | Un paso nuevo, después del modelo, que agrega las líneas `ip` con la lógica de `_Suggestions` de `validator.py` | Más código, y el alumno no puede pedir redes concretas («usa 10.0.0.0/8») |

## 3. Flujo

```mermaid
sequenceDiagram
    actor A as Alumno
    participant F as Frontend (Topologías)
    participant B as Backend (TopologyAssistant)
    participant M as Modelo (proveedor)
    A->>F: Describe la topología y pulsa «Generar»
    F->>B: POST /api/topology-builder/assistant
    B->>M: Instrucciones + referencia + catálogo + ejemplos + descripción
    M-->>B: Texto en el lenguaje
    loop Hasta 3 vueltas mientras analyze encuentre errores
        B->>B: analyze(texto)
        B->>M: El texto y sus problemas, por línea
        M-->>B: Texto corregido
    end
    B-->>F: Texto, análisis y número de vueltas
    F->>A: Pide confirmar si reemplaza el texto actual
    A->>F: Revisa el borrador y, si quiere, «Crear en GNS3»
```

Las advertencias no provocan otra vuelta: solo los errores, porque una
advertencia no impide crear la topología y a veces es intencional.

## 4. Lo que recibe el modelo

### 4.1 Mensaje del sistema

Se arma en el backend cada vez, con datos del propio módulo, para que nunca
se desactualice:

1. **Rol y formato de salida:** responde **solo** con el texto en el
   lenguaje, sin explicaciones ni bloques de código; comentarios con `#` en
   español; no inventes equipos ni instrucciones.
2. **Referencia del lenguaje:** la tabla de instrucciones de la sección 3 de
   `topology_module.md`.
3. **Catálogo:** el de `GET /catalog` (tipos, plantilla y puertos de cada
   equipo) y el máximo de routers.
4. **Reglas que revisa `analyze`:** una red por segmento, el router es la
   puerta de enlace de las PC, OSPF o rutas para alcanzar otras redes,
   `multicast` en los routers que usan IGMP o MSDP.
5. **Ejemplos:** las plantillas del selector, completas.

Hoy la referencia vive en dos lugares (`LanguageHelp.jsx` y
`topology_module.md`) y las plantillas solo en el frontend
(`templates.js`). Para no tener tres copias:

- la referencia pasa a un módulo del backend
  (`services/topology_builder/reference.py`), con una prueba que falle si el
  parser acepta una palabra clave que la referencia no menciona;
- las plantillas pasan al backend y se sirven con
  `GET /api/topology-builder/templates`; el selector las pide ahí.

### 4.2 Mensaje del usuario

La descripción del alumno, tal cual, dentro de una etiqueta que la separa
de las instrucciones. Si el editor ya tiene texto y el alumno marca
«Modificar el texto actual», se agrega ese texto y se pide un cambio sobre
él («agrega una PC a la LAN de R2»).

### 4.3 Mensaje de corrección

```text
El texto tiene estos errores. Corrígelos y responde con el texto completo.

línea 7: «SW3» no está declarado. ¿Quisiste decir «SW2»?
línea 12: 192.168.1.1/24 ya la tiene PC1 (línea 10).
```

Los mensajes son los de `analyze`, con su línea: ya traen la sugerencia.

## 5. Backend

### 5.1 Archivos nuevos

| Archivo | Para qué |
|---|---|
| `services/topology_ai/provider.py` | `TopologyModel` (`Protocol`): `async def complete(messages: list[ChatMessage]) -> str`. Un adaptador por proveedor, con `httpx.AsyncClient` (ya es dependencia; sin SDK nuevo salvo motivo) |
| `services/topology_ai/prompt.py` | Arma los mensajes del sistema, del usuario y de corrección (sección 4) |
| `services/topology_ai/service.py` | `TopologyAssistant.generate(description, current_text=None)`: llama al modelo, limpia la respuesta, corre `analyze` y repite la corrección |
| `services/topology_ai/settings.py` | Si se elige el formulario (2.2 B): guardar, leer y probar la configuración, como `services/gns3_connection.py` |
| `schemas/topology_ai.py` | Entrada y salida de la API |

El router va en `routers/topology_builder.py`, delgado, como los demás.

### 5.2 Limpieza de la respuesta

Aunque se le pida solo texto, un modelo puede envolverlo en un bloque de
código o agregar una frase. Se quita un bloque de código si lo hay y se
conserva el texto tal cual. Lo que no sea lenguaje lo reporta `analyze`
como error y entra en la siguiente vuelta. Una respuesta de más de
`MAX_TEXT_LENGTH` caracteres (20 000) se rechaza.

### 5.3 API

`GET /api/topology-builder/assistant`: si la IA está configurada.

```json
{"configured": true, "provider": "…", "model": "…"}
```

`POST /api/topology-builder/assistant`

```json
{"description": "Dos LAN unidas por dos routers con OSPF", "text": null, "positions": {}}
```

Respuesta 200:

```json
{
  "text": "topologia \"Dos LAN con OSPF\"\n…",
  "analysis": { "ok": true, "issues": [], "devices": [], "links": [], "segments": [] },
  "rounds": 2
}
```

`analysis` es el mismo `AnalysisOut` de `/parse`, así que el frontend lo
dibuja sin cambios. Si tras 3 vueltas sigue con errores, se devuelve igual
(200, `ok: false`): el alumno ve el texto y sus problemas y termina él.

| Código | Cuándo | `detail` (ejemplo) |
|---|---|---|
| 422 | Descripción vacía o de más de 2 000 caracteres | «La descripción está vacía.» |
| 503 | La IA no está configurada | «La IA no está configurada. Agrega la clave en «Configurar IA».» |
| 502 | El proveedor respondió con error (clave inválida, sin saldo, límite de uso) | «El proveedor de IA rechazó la petición: …» |
| 504 | El proveedor no respondió a tiempo | «El proveedor de IA no respondió en 60 s.» |
| 409 | Ya hay una generación en curso | «Ya se está generando una topología.» |

Los errores se mapean en `error_handlers.py`, como los demás del dominio.

### 5.4 Petición síncrona

Una generación tarda de segundos a un minuto. Basta con una petición
normal: el nginx del paquete espera hasta 1 h y el proxy de Vite no tiene
límite. Una a la vez (un `asyncio.Lock`), con un tiempo límite por llamada
al modelo (`ESCOMPACK_AI_TIMEOUT`, 60 s) y uno total (`3 × límite`). Si se
vuelve lenta, se pasa al patrón de trabajos en segundo plano de
`TopologyDeployService` (202 y sondeo).

### 5.5 Configuración

| Variable | Por defecto | Para qué |
|---|---|---|
| `ESCOMPACK_AI_PROVIDER` | — | Adaptador (abierta, 2.2 A) |
| `ESCOMPACK_AI_MODEL` | — | Modelo del proveedor |
| `ESCOMPACK_AI_API_KEY` | — | Clave (o desde el formulario, 2.2 B) |
| `ESCOMPACK_AI_BASE_URL` | la del proveedor | Para un servidor local compatible |
| `ESCOMPACK_AI_MAX_ROUNDS` | 3 | Vueltas de corrección |
| `ESCOMPACK_AI_TIMEOUT` | 60 | Segundos por llamada |

## 6. Frontend

- **Dónde:** un botón «Describir con IA» en `TopologyHeader`, junto a las
  plantillas. Abre una ventana (como `Gns3ConnectionDialog`) con:
  - un área de texto para la descripción, con ejemplos en el *placeholder*;
  - la casilla «Modificar el texto actual» (solo si el editor tiene texto);
  - «Generar», con un indicador mientras espera y la opción de cancelar
    (aborta la petición con `AbortController`).
- **Resultado:** igual que una plantilla. Si el editor tiene un texto
  propio, `window.confirm` antes de reemplazarlo; las posiciones a mano se
  borran (`useTopologyPositions`). El texto se guarda como borrador
  (`useTopologyDraft`) y se analiza con el `/parse` de siempre.
- **Sin configurar:** el botón lleva a «Configurar IA» (si se elige el
  formulario) o explica cómo configurarla.
- Un mensaje dice cuántas vueltas hicieron falta y, si quedaron errores,
  que están en Problemas.
- **Recorrido guiado:** un paso sobre el botón («Describe tu topología y
  la IA escribe el texto; tú lo revisas antes de crearla»).
- Archivos: `components/AssistantDialog.jsx` y `hooks/useTopologyAssistant.js`,
  con sus entradas en `COMPONENTS_GUIDE.md`.

## 7. Seguridad y privacidad

- **Qué sale del equipo:** solo la descripción, el texto actual (si el
  alumno lo pide), la referencia, el catálogo y las plantillas. Nunca
  capturas, la conexión de GNS3 ni su contraseña.
- **La clave:** cifrada si va en MongoDB; nunca en respuestas, registros ni
  mensajes de error.
- **Inyección de instrucciones:** la respuesta del modelo nunca se ejecuta.
  Solo es texto que pasa por `analyze`, que acepta únicamente las
  instrucciones del lenguaje y los equipos del catálogo; el despliegue lo
  sigue decidiendo el alumno. La descripción va delimitada en el mensaje
  del usuario, y lo peor que logra es un texto con errores.
- **Costo:** una generación a la vez, límite de vueltas y de longitud de la
  descripción y de la respuesta. Si se implementa el `limit_req` de nginx
  (pendiente 6 de `CLAUDE.md`), incluir esta ruta.

## 8. Pruebas

- **pytest, sin red:** un `TopologyModel` falso con respuestas guionadas.
  Casos:
  - texto correcto a la primera (1 vuelta);
  - errores que se corrigen en la segunda;
  - errores que no se corrigen (3 vueltas, `ok: false`);
  - respuesta envuelta en un bloque de código;
  - respuesta demasiado larga;
  - proveedor con 401, 429 y sin respuesta (502/504);
  - sin configurar (503);
  - dos generaciones a la vez (409);
  - el mensaje de corrección lleva las líneas de `analyze`;
  - la referencia menciona todas las palabras clave del parser.
- **Adaptadores:** con `httpx.MockTransport`, que la petición lleve el
  modelo y la clave en la cabecera correcta y que la respuesta se lea bien.
- **Evaluación manual con el proveedor real:** 10 descripciones (una por
  protocolo, dos LAN con OSPF, rutas estáticas, un límite excedido y una
  ambigua). Se anota, por cada una, si terminó sin errores y en cuántas
  vueltas. Sirve para ajustar el *prompt* y para el capítulo V.
- **jsdom:** la ventana, la confirmación al reemplazar y el mensaje de
  vueltas, con respuestas simuladas.

## 9. Lo que no hace

- No despliega ni toca GNS3.
- No explica el texto ni responde preguntas: solo escribe el lenguaje.
- No conserva una conversación: cada «Generar» empieza de cero (con el texto
  actual si se marca la casilla).
- No agrega equipos ni instrucciones al lenguaje; si algo no se puede
  expresar, el modelo debe omitirlo y decirlo en un comentario `#`.

## 10. Orden de construcción

1. Mover la referencia y las plantillas al backend (`reference.py`,
   `GET /templates`) y su prueba. No depende del proveedor.
2. `prompt.py` y `service.py` con el modelo falso y todas sus pruebas.
3. Adaptador del proveedor elegido (2.2 A) y su configuración (2.2 B).
4. API, errores y pruebas del router.
5. Frontend: ventana, hook, recorrido y guía de componentes.
6. Evaluación manual con el proveedor real; ajustar el *prompt*.
7. Documentación: `topology_module.md` (Avance), README, sección 4.7 y
   capítulo V del reporte.
