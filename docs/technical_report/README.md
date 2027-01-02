# Reporte técnico de ESCOMPack: Diseño y pruebas

**Trabajo Terminal:** 2027-A020
**Para quién es:** los sinodales y el director del Trabajo Terminal. Explica
cómo está diseñada la aplicación y por qué, con diagramas y ejemplos reales,
sin necesidad de leer el código. La documentación para desarrolladores,
con nombres de archivos y funciones, está en
[`../technical_documentation/`](../technical_documentation/).

Estas secciones reemplazan el capítulo IV del reporte anterior (versión
con WebSocket) y agregan el capítulo V. Los capítulos I a III se conservan,
con las correcciones que se indican en
[`correcciones_capitulos_1_3.md`](correcciones_capitulos_1_3.md).

## Índice

| Sección | Archivo |
|---|---|
| 3.4 Metodología: iteraciones del modelo en espiral (corrige el cap. III) | [3_4_metodologia.md](3_4_metodologia.md) |
| 4.1 Arquitectura | [4_1_arquitectura.md](4_1_arquitectura.md) |
| 4.2 Interfaz de usuario | [4_2_interfaz.md](4_2_interfaz.md) |
| 4.3 Modelo de datos | [4_3_modelo_de_datos.md](4_3_modelo_de_datos.md) |
| 4.4 Módulo de captura | [4_4_captura.md](4_4_captura.md) |
| 4.5 Módulos de manipulación y exportación | [4_5_manipulacion.md](4_5_manipulacion.md) |
| 4.6 Módulo de reenvío | [4_6_reenvio.md](4_6_reenvio.md) |
| 4.7 Módulo de construcción de topologías | [4_7_topologias.md](4_7_topologias.md) |
| 4.8 Decisiones de diseño y limitaciones | [4_8_decisiones.md](4_8_decisiones.md) |
| V. Pruebas y resultados | [5_pruebas.md](5_pruebas.md) |
| Anexo A. Módulos y archivos del código | [anexo_a_codigo.md](anexo_a_codigo.md) |

## Convenciones

- Las figuras están en **Mermaid**, que GitHub y VS Code dibujan
  directamente. Para pasarlas a Word se exportan como imagen (por ejemplo
  con [mermaid.live](https://mermaid.live)).
- Las figuras y tablas se numeran por sección (Figura 4.1.1, Tabla 4.1.1)
  para que se puedan renumerar al armar el documento final.
- Los ejemplos de peticiones y respuestas de la API son reales o tienen
  exactamente la forma que devuelve la aplicación; solo se acortan los
  identificadores largos.
