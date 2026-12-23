import { useNavigate } from 'react-router-dom';

import Beams from '@components/Beams';
import Button from '@components/Button';
import Gns3Status from '@components/Gns3Status';

import escomPackIcon from '@assets/others/icon-v2.png';

import './HomeHeader.css';

/**
 * Componente que renderiza el header la vista principal.
 * 
 * @returns {React.JSX.Element}
 */
function HomeHeader() {
    const navigate = useNavigate();

    return (
        <header className='home-header'>
            <div className='home-header__background'>
                <Beams
                    color="#0080d0"
                    beamWidth={140}
                    rotation={30}
                    speed={1}
                    glow={0.6}
                    opacity={0.3}
                />
            </div>
            <div className='home-header__content'>
                <h1 className='home-header__title'>
                    Bienvenido a <span className='home-header__title-accent'>ESCOM</span>Pack
                </h1>
                <p className='home-header__description'>
                    Una aplicación web para la captura y manipulación de paquetes de red
                </p>
                <p className='home-header__summary'>
                    Captura y manipula paquetes de red, y expórtalos para su posterior análisis en formato .pcap.
                </p>
                <div className='home-header__actions'>
                    <Button
                        buttonText='Empezar a capturar'
                        rol='start_capture'
                        animation='right'
                        onClick={() => navigate('/capture')}
                        background_color='highlight'
                    />
                    <Button
                        buttonText='Ver capturas guardadas'
                        rol='link'
                        animation='right'
                        onClick={() => navigate('/manipulation')}
                        background_color='elevated'
                    />
                </div>
                <Gns3Status />
            </div>
            <img className='home-header__icon' src={escomPackIcon} alt="" width={300}/>
        </header>
    );
}

export default HomeHeader;
