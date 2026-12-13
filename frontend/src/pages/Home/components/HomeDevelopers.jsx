import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faUsers } from '@fortawesome/free-solid-svg-icons';

import { DEVELOPERS } from '@constants';
import DeveloperCard from '@components/DeveloperCard';

import './HomeDevelopers.css';

/**
 * Componente que renderiza la sección de los desarrolladores
 * de la vista principal.
 * 
 * @returns {React.JSX.Element}
 */
function HomeDevelopers() {
    return (
        <section className='home-developers'>
            <div className='home-developers__title-section'>
                <div className='home-developers__title'>
                    <FontAwesomeIcon
                        icon={faUsers}
                        size='2x'
                    />
                    <h2>Desarrolladores</h2>
                </div>
                <p>Conoce a las personas detrás de <span>ESCOM</span>Pack.</p>
            </div>
            <div className='home-developers__content-section'>
                {DEVELOPERS.map((developer) => (
                    <DeveloperCard
                        key={developer.id}
                        photo={developer.photo}
                        name={developer.name}
                        role={developer.role}
                        description={developer.description}
                        email={developer.email}
                        linkedin={developer.linkedin}
                        github={developer.github}
                    />
                ))}
            </div>
        </section>
    );
}

export default HomeDevelopers;
