import PropTypes from 'prop-types';

import Button from '@components/Button';

import { TOPOLOGY_TEMPLATES } from '@pages/TopologyBuilder/templates';

import './TopologyHeader.css';

/**
 * Componente que renderiza el header de la vista de construcción de
 * topologías: título del módulo, descripción, selector de plantillas y
 * botón del recorrido guiado.
 *
 * El selector siempre muestra «Cargar una plantilla…»: elegir una llama a
 * `onLoadTemplate` y la vista decide si reemplaza el texto.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onLoadTemplate - Función callback que recibe la clave de la plantilla elegida.
 * @param {function} props.onStartTour - Función callback que inicia el recorrido guiado.
 * @param {boolean} [props.disableTour] - Deshabilita el botón del recorrido.
 * @returns {React.JSX.Element}
 */
function TopologyHeader({ onLoadTemplate, onStartTour, disableTour = false }) {
    return (
        <header className='topology-header'>
            <div className='topology-header__text'>
                <h1 className='topology-header__title'>
                    Módulo de <span className='topology-header__title-accent'>Construcción de topologías</span>
                </h1>
                <p className='topology-header__summary'>
                    Describe tu topología en texto y créala en GNS3 ya cableada y configurada.
                </p>
            </div>
            <div className='topology-header__actions'>
                <label className='topology-header__templates'>
                    <span>Plantilla</span>
                    <select
                        value=''
                        onChange={(event) => onLoadTemplate(event.target.value)}
                        data-tour='topology-templates'>
                        <option value='' disabled>Cargar una plantilla…</option>
                        {TOPOLOGY_TEMPLATES.map((template) => (
                            <option key={template.key} value={template.key} title={template.description}>
                                {template.title}
                            </option>
                        ))}
                    </select>
                </label>
                <Button
                    buttonText='Recorrido guiado'
                    rol='guide'
                    onClick={onStartTour}
                    disable={disableTour}
                    background_color='elevated'
                />
            </div>
        </header>
    );
}

TopologyHeader.propTypes = {
    /** Función callback que recibe la clave de la plantilla elegida */
    onLoadTemplate: PropTypes.func.isRequired,

    /** Función callback que inicia el recorrido guiado */
    onStartTour: PropTypes.func.isRequired,

    /** Deshabilita el botón del recorrido */
    disableTour: PropTypes.bool,
};

export default TopologyHeader;
