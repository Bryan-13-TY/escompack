import PropTypes from 'prop-types';

import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faXmark, faFilter } from '@fortawesome/free-solid-svg-icons';

import './FilterModalHeader.css';

/**
 * Componente que renderiza el botón para cerrar la ventana modal
 * para el filtrado de capturas.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onClick - Función callback que se ejecuta al hacer clic en el botón.
 * @returns {React.JSX.Element}
 */
const CloseFilterModalButton = ({ onClick, }) => {
    return (
        <button onClick={onClick} className='manipulation-modal__close-button'>
            <span>
                <FontAwesomeIcon
                    icon={faXmark}
                    size='2x'
                />
            </span>
        </button>
    );
};

CloseFilterModalButton.propTypes = {
    /** Función callback que se ejecuta al hacer clic en el botón */
    onClick: PropTypes.func.isRequired,
};

/**
 * Componente que renderiza el header de la ventana modal para el
 * filtrado de capturas.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onClick - Función callback que se ejecuta al hacer clic en el botón. 
 * @returns {React.JSX.Element}
 */
function FilterModalHeader({ onClick, }) {
    return (
        <header className='manipulation-modal__header'>
            <div className='manipulation-modal__heading'>
                <div className='manipulation-modal__label'>
                    <FontAwesomeIcon
                        icon={faFilter}
                        size='xl'
                    />
                    <div>
                        <p className='manipulation-modal__title'>Filtrar capturas de red</p>
                        <span className='manipulation-modal__format'>.pcap</span>
                    </div>
                </div>
                <CloseFilterModalButton onClick={onClick}/>
            </div>
            <p className='manipulation-modal__description'>Selecciona un protocolo y rango de fecha para cargar o manipular trazas .pcap almacenadas</p>
        </header>
    );
}

FilterModalHeader.propTypes = {
    /** Función callback que se ejecuta al hacer clic en el botón */
    onClick: PropTypes.func.isRequired,
};

export default FilterModalHeader;
