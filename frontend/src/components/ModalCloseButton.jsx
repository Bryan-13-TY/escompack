import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faXmark } from '@fortawesome/free-solid-svg-icons';

import './ModalCloseButton.css';

/**
 * Componente que renderiza el botón X para cerrar una ventana modal.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onClick - Función callback que cierra la ventana.
 * @param {React.Ref} [props.ref] - Referencia al botón, para darle el foco.
 * @returns {React.JSX.Element}
 */
function ModalCloseButton({ onClick, ref }) {
    return (
        <button
            ref={ref}
            type='button'
            className='modal-close-button'
            onClick={onClick}
            aria-label='Cerrar'
            title='Cerrar'
        >
            <FontAwesomeIcon icon={faXmark} size='lg' />
        </button>
    );
}

ModalCloseButton.propTypes = {
    /** Función callback que cierra la ventana */
    onClick: PropTypes.func.isRequired,

    /** Referencia al botón, para darle el foco */
    ref: PropTypes.oneOfType([PropTypes.func, PropTypes.object]),
};

export default ModalCloseButton;
