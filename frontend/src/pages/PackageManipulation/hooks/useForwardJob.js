import { useCallback, useEffect, useRef, useState } from 'react';

import axios from 'axios';

import { describeApiError } from '@pages/PackageManipulation/hooks/useApiGet';
import { FINAL_STATES } from '@pages/PackageManipulation/forwardSelection';
import { playAppSound } from '@/utils/sounds';

const API = '/api/forwarding';
/** Cada cuánto se consulta el avance, en milisegundos. */
export const POLL_MS = 500;

/**
 * Hook que lanza un reenvío a GNS3, sigue su avance y lo cancela.
 *
 * El reenvío corre en el backend: aunque se cierre la ventana o se cambie
 * de captura, sigue. Al montarse, el hook pregunta por el reenvío en curso
 * (`GET /jobs/current`) para retomarlo. Mientras no termine, consulta su
 * estado cada `POLL_MS` (*polling*, una consulta a la vez). Al terminar
 * suena `captureFinished`, o `error` si falló; siempre junto al mensaje de
 * la ventana.
 *
 * @returns {Object} `job`, `error`, `isStarting`, `isCancelling`, `isActive`
 *     y las acciones `start`, `cancel` y `dismiss`.
 */
export function useForwardJob() {
    const [job, setJob] = useState(null);
    const [error, setError] = useState(null);
    const [isStarting, setIsStarting] = useState(false);
    const [isCancelling, setIsCancelling] = useState(false);
    // el reenvío que se está siguiendo, para descartar respuestas viejas
    const jobIdRef = useRef(null);

    /** Guarda el estado nuevo y avisa con un sonido si acaba de terminar. */
    const update = useCallback((next) => {
        if (next.job_id !== jobIdRef.current) return;
        setJob((previous) => {
            const finishedNow = FINAL_STATES.has(next.state)
                && !(previous && FINAL_STATES.has(previous.state));
            if (finishedNow && next.state !== 'cancelled') {
                playAppSound(next.state === 'finished' ? 'captureFinished' : 'error');
            }
            return next;
        });
    }, []);

    // retoma el reenvío en curso (p. ej. tras recargar la página)
    useEffect(() => {
        let alive = true;
        axios.get(`${API}/jobs/current`)
            .then(({ data }) => {
                if (!alive || !data || jobIdRef.current) return;
                jobIdRef.current = data.job_id;
                setJob(data);
            })
            .catch(() => {
                // sin backend no hay nada que retomar; los errores se ven al usar la ventana
            });
        return () => {
            alive = false;
        };
    }, []);

    // consulta el avance mientras no termine (una consulta a la vez)
    const jobId = job?.job_id;
    const isActive = Boolean(job) && !FINAL_STATES.has(job.state);
    useEffect(() => {
        if (!isActive) return undefined;
        let inFlight = false;
        const timer = setInterval(() => {
            if (inFlight) return;
            inFlight = true;
            axios.get(`${API}/jobs/${jobId}`)
                .then(({ data }) => {
                    setError(null);
                    update(data);
                })
                .catch((err) => setError(describeApiError(err)))
                .finally(() => {
                    inFlight = false;
                });
        }, POLL_MS);
        return () => clearInterval(timer);
    }, [isActive, jobId, update]);

    /**
     * Pide el reenvío.
     *
     * @param {Object} request - Cuerpo de `POST /api/forwarding/jobs`.
     * @returns {Promise<{ok: boolean, status: number|null}>} Si el backend lo
     *     aceptó y, si no, el código HTTP (503: el inyector no está en ejecución).
     */
    const start = useCallback(async (request) => {
        setIsStarting(true);
        setError(null);
        try {
            const { data } = await axios.post(`${API}/jobs`, request);
            jobIdRef.current = data.job_id;
            setJob(data);
            return { ok: true, status: null };
        } catch (err) {
            setError(describeApiError(err));
            playAppSound('error');
            return { ok: false, status: err.response?.status ?? null };
        } finally {
            setIsStarting(false);
        }
    }, []);

    /** Detiene el reenvío; el backend responde cuando ya borró el Cloud. */
    const cancel = useCallback(async () => {
        if (!jobIdRef.current) return;
        setIsCancelling(true);
        try {
            const { data } = await axios.post(`${API}/jobs/${jobIdRef.current}/cancel`);
            update(data);
        } catch (err) {
            setError(describeApiError(err));
        } finally {
            setIsCancelling(false);
        }
    }, [update]);

    /** Olvida el reenvío terminado (o el error) para preparar otro. */
    const dismiss = useCallback(() => {
        jobIdRef.current = null;
        setJob(null);
        setError(null);
    }, []);

    return {
        job,
        error,
        isStarting,
        isCancelling,
        isActive,
        start,
        cancel,
        dismiss,
    };
}
