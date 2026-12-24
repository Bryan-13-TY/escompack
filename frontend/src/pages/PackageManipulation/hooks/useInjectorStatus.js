import { useCallback, useEffect, useState } from 'react';

import axios from 'axios';

import { describeApiError } from '@pages/PackageManipulation/hooks/useApiGet';

/**
 * Hook que comprueba si el inyector de WSL está en ejecución
 * (`GET /api/forwarding/injector`): al montarse y cada vez que se llama
 * a `recheck`. Cada comprobación lleva un número; mientras la respuesta no
 * sea la de la última, `isChecking` es `true` (estado derivado).
 *
 * @returns {{isChecking: boolean, running: boolean, error: string|null, recheck: function}}
 */
export function useInjectorStatus() {
    const [version, setVersion] = useState(0);
    const [result, setResult] = useState({ version: -1, running: false, error: null });

    useEffect(() => {
        const controller = new AbortController();
        axios.get('/api/forwarding/injector', { signal: controller.signal })
            .then(() => setResult({ version, running: true, error: null }))
            .catch((error) => {
                if (axios.isCancel(error)) return;
                setResult({ version, running: false, error: describeApiError(error) });
            });
        return () => controller.abort();
    }, [version]);

    const recheck = useCallback(() => setVersion((current) => current + 1), []);
    const isChecking = result.version !== version;

    return {
        isChecking,
        running: !isChecking && result.running,
        error: isChecking ? null : result.error,
        recheck,
    };
}
