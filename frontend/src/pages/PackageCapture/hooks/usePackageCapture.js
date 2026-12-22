import { useState, useEffect, useRef } from 'react';

import axios from 'axios';

import { playAppSound } from '@/utils/sounds';

const API_BASE = '/api/capture';

/**
 * Convierte un error de Axios en un mensaje para el usuario.
 *
 * @param {import('axios').AxiosError} error - Error de la petición.
 * @returns {string}
 */
function getErrorMessage(error) {
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) return 'Revisa los datos del formulario';
    return 'No se pudo iniciar la captura';
}

/**
 * Hook para gestionar la captura de paquetes de red en tiempo real.
 *
 * Inicia la captura con `POST /api/capture/start` y recibe los
 * paquetes por Server-Sent Events (`EventSource`) desde
 * `/api/capture/{id}/stream`.
 *
 * Suena al empezar, al reunir todos los paquetes y al fallar; no suena
 * si el usuario detiene la captura.
 *
 * @example
 * const { packets, isCapturing, error, startCapture } = usePacketCapture();
 */
export function usePacketCapture() {
    const [protocolSelected, setProtocolSelected] = useState('tcp');
    const [packets, setPackets] = useState([]);
    const [totalPackets, setTotalPackets] = useState(0);
    // 'idle', 'capturing', 'stopped' o 'finished'
    const [status, setStatus] = useState('idle');
    // Texto del enlace en captura; el elegido puede cambiar después.
    const [linkLabel, setLinkLabel] = useState('');
    // Protocolo en captura; el del formulario puede cambiar mientras tanto.
    const [capturedProtocol, setCapturedProtocol] = useState('');
    const [error, setError] = useState(null);
    const sourceRef = useRef(null);
    const sessionIdRef = useRef(null);
    const isMountedRef = useRef(false);

    const closeStream = () => {
        sourceRef.current?.close();
        sourceRef.current = null;
    };

    // Al salir de la vista se cierra el flujo; el backend detecta la
    // desconexión y detiene la captura.
    useEffect(() => {
        isMountedRef.current = true;
        return () => {
            isMountedRef.current = false;
            sourceRef.current?.close();
        };
    }, []);

    const isCapturing = status === 'capturing';

    const openStream = (sessionId, packetsRequested) => {
        const source = new EventSource(`${API_BASE}/${sessionId}/stream`);
        sourceRef.current = source;

        source.addEventListener('packet', (event) => {
            setPackets((prev) => [...prev, JSON.parse(event.data)]);
        });

        source.addEventListener('capture_finished', (event) => {
            closeStream();
            // Si no se reunieron todos los paquetes, se detuvo antes.
            const { packet_count: packetCount } = JSON.parse(event.data);
            const isComplete = packetCount >= packetsRequested;
            setStatus(isComplete ? 'finished' : 'stopped');
            if (isComplete) playAppSound('captureFinished');
        });

        source.addEventListener('capture_error', (event) => {
            closeStream();
            setError(JSON.parse(event.data).message);
            setStatus('stopped');
            playAppSound('error');
        });

        // Sin esto, EventSource reintentaría la conexión solo.
        source.onerror = () => {
            closeStream();
            setError('Se perdió la conexión con el servidor.');
            setStatus('stopped');
            playAppSound('error');
        };
    };

    /**
     * Inicia una captura en el enlace elegido.
     *
     * @param {React.FormEvent<HTMLFormElement>} event - Envío del formulario.
     * @param {Object} target - Enlace de GNS3 donde se captura.
     * @param {string} target.projectId - Identificador del proyecto.
     * @param {string} target.linkId - Identificador del enlace.
     * @param {string} target.linkLabel - Texto legible del enlace (p. ej. "PC1 e0 ↔ SW1 e0").
     */
    const startCapture = async (event, { projectId, linkId, linkLabel }) => {
        event.preventDefault();

        const formData = new FormData(event.target);
        const packetsRequested = Number(formData.get('input-packets-number'));

        closeStream();
        sessionIdRef.current = null; // la sesión anterior ya no se puede detener
        setError(null);
        setPackets([]);
        setTotalPackets(packetsRequested);
        setLinkLabel(linkLabel);
        setCapturedProtocol(protocolSelected);
        setStatus('capturing');

        try {
            const { data } = await axios.post(`${API_BASE}/start`, {
                project_id: projectId,
                link_id: linkId,
                packets: packetsRequested,
                protocol: protocolSelected,
            });
            // Se salió de la vista antes de la respuesta: sin flujo, el
            // backend no detectaría la desconexión.
            if (!isMountedRef.current) {
                axios.post(`${API_BASE}/${data.session_id}/stop`).catch(() => {});
                return;
            }
            sessionIdRef.current = data.session_id;
            openStream(data.session_id, packetsRequested);
            playAppSound('captureStarted');
        } catch (err) {
            setError(getErrorMessage(err));
            setStatus('idle');
            // fuera de la vista no se ve el mensaje: tampoco suena
            if (isMountedRef.current) playAppSound('error');
        }
    };

    /** Pide detener la captura en curso. */
    const stopCapture = async () => {
        if (!sessionIdRef.current) return;
        try {
            // El cierre llega por el flujo con `capture_finished`.
            await axios.post(`${API_BASE}/${sessionIdRef.current}/stop`);
        } catch {
            // Si el flujo ya terminó, no hay nada que detener.
            if (!sourceRef.current) return;
            // Cerrar el flujo también detiene la captura, y evita que la
            // vista se quede en "Capturando" si el backend no responde.
            closeStream();
            setError('No se pudo confirmar que la captura se detuvo.');
            setStatus('stopped');
            playAppSound('error');
        }
    };

    const progressPercentage = totalPackets > 0
        ? Math.min(100, Math.round((packets.length / totalPackets) * 100))
        : 0;

    return {
        protocolSelected,
        setProtocolSelected,
        packets,
        totalPackets,
        status,
        isCapturing,
        linkLabel,
        capturedProtocol,
        error,
        progressPercentage,
        startCapture,
        stopCapture,
    };
}
