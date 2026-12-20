import { useEffect } from 'react';
import { useBlocker } from 'react-router-dom';

/** Estado de navegación que marca un cambio de captura ya confirmado. */
export const CONFIRMED_NAVIGATION = { leaveConfirmed: true };

/**
 * Pide confirmación antes de salir de la captura con cambios sin guardar.
 *
 * Detiene cualquier navegación dentro de la aplicación (enlaces del
 * header, «Atrás» y «Adelante» del navegador) que lleve a otra vista o a
 * otra captura, y pregunta con `window.confirm`. Recargar o cerrar la
 * pestaña no pasa por el router: eso lo cubre `beforeunload` en
 * `ManipulationWorkspace`.
 *
 * Una navegación que ya se confirmó (p. ej. elegir otra captura en el
 * filtro) lleva `CONFIRMED_NAVIGATION` como `state` y no se vuelve a
 * preguntar.
 *
 * @param {boolean} isDirty - `true` si hay cambios sin guardar.
 * @param {string} message - Pregunta que se muestra al usuario.
 */
function useLeaveConfirmation(isDirty, message) {
    const blocker = useBlocker(({ currentLocation, nextLocation }) => {
        if (!isDirty || nextLocation.state?.leaveConfirmed) return false;
        const capture = (location) => new URLSearchParams(location.search).get('capture');
        return currentLocation.pathname !== nextLocation.pathname
            || capture(currentLocation) !== capture(nextLocation);
    });

    useEffect(() => {
        if (blocker.state !== 'blocked') return;
        if (window.confirm(message)) blocker.proceed();
        else blocker.reset();
    }, [blocker, message]);
}

export default useLeaveConfirmation;
