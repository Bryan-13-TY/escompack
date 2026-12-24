/**
 * Selección de paquetes para el reenvío, por ejemplo «1-3, 7».
 *
 * Sigue las mismas reglas que `parse_selection` del backend (que es quien
 * decide): números y rangos `a-b` separados por comas o espacios, sin
 * repetidos. Aquí solo sirve para avisar antes de enviar y para contar
 * cuántos paquetes saldrán.
 *
 * @param {string} text - Lo que escribió el usuario.
 * @param {number} total - Paquetes de la captura (se numeran desde 1).
 * @returns {{count: number, error: string|null}}
 */
export function parseSelection(text, total) {
    const pieces = text.replace(/,/g, ' ').split(/\s+/).filter(Boolean);
    if (pieces.length === 0) {
        return { count: 0, error: 'Escribe qué paquetes reenviar, por ejemplo «1-3, 7».' };
    }

    const chosen = new Set();
    for (const piece of pieces) {
        const match = /^(\d+)(?:-(\d+))?$/.exec(piece);
        if (!match) {
            return { count: 0, error: `«${piece}» no es un número de paquete ni un rango como «1-3».` };
        }
        const start = Number(match[1]);
        const end = match[2] === undefined ? start : Number(match[2]);
        if (start > end) {
            return { count: 0, error: `El rango «${piece}» está al revés; escríbelo como «${end}-${start}».` };
        }
        if (start < 1 || end > total) {
            return { count: 0, error: `La captura tiene ${total} paquetes; «${piece}» se sale de ese rango.` };
        }
        for (let number = start; number <= end; number++) chosen.add(number);
    }
    return { count: chosen.size, error: null };
}

/** Pausa máxima entre paquetes con intervalo fijo, en milisegundos (como el backend). */
export const MAX_INTERVAL_MS = 60000;

/** Etapas de un reenvío que ya no cambian. */
export const FINAL_STATES = new Set(['finished', 'failed', 'cancelled']);

/**
 * Escribe una duración en segundos de forma legible: «0.5 s», «2 min 5 s».
 *
 * @param {number} seconds - Duración en segundos.
 * @returns {string}
 */
export function formatDuration(seconds) {
    if (seconds < 60) return `${Number(seconds.toFixed(1))} s`;
    const minutes = Math.floor(seconds / 60);
    const rest = Math.round(seconds % 60);
    return rest ? `${minutes} min ${rest} s` : `${minutes} min`;
}
