import { useNavigate } from 'react-router-dom';

import Silk from '@/components/Silk';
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
                <Silk
                    color="#0080d0"
                    sheenColor="#dedede"
                    speed={4}
                    scale={1}
                    rotation={0}
                    sheen={0}
                    depth={0.65}
                    glow={0}
                    noiseIntensity={5}
                    mouseInteraction={false}
                    clickRipple={false}
                    intro
                    fade={1}
                />
            </div>
            <div className='home-header__content'>
                <h1 className='home-header__title'>
                    Bienvenido a <span className='home-header__title-accent'>ESCOM</span>Pack
                </h1>
                <p className='home-header__description'>
                    Una aplicación web para la captura y manipulación de paquetes de red.
                </p>
                <p className='home-header__summary'>
                    Captura y manipula paquetes de red , expórtalos en formato .pcap para su posterior análisis.
                </p>
                <div className='home-header__actions'>
                    <Button
                        buttonText='Empezar a capturar'
                        rol='start_capture'
                        animation='right'
                        onClick={() => navigate('/capture')}
                        background_color='elevated'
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
