/** Fecha y hora en UTC, igual que el filtro de fecha de Manipulación. */
const DATE_FORMAT = new Intl.DateTimeFormat('es-MX', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'UTC',
});

/**
 * Da formato a la fecha de una captura. MongoDB la devuelve en UTC,
 * pero sin zona horaria.
 * 
 * @param {string} capturedAt - Fecha en formato ISO.
 * @returns {string}
 * @example
 * formatCapturedAt('2026-12-16T06:43:52.936000'); // '16 dic 2026, 6:43 a.m. UTC'
 */
export function formatCapturedAt(capturedAt) {
    const hasTimeZone = /(Z|[+-]\d{2}:\d{2})$/.test(capturedAt);
    const date = new Date(hasTimeZone ? capturedAt : `${capturedAt}Z`);
    return Number.isNaN(date.getTime()) ? capturedAt : `${DATE_FORMAT.format(date)} UTC`;
}

/** Fecha y hora de un paquete en UTC, con milisegundos. */
const PACKET_TIME_FORMAT = new Intl.DateTimeFormat('es-MX', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    fractionalSecondDigits: 3,
    hourCycle: 'h23',
    timeZone: 'UTC',
});

/**
 * Da formato a la marca de tiempo de un paquete (segundos desde la época
 * Unix, como la guarda el PCAP).
 * 
 * @param {number} timestamp - Segundos desde la época Unix.
 * @returns {string}
 * @example
 * formatPacketTime(1797402678.656449); // '16 dic 2026, 06:31:18.656 UTC'
 */
export function formatPacketTime(timestamp) {
    return `${PACKET_TIME_FORMAT.format(new Date(timestamp * 1000))} UTC`;
}
