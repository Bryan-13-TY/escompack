import { useEffect, useState } from 'react';

import axios from 'axios';

const REQUIREMENTS_URL = '/api/topology-builder/requirements';
/** Cada cuánto se vuelve a preguntar mientras falte algo, en milisegundos. */
export const REQUIREMENTS_POLL_MS = 5000;

/**
 * Hook que consulta lo que GNS3 necesita para crear topologías
 * (`GET /api/topology-builder/requirements`): las plantillas que le
 * faltan (el c7200 no viene con GNS3) y la imagen del c7200 que ofrece
 * esta instalación.
 *
 * Pregunta al montarse y al volver a la ventana. Mientras falte una
 * plantilla, o GNS3 no responda (`missingTemplates` en `null`), repite cada
 * `REQUIREMENTS_POLL_MS`: así el error desaparece solo en cuanto el
 * usuario agrega el router en GNS3. Con todo en orden deja de preguntar.
 *
 * @returns {{missingTemplates: string[]|null, routerImage: {filename: string, size: number}|null}}
 */
export function useBuilderRequirements() {
    const [requirements, setRequirements] = useState({ missingTemplates: null, routerImage: null });
    const settled = requirements.missingTemplates?.length === 0;

    useEffect(() => {
        let controller = null;
        const load = () => {
            controller?.abort(); // una petición a la vez
            controller = new AbortController();
            axios.get(REQUIREMENTS_URL, { signal: controller.signal })
                .then(({ data }) => setRequirements({
                    missingTemplates: data.missing_templates,
                    routerImage: data.router_image,
                }))
                .catch(() => {
                    // cancelada o sin backend: se conserva lo último que se supo
                });
        };
        load();
        window.addEventListener('focus', load);
        const timer = settled ? null : setInterval(load, REQUIREMENTS_POLL_MS);
        return () => {
            window.removeEventListener('focus', load);
            if (timer) clearInterval(timer);
            controller?.abort();
        };
    }, [settled]);

    return requirements;
}
