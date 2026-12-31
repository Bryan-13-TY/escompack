import { useCallback, useEffect, useRef, useState } from "react";

import axios from "axios";

import { describeApiError } from '@pages/PackageManipulation/hooks/useApiGet';

/**
 * Hook para gestionar el filtrado de capturas (por ahora).
 * 
 * Maneja la petición HTTP con `/api/captures/` para obtener los
 * capturas de acuerdo al protocolo y fecha de captura. Al montarse
 * carga todas las capturas guardadas, y vuelve a cargarlas al limpiar
 * el filtro.
 *
 * También borra capturas (`DELETE /api/manipulation/captures/{id}`): la
 * borrada sale de la lista sin volver a buscar, y `deletion` describe el
 * resultado del último borrado para mostrarlo en el filtro.
 * 
 * @example
 * const { captures, capturedProtocol, capturedDate } =
 * usePackageManipulation();
 */
export function usePackageManipulation() {
    const [protocolSelected, setProtocolSelected] = useState('');
    const [capturedDate, setCapturedDate] = useState('');
    const [capturedProtocol, setCapturedProtocol] = useState('');
    const [captures, setCaptures] = useState([]);
    const [hasSearched, setHasSearched] = useState(false);
    // ID de la captura que se está borrando
    const [deletingId, setDeletingId] = useState(null);
    // resultado del último borrado: { ok, message }
    const [deletion, setDeletion] = useState(null);

    // contador para descartar respuestas de búsquedas anteriores
    const requestRef = useRef(0);

    // pide las capturas al backend y guarda solo la respuesta más reciente
    const fetchCaptures = useCallback((protocol = '', date = '') => {
        const requestId = ++requestRef.current;

        // se contruyen los parámetros solo con lo que se selecciono
        // formulario
        const params = {};
        if (protocol) params.protocol = protocol;
        if (date) params.captured_date = date;

        return axios.get('/api/captures/', { params })
            .then((response) => {
                if (requestId !== requestRef.current) return;
                setCaptures(response.data);
                setCapturedDate(date);
                setCapturedProtocol(protocol);
                setHasSearched(true);
            })
            .catch((error) => {
                console.error('Error al filtrar capturas:', error.response?.data || error.message);
            });
    }, []);

    // al abrir el filtro se muestran todas las capturas guardadas
    useEffect(() => {
        fetchCaptures();
    }, [fetchCaptures]);

    /**
     * Borra la captura y la quita de la lista.
     *
     * Un 404 significa que ya no existía (p. ej. se borró en otra
     * pestaña): también sale de la lista.
     *
     * @param {Object} capture - Captura de la lista (`id`, `filename`).
     * @returns {Promise<boolean>} `true` si la captura ya no existe.
     */
    const deleteCapture = async (capture) => {
        setDeletingId(capture.id);
        setDeletion(null);
        const removeFromList = () => setCaptures((list) => list.filter((item) => item.id !== capture.id));
        try {
            const { data } = await axios.delete(`/api/manipulation/captures/${encodeURIComponent(capture.id)}`);
            removeFromList();
            const kept = data.derived_updated;
            setDeletion({
                ok: true,
                message: `Se borró «${data.filename}».`
                    + (kept ? ` ${kept === 1 ? 'La captura editada' : `Las ${kept} capturas editadas`} a partir de ella se ${kept === 1 ? 'conserva' : 'conservan'}.` : ''),
            });
            return true;
        } catch (error) {
            if (error.response?.status === 404) {
                removeFromList();
                setDeletion({ ok: true, message: `«${capture.filename}» ya no existía.` });
                return true;
            }
            setDeletion({ ok: false, message: `No se pudo borrar «${capture.filename}»: ${describeApiError(error)}` });
            return false;
        } finally {
            setDeletingId(null);
        }
    };

    // reseteamos todo el filtro y volvemos a mostrar todas las capturas
    const resetProtocol = () => {
        setProtocolSelected('');
        fetchCaptures();
    }

    const getCaptures = (e) => {
        e.preventDefault(); // evita que se recargue la página

        const formData = new FormData(e.target);
        fetchCaptures(
            formData.get('capture-protocol') ?? '',
            formData.get('input-captured-date') ?? '',
        );
    }

    return {
        protocolSelected,
        setProtocolSelected,
        resetProtocol,
        getCaptures,
        captures,
        capturedDate,
        capturedProtocol,
        hasSearched,
        deleteCapture,
        deletingId,
        deletion,
    }
}
