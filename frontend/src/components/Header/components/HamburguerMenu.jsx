import { NavLink } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faBars, faXmark } from '@fortawesome/free-solid-svg-icons';

import { useHamburguerMenu } from '@components/Header/hooks/useHamburguerMenu';

import './HamburguerMenu.css';

/**
 * Componente que renderiza el menú hamburguesa.
 * 
 * @returns {React.JSX.Element}
 */
function HamburguerMenu() {
    const {isOpen, menuRef, toogleMenu} = useHamburguerMenu();

    return (
        <div ref={menuRef} className='hamburguer-menu'>
            {/* Botón para abrir el menú hamburguesa */}
            <button onClick={toogleMenu} type='button' className='hamburguer-menu__button'>
                <span>
                    <FontAwesomeIcon
                        icon={isOpen ? faXmark : faBars}
                        size='2x'
                    />
                </span>
            </button>

            {/* Ventana flotante para el navbar del menú hamburguesa */}
            {isOpen && (
                <nav className='hamburguer-menu__nav'>
                    <ul>
                        <NavLink to={'/home'}><li>Inicio</li></NavLink>
                        <NavLink to={'/capture'}><li>Capturar</li></NavLink>
                        <NavLink to={'/manipulation'}><li>Manipular</li></NavLink>
                        <NavLink to={'/topology'}><li>Construir topología</li></NavLink>
                    </ul>
                </nav> 
            )}
        </div>
    );
}

export default HamburguerMenu;
