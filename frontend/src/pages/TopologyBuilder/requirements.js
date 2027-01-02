/** Descarga de la imagen de IOS del c7200 (la sirve el backend). */
export const ROUTER_IMAGE_URL = '/api/topology-builder/router-image';

/** Plantilla del router: GNS3 no la trae, el usuario la crea con la imagen. */
export const ROUTER_TEMPLATE = 'c7200';

/**
 * Mensaje del error cuando GNS3 no tiene una plantilla que usa el texto.
 *
 * @param {string} template - Nombre de la plantilla (`c7200`, `VPCS`…).
 * @returns {string}
 */
export function missingTemplateMessage(template) {
    if (template === ROUTER_TEMPLATE) {
        return 'No cuentas con el router c7200 en GNS3: descárgalo con el botón junto al selector '
            + 'de plantillas y agrégalo en GNS3 (Edit > Preferences > Dynamips > IOS routers) '
            + 'con el nombre c7200. Este error se quita solo al agregarlo.';
    }
    return `GNS3 no tiene la plantilla «${template}»: agrégala con ese nombre.`;
}

/**
 * Agrega al análisis un error por cada plantilla que falta en GNS3 y que
 * el texto usa, en la línea del primer equipo que la usa, y lo marca como
 * no desplegable (`ok: false`).
 *
 * El análisis del backend no consulta GNS3 (se pide en cada pausa al
 * escribir); las plantillas se revisan aparte (`useBuilderRequirements`)
 * y se combinan aquí.
 *
 * @param {Object|null} analysis - Análisis del texto.
 * @param {string[]|null} missingTemplates - Plantillas que faltan; `null` si no se sabe.
 * @returns {Object|null} El mismo análisis si no falta nada que use.
 */
export function withMissingTemplates(analysis, missingTemplates) {
    if (!analysis || !missingTemplates?.length) return analysis;
    const issues = missingTemplates.flatMap((template) => {
        const first = analysis.devices.find((device) => device.template === template);
        return first ? [{ severity: 'error', message: missingTemplateMessage(template), line: first.line }] : [];
    });
    if (issues.length === 0) return analysis;
    return { ...analysis, ok: false, issues: [...issues, ...analysis.issues] };
}
