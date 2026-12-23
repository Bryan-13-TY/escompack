import { useCallback, useState } from 'react';

import axios from 'axios';

import { describeApiError } from '@pages/PackageManipulation/hooks/useApiGet';
import { playAppSound } from '@/utils/sounds';

/**
 * Hook que guarda los cambios de una captura como un PCAP derivado
 * (`POST /api/manipulation/captures/{id}/save`). La captura original no
 * cambia.
 *
 * Si el backend rechaza los cambios (422), devuelve en `invalidNumbers`
 * los paquetes con errores que trae la respuesta (`packets`), para
 * marcarlos en la lista. Suena al guardar y al fallar.
 *
 * @param {string} baseUrl - `/api/manipulation/captures/{id}`.
 * @returns {{
 *   save: function(Array<Object>): Promise<{ok: boolean, invalidNumbers: number[]}>,
 *   isSaving: boolean,
 *   error: string|null,
 *   derived: Object|null,
 *   dismiss: function(): void,
 * }}
 * @example
 * const { save } = useSaveCapture(baseUrl);
 * await save([{ number: 1, changes: [{ header: 'ipv4', field: 'ttl', value: 5, manual: false }] }]);
 */
export function useSaveCapture(baseUrl) {
    const [isSaving, setIsSaving] = useState(false);
    const [error, setError] = useState(null);
    const [derived, setDerived] = useState(null);

    const save = useCallback(async (edits) => {
        setIsSaving(true);
        setError(null);
        setDerived(null);
        try {
            const { data } = await axios.post(`${baseUrl}/save`, { edits });
            setDerived(data);
            playAppSound('captureSaved');
            return { ok: true, invalidNumbers: [] };
        } catch (requestError) {
            setError(describeApiError(requestError));
            playAppSound('error');
            const packets = requestError.response?.data?.packets ?? {};
            return { ok: false, invalidNumbers: Object.keys(packets).map(Number) };
        } finally {
            setIsSaving(false);
        }
    }, [baseUrl]);

    /** Oculta el resultado o el error del último guardado. */
    const dismiss = useCallback(() => {
        setError(null);
        setDerived(null);
    }, []);

    return { save, isSaving, error, derived, dismiss };
}
