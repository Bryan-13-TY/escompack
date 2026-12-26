import { useCallback, useEffect, useRef, useState } from 'react';

import axios from 'axios';

import { describeApiError } from '@pages/PackageManipulation/hooks/useApiGet';
import { playAppSound } from '@/utils/sounds';

const API = '/api/topology-builder/deployments';
/** Cada cuánto se consulta el avance, en milisegundos. */
export const POLL_MS = 500;
/** Estados en que el despliegue ya terminó. */
export const FINAL_STATES = new Set(['finished', 'failed', 'cancelled']);

/**
 * Hook que crea la topología en GNS3, sigue su avance y lo cancela.
 *
 * Funciona igual que el reenvío de Manipulación (`useForwardJob`): el
 * despliegue corre en el backend, así que al montarse se pregunta por el
 * que esté en curso (`GET /deployments/current`) para retomarlo, y
 * mientras no termine se consulta su estado cada `POLL_MS` (*polling*,
 * una consulta a la vez). Al terminar suena `captureFinished`, o `error`
 * si falló; siempre junto al mensaje del panel.
 *
 * @returns {Object} `job`, `error`, `isStarting`, `isCancelling`, `isActive`
 *     y las acciones `start`, `cancel` y `dismiss`.
 */
export function useDeployJob() {
    const [job, setJob] = useState(null);
    const [error, setError] = useState(null);
    const [isStarting, setIsStarting] = useState(false);
    const [isCancelling, setIsCancelling] = useState(false);
    // el despliegue que se está siguiendo, para descartar respuestas viejas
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

    // retoma el despliegue en curso (p. ej. tras recargar la página)
    useEffect(() => {
        let alive = true;
        axios.get(`${API}/current`)
            .then(({ data }) => {
                if (!alive || !data || jobIdRef.current) return;
                jobIdRef.current = data.job_id;
                setJob(data);
            })
            .catch(() => {
                // sin backend no hay nada que retomar; el análisis ya muestra el error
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
            axios.get(`${API}/${jobId}`)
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
     * Pide crear la topología.
     *
     * @param {{text: string, start_nodes: boolean}} request - Cuerpo de
     *     `POST /api/topology-builder/deployments`.
     * @returns {Promise<boolean>} Si el backend lo aceptó.
     */
    const start = useCallback(async (request) => {
        setIsStarting(true);
        setError(null);
        try {
            const { data } = await axios.post(API, request);
            jobIdRef.current = data.job_id;
            setJob(data);
            return true;
        } catch (err) {
            setError(describeApiError(err));
            playAppSound('error');
            return false;
        } finally {
            setIsStarting(false);
        }
    }, []);

    /** Detiene el despliegue; el backend responde cuando ya borró el proyecto. */
    const cancel = useCallback(async () => {
        if (!jobIdRef.current) return;
        setIsCancelling(true);
        try {
            const { data } = await axios.post(`${API}/${jobIdRef.current}/cancel`);
            update(data);
        } catch (err) {
            setError(describeApiError(err));
        } finally {
            setIsCancelling(false);
        }
    }, [update]);

    /** Olvida el despliegue terminado (o el error) para preparar otro. */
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
