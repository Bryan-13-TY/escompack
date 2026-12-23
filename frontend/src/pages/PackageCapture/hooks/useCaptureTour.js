import { useCallback, useState } from 'react';

import { ACTIONS, ORIGIN, STATUS } from 'react-joyride';

import { hasSeenTour, markTourAsSeen } from '@/utils/tourStorage';

// marca en el navegador que el usuario ya vio el recorrido
const TOUR_SEEN_KEY = 'escompack.captureTourSeen';

/**
 * Hook para controlar el recorrido guiado de la vista de captura.
 * 
 * El recorrido se inicia solo la primera vez que se abre la vista
 * en el navegador, y después con `startTour`.
 * 
 * @example
 * const { run, tourKey, startTour, handleTourEvent } = useCaptureTour();
 */
export function useCaptureTour() {
    const [run, setRun] = useState(() => !hasSeenTour(TOUR_SEEN_KEY));

    // cambia en cada inicio para que el recorrido empiece desde el primer paso
    const [tourKey, setTourKey] = useState(0);

    const startTour = useCallback(() => {
        setTourKey((key) => key + 1);
        setRun(true);
    }, []);

    const handleTourEvent = useCallback((data, controls) => {
        // la tecla Esc termina el recorrido
        if (data.action === ACTIONS.CLOSE && data.origin === ORIGIN.KEYBOARD) {
            controls.skip();
            return;
        }

        if (data.status === STATUS.FINISHED || data.status === STATUS.SKIPPED) {
            setRun(false);
            markTourAsSeen(TOUR_SEEN_KEY);
        }
    }, []);

    return {
        run,
        tourKey,
        startTour,
        handleTourEvent,
    };
}
