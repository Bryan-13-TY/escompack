import PropTypes from 'prop-types';

import './CaptureTourTooltip.css';

/**
 * Componente que renderiza la ventana de cada paso del recorrido
 * guiado. Joyride le pasa las propiedades de sus botones.
 * 
 * @param {Object} props - Las propiedades que entrega Joyride.
 * @returns {React.JSX.Element}
 */
function CaptureTourTooltip({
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
        <div className='capture-tour' {...tooltipProps}>
            <div className='capture-tour__header'>
                <span className='capture-tour__progress'>Paso {index + 1} de {size}</span>
                {!isLastStep && (
                    <button className='capture-tour__skip' {...skipProps}>
                        Saltar
                    </button>
                )}
            </div>
            {step.title && <h3 className='capture-tour__title'>{step.title}</h3>}
            <p className='capture-tour__content'>{step.content}</p>
            <div className='capture-tour__actions'>
                {index > 0 && (
                    <button className='capture-tour__button' {...backProps}>
                        Atrás
                    </button>
                )}
                <button className='capture-tour__button capture-tour__button--primary' {...primaryProps}>
                    {isLastStep ? 'Terminar' : 'Siguiente'}
                </button>
            </div>
        </div>
    );
}

CaptureTourTooltip.propTypes = {
    index: PropTypes.number.isRequired,
    size: PropTypes.number.isRequired,
    isLastStep: PropTypes.bool.isRequired,
    step: PropTypes.object.isRequired,
    backProps: PropTypes.object.isRequired,
    primaryProps: PropTypes.object.isRequired,
    skipProps: PropTypes.object.isRequired,
    tooltipProps: PropTypes.object.isRequired,
};

export default CaptureTourTooltip;
