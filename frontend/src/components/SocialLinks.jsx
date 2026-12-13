import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faGithub, faLinkedin } from '@fortawesome/free-brands-svg-icons';
import { faEnvelope } from '@fortawesome/free-solid-svg-icons';

import './SocialLinks.css';

/**
 * Componente que renderiza la etiqueta con las redes sociales de una
 * persona. Solo se muestran los iconos de las redes que se indiquen.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {string} [props.email] - Correo electrónico, sin `mailto:`.
 * @param {string} [props.linkedin] - URL del perfil de LinkedIn.
 * @param {string} [props.github] - URL del perfil de GitHub.
 * @returns {React.JSX.Element}
 */
function SocialLinks({ email, linkedin, github }) {
    return (
        <div className='social-links'>
            {email && (
                <a href={`mailto:${email}`} target='_blank' aria-label='Correo electrónico'>
                    <FontAwesomeIcon icon={faEnvelope} size='1x' />
                </a>
            )}
            {linkedin && (
                <a href={linkedin} target='_blank' aria-label='LinkedIn'>
                    <FontAwesomeIcon icon={faLinkedin} size='1x' />
                </a>
            )}
            {github && (
                <a href={github} target='_blank' aria-label='GitHub'>
                    <FontAwesomeIcon icon={faGithub} size='1x' />
                </a>
            )}
        </div>
    );
}

SocialLinks.propTypes = {
    /** Correo electrónico */
    email: PropTypes.string,

    /** URL del perfil de LinkedIn */
    linkedin: PropTypes.string,

    /** URL del perfil de GitHub */
    github: PropTypes.string,
};

export default SocialLinks;
