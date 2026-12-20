import PropTypes from 'prop-types';

import './TourTooltip.css';

/**
 * Componente que renderiza la ventana de cada paso de los recorridos
 * guiados (captura y manipulación). Joyride le pasa las propiedades de
 * sus botones.
 * 
 * @param {Object} props - Las propiedades que entrega Joyride.
 * @returns {React.JSX.Element}
 */
function TourTooltip({
    index,
    size,
    isLastStep,
    step,
    backProps,
    primaryProps,
    skipProps,
    tooltipProps,
}) {
    return (
        <div className='tour-tooltip' {...tooltipProps}>
            <div className='tour-tooltip__header'>
                <span className='tour-tooltip__progress'>Paso {index + 1} de {size}</span>
                {!isLastStep && (
                    <button className='tour-tooltip__skip' {...skipProps}>
                        Saltar
                    </button>
                )}
            </div>
            {step.title && <h3 className='tour-tooltip__title'>{step.title}</h3>}
            <p className='tour-tooltip__content'>{step.content}</p>
            <div className='tour-tooltip__actions'>
                {index > 0 && (
                    <button className='tour-tooltip__button' {...backProps}>
                        Atrás
                    </button>
                )}
                <button className='tour-tooltip__button tour-tooltip__button--primary' {...primaryProps}>
                    {isLastStep ? 'Terminar' : 'Siguiente'}
                </button>
            </div>
        </div>
    );
}

TourTooltip.propTypes = {
    index: PropTypes.number.isRequired,
    size: PropTypes.number.isRequired,
    isLastStep: PropTypes.bool.isRequired,
    step: PropTypes.object.isRequired,
    backProps: PropTypes.object.isRequired,
    primaryProps: PropTypes.object.isRequired,
    skipProps: PropTypes.object.isRequired,
    tooltipProps: PropTypes.object.isRequired,
};

export default TourTooltip;
