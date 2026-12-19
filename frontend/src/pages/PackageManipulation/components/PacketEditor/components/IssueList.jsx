import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import {
    faCircleInfo,
    faCircleXmark,
    faTriangleExclamation,
} from '@fortawesome/free-solid-svg-icons';

import './IssueList.css';

/** Icono y nombre de cada gravedad. */
const SEVERITIES = {
    error: { icon: faCircleXmark, label: 'Error' },
    warning: { icon: faTriangleExclamation, label: 'Advertencia' },
    info: { icon: faCircleInfo, label: 'Información' },
};

/**
 * Componente que renderiza los problemas que el backend encontró en un
 * paquete: errores, advertencias e información, en ese orden. Si no hay
 * ninguno, no muestra nada.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Array} props.issues - Problemas: `severity`, `code`, `message`, `header` y `field`.
 * @returns {React.JSX.Element|null}
 */
function IssueList({ issues }) {
    if (issues.length === 0) return null;

    const order = Object.keys(SEVERITIES);
    const sorted = [...issues].sort(
        (a, b) => order.indexOf(a.severity) - order.indexOf(b.severity),
    );

    return (
        <section className='issue-list' aria-label='Problemas del paquete'>
            <h3 className='issue-list__title'>Problemas del paquete ({issues.length})</h3>
            <ul className='issue-list__items'>
                {sorted.map((issue, index) => {
                    const severity = SEVERITIES[issue.severity];
                    return (
                        <li
                            // un mismo código puede repetirse en varios campos
                            key={`${issue.code}-${issue.header}-${issue.field}-${index}`}
                            className={`issue-list__item issue-list__item--${issue.severity}`}
                        >
                            <FontAwesomeIcon
                                icon={severity.icon}
                                className='issue-list__icon'
                                title={severity.label}
                            />
                            <span className='issue-list__message'>{issue.message}</span>
                            {issue.header && (
                                <span className='issue-list__where'>
                                    {issue.header}{issue.field ? ` · ${issue.field}` : ''}
                                </span>
                            )}
                        </li>
                    );
                })}
            </ul>
        </section>
    );
}

IssueList.propTypes = {
    /** Problemas del paquete */
    issues: PropTypes.arrayOf(PropTypes.shape({
        severity: PropTypes.oneOf(['error', 'warning', 'info']).isRequired,
        code: PropTypes.string.isRequired,
        message: PropTypes.string.isRequired,
        header: PropTypes.string,
        field: PropTypes.string,
    })).isRequired,
};

export default IssueList;
