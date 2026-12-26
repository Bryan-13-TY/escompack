import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import './CapturePanel.css';

/**
 * Componente que renderiza un panel con header (icono y título) para
 * las secciones de las vistas de trabajo: Captura, Manipulación y
 * Construcción de topologías. Conserva el nombre y las clases
 * `capture-panel` de cuando solo lo usaba Captura.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.title - Título del panel.
 * @param {Object} props.icon - Icono de FontAwesome del header.
 * @param {React.ReactNode} props.indicator - Contenido opcional al otro extremo del header.
 * @param {string} props.className - Clase CSS adicional, para colocar el panel en la vista.
 * @param {string} [props.tourId] - Identificador del panel para el recorrido guiado.
 * @param {React.ReactNode} props.children - Contenido del panel.
 * @returns {React.JSX.Element}
 */
function CapturePanel({ title, icon, indicator = null, className = '', tourId, children }) {
    return (
        <div className={`capture-panel ${className}`} data-tour={tourId}>
            <header className='capture-panel__header'>
                <div className='capture-panel__heading'>
                    <FontAwesomeIcon icon={icon} size='xl' />
                    <h2 className='capture-panel__title'>{title}</h2>
                </div>
                {indicator}
            </header>
            <div className='capture-panel__body'>
                {children}
            </div>
        </div>
    );
}

CapturePanel.propTypes = {
    /** Título del panel */
    title: PropTypes.string.isRequired,

    /** Icono de FontAwesome del header */
    icon: PropTypes.object.isRequired,

    /** Contenido opcional al otro extremo del header */
    indicator: PropTypes.node,

    /** Clase CSS adicional, para colocar el panel en la vista */
    className: PropTypes.string,

    /** Identificador del panel para el recorrido guiado */
    tourId: PropTypes.string,

    /** Contenido del panel */
    children: PropTypes.node.isRequired,
};

export default CapturePanel;
