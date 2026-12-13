import { Link, NavLink } from 'react-router-dom';

import escomPackIcon from '@assets/others/icon-v2.png';
import HamburguerMenu from '@components/Header/components/HamburguerMenu';

import './HeaderMain.css';

/**
 * Componente que renderiza el menú principal del header.
 * 
 * @returns {React.JSX.Element}
 */
function HeaderMain() {
    return (
        <header className='application-header'>
            <div className='application-header__content'>
                <HamburguerMenu />
                
                {/* Icono de la aplicación */}
                <div className='application-header__icon'>
                    <Link to={'/home'}>
                        <img src={escomPackIcon} alt="Icono de ESCOMPack" width={40}/>
                        <div className='application-header__label'>
                            <span className='application-header__label-escom'>ESCOM</span>
                            <span className='application-header__label-pack'>Pack</span>
                        </div>
                    </Link>
                </div>

                {/* Nabvar de la aplicación */}
                <nav className='application-header__nav'>
                    <ul>
                        <NavLink to={'/home'}><li>Inicio</li></NavLink>
                        <NavLink to={'/capture'}><li>Capturar</li></NavLink>
                        <NavLink to={'/manipulation'}><li>Manipular</li></NavLink>
                        {/* cambiar a NavLink cuando tenga su propia ruta */}
                        <Link to={'/manipulation'}><li>Construir topología</li></Link>
                    </ul>
                </nav>
            </div>
        </header>
    );
}

export default HeaderMain;
