import { useCallback, useEffect, useRef, useState } from 'react';

import axios from 'axios';

// cuántas capturas recientes se muestran en Home
const RECENT_LIMIT = 5;

/**
 * Hook que carga las capturas guardadas más recientes, con
 * `GET /api/captures/?limit=5`.
 * 
 * `status` es `loading`, `ready` o `error`. `retry` vuelve a pedirlas.
 * 
 * @example
 * const { captures, status, retry } = useRecentCaptures();
 */
export function useRecentCaptures() {
    const [captures, setCaptures] = useState([]);
    const [status, setStatus] = useState('loading');

    // descarta respuestas que llegan después de desmontar o de reintentar
    const requestRef = useRef(0);

    const load = useCallback(() => {
        const requestId = ++requestRef.current;
        return axios.get('/api/captures/', { params: { limit: RECENT_LIMIT } })
            .then(({ data }) => {
                if (requestId !== requestRef.current) return;
                setCaptures(data);
                setStatus('ready');
            })
            .catch(() => {
                if (requestId === requestRef.current) setStatus('error');
            });
    }, []);

    useEffect(() => {
        load();
        return () => {
            requestRef.current += 1;
        };
    }, [load]);

    const retry = useCallback(() => {
        setStatus('loading');
        load();
    }, [load]);

    return { captures, status, retry };
}
