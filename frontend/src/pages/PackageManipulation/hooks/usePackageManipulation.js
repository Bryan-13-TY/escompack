import { useCallback, useEffect, useRef, useState } from "react";

import axios from "axios";

/**
 * Hook para gestionar el filtrado de capturas (por ahora).
 * 
 * Maneja la petición HTTP con `/api/captures/` para obtener los
 * capturas de acuerdo al protocolo y fecha de captura. Al montarse
 * carga todas las capturas guardadas, y vuelve a cargarlas al limpiar
 * el filtro.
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
    }
}
