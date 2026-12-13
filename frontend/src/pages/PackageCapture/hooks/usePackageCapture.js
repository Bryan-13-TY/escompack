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
    const [isCapturing, setIsCapturing] = useState(false);
    const [linkId, setLinkId] = useState('');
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

    const openStream = (sessionId) => {
        const source = new EventSource(`${API_BASE}/${sessionId}/stream`);
        sourceRef.current = source;

        source.addEventListener('packet', (event) => {
            setPackets((prev) => [...prev, JSON.parse(event.data)]);
        });

        source.addEventListener('capture_finished', () => {
            closeStream();
            setIsCapturing(false);
        });

        source.addEventListener('capture_error', (event) => {
            closeStream();
            setError(JSON.parse(event.data).message);
            setIsCapturing(false);
        });

        // Sin esto, EventSource reintentaría la conexión solo.
        source.onerror = () => {
            closeStream();
            setError('Se perdió la conexión con el servidor.');
            setIsCapturing(false);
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
        setIsCapturing(true);

        try {
            const { data } = await axios.post(`${API_BASE}/start`, {
                project_id: String(formData.get('input-project-id')).trim(),
                link_id: link,
                packets: packetsRequested,
                protocol: protocolSelected,
            });
            sessionIdRef.current = data.session_id;
            openStream(data.session_id);
        } catch (err) {
            setError(getErrorMessage(err));
            setIsCapturing(false);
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
        isCapturing,
        linkId,
        error,
        progressPercentage,
        startCapture,
        stopCapture,
    };
}
