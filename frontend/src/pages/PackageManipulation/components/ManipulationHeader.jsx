import './ManipulationHeader.css';

/**
 * Componente que renderiza el header de la vista de manipulación
 * de paquetes.
 * 
 * @returns {React.JSX.Element}
 */
function ManipulationHeader() {
    return (
        <header className='manipulation-header'>
            <h1 className='manipulation-header__title'>
                Módulo de <span className='manipulation-header__title-accent'>Manipulación de paquetes</span> 
            </h1>
            <p className='manipulation-header__summary'>
                Manipula los paquetes capturados a tu gusto
            </p>
        </header>
    );
}

export default ManipulationHeader;
