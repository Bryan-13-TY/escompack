import { useCallback, useEffect, useRef, useState } from 'react';

import axios from 'axios';

// cada cuánto se vuelve a comprobar la conexión
const CHECK_INTERVAL_MS = 30000;

// así empieza el `detail` del backend cuando GNS3 responde 401
const REJECTED_PREFIX = 'GNS3 rechazó';

/**
 * Hook que comprueba si el backend se comunica con GNS3, con
 * `GET /api/gns3/status`.
 * 
 * Comprueba al montarse, cada 30 segundos y al llamar a `recheck`.
 * `status` es `checking` hasta la primera respuesta y después
 * `connected` o `disconnected`; mientras vuelve a comprobar conserva el
 * último resultado para que el indicador no parpadee. `rejected` es `true`
 * si GNS3 respondió pero rechazó el usuario o la contraseña (el backend lo
 * indica en el `detail` del 502).
 * 
 * @example
 * const { status, version, rejected, rechecking, recheck } = useGns3Status();
 */
export function useGns3Status() {
    const [status, setStatus] = useState('checking');
    const [version, setVersion] = useState('');
    const [rejected, setRejected] = useState(false);
    const [rechecking, setRechecking] = useState(false);

    // descarta respuestas de comprobaciones anteriores
    const requestRef = useRef(0);

    const check = useCallback(() => {
        const requestId = ++requestRef.current;
        return axios.get('/api/gns3/status')
            .then(({ data }) => {
                if (requestId !== requestRef.current) return;
                setStatus('connected');
                setVersion(data.version);
                setRejected(false);
            })
            .catch((error) => {
                if (requestId !== requestRef.current) return;
                setStatus('disconnected');
                setVersion('');
                setRejected(String(error.response?.data?.detail ?? '').startsWith(REJECTED_PREFIX));
            })
            .finally(() => {
                if (requestId === requestRef.current) setRechecking(false);
            });
    }, []);

    useEffect(() => {
        check();
        const interval = setInterval(check, CHECK_INTERVAL_MS);
        return () => {
            clearInterval(interval);
            requestRef.current += 1; // ignora la respuesta pendiente
        };
    }, [check]);

    const recheck = useCallback(() => {
        setRechecking(true);
        check();
    }, [check]);

    return { status, version, rejected, rechecking, recheck };
}
