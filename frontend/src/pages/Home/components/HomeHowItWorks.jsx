import { useNavigate } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faCircleQuestion } from '@fortawesome/free-solid-svg-icons';

import { CAPTURE_STEPS } from '@constants';
import Button from '@components/Button';

import './HomeHowItWorks.css';

/**
 * Componente que renderiza la sección "¿Cómo funciona?" de la vista
 * principal, con los pasos para realizar una captura.
 * 
 * @returns {React.JSX.Element}
 */
function HomeHowItWorks() {
    const navigate = useNavigate();

    return (
        <section className='home-how-it-works' aria-labelledby='home-how-it-works-title'>
            <div className='home-how-it-works__title-section'>
                <div className='home-how-it-works__title'>
                    <FontAwesomeIcon icon={faCircleQuestion} size='2x' />
                    <h2 id='home-how-it-works-title'>¿Cómo funciona?</h2>
                </div>
                <p>Sigue estos pasos para capturar el tráfico de tu topología de GNS3 con <span>ESCOM</span>Pack.</p>
            </div>
            <div className='home-how-it-works__flow'>
                <h3 className='home-how-it-works__flow-title'>Realizar una captura</h3>
                <ol className='home-how-it-works__steps'>
                    {CAPTURE_STEPS.map((step, index) => (
                        <li key={step.id} className='home-how-it-works__step'>
                            <div className='home-how-it-works__step-header'>
                                <span className='home-how-it-works__step-icon'>
                                    <FontAwesomeIcon icon={step.icon} size='lg' />
                                </span>
                                <span className='home-how-it-works__step-number' aria-hidden='true'>
                                    {String(index + 1).padStart(2, '0')}
                                </span>
                            </div>
                            <h4>{step.title}</h4>
                            <p>{step.description}</p>
                        </li>
                    ))}
                </ol>
                <div className='home-how-it-works__actions'>
                    <Button
                        buttonText='Empezar a capturar'
                        rol='start_capture'
                        animation='right'
                        onClick={() => navigate('/capture')}
                        background_color='elevated'
                    />
                </div>
            </div>
        </section>
    );
}

export default HomeHowItWorks;
