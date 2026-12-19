import { useEffect, useState } from 'react';

import axios from 'axios';

/**
 * Convierte un error de axios en un mensaje para el usuario. Usa el
 * `detail` del backend (ya viene en español) cuando lo hay; los errores
 * de validación de la petición (lista de FastAPI) se unen en uno.
 *
 * @param {Error} error - Error de la petición.
 * @returns {string}
 */
export function describeApiError(error) {
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    // errores de validación de FastAPI: una lista con un `msg` por problema
    if (Array.isArray(detail)) return detail.map((item) => item.msg).join(' ');
    if (error.response) return `El servidor respondió con el código ${error.response.status}.`;
    return 'No se pudo conectar con el servidor.';
}

/**
 * Hook que hace una petición GET cada vez que cambia la URL.
 *
 * Al cambiar la URL, la petición anterior se cancela con un
 * `AbortController`, así que nunca se muestra la respuesta de una URL
 * vieja. Mientras llega la nueva, `previousData` conserva la última
 * respuesta para que la vista no parpadee.
 *
 * @param {string|null} url - Ruta relativa (`/api/...`); `null` no pide nada.
 * @returns {{data: any, previousData: any, error: string|null, isLoading: boolean}}
 * @example
 * const { data, error, isLoading } = useApiGet('/api/captures/');
 */
export function useApiGet(url) {
    // la respuesta guarda su URL: así se sabe si corresponde a la actual
    const [result, setResult] = useState({ url: null, data: null, error: null });

    useEffect(() => {
        if (!url) return undefined;

        const controller = new AbortController();
        axios.get(url, { signal: controller.signal })
            .then((response) => setResult({ url, data: response.data, error: null }))
            .catch((error) => {
                if (axios.isCancel(error)) return;
                setResult({ url, data: null, error: describeApiError(error) });
            });

        return () => controller.abort();
    }, [url]);

    const isCurrent = url !== null && result.url === url;

    return {
        data: isCurrent ? result.data : null,
        previousData: result.data,
        error: isCurrent ? result.error : null,
        isLoading: url !== null && !isCurrent,
    };
}
