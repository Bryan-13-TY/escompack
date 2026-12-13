import PropTypes from 'prop-types';

import Button from '@components/Button';

import './ManipulationHeader.css';

/**
 * Componente que renderiza el header de la vista de manipulación
 * de paquetes.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onOpenFilter - Función callback que abre la ventana modal del filtro de capturas.
 * @returns {React.JSX.Element}
 */
function ManipulationHeader({ onOpenFilter }) {
    return (
        <header className='manipulation-header'>
            <div className='manipulation-header__text'>
                <h1 className='manipulation-header__title'>
                    Módulo de <span className='manipulation-header__title-accent'>Manipulación de paquetes</span> 
                </h1>
                <p className='manipulation-header__summary'>
                    Manipula los paquetes capturados a tu gusto
                </p>
            </div>
            <Button
                buttonText='Buscar capturas'
                rol='apply_filter'
                position='before'
                onClick={onOpenFilter}
            />
        </header>
    );
}

ManipulationHeader.propTypes = {
    /** Función callback que abre la ventana modal del filtro de capturas */
    onOpenFilter: PropTypes.func.isRequired,
};

export default ManipulationHeader;
