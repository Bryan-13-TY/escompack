import { useLocation, useNavigate } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faCircleQuestion, faLaptop, faXmark } from '@fortawesome/free-solid-svg-icons';

import LetterGlitch from '@components/LetterGlitch';
import Button from '@components/Button';

import './NotFound.css';

/**
 * Componente que renderiza la vista 404 de la aplicación.
 * 
 * @returns {React.JSX.Element}
 */
function NotFound() {
    const { pathname } = useLocation();
    const navigate = useNavigate();

    return (
        <div className='not-found'>
            <div className='not-found__background'>
                <LetterGlitch
                    glitchColors={['#dedede', '#3db5ff']}
                    glitchAmount={0.5}
                    speed={1}
                    flow={0.5}
                    clickEffect='tear'
                    baseColor='#1e2c44'
                    characters='01'
                    centerFade={0.8}
                />
            </div>
            <main>
                <section className='not-found__content'>
                    <h1 className='not-found__code'>4<span>0</span>4</h1>

                    {/* paquete que no llega a su destino, es decorativo */}
                    <div className='not-found__route' aria-hidden='true'>
                        <FontAwesomeIcon className='not-found__node' icon={faLaptop} />
                        <div className='not-found__link'>
                            <span className='not-found__packet' />
                        </div>
                        <FontAwesomeIcon className='not-found__break' icon={faXmark} />
                        <div className='not-found__link not-found__link--broken' />
                        <FontAwesomeIcon className='not-found__node not-found__node--lost' icon={faCircleQuestion} />
                    </div>

                    <div className='not-found__description'>
                        <h2>Destino inalcanzable</h2>
                        <p>No encontramos ninguna página en esta dirección:</p>
                        <code className='not-found__path'>{pathname}</code>
                    </div>
                    <Button
                        buttonText='Volver al inicio'
                        rol='back'
                        position='before'
                        animation='left'
                        onClick={() => navigate('/home')}
                    />
                </section>
            </main>
        </div>
    );
}

export default NotFound;
