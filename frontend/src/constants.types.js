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
