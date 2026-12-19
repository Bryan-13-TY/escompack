import { useCallback, useEffect, useMemo, useState } from 'react';

import axios from 'axios';

import { toApiChanges } from '@pages/PackageManipulation/fieldValues';
import { describeApiError } from '@pages/PackageManipulation/hooks/useApiGet';

/** Espera tras la última edición antes de pedir la vista previa (*debounce*). */
const PREVIEW_DELAY_MS = 300;

/**
 * Hook que pide la vista previa de un paquete con sus cambios
 * (`POST .../packets/{n}/preview`) 300 ms después de la última edición
 * (técnica de *debounce*: cada edición reinicia la espera).
 *
 * Siempre se mandan todos los cambios del paquete sobre el paquete
 * original. Al cambiar de nuevo, la petición en curso se cancela, así que
 * nunca se muestra la vista previa de cambios viejos. Además recuerda si
 * la última vista previa de cada paquete fue válida, para marcar en la
 * lista los paquetes con errores, y la última vista previa válida del
 * paquete: si un cambio es inválido, la vista sigue mostrando esa en vez
 * de volver a la captura original.
 *
 * @param {string} baseUrl - `/api/manipulation/captures/{id}`.
 * @param {number|null} number - Paquete (desde 1); `null` no pide nada.
 * @param {Object} changes - Cambios del paquete (ver `usePacketEdits`).
 * @returns {{
 *   result: Object|null,
 *   lastValidPacket: Object|null,
 *   isPending: boolean,
 *   error: string|null,
 *   invalidNumbers: Set<number>,
 *   markInvalid: function(number[]): void,
 * }}
 */
export function usePacketPreview(baseUrl, number, changes) {
    const body = useMemo(() => ({ changes: toApiChanges(changes) }), [changes]);
    const hasChanges = body.changes.length > 0;

    // la petición se identifica por paquete y cambios
    const requestKey = number !== null && hasChanges ? `${number}:${JSON.stringify(body)}` : null;

    const [response, setResponse] = useState({ key: null, number: null, data: null, error: null });
    const [validity, setValidity] = useState({}); // { [número]: true | false }
    const [lastValid, setLastValid] = useState({ number: null, packet: null });

    useEffect(() => {
        if (requestKey === null) return undefined;

        const controller = new AbortController();
        const timer = setTimeout(() => {
            axios.post(`${baseUrl}/packets/${number}/preview`, body, { signal: controller.signal })
                .then(({ data }) => {
                    setResponse({ key: requestKey, number, data, error: null });
                    setValidity((previous) => ({ ...previous, [number]: data.valid }));
                    if (data.valid) setLastValid({ number, packet: data.packet });
                })
                .catch((error) => {
                    if (axios.isCancel(error)) return;
                    setResponse({ key: requestKey, number, data: null, error: describeApiError(error) });
                });
        }, PREVIEW_DELAY_MS);

        return () => {
            clearTimeout(timer);
            controller.abort();
        };
    }, [baseUrl, number, body, requestKey]);

    const isCurrent = requestKey !== null && response.key === requestKey;
    // mientras llega la nueva, se conserva la última del mismo paquete
    const sameNumber = hasChanges && response.number === number;

    const invalidNumbers = useMemo(
        () => new Set(Object.entries(validity)
            .filter(([, valid]) => !valid)
            .map(([key]) => Number(key))),
        [validity],
    );

    // el guardado puede descubrir errores en paquetes que no se previsualizaron
    const markInvalid = useCallback((numbers) => {
        setValidity((previous) => ({
            ...previous,
            ...Object.fromEntries(numbers.map((item) => [item, false])),
        }));
    }, []);

    return {
        markInvalid,
        result: sameNumber ? response.data : null,
        lastValidPacket: hasChanges && lastValid.number === number ? lastValid.packet : null,
        error: isCurrent ? response.error : null,
        isPending: requestKey !== null && !isCurrent,
        invalidNumbers,
    };
}
