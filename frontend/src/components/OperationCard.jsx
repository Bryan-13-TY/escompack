import PropTypes from 'prop-types';
import { Link } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faArrowUpRightFromSquare, faCircleQuestion } from '@fortawesome/free-solid-svg-icons';

import './OperationCard.css';

/**
 * Icono de FontAwesome
 * @typedef {import('../constants.types').IconDefinition} IconDefinition
 */

/**
 * Componente que renderiza una de las tarjetas de las operaciones
 * principales de la aplicación.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {IconDefinition} props.icon - Icono FontAwesome de la tarjeta. 
 * @param {string} props.title - Título de la tarjeta.
 * @param {string} props.description - Descripción de la tarjeta.
 * @param {string} [props.pageLink] - URL a la que lleva la tarjeta.
 * @param {boolean} [props.comingSoon] - Marca la función como "Próximamente";
 * la tarjeta no lleva a ninguna página.
 * @param {string} [props.note] - Aviso breve al pie de la tarjeta.
 * @example
 * import { faMagnifyingGlass } from '@fortawesome/free-solid-svg-icons';
 * 
 * return (
 *  <OperationCard
 *      icon={faMagnifyingGlass}
 *      title='Captura de paquetes'
 *      description='Captura de paquetes en tiempo real.'
 *      pageLink='/capture'
 *  /> 
 * );
 * @returns {React.JSX.Element}
 */
function OperationCard({
    icon,
    title,
    description,
    pageLink = '',
    comingSoon = false,
    note = '',
}) {
    const content = (
        <>
            <header className='operation-card__header'>
                <FontAwesomeIcon className='operation-card__icon' icon={icon} size='2x' />
                {comingSoon ? (
                    <span className='operation-card__badge'>Próximamente</span>
                ) : (
                    <FontAwesomeIcon className='operation-card__expand-icon' icon={faArrowUpRightFromSquare} />
                )}
            </header>
            <div className='operation-card__content'>
                <p className='operation-card__title'>{title}</p>
                <p className='operation-card__description'>{description}</p>
            </div>
            {note && (
                <p className='operation-card__note'>
                    <FontAwesomeIcon icon={faCircleQuestion} />
                    {note}
                </p>
            )}
        </>
    );

    // una función que todavía no existe no lleva a ninguna página
    if (comingSoon) {
        return (
            <div className='operation-card operation-card--soon' aria-disabled='true'>
                {content}
            </div>
        );
    }

    return (
        <Link className='operation-card' to={pageLink}>
            {content}
        </Link>
    );
}

OperationCard.propTypes = {
    /** Icono de la tarjeta */
    icon: PropTypes.oneOfType([
        PropTypes.object,
        PropTypes.array,
        PropTypes.string,
    ]).isRequired,

    /** Título que indica la función de la tarjeta */
    title: PropTypes.string.isRequired,

    /** Descripción pequeña de la función de la tarjeta */
    description: PropTypes.string.isRequired,

    /** Ruta a la que nos dirige la tarjeta al dar clic */
    pageLink: PropTypes.string,

    /** Marca la función como "Próximamente" y desactiva la tarjeta */
    comingSoon: PropTypes.bool,

    /** Aviso breve que se muestra al pie de la tarjeta */
    note: PropTypes.string,
};

export default OperationCard;
