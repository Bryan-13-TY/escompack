import PropTypes from 'prop-types';
import { Joyride } from 'react-joyride';

import TourTooltip from '@components/TourTooltip';
import { TOUR_STEPS } from '@pages/PackageManipulation/tourSteps';
import { TOUR_LOCALE, TOUR_OPTIONS } from '@/utils/tourConfig';

/**
 * Componente que renderiza el recorrido guiado de la vista de
 * manipulación de paquetes, desde el filtro de capturas hasta la vista
 * por capas. Es un recorrido controlado: el paso lo lleva
 * `useManipulationTour`.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {boolean} props.run - Indica si el recorrido se está mostrando.
 * @param {number} props.stepIndex - Paso que se muestra.
 * @param {function} props.onEvent - Función callback que recibe los eventos del recorrido.
 * @returns {React.JSX.Element}
 */
function ManipulationTour({ run, stepIndex, onEvent }) {
    return (
        <Joyride
            steps={TOUR_STEPS}
            run={run}
            stepIndex={stepIndex}
            continuous
            scrollToFirstStep
            onEvent={onEvent}
            tooltipComponent={TourTooltip}
            options={TOUR_OPTIONS}
            locale={TOUR_LOCALE}
        />
    );
}

ManipulationTour.propTypes = {
    /** Indica si el recorrido se está mostrando */
    run: PropTypes.bool.isRequired,

    /** Paso que se muestra */
    stepIndex: PropTypes.number.isRequired,

    /** Función callback que recibe los eventos del recorrido */
    onEvent: PropTypes.func.isRequired,
};

export default ManipulationTour;
