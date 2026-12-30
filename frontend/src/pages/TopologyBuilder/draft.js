import { DEFAULT_TEMPLATE, REPLACE_QUESTION, findTemplate, isReplaceable } from '@pages/TopologyBuilder/templates';

/**
 * Borrador del editor de topologías, guardado en `localStorage`.
 *
 * Lo usan el editor (`useTopologyDraft`) y quien quiera abrir la vista con
 * un texto ya cargado, como la ventana de topología de cada protocolo en
 * Inicio: escribe el borrador y después navega a `/topology`, que lo lee
 * al montarse. Así no hace falta pasar el texto por la URL ni cargarlo con
 * un efecto.
 *
 * Junto al texto se guardan las posiciones de los equipos que el alumno
 * acomodó en el diagrama ampliado (`POSITIONS_KEY`): se mandan al backend
 * al analizar y al crear en GNS3. Cambiar de plantilla las borra, porque
 * son de otra topología.
 */

/** Clave de `localStorage` donde se guarda el texto del editor. */
export const DRAFT_KEY = 'escompack.topologyDraft';

/** Clave de `localStorage` con las posiciones fijadas a mano: `{nombre: {x, y}}`. */
export const POSITIONS_KEY = 'escompack.topologyPositions';
/** Sin posiciones fijadas: todos los equipos se acomodan solos. */
export const NO_POSITIONS = Object.freeze({});

/**
 * Lee el borrador guardado.
 *
 * @returns {string|null} El texto, o `null` si no hay o el almacenamiento está bloqueado.
 */
export function readDraft() {
    try {
        return window.localStorage.getItem(DRAFT_KEY);
    } catch {
        return null;
    }
}

/**
 * Guarda el borrador.
 *
 * @param {string} text - Texto del editor.
 * @returns {boolean} Si se pudo guardar.
 */
export function writeDraft(text) {
    try {
        window.localStorage.setItem(DRAFT_KEY, text);
        return true;
    } catch {
        return false; // sin almacenamiento, el texto solo dura mientras la vista esté abierta
    }
}

/**
 * Lee las posiciones fijadas a mano.
 *
 * @returns {Object<string, {x: number, y: number}>} Por nombre de equipo;
 *     vacío si no hay, están dañadas o el almacenamiento está bloqueado.
 */
export function readPositions() {
    try {
        const parsed = JSON.parse(window.localStorage.getItem(POSITIONS_KEY) ?? '{}');
        const valid = parsed && typeof parsed === 'object' && !Array.isArray(parsed)
            && Object.values(parsed).every((point) => Number.isInteger(point?.x) && Number.isInteger(point?.y));
        return valid ? parsed : NO_POSITIONS;
    } catch {
        return NO_POSITIONS;
    }
}

/**
 * Guarda las posiciones fijadas a mano (un objeto vacío las borra).
 *
 * @param {Object<string, {x: number, y: number}>} positions - Por nombre de equipo.
 * @returns {boolean} Si se pudo guardar.
 */
export function writePositions(positions) {
    try {
        if (Object.keys(positions).length === 0) window.localStorage.removeItem(POSITIONS_KEY);
        else window.localStorage.setItem(POSITIONS_KEY, JSON.stringify(positions));
        return true;
    } catch {
        return false;
    }
}

/**
 * Deja una plantilla como borrador, para abrirla en `/topology`. Si el
 * borrador actual tiene texto escrito a mano, pide confirmación con la
 * misma pregunta que el selector de plantillas.
 *
 * @param {string} key - Clave de la plantilla.
 * @returns {boolean} `true` si la plantilla quedó como borrador (se puede navegar).
 */
export function loadTemplateAsDraft(key) {
    const template = findTemplate(key);
    if (!template) return false;
    const current = readDraft() ?? DEFAULT_TEMPLATE.text;
    if (current !== template.text && !isReplaceable(current) && !window.confirm(REPLACE_QUESTION)) {
        return false;
    }
    if (!writeDraft(template.text)) return false;
    writePositions(NO_POSITIONS); // eran de la topología anterior
    return true;
}
