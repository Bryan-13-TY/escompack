import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faBoxesStacked, faClock, faFingerprint } from '@fortawesome/free-solid-svg-icons';

import { PROTOCOLS } from '@constants';
import Button from '@components/Button';

import './FilterResults.css';

/** Fecha y hora en UTC, igual que el filtro de fecha. */
const DATE_FORMAT = new Intl.DateTimeFormat('es-MX', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'UTC',
});

/**
 * Da formato a la fecha de una captura. MongoDB la devuelve en UTC,
 * pero sin zona horaria.
 * 
 * @param {string} capturedAt - Fecha en formato ISO.
 * @returns {string}
 */
function formatCapturedAt(capturedAt) {
    const hasTimeZone = /(Z|[+-]\d{2}:\d{2})$/.test(capturedAt);
    const date = new Date(hasTimeZone ? capturedAt : `${capturedAt}Z`);
    return Number.isNaN(date.getTime()) ? capturedAt : `${DATE_FORMAT.format(date)} UTC`;
}

/**
 * Componente que renderiza una de las capturas encontradas después
 * de aplicar el filtro.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.id - Identificador de la captura.
 * @param {string} props.filename - Nombre del archivo de la captura.
 * @param {string} props.protocol - Protocolo de los paquetes de la captura.
 * @param {number} props.packet_count - Número de paquetes capturados.
 * @param {string} props.captured_at - Fecha en la que se hizo la captura.
 * @returns {React.JSX.Element}
 */
function FilterResults({
    id,
    filename,
    protocol,
    packet_count,
    captured_at,
}) {
    const protocolInfo = PROTOCOLS.find((item) => item.id === protocol.toLowerCase());

    return (
        <article className='manipulation-results__item'>
            <div className='manipulation-results__protocol'>
                {protocolInfo && <img src={protocolInfo.icon} alt='' width={32} height={32} />}
                <span>{protocol.toUpperCase()}</span>
            </div>
            <div className='manipulation-results__details'>
                <p className='manipulation-results__filename' title={filename}>{filename}</p>
                <dl className='manipulation-results__meta'>
                    <div>
                        <dt><FontAwesomeIcon icon={faClock} /><span className='manipulation-results__label'>Fecha</span></dt>
                        <dd>{formatCapturedAt(captured_at)}</dd>
                    </div>
                    <div>
                        <dt><FontAwesomeIcon icon={faBoxesStacked} /><span className='manipulation-results__label'>Paquetes</span></dt>
                        <dd>{packet_count} {packet_count === 1 ? 'paquete' : 'paquetes'}</dd>
                    </div>
                    <div>
                        <dt><FontAwesomeIcon icon={faFingerprint} /><span className='manipulation-results__label'>ID</span></dt>
                        <dd className='manipulation-results__id'>{id}</dd>
                    </div>
                </dl>
            </div>
            <Button
                buttonText='Manipular'
                type='button'
                rol='load_capture'
                position='before'
                background_color='elevated'
            />
        </article>
    );
}

FilterResults.propTypes = {
    /** Identificador de la captura */
    id: PropTypes.string.isRequired,

    /** Nombre del archivo de la captura */
    filename: PropTypes.string.isRequired,

    /** Protocolo de los paquetes de la captura */
    protocol: PropTypes.string.isRequired,

    /** Número de paquetes capturados */
    packet_count: PropTypes.number.isRequired,

    /** Fecha en la que se hizo la captura */
    captured_at: PropTypes.string.isRequired,
};

export default FilterResults;
