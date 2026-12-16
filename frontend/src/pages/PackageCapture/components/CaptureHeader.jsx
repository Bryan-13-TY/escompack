import PropTypes from 'prop-types';

import Button from '@components/Button';

import './CaptureHeader.css';

/**
 * Componente que se renderiza el header la vista de captura de paquetes.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onStartTour - Función callback que inicia el recorrido guiado.
 * @param {boolean} props.disableTour - Deshabilita el botón del recorrido.
 * @returns {React.JSX.Element}
 */
function CaptureHeader({ onStartTour, disableTour = false }) {
    return (
        <header className='capture-header'>
            <h1 className='capture-header__title'>
                Módulo de <span className='capture-header__title-accent'>Captura de paquetes</span>
            </h1>
            <p className='capture-header__summary'>
                Captura el tráfico de un enlace de GNS3 y obsérvalo en tiempo real..
            </p>
            <div className='capture-header__actions'>
                <Button
                    buttonText='Recorrido guiado'
                    rol='guide'
                    onClick={onStartTour}
                    disable={disableTour}
                    background_color='elevated'
                />
            </div>
        </header>
    );
}

CaptureHeader.propTypes = {
    /** Función callback que inicia el recorrido guiado */
    onStartTour: PropTypes.func.isRequired,

    /** Deshabilita el botón del recorrido */
    disableTour: PropTypes.bool,
};

export default CaptureHeader;
