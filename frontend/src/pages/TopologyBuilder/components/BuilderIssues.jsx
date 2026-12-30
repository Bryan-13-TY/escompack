import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faCircleCheck, faCircleExclamation, faCircleInfo, faTriangleExclamation } from '@fortawesome/free-solid-svg-icons';

import './BuilderIssues.css';

const SEVERITY = {
    error: { icon: faCircleExclamation, label: 'Error' },
    warning: { icon: faTriangleExclamation, label: 'Advertencia' },
    info: { icon: faCircleInfo, label: 'Información' },
};

/**
 * Componente que lista los problemas del texto, con los mismos tres
 * niveles que Manipulación. Cada problema con línea es un botón que lleva
 * a esa línea del editor.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object[]} props.issues - Problemas del análisis.
 * @param {string|null} props.error - Error al pedir el análisis.
 * @param {function(number): void} props.onSelectLine - Recibe la línea.
 * @returns {React.JSX.Element}
 */
function BuilderIssues({ issues, error, onSelectLine }) {
    if (error) {
        return (
            <p className='builder-issues__empty builder-issues__empty--error' role='alert' data-tour='topology-issues'>
                <FontAwesomeIcon icon={faCircleExclamation} /> {error}
            </p>
        );
    }
    if (issues.length === 0) {
        return (
            <p className='builder-issues__empty' data-tour='topology-issues'>
                <FontAwesomeIcon icon={faCircleCheck} /> Sin problemas: la topología se puede crear.
            </p>
        );
    }

    return (
        <ul className='builder-issues' data-tour='topology-issues'>
            {issues.map((issue, index) => {
                const { icon, label } = SEVERITY[issue.severity];
                const content = (
                    <>
                        <FontAwesomeIcon className='builder-issues__icon' icon={icon} title={label} />
                        <span className='builder-issues__line'>
                            {issue.line ? `Línea ${issue.line}` : 'General'}
                        </span>
                        <span className='builder-issues__message'>{issue.message}</span>
                    </>
                );
                return (
                    <li key={index} className={`builder-issues__item builder-issues__item--${issue.severity}`}>
                        {issue.line ? (
                            <button
                                type='button'
                                className='builder-issues__button'
                                onClick={() => onSelectLine(issue.line)}>
                                {content}
                            </button>
                        ) : (
                            <div className='builder-issues__button'>{content}</div>
                        )}
                    </li>
                );
            })}
        </ul>
    );
}

BuilderIssues.propTypes = {
    /** Problemas del análisis */
    issues: PropTypes.arrayOf(PropTypes.shape({
        severity: PropTypes.oneOf(['error', 'warning', 'info']).isRequired,
        message: PropTypes.string.isRequired,
        line: PropTypes.number,
    })).isRequired,
    /** Error al pedir el análisis */
    error: PropTypes.string,
    /** Recibe la línea del problema elegido */
    onSelectLine: PropTypes.func.isRequired,
};

export default BuilderIssues;
