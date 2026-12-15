import { useCallback, useState } from 'react';

import { ACTIONS, ORIGIN, STATUS } from 'react-joyride';

// marca en el navegador que el usuario ya vio el recorrido
const TOUR_SEEN_KEY = 'escompack.captureTourSeen';

function hasSeenTour() {
    try {
        return localStorage.getItem(TOUR_SEEN_KEY) === 'true';
    } catch {
        return true; // sin almacenamiento disponible no se inicia solo
    }
}

function markTourAsSeen() {
    try {
        localStorage.setItem(TOUR_SEEN_KEY, 'true');
    } catch {
        // si no se puede guardar, el recorrido volverá a iniciarse solo
    }
}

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
    const [run, setRun] = useState(() => !hasSeenTour());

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
            markTourAsSeen();
        }
    }, []);

    return {
        run,
        tourKey,
        startTour,
        handleTourEvent,
    };
}
