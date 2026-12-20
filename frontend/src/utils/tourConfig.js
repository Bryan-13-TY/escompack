/**
 * Configuración de Joyride que comparten los recorridos guiados de la
 * aplicación (captura y manipulación), para que todos se vean igual.
 */

/** Opciones de todos los pasos. */
export const TOUR_OPTIONS = {
    skipBeacon: true,
    arrowColor: 'var(--color-accent-border)', // mismo color que el borde de la ventana
    overlayClickAction: false,
    overlayColor: 'rgba(3, 8, 18, 0.72)',
    spotlightPadding: 8,
    spotlightRadius: 8,
    scrollOffset: 120, // deja libre el header flotante
    zIndex: 1000, // por encima de las ventanas modales (z-index 200)
};

/** Textos de los botones de Joyride. */
export const TOUR_LOCALE = {
    back: 'Atrás',
    close: 'Cerrar',
    last: 'Terminar',
    next: 'Siguiente',
    skip: 'Saltar recorrido',
};
