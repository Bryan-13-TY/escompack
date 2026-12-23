import { useCallback, useState } from 'react';

import axios from 'axios';

import { describeApiError } from '@pages/PackageManipulation/hooks/useApiGet';

/**
 * Guarda `blob` en el equipo del usuario con el nombre `filename`: crea un
 * enlace temporal con `download` y lo pulsa.
 *
 * @param {Blob} blob - Contenido del archivo.
 * @param {string} filename - Nombre con el que se guarda.
 */
function saveBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.append(link);
    link.click();
    link.remove();
    // el navegador ya tomó el archivo; se libera la memoria del blob
    setTimeout(() => URL.revokeObjectURL(url), 0);
}

/**
 * Convierte el error de una petición con `responseType: 'blob'` en un
 * mensaje: el `detail` de la API llega dentro de un `Blob` con JSON.
 *
 * @param {import('axios').AxiosError} error - Error de la petición.
 * @returns {Promise<string>}
 */
async function describeBlobError(error) {
    const body = error.response?.data;
    if (body instanceof Blob) {
        try {
            const detail = JSON.parse(await body.text()).detail;
            if (typeof detail === 'string') return detail;
        } catch {
            // no era JSON: se usa el mensaje general
        }
    }
    return describeApiError(error);
}

/**
 * Hook que descarga el archivo PCAP de una captura
 * (`GET /api/manipulation/captures/{id}/download`), byte por byte como
 * está guardado en el servidor.
 *
 * Se pide con axios y se guarda con un enlace temporal (en lugar de un
 * enlace directo) para mostrar en la vista el error del servidor, si lo
 * hay, en vez de que el navegador descargue el JSON del error.
 *
 * @param {string} baseUrl - `/api/manipulation/captures/{id}`.
 * @returns {{
 *   download: function(string): Promise<boolean>,
 *   isDownloading: boolean,
 *   error: string|null,
 * }}
 * @example
 * const { download } = useDownloadCapture(baseUrl);
 * const ok = await download('Capture_tcp_20261216_054452_8cb41e0a.pcap');
 */
export function useDownloadCapture(baseUrl) {
    const [isDownloading, setIsDownloading] = useState(false);
    const [error, setError] = useState(null);

    const download = useCallback(async (filename) => {
        setIsDownloading(true);
        setError(null);
        try {
            const { data } = await axios.get(`${baseUrl}/download`, { responseType: 'blob' });
            saveBlob(data, filename);
            return true;
        } catch (requestError) {
            setError(await describeBlobError(requestError));
            return false;
        } finally {
            setIsDownloading(false);
        }
    }, [baseUrl]);

    return { download, isDownloading, error };
}
