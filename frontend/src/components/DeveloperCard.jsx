import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faUser } from '@fortawesome/free-solid-svg-icons';

import SocialLinks from '@components/SocialLinks';

import './DeveloperCard.css';

/**
 * Componente que renderiza la tarjeta de un desarrollador.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {string|null} [props.photo] - Foto del desarrollador, si no hay se muestra un icono.
 * @param {string} props.name - Nombre del desarrollador.
 * @param {string} props.role - Rol dentro del proyecto.
 * @param {string} props.description - Descripción breve.
 * @param {string} [props.email] - Correo electrónico.
 * @param {string} [props.linkedin] - URL del perfil de LinkedIn.
 * @param {string} [props.github] - URL del perfil de GitHub.
 * @returns {React.JSX.Element}
 */
function DeveloperCard({
    photo,
    name,
    role,
    description,
    email,
    linkedin,
    github,
}) {
    return (
        <article className='developer-card'>
            <header className='developer-card__header'>
                <div className='developer-card__photo'>
                    {photo
                        ? <img src={photo} alt={`Foto de ${name}`} />
                        : <FontAwesomeIcon icon={faUser} size='2x' />
                    }
                </div>
                <div>
                    <h3 className='developer-card__name'>{name}</h3>
                    <p className='developer-card__role'>{role}</p>
                </div>
            </header>
            <p className='developer-card__description'>{description}</p>
            <footer className='developer-card__footer'>
                <SocialLinks email={email} linkedin={linkedin} github={github} />
            </footer>
        </article>
    );
}

DeveloperCard.propTypes = {
    /** Foto del desarrollador */
    photo: PropTypes.string,

    /** Nombre del desarrollador */
    name: PropTypes.string.isRequired,

    /** Rol dentro del proyecto */
    role: PropTypes.string.isRequired,

    /** Descripción breve del desarrollador */
    description: PropTypes.string.isRequired,

    /** Correo electrónico */
    email: PropTypes.string,

    /** URL del perfil de LinkedIn */
    linkedin: PropTypes.string,

    /** URL del perfil de GitHub */
    github: PropTypes.string,
};

export default DeveloperCard;
