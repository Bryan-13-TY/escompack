/**
 * Geometría del diagrama de topologías: tamaño de la píldora de cada equipo
 * (ícono y nombre), dónde van las etiquetas de los puertos y qué parte del
 * lienzo hay que mostrar.
 *
 * Las posiciones `x`, `y` de un equipo son su centro, en píxeles de GNS3
 * (las mismas que manda el backend). Kode Mono es monoespaciada: el ancho
 * de un nombre se calcula con el ancho de un carácter, sin medir el texto.
 */

/** Tamaño de letra del nombre, en píxeles. */
export const NAME_FONT_SIZE = 15;
/** Ancho de un carácter de Kode Mono: 0.6 em. */
export const NAME_CHAR_WIDTH = NAME_FONT_SIZE * 0.6;
export const ICON_SIZE = 22;
export const PILL_HEIGHT = 40;
/** Márgenes dentro de la píldora y separación entre ícono y nombre. */
export const PILL_PADDING = 12;
export const PILL_GAP = 8;
/** Separación entre el borde de la píldora y la etiqueta del puerto. */
export const PORT_GAP = 20;
/** Alto de una línea de IP bajo la píldora y su separación. */
export const ADDRESS_LINE = 15;
export const ADDRESS_GAP = 16;
/** Ancho aproximado de un carácter de las IP (12 px). */
export const ADDRESS_CHAR_WIDTH = 12 * 0.6;
/** Margen alrededor del dibujo, para las etiquetas de los puertos. */
export const MARGIN = 50;

/**
 * Medidas de la píldora de un equipo.
 *
 * @param {string} name - Nombre del equipo.
 * @returns {{width: number, height: number}}
 */
export function pillSize(name) {
    return {
        width: PILL_PADDING * 2 + ICON_SIZE + PILL_GAP + name.length * NAME_CHAR_WIDTH,
        height: PILL_HEIGHT,
    };
}

/**
 * Distancia del centro de la píldora a su borde en una dirección: la del
 * rectángulo que la contiene (las esquinas redondeadas casi no cambian la
 * etiqueta, que queda `PORT_GAP` más allá).
 *
 * @param {{width: number, height: number}} size - Medidas de la píldora.
 * @param {number} ux - Dirección horizontal (vector unitario).
 * @param {number} uy - Dirección vertical.
 * @returns {number}
 */
export function edgeDistance(size, ux, uy) {
    const byX = Math.abs(ux) > 1e-9 ? size.width / 2 / Math.abs(ux) : Infinity;
    const byY = Math.abs(uy) > 1e-9 ? size.height / 2 / Math.abs(uy) : Infinity;
    return Math.min(byX, byY);
}

/**
 * IP con prefijo de las interfaces de un equipo, en orden.
 *
 * @param {Object} device - Equipo del análisis.
 * @returns {string[]}
 */
export function addressesOf(device) {
    return device.interfaces.filter((iface) => iface.address).map((iface) => iface.address);
}

/**
 * Parte del lienzo que ocupa el dibujo: píldoras, IP bajo ellas (si se
 * muestran) y un margen para las etiquetas de los puertos.
 *
 * @param {Object[]} devices - Equipos con `x`, `y`, `name` e `interfaces`.
 * @param {boolean} showAddresses - Si se dibujan las IP.
 * @returns {{x: number, y: number, width: number, height: number}} Para el `viewBox`.
 */
export function drawingBox(devices, showAddresses) {
    let left = Infinity;
    let right = -Infinity;
    let top = Infinity;
    let bottom = -Infinity;
    for (const device of devices) {
        const size = pillSize(device.name);
        let halfWidth = size.width / 2;
        let below = size.height / 2;
        const addresses = showAddresses ? addressesOf(device) : [];
        if (addresses.length) {
            const longest = Math.max(...addresses.map((address) => address.length));
            halfWidth = Math.max(halfWidth, (longest * ADDRESS_CHAR_WIDTH) / 2);
            below += ADDRESS_GAP + ADDRESS_LINE * addresses.length;
        }
        left = Math.min(left, device.x - halfWidth);
        right = Math.max(right, device.x + halfWidth);
        top = Math.min(top, device.y - size.height / 2);
        bottom = Math.max(bottom, device.y + below);
    }
    return {
        x: left - MARGIN,
        y: top - MARGIN,
        width: right - left + 2 * MARGIN,
        height: bottom - top + 2 * MARGIN,
    };
}

/**
 * Red de cada segmento, una sola vez: en el primer enlace que lo toca.
 *
 * @param {Object[]} links - Enlaces del análisis.
 * @param {Object[]} segments - Segmentos del análisis.
 * @returns {Map<number, string>} Red por índice de enlace.
 */
export function networkLabels(links, segments) {
    const segmentOf = new Map();
    segments.forEach((segment, index) => {
        for (const member of segment.members) segmentOf.set(`${member.device}:${member.port}`, index);
    });
    const labels = new Map();
    const labelled = new Set();
    links.forEach((link, index) => {
        const segment = [link.a, link.b]
            .map((end) => segmentOf.get(`${end.device}:${end.port}`))
            .find((found) => found !== undefined);
        if (segment === undefined || labelled.has(segment) || !segments[segment].network) return;
        labelled.add(segment);
        labels.set(index, segments[segment].network);
    });
    return labels;
}

/**
 * Convierte un punto de la pantalla a coordenadas del lienzo, con la caja
 * que muestra el SVG y el rectángulo que ocupa en pantalla (el SVG se
 * dibuja con su misma proporción, así que basta una regla de tres).
 *
 * @param {number} clientX - Posición horizontal del puntero.
 * @param {number} clientY - Posición vertical del puntero.
 * @param {{x: number, y: number, width: number, height: number}} box - `viewBox`.
 * @param {{left: number, top: number, width: number, height: number}} rect - `getBoundingClientRect()`.
 * @returns {{x: number, y: number}}
 */
export function toCanvas(clientX, clientY, box, rect) {
    return {
        x: box.x + ((clientX - rect.left) * box.width) / rect.width,
        y: box.y + ((clientY - rect.top) * box.height) / rect.height,
    };
}
