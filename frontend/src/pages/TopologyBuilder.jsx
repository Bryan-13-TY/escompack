import { useNavigate } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faNetworkWired } from '@fortawesome/free-solid-svg-icons';

import { Header } from '@components/Header';
import Footer from '@components/Footer';
import DotGrid from '@components/DotGrid';
import Button from '@components/Button';

import './TopologyBuilder.css';

/**
 * Componente que renderiza la vista de construcción de topologías.
 *
 * El módulo todavía no existe: la vista solo avisa que está en desarrollo,
 * para que el enlace del header tenga su propia ruta.
 *
 * @returns {React.JSX.Element}
 */
function TopologyBuilder() {
    const navigate = useNavigate();

    return (
        <div className='topology-builder'>
            {/* mismo fondo que las vistas de captura y manipulación */}
            <div className='topology-builder__background'>
                <DotGrid
                    baseColor='#1e2c44'
                    activeColor='#dedede'
                    fade={0.6}
                />
            </div>
            <Header />
            <main>
                <section className='topology-builder__content'>
                    <FontAwesomeIcon className='topology-builder__icon' icon={faNetworkWired} />
                    <span className='topology-builder__badge'>Próximamente</span>
                    <h1 className='topology-builder__title'>Construir topología</h1>
                    <p className='topology-builder__description'>
                        Aquí podrás diseñar tu propia topología de GNS3 de forma remota.
                        Mientras tanto, puedes capturar paquetes en las topologías de
                        prueba y manipularlos.
                    </p>
                    <div className='topology-builder__actions'>
                        <Button
                            buttonText='Volver al inicio'
                            rol='back'
                            position='before'
                            animation='left'
                            onClick={() => navigate('/home')}
                        />
                    </div>
                </section>
            </main>
            <Footer />
        </div>
    );
}

export default TopologyBuilder;
