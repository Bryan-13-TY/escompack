/**
 * Marca, en el `localStorage` del navegador, qué recorridos guiados ya
 * vio el usuario. Cada recorrido usa su propia clave
 * (p. ej. `escompack.captureTourSeen`).
 */

/**
 * Indica si el usuario ya vio el recorrido de `key`.
 *
 * @param {string} key - Clave del recorrido en `localStorage`.
 * @returns {boolean} `true` si ya lo vio o si no hay almacenamiento
 * disponible (así el recorrido no se inicia solo cada vez).
 */
export function hasSeenTour(key) {
    try {
        return localStorage.getItem(key) === 'true';
    } catch {
        return true;
    }
}

/**
 * Guarda que el usuario ya vio el recorrido de `key`.
 *
 * @param {string} key - Clave del recorrido en `localStorage`.
 */
export function markTourAsSeen(key) {
    try {
        localStorage.setItem(key, 'true');
    } catch {
        // si no se puede guardar, el recorrido volverá a iniciarse solo
    }
}
