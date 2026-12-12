import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faEye } from '@fortawesome/free-solid-svg-icons';

import gns3 from '@assets/icons/icon-gns3.png';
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
 * @example
 * return (
 *  <ProtocolCard
 *      icon='./assets/icons/icon-pim-dark.png'
 *      acronym='PIM'
 *      rep='(Protocol Independent Multicast)'
 *      description='Familia de protocolos de enrutamiento multidifusión.'
 *  />
 * );
 * @returns {React.JSX.Element}
 */
function ProtocolCard({ icon, acronym, rep, description, layer, layer_icon}) {
    return (
        <div className='protocol-card'>
            <header className='protocol-card__header'>
                <img src={icon} alt='' width={60} className='protocol-card__icon'/>
                <div className='protocol-card__label'>
                    <p className='protocol-card__acronym'>{acronym}</p>
                    <span className='protocol-card__acronym-rep'>{rep}</span>
                </div>
            </header>
            <div className='protocol-card__content'>
                <p className='protocol-card__description'>{description}</p>
                <div className='protocol-card__topology'>
                    <div className='protocol-card__topology-link'>
                        <FontAwesomeIcon className='protocol-card__topology-icon' icon={faEye} />
                        <span>Ver topología de red</span>
                    </div>
                    <img src={gns3} alt='' width={50} className='protocol-card__gns3-icon'/>
                </div>
            </div>
            <footer className='protocol-card__footer'>
                <FontAwesomeIcon className='protocol-card__layer-icon' icon={layer_icon} />
                <span>{layer}</span>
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
};

export default ProtocolCard;
