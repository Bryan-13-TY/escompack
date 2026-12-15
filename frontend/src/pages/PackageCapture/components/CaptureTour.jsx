import PropTypes from 'prop-types';
import { Joyride } from 'react-joyride';

import CaptureTourTooltip from '@pages/PackageCapture/components/CaptureTourTooltip';

/** Pasos del recorrido, en el orden en que se hace una captura. */
const TOUR_STEPS = [
    {
        target: 'body',
        placement: 'center',
        title: 'Bienvenido al módulo de captura',
        content: 'Te mostramos cómo capturar el tráfico de un enlace de tu topología de GNS3, paso a paso.',
    },
    {
        target: '[data-tour="capture-project"]',
        title: 'Elige el proyecto',
        content: 'Selecciona el proyecto de GNS3 donde está tu topología. Si no aparece, presiona ↻ para actualizar la lista. Si está cerrado, podrás abrirlo desde aquí.',
    },
    {
        target: '[data-tour="capture-link"]',
        title: 'Elige el enlace',
        content: 'Selecciona el enlace entre los dos nodos que quieres escuchar. Los nodos deben estar encendidos; si un enlace no está disponible, verás el motivo.',
    },
    {
        target: '[data-tour="capture-protocol"]',
        title: 'Elige el protocolo',
        content: 'Solo se capturan los paquetes del protocolo que marques.',
    },
    {
        target: '[data-tour="capture-packets"]',
        title: 'Indica cuántos paquetes',
        content: 'La captura termina sola al reunir esta cantidad, de 5 a 100 paquetes.',
    },
    {
        target: '[data-tour="capture-actions"]',
        title: 'Inicia o detén la captura',
        content: '"Empezar captura" se habilita cuando eliges un proyecto abierto y un enlace disponible. Puedes detenerla en cualquier momento.',
    },
    {
        target: '[data-tour="capture-progress"]',
        placement: 'left',
        title: 'Sigue el avance',
        content: 'Aquí ves el progreso de la captura y debajo aparece la tabla con los paquetes en tiempo real. Al terminar, la captura se guarda y la encuentras en la vista de manipulación.',
    },
];

/**
 * Componente que renderiza el recorrido guiado de la vista de captura
 * de paquetes.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {boolean} props.run - Indica si el recorrido se está mostrando.
 * @param {function} props.onEvent - Función callback que recibe los eventos del recorrido.
 * @returns {React.JSX.Element}
 */
function CaptureTour({ run, onEvent }) {
    return (
        <Joyride
            steps={TOUR_STEPS}
            run={run}
            continuous
            scrollToFirstStep
            onEvent={onEvent}
            tooltipComponent={CaptureTourTooltip}
            options={{
                skipBeacon: true,
                arrowColor: 'var(--color-accent-border)', // mismo color que el borde de la ventana
                overlayClickAction: false,
                overlayColor: 'rgba(3, 8, 18, 0.72)',
                spotlightPadding: 8,
                spotlightRadius: 8,
                scrollOffset: 120, // deja libre el header flotante
                zIndex: 1000,
            }}
            locale={{
                back: 'Atrás',
                close: 'Cerrar',
                last: 'Terminar',
                next: 'Siguiente',
                skip: 'Saltar recorrido',
            }}
        />
    );
}

CaptureTour.propTypes = {
    /** Indica si el recorrido se está mostrando */
    run: PropTypes.bool.isRequired,

    /** Función callback que recibe los eventos del recorrido */
    onEvent: PropTypes.func.isRequired,
};

export default CaptureTour;
