import PropTypes from 'prop-types';

import './CaptureProgress.css';

/**
 * Componente que rederiza la barra de progreso de la captura de 
 * paquetes.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {number} props.capturedCount - Paquetes capturados.
 * @param {number} props.totalPackets - Total de paquetes a capturar.
 * @param {number} props.percentage - Porcentaje de paquetes capturados.
 * @param {string} props.linkId - Enlace de GNS3 donde se captura.
 * @returns {React.JSX.Element}
 */
function CaptureProgress({
    capturedCount,
    totalPackets,
    percentage,
    linkId
}) {
    return (
        <div className='capture-progress'>
            <header className='capture-progress__header'>
                <p className='capture-progress__label'>Proceso de captura</p>
                <span className='capture-progress__percentage'>{percentage}%</span>
            </header>
            <div className='capture-progress__track'>
                <div className='capture-progress__bar' style={{ width: `${percentage}%` }}></div>
            </div>
            <footer className='capture-progress__footer'>
                <p className='capture-progress__total-packets'>{capturedCount} / {totalPackets} paquetes</p>
                <span className='capture-progress__link-id'>Enlace: {linkId.slice(0, 8)}...</span>
            </footer>
        </div>
    );
}

CaptureProgress.propTypes = {
    /** Paquetes capturados */
    capturedCount: PropTypes.number.isRequired,

    /** Total de paquetes a capturar */
    totalPackets: PropTypes.number.isRequired,

    /** Porcentaje de paquetes capturados */
    percentage: PropTypes.number.isRequired,

    /** Enlace de GNS3 donde se captura */
    linkId: PropTypes.string.isRequired,
};

export default CaptureProgress;
