import { useCallback, useState } from 'react';

import { ACTIONS, EVENTS, ORIGIN, STATUS } from 'react-joyride';

import { hasSeenTour, markTourAsSeen } from '@/utils/tourStorage';

// marca en el navegador que el usuario ya vio el recorrido
const TOUR_SEEN_KEY = 'escompack.topologyTourSeen';

/**
 * Hook para controlar el recorrido guiado de la vista de construcción de
 * topologías (igual que `useCaptureTour`).
 *
 * El recorrido se inicia solo la primera vez que se abre la vista en el
 * navegador, y después con `startTour`. Al empezar llama a `onStart`: la
 * vista lo usa para cargar una plantilla si el texto está vacío, porque
 * los paneles de problemas, diagrama y configuración solo tienen algo que
 * mostrar con una topología escrita.
 *
 * @param {function(): void} onStart - Se llama cuando el recorrido empieza.
 * @returns {{run: boolean, tourKey: number, startTour: function, handleTourEvent: function}}
 *
 * @example
 * const { run, tourKey, startTour, handleTourEvent } = useTopologyTour(loadExampleIfEmpty);
 */
export function useTopologyTour(onStart) {
    const [run, setRun] = useState(() => !hasSeenTour(TOUR_SEEN_KEY));

    // cambia en cada inicio para que el recorrido empiece desde el primer paso
    const [tourKey, setTourKey] = useState(0);

    const startTour = useCallback(() => {
        setTourKey((key) => key + 1);
        setRun(true);
    }, []);

    const handleTourEvent = useCallback((data, controls) => {
        // también cubre el inicio automático de la primera visita
        if (data.type === EVENTS.TOUR_START) {
            onStart();
            return;
        }

        // la tecla Esc termina el recorrido
        if (data.action === ACTIONS.CLOSE && data.origin === ORIGIN.KEYBOARD) {
            controls.skip();
            return;
        }

        if (data.status === STATUS.FINISHED || data.status === STATUS.SKIPPED) {
            setRun(false);
            markTourAsSeen(TOUR_SEEN_KEY);
        }
    }, [onStart]);

    return {
        run,
        tourKey,
        startTour,
        handleTourEvent,
    };
}
