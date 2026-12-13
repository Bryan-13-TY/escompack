import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faFaceDizzy } from '@fortawesome/free-solid-svg-icons';
import { Link } from 'react-router-dom';

import Button from '@components/Button';

import './NotFound.css';

/**
 * Componente que renderiza la vista 404 de la aplicación.
 * 
 * @returns {React.JSX.Element}
 */
function NotFound() {
    return (
        <div className='not-found'>
            <div className='not-found__wrapper'>
                <main>
                    <section className='not-found__content'>
                        <div className='not-found__body'>
                            <FontAwesomeIcon className='not-found__icon' icon={faFaceDizzy} size='10x' />
                            <div className='not-found__description'>
                                <h1>404</h1>
                                <h2>Esta página no está disponible.</h2>
                            </div>
                            <Link to={'/home'}>
                                <Button
                                    buttonText='Volver al inicio'
                                    rol='back'
                                    position='before'
                                    animation='left'
                                    background_color='elevated'
                                />
                            </Link>
                        </div>
                    </section>
                </main>
            </div>
        </div>
    );
}

export default NotFound;
