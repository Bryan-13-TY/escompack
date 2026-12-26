import { useEffect, useState } from 'react';

import { DEFAULT_TEMPLATE } from '@pages/TopologyBuilder/templates';

/** Clave de `localStorage` donde se guarda el texto del editor. */
export const DRAFT_KEY = 'escompack.topologyDraft';

function readDraft() {
    try {
        return window.localStorage.getItem(DRAFT_KEY);
    } catch {
        return null; // almacenamiento bloqueado: se empieza con la plantilla
    }
}

/**
 * Hook con el texto del editor, guardado en el navegador.
 *
 * Así el texto sobrevive a recargar la página o a ir a otra vista, y no
 * hace falta pedir confirmación al salir. La primera vez empieza con la
 * plantilla predeterminada.
 *
 * @returns {[string, function(string): void]} El texto y cómo cambiarlo.
 */
export function useTopologyDraft() {
    const [text, setText] = useState(() => readDraft() ?? DEFAULT_TEMPLATE.text);

    useEffect(() => {
        try {
            window.localStorage.setItem(DRAFT_KEY, text);
        } catch {
            // sin almacenamiento, el texto solo dura mientras la vista esté abierta
        }
    }, [text]);

    return [text, setText];
}
