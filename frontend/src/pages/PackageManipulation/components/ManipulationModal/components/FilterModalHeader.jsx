import PropTypes from 'prop-types';

import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faFilter } from '@fortawesome/free-solid-svg-icons';

import ModalCloseButton from '@components/ModalCloseButton';

import './FilterModalHeader.css';

/**
 * Componente que renderiza el header de la ventana modal para el
 * filtrado de capturas.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onClick - Función callback que se ejecuta al hacer clic en el botón. 
 * @param {string} props.titleId - Identificador del título, para nombrar la ventana.
 * @param {React.Ref} props.closeRef - Referencia al botón X, que recibe el foco al abrir.
 * @returns {React.JSX.Element}
 */
function FilterModalHeader({ onClick, titleId, closeRef }) {
    return (
        <header className='manipulation-modal__header'>
            <div className='manipulation-modal__heading'>
                <div className='manipulation-modal__label'>
                    <FontAwesomeIcon
                        icon={faFilter}
                        size='xl'
                    />
                    <div>
                        <h2 id={titleId} className='manipulation-modal__title'>Filtrar capturas de red</h2>
                        <span className='manipulation-modal__format'>.pcap</span>
                    </div>
                </div>
                <ModalCloseButton ref={closeRef} onClick={onClick} />
            </div>
            <p className='manipulation-modal__description'>Selecciona un protocolo y rango de fecha para cargar o manipular trazas .pcap almacenadas</p>
        </header>
    );
}

FilterModalHeader.propTypes = {
    /** Función callback que se ejecuta al hacer clic en el botón */
    onClick: PropTypes.func.isRequired,

    /** Identificador del título, para nombrar la ventana */
    titleId: PropTypes.string.isRequired,

    /** Referencia al botón X, que recibe el foco al abrir */
    closeRef: PropTypes.oneOfType([PropTypes.func, PropTypes.object]).isRequired,
};

export default FilterModalHeader;
