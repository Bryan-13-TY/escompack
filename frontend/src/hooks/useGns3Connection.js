import { useCallback, useEffect, useState } from 'react';

import axios from 'axios';

const CONNECTION_URL = '/api/gns3/connection';

/**
 * Convierte el error de una petición en un mensaje para el usuario.
 *
 * FastAPI responde la validación del cuerpo (422) con una lista de
 * errores; los errores propios traen `detail` como texto.
 *
 * @param {Error} error - Error de axios.
 * @returns {string}
 */
function describeError(error) {
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail) && detail[0]?.msg) {
        return detail[0].msg.replace(/^Value error, /, '');
    }
    return 'No se pudo comunicar con el servidor de ESCOMPack.';
}

/**
 * Hook de la ventana «Conexión con GNS3»: lee la conexión actual
 * (`GET /api/gns3/connection`, nunca trae la contraseña) y la guarda
 * (`PUT`), que antes prueba la conexión en el backend.
 *
 * `result` es la respuesta del último guardado: `{ connection, check }`,
 * con `check.reachable` en `false` si GNS3 no respondió (se guardó igual).
 * `saveError` es el motivo si no se guardó (usuario o contraseña
 * rechazados, otro servicio, versión).
 *
 * @example
 * const { connection, loadError, save, saving, saveError, result } = useGns3Connection();
 */
export function useGns3Connection() {
    const [connection, setConnection] = useState(null);
    const [loadError, setLoadError] = useState(null);
    const [saving, setSaving] = useState(false);
    const [saveError, setSaveError] = useState(null);
    const [result, setResult] = useState(null);

    useEffect(() => {
        const controller = new AbortController();
        axios.get(CONNECTION_URL, { signal: controller.signal })
            .then(({ data }) => setConnection(data))
            .catch((error) => {
                if (!axios.isCancel(error)) setLoadError(describeError(error));
            });
        return () => controller.abort();
    }, []);

    /**
     * Prueba y guarda la conexión.
     *
     * @param {{url: string, user: string, password: (string|null)}} values -
     *     `password` en `null` conserva la guardada.
     * @returns {Promise<boolean>} `true` si se guardó.
     */
    const save = useCallback(async (values) => {
        setSaving(true);
        setSaveError(null);
        setResult(null);
        try {
            const { data } = await axios.put(CONNECTION_URL, values);
            setConnection(data.connection);
            setResult(data);
            return true;
        } catch (error) {
            setSaveError(describeError(error));
            return false;
        } finally {
            setSaving(false);
        }
    }, []);

    return { connection, loadError, save, saving, saveError, result };
}
