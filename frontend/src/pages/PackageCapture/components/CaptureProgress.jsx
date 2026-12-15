import PropTypes from 'prop-types';
import { faBarsProgress } from '@fortawesome/free-solid-svg-icons';

import CapturePanel from '@pages/PackageCapture/components/CapturePanel';

import './CaptureProgress.css';

/** Texto del indicador para cada estado de la captura. */
const STATUS_LABELS = {
    idle: 'Sin captura',
    capturing: 'Capturando',
    stopped: 'Detenida',
    finished: 'Terminada',
};

/**
 * Componente que rederiza el panel con el estado y la barra de
 * progreso de la captura de paquetes.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.status - Estado de la captura.
 * @param {number} props.capturedCount - Paquetes capturados.
 * @param {number} props.totalPackets - Total de paquetes a capturar.
 * @param {number} props.percentage - Porcentaje de paquetes capturados.
 * @param {string} props.linkLabel - Texto legible del enlace donde se captura.
 * @param {string} props.protocol - Protocolo que se captura.
 * @returns {React.JSX.Element}
 */
function CaptureProgress({
    status,
    capturedCount,
    totalPackets,
    percentage,
    linkLabel,
    protocol,
}) {
    const indicator = (
        <span role='status' className={`capture-progress__status capture-progress__status--${status}`}>
            {STATUS_LABELS[status]}
        </span>
    );

    return (
        <CapturePanel
            title='Proceso de captura'
            icon={faBarsProgress}
            indicator={indicator}
            tourId='capture-progress'
        >
            <div className='capture-progress'>
                <span className='capture-progress__percentage'>{percentage}%</span>
                <div className='capture-progress__track'>
                    <div className='capture-progress__bar' style={{ width: `${percentage}%` }}></div>
                </div>
                <dl className='capture-progress__details'>
                    <div className='capture-progress__detail'>
                        <dt>Paquetes</dt>
                        <dd>{capturedCount} / {totalPackets}</dd>
                    </div>
                    <div className='capture-progress__detail'>
                        <dt>Protocolo</dt>
                        <dd>{protocol ? protocol.toUpperCase() : '-'}</dd>
                    </div>
                    <div className='capture-progress__detail'>
                        <dt>Enlace</dt>
                        <dd title={linkLabel}>{linkLabel || '-'}</dd>
                    </div>
                </dl>
                <p className='capture-progress__note'>
                    La captura se detiene sola al llegar {totalPackets > 0 ? `a ${totalPackets} paquetes` : 'al número de paquetes'} del protocolo elegido.
                </p>
            </div>
        </CapturePanel>
    );
}

CaptureProgress.propTypes = {
    /** Estado de la captura */
    status: PropTypes.oneOf(['idle', 'capturing', 'stopped', 'finished']).isRequired,

    /** Paquetes capturados */
    capturedCount: PropTypes.number.isRequired,

    /** Total de paquetes a capturar */
    totalPackets: PropTypes.number.isRequired,

    /** Porcentaje de paquetes capturados */
    percentage: PropTypes.number.isRequired,

    /** Texto legible del enlace donde se captura */
    linkLabel: PropTypes.string.isRequired,

    /** Protocolo que se captura */
    protocol: PropTypes.string.isRequired,
};

export default CaptureProgress;
