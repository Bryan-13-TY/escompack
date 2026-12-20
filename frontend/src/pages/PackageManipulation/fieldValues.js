/**
 * Utilidades para comparar, validar y enviar los valores de los campos
 * que el usuario edita. Siguen las mismas reglas que
 * `services/packet_editor/values.py` en el backend.
 */

/** Un entero en decimal o en hexadecimal con prefijo `0x`. */
const UINT_RE = /^(0x[0-9a-f]+|\d+)$/i;

/**
 * Forma canónica de un valor, para saber si el usuario lo dejó igual que
 * el original aunque lo haya escrito distinto (`0x40` y `64`, MAC en
 * mayúsculas o con guiones, hexadecimal con espacios…).
 *
 * @param {string} kind - Tipo del campo (`mac`, `ipv4`, `uint`, `flags`, `hex`).
 * @param {any} value - Valor escrito o recibido del backend.
 * @returns {string}
 */
function canonical(kind, value) {
    switch (kind) {
        case 'flags':
            return [...value].sort().join(',');
        case 'hex':
            return String(value).replace(/[\s:]/g, '').toLowerCase();
        case 'uint': {
            const text = String(value).trim();
            return UINT_RE.test(text) ? String(Number(text)) : text;
        }
        default: // mac, ipv4
            return String(value).trim().toLowerCase().replaceAll('-', ':');
    }
}

/**
 * Indica si dos valores de un campo son el mismo.
 *
 * @param {string} kind - Tipo del campo.
 * @param {any} a - Primer valor.
 * @param {any} b - Segundo valor.
 * @returns {boolean}
 */
export function sameValue(kind, a, b) {
    return canonical(kind, a) === canonical(kind, b);
}

/**
 * Valor tal como se manda al backend: los enteros en decimal se mandan
 * como número; lo demás, tal cual (el backend acepta `0x…` como texto y
 * explica lo que no sea válido).
 *
 * @param {string} kind - Tipo del campo.
 * @param {any} value - Valor escrito por el usuario.
 * @returns {any}
 */
export function toApiValue(kind, value) {
    if (kind === 'uint') {
        const text = String(value).trim();
        if (/^\d+$/.test(text)) return Number(text);
    }
    return value;
}

/**
 * Cambios de un paquete con la forma que pide la API
 * (`{header, field, value, manual}`), sin los datos que solo usa el
 * navegador.
 *
 * @param {Object} changes - Cambios del paquete (`'encabezado.campo'` → cambio).
 * @returns {Array<Object>}
 */
export function toApiChanges(changes) {
    return Object.values(changes).map(({ header, field, kind, value, manual, action }) => (
        action
            // agregar o quitar una opción: `value` es el tipo de la opción nueva
            ? { header, action, value: action === 'add' ? value : null }
            : { header, field, value: toApiValue(kind, value), manual }
    ));
}

/**
 * Valida en el navegador un entero contra su ancho en bits, para avisar
 * al instante sin esperar la vista previa.
 *
 * @param {string} text - Lo que escribió el usuario.
 * @param {number} bits - Ancho del campo.
 * @returns {string|null} El error, o `null` si el valor cabe.
 */
export function uintError(text, bits) {
    const trimmed = String(text).trim();
    if (!UINT_RE.test(trimmed)) return 'Escribe un número entero (decimal o 0x…).';
    const maximum = 2 ** bits - 1;
    if (Number(trimmed) > maximum) return `El valor debe estar entre 0 y ${maximum}.`;
    return null;
}

/**
 * Agrupa una cadena hexadecimal por bytes: `'45000054'` → `'45 00 00 54'`.
 *
 * @param {string} hex - Bytes en hexadecimal, sin separadores.
 * @returns {string}
 */
export function groupBytes(hex) {
    return hex.match(/.{1,2}/g)?.join(' ') ?? '';
}

/**
 * Clave de un cambio: un campo de un encabezado.
 *
 * @param {string} header - Clave del encabezado (`ipv4`, `pim_opt0`…).
 * @param {string} field - Clave del campo.
 * @returns {string}
 */
export function changeKey(header, field) {
    return `${header}.${field}`;
}

/**
 * Clave del cambio que agrega o quita la opción `header` (IPv4 o TCP).
 * Empieza con la clave del encabezado, como la de sus campos, para que
 * cuente como un cambio de esa tarjeta.
 *
 * @param {string} header - Clave de la opción (`tcp_opt3`, `tcp_new0`…).
 * @returns {string}
 */
export function optionChangeKey(header) {
    return changeKey(header, '#option');
}
