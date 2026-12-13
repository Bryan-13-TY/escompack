import './CaptureHeader.css';

/**
 * Componente que se renderiza el header la vista de captura de paquetes.
 * 
 * @returns {React.JSX.Element}
 */
function CaptureHeader() {
    return (
        <header className='capture-header'>
            <h1 className='capture-header__title'>
                Módulo de <span className='capture-header__title-accent'>Captura de paquetes</span>
            </h1>
            <p className='capture-header__summary'>
                Captura el tráfico de un enlace de GNS3 y obsérvalo en tiempo real..
            </p>
        </header>
    );
}

export default CaptureHeader;
