/**
 * Cuenta los problemas de cada gravedad, para el resumen de la vista.
 *
 * @param {Object[]} issues - Problemas del análisis (`severity`).
 * @returns {{error: number, warning: number, info: number}}
 */
export function countIssues(issues) {
    const counts = { error: 0, warning: 0, info: 0 };
    for (const issue of issues) counts[issue.severity] += 1;
    return counts;
}
