import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faCircleExclamation, faFolderOpen } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';

import './ManipulationNotice.css';

/**
 * Componente que renderiza un aviso en el área de trabajo de la vista de
 * manipulación: cuando no hay captura elegida o cuando no se pudo cargar.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.title - Título del aviso.
 * @param {string} props.message - Explicación para el usuario.
 * @param {boolean} [props.isError] - Muestra el aviso como error.
 * @param {function} props.onOpenFilter - Abre el filtro de capturas.
 * @returns {React.JSX.Element}
 */
function ManipulationNotice({ title, message, isError = false, onOpenFilter }) {
    return (
        <div
            className={`manipulation-notice ${isError ? 'manipulation-notice--error' : ''}`}
            role={isError ? 'alert' : undefined}
        >
            <FontAwesomeIcon
                icon={isError ? faCircleExclamation : faFolderOpen}
                size='2x'
                className='manipulation-notice__icon'
            />
            <div className='manipulation-notice__text'>
                <h2 className='manipulation-notice__title'>{title}</h2>
                <p className='manipulation-notice__message'>{message}</p>
            </div>
            <Button
                buttonText='Buscar capturas'
                rol='apply_filter'
                position='before'
                onClick={onOpenFilter}
                background_color='elevated'
            />
        </div>
    );
}

ManipulationNotice.propTypes = {
    /** Título del aviso */
    title: PropTypes.string.isRequired,

    /** Explicación para el usuario */
    message: PropTypes.string.isRequired,

    /** Muestra el aviso como error */
    isError: PropTypes.bool,

    /** Abre el filtro de capturas */
    onOpenFilter: PropTypes.func.isRequired,
};

export default ManipulationNotice;
