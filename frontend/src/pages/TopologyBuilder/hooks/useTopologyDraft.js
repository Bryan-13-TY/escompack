import { useEffect, useState } from 'react';

import { DEFAULT_TEMPLATE } from '@pages/TopologyBuilder/templates';
import { readDraft, writeDraft } from '@pages/TopologyBuilder/draft';

/**
 * Hook con el texto del editor, guardado en el navegador (`draft.js`).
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
        writeDraft(text);
    }, [text]);

    return [text, setText];
}
