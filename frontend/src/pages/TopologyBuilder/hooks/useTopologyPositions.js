import { useEffect, useState } from 'react';

import { readPositions, writePositions } from '@pages/TopologyBuilder/draft';

/**
 * Hook con las posiciones de los equipos que el alumno acomodó a mano en
 * el diagrama ampliado, guardadas en el navegador junto al borrador
 * (`draft.js`).
 *
 * Son `{nombre: {x, y}}` en píxeles de GNS3. Se mandan al backend al
 * analizar y al crear: esos equipos no se mueven y los demás se acomodan
 * solos a su alrededor. Un objeto vacío vuelve al acomodo automático.
 *
 * @returns {[Object<string, {x: number, y: number}>, function(Object): void]}
 *     Las posiciones y cómo cambiarlas.
 */
export function useTopologyPositions() {
    const [positions, setPositions] = useState(readPositions);

    useEffect(() => {
        writePositions(positions);
    }, [positions]);

    return [positions, setPositions];
}
