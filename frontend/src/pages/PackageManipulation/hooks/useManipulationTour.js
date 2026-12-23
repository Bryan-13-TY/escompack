import { useCallback, useState } from 'react';

import { ACTIONS, EVENTS, ORIGIN, STATUS } from 'react-joyride';

import { FILTER_STEPS } from '@pages/PackageManipulation/tourSteps';
import { hasSeenTour, markTourAsSeen } from '@/utils/tourStorage';

// marca en el navegador que el usuario ya vio el recorrido
const TOUR_SEEN_KEY = 'escompack.manipulationTourSeen';

/**
 * Hook para controlar el recorrido guiado de la vista de manipulación.
 *
 * El recorrido se inicia solo la primera vez que se abre la vista en el
 * navegador, y después con `startTour`. Es un recorrido **controlado**
 * de Joyride (la página lleva el paso en `stepIndex`) porque cruza dos
 * pantallas: sus pasos del filtro (`FILTER_STEPS`) abren la ventana
 * modal (`showsFilter`) y los siguientes necesitan una captura abierta.
 *
 * En el paso de los resultados, el usuario puede pulsar «Manipular» en
 * una captura (la página avisa con `captureOpened`) o «Siguiente», que
 * abre la primera con `openFirstCapture`. Si no hay ninguna captura, el
 * recorrido termina ahí.
 *
 * @param {function(): boolean} openFirstCapture - Abre la primera captura
 * de los resultados; devuelve `false` si no hay ninguna.
 * @example
 * const tour = useManipulationTour(openFirstCapture);
 * <ManipulationTour key={tour.tourKey} run={tour.run} stepIndex={tour.stepIndex} onEvent={tour.handleTourEvent} />
 */
export function useManipulationTour(openFirstCapture) {
    const [run, setRun] = useState(() => !hasSeenTour(TOUR_SEEN_KEY));
    const [stepIndex, setStepIndex] = useState(0);

    // cambia en cada inicio para que el recorrido empiece desde el primer paso
    const [tourKey, setTourKey] = useState(0);

    const startTour = useCallback(() => {
        setTourKey((key) => key + 1);
        setStepIndex(0);
        setRun(true);
    }, []);

    const finishTour = useCallback(() => {
        setRun(false);
        setStepIndex(0);
        markTourAsSeen(TOUR_SEEN_KEY);
    }, []);

    // «Manipular» en el paso de los resultados continúa en el área de trabajo
    const captureOpened = useCallback(() => {
        if (run && stepIndex === FILTER_STEPS.results) setStepIndex(FILTER_STEPS.results + 1);
    }, [run, stepIndex]);

    const handleTourEvent = useCallback((data, controls) => {
        // la tecla Esc termina el recorrido
        if (data.action === ACTIONS.CLOSE && data.origin === ORIGIN.KEYBOARD) {
            controls.skip();
            return;
        }

        if (data.status === STATUS.FINISHED || data.status === STATUS.SKIPPED) {
            finishTour();
            return;
        }

        // en modo controlado, Joyride solo avisa; el paso lo cambia la página.
        // Un elemento que no aparece se salta en la misma dirección.
        if (data.type !== EVENTS.STEP_AFTER && data.type !== EVENTS.TARGET_NOT_FOUND) return;

        if (data.action === ACTIONS.PREV) {
            setStepIndex(Math.max(data.index - 1, 0));
            return;
        }

        if (data.index === FILTER_STEPS.results && data.action === ACTIONS.NEXT && !openFirstCapture()) {
            finishTour(); // sin capturas no hay nada más que mostrar
            return;
        }

        // pasar del último paso termina el recorrido (Joyride emite FINISHED)
        setStepIndex(data.index + 1);
    }, [finishTour, openFirstCapture]);

    return {
        run,
        stepIndex,
        tourKey,
        startTour,
        handleTourEvent,
        captureOpened,
        showsFilter: run && stepIndex >= FILTER_STEPS.first && stepIndex <= FILTER_STEPS.results,
    };
}
