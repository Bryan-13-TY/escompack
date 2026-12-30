import { useEffect, useState } from 'react';

import axios from 'axios';

import { describeApiError } from '@pages/PackageManipulation/hooks/useApiGet';

const PARSE_URL = '/api/topology-builder/parse';
/** Pausa al escribir antes de analizar, en milisegundos (*debounce*). */
export const ANALYSIS_DEBOUNCE_MS = 300;

/**
 * Hook que analiza el texto de la topología en el backend mientras se
 * escribe.
 *
 * Espera `ANALYSIS_DEBOUNCE_MS` desde la última tecla y manda el texto a
 * `POST /api/topology-builder/parse`; si el texto cambia antes de que
 * llegue la respuesta, la petición se cancela con un `AbortController`.
 * La respuesta se guarda junto con su texto y sus posiciones: así se sabe
 * si corresponde a lo actual (`isCurrent`) sin hacer `setState` dentro
 * del efecto.
 * Mientras llega la nueva, `analysis` conserva la anterior para que la
 * vista previa no parpadee.
 *
 * @param {string} text - Lo que hay en el editor.
 * @param {Object<string, {x: number, y: number}>} positions - Equipos
 *     acomodados a mano (`useTopologyPositions`); se comparan por identidad.
 * @returns {{analysis: Object|null, error: string|null, isCurrent: boolean}}
 *     `analysis` es la última respuesta (`AnalysisOut`), aunque sea de un
 *     texto anterior; `isCurrent` dice si ya es la del texto actual.
 */
export function useTopologyAnalysis(text, positions) {
    const [result, setResult] = useState({ text: null, positions: null, data: null, error: null });

    useEffect(() => {
        const controller = new AbortController();
        const timer = setTimeout(() => {
            axios.post(PARSE_URL, { text, positions }, { signal: controller.signal })
                .then(({ data }) => setResult({ text, positions, data, error: null }))
                .catch((error) => {
                    if (axios.isCancel(error)) return;
                    setResult((previous) => ({
                        text, positions, data: previous.data, error: describeApiError(error),
                    }));
                });
        }, ANALYSIS_DEBOUNCE_MS);

        return () => {
            clearTimeout(timer);
            controller.abort();
        };
    }, [text, positions]);

    const isCurrent = result.text === text && result.positions === positions;
    return {
        analysis: result.data,
        error: isCurrent ? result.error : null,
        isCurrent,
    };
}
