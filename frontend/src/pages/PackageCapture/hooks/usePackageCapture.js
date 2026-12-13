import { useState, useEffect, useRef } from "react";

import axios from 'axios';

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
 * @example
 * const { packets, isCapturing, error, startCapture } = usePacketCapture();
 */
export function usePacketCapture() {
    const [protocolSelected, setProtocolSelected] = useState('tcp');
    const [packets, setPackets] = useState([]);
    const [totalPackets, setTotalPackets] = useState(0);
    // 'idle', 'capturing', 'stopped' o 'finished'
    const [status, setStatus] = useState('idle');
    const [linkId, setLinkId] = useState('');
    // Protocolo en captura; el del formulario puede cambiar mientras tanto.
    const [capturedProtocol, setCapturedProtocol] = useState('');
    const [error, setError] = useState(null);
    const sourceRef = useRef(null);
    const sessionIdRef = useRef(null);

    const closeStream = () => {
        sourceRef.current?.close();
        sourceRef.current = null;
    };

    // Al salir de la vista se cierra el flujo; el backend detecta la
    // desconexión y detiene la captura.
    useEffect(() => () => sourceRef.current?.close(), []);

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
            setStatus(packetCount >= packetsRequested ? 'finished' : 'stopped');
        });

        source.addEventListener('capture_error', (event) => {
            closeStream();
            setError(JSON.parse(event.data).message);
            setStatus('stopped');
        });

        // Sin esto, EventSource reintentaría la conexión solo.
        source.onerror = () => {
            closeStream();
            setError('Se perdió la conexión con el servidor.');
            setStatus('stopped');
        };
    };

    const startCapture = async (e) => {
        e.preventDefault();

        const formData = new FormData(e.target);
        const packetsRequested = Number(formData.get('input-packets-number'));
        const link = String(formData.get('input-link-id')).trim();

        closeStream();
        setError(null);
        setPackets([]);
        setTotalPackets(packetsRequested);
        setLinkId(link);
        setCapturedProtocol(protocolSelected);
        setStatus('capturing');

        try {
            const { data } = await axios.post(`${API_BASE}/start`, {
                project_id: String(formData.get('input-project-id')).trim(),
                link_id: link,
                packets: packetsRequested,
                protocol: protocolSelected,
            });
            sessionIdRef.current = data.session_id;
            openStream(data.session_id, packetsRequested);
        } catch (err) {
            setError(getErrorMessage(err));
            setStatus('idle');
        }
    };

    const stopCapture = async () => {
        if (!sessionIdRef.current) return;
        try {
            // El cierre llega por el flujo con `capture_finished`.
            await axios.post(`${API_BASE}/${sessionIdRef.current}/stop`);
        } catch {
            setError('No se pudo detener la captura.');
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
        linkId,
        capturedProtocol,
        error,
        progressPercentage,
        startCapture,
        stopCapture,
    };
}
