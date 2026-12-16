import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faEye } from '@fortawesome/free-solid-svg-icons';

import './ProtocolCard.css';

/**
 * Componente que renderiza una tarjeta de uno de los protocolos
 * soportados por la aplicación
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.icon - Imagen del icono del protocolo.
 * @param {string} props.acronym - Acrónimo oficial del protocolo.
 * @param {string} props.rep - Significado del acrónimo.
 * @param {string} props.description - Explicación sobre el propósito del protocolo.
 * @param {string} props.layer - Capa a la que pertenece el protocolo.
 * @param {Object} props.layer_icon - Icono de FontAwesome de la capa.
 * @param {function} props.onShowTopology - Función callback que abre la topología del protocolo.
 * @example
 * return (
 *  <ProtocolCard
 *      icon='./assets/icons/icon-pim-dark.png'
 *      acronym='PIM'
 *      rep='Protocol Independent Multicast'
 *      description='Familia de protocolos de enrutamiento multidifusión.'
 *  />
 * );
 * @returns {React.JSX.Element}
 */
function ProtocolCard({ icon, acronym, rep, description, layer, layer_icon, onShowTopology }) {
    return (
        <div className='protocol-card'>
            <header className='protocol-card__header'>
                <img src={icon} alt='' width={44} height={44} className='protocol-card__icon'/>
                <h3 className='protocol-card__acronym'>{acronym}</h3>
            </header>
            <div className='protocol-card__content'>
                <p className='protocol-card__acronym-rep'>{rep}</p>
                <p className='protocol-card__description'>{description}</p>
            </div>
            <footer className='protocol-card__footer'>
                <span className='protocol-card__layer'>
                    <FontAwesomeIcon icon={layer_icon} />
                    {layer}
                </span>
                <button
                    type='button'
                    className='protocol-card__topology-link'
                    onClick={onShowTopology}
                    aria-label={`Ver topología para capturar ${acronym}`}
                    title='Ver topología de red'
                >
                    <FontAwesomeIcon icon={faEye} />
                    Topología
                </button>
            </footer>
        </div>
    );
}

ProtocolCard.propTypes = {
    /** Icono de la tarjeta */
    icon: PropTypes.oneOfType([
        PropTypes.object,
        PropTypes.string,
    ]).isRequired,

    /** Acrónimo del protocolo */
    acronym: PropTypes.string.isRequired,

    /** Significado del acrónimo del protocolo */
    rep: PropTypes.string.isRequired,

    /** Descripción del protocolo */
    description: PropTypes.string.isRequired,

    /** Capa a la que pertenece el protocolo */
    layer: PropTypes.string.isRequired,

    /** Icono de la capa */
    layer_icon: PropTypes.object.isRequired,

    /** Función callback que abre la topología del protocolo */
    onShowTopology: PropTypes.func.isRequired,
};

export default ProtocolCard;
