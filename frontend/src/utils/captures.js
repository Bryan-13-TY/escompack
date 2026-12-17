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
