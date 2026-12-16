/**
 * Icono de FontAwesome
 * @typedef {import('@fortawesome/fontawesome-svg-core').IconDefinition} IconDefinition
 */

/**
 * Estructura para la selección del protocolo en el formulario.
 * @typedef {Object} ProtocolInput
 * @property {string} id - identificador único del protocolo.
 * @property {string} label - etiqueta del input.
 * @property {string} icon - imagen del icono del protocolo por tema.
 */

/**
 * Estructura para la galería de protocolos soportados
 * @typedef {Object} ProtocolCard
 * @property {string} icon - imagen del icono del protocolo por tema.
 * @property {string} acronym - acrónimo oficial del protocolo.
 * @property {string} rep - significado del acrónimo.
 * @property {string} description - explicación sobre el propósito del protocolo.
 * @property {string} layer - capa a la que pertenece el protocolo.
 * @property {IconDefinition} layer_icon - icono de FontAwesome de la capa.
 * @property {ProtocolCapture} capture - cómo generar el tráfico del protocolo.
 */

/**
 * Cómo generar el tráfico de un protocolo en su topología.
 * @typedef {Object} ProtocolCapture
 * @property {string} topology - clave de la topología en `CAPTURE_TOPOLOGIES`.
 * @property {string|null} device - equipo donde se ejecuta el comando.
 * @property {string|null} command - comando que genera el tráfico; null si llega solo.
 * @property {string} note - qué genera el comando o qué esperar.
 * @property {string} [warning] - condición que hay que cumplir antes.
 */

/**
 * Equipo de una topología de captura.
 * @typedef {Object} TopologyNode
 * @property {string} name - nombre del equipo en GNS3.
 * @property {'pc'|'router'} kind - tipo de equipo, para su icono.
 * @property {string} port - interfaz conectada al otro equipo.
 * @property {string} address - dirección IP con su máscara.
 * @property {string} config - comandos de configuración del equipo.
 */

/**
 * Topología de GNS3 para capturar uno o varios protocolos.
 * @typedef {Object} CaptureTopology
 * @property {string} title - descripción corta de la topología.
 * @property {string} setup - cómo armarla en GNS3.
 * @property {TopologyNode[]} nodes - los dos equipos, conectados entre sí.
 * @property {{device: string, command: string, note: string}|null} verify - comprobación antes de capturar.
 */

/**
 * Estructura para la sección de desarrolladores.
 * @typedef {Object} Developer
 * @property {string} id - identificador único del desarrollador.
 * @property {string|null} photo - foto del desarrollador, si es null se muestra un icono.
 * @property {string} name - nombre completo.
 * @property {string} role - rol dentro del proyecto.
 * @property {string} description - descripción breve.
 * @property {string} [email] - correo electrónico.
 * @property {string} [linkedin] - URL del perfil de LinkedIn.
 * @property {string} [github] - URL del perfil de GitHub.
 */

/**
 * Estructura de un paso de la sección "¿Cómo funciona?".
 * @typedef {Object} HowItWorksStep
 * @property {string} id - identificador único del paso.
 * @property {IconDefinition} icon - icono de FontAwesome del paso.
 * @property {string} title - nombre corto del paso.
 * @property {string} description - explicación de lo que hace el usuario.
 */

/**
 * Configuración de estilos e icono asignado a cada rol del botón.
 * @typedef {Object} ButtonRoleConfig
 * @property {string} className - clases CSS para el botón.
 * @property {IconDefinition} icon - icono de FontAwesome para el rol.
 */

/**
 * Configuración de la animación del icono de los botones
 * @typedef {Object} IconAnimationConfig
 * @property {string} className - clases CSS para el botón.
 * @property {string} direction - dirección de la animación.
 */

export {}; // Módulo ES6
