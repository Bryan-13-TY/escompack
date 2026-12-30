import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faExpand } from '@fortawesome/free-solid-svg-icons';

import TopologyCanvas from '@pages/TopologyBuilder/components/TopologyCanvas';
import { drawingBox } from '@pages/TopologyBuilder/diagramGeometry';

import './TopologyPreview.css';

/**
 * Componente que muestra la topología analizada en el panel «Diagrama»
 * (`TopologyCanvas`). Las IP de cada equipo se ven según la casilla de la
 * ventana ampliada (`showAddresses`).
 *
 * Las posiciones vienen del backend: el acomodo automático
 * (Fruchterman-Reingold) o las que el alumno fijó en la ventana ampliada,
 * las mismas que tendrán los nodos en GNS3. El dibujo se escala para
 * caber. Hacer clic en un equipo lleva a la línea donde se declaró; un
 * clic en el fondo o en «Ampliar» abre la ventana ampliada (`onExpand`).
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object|null} props.analysis - Respuesta de `POST /parse`.
 * @param {boolean} props.isStale - Si el texto cambió desde ese análisis.
 * @param {boolean} [props.isManual] - Si hay equipos acomodados a mano.
 * @param {boolean} [props.showAddresses] - Si se dibujan las IP bajo cada equipo.
 * @param {function(number): void} props.onSelectLine - Recibe la línea.
 * @param {function(): void} props.onExpand - Abre la ventana ampliada.
 * @returns {React.JSX.Element}
 */
function TopologyPreview({ analysis, isStale, isManual = false, showAddresses = false, onSelectLine, onExpand }) {
    const devices = analysis?.devices ?? [];
    if (devices.length === 0) {
        return (
            <div className='topology-preview topology-preview--empty' data-tour='topology-preview'>
                <p>Declara equipos para ver aquí el diagrama.</p>
            </div>
        );
    }

    return (
        <figure
            className={`topology-preview${isStale ? ' topology-preview--stale' : ''}`}
            data-tour='topology-preview'>
            <button
                type='button'
                className='topology-preview__expand'
                onClick={onExpand}
                title='Ver el diagrama en grande y acomodar los equipos'>
                <FontAwesomeIcon icon={faExpand} />
                Ampliar
            </button>
            <TopologyCanvas
                className='topology-preview__canvas'
                devices={devices}
                links={analysis.links}
                segments={analysis.segments}
                box={drawingBox(devices, showAddresses)}
                showAddresses={showAddresses}
                deviceAction='ir a su línea'
                onDeviceActivate={(device) => onSelectLine(device.line)}
                onBackgroundClick={onExpand}
            />
            <figcaption className='topology-preview__caption'>
                Así quedarán los equipos en GNS3{isManual ? ' (acomodados a mano)' : ''}.
                Haz clic en uno para ir a su línea, o en el fondo para ampliar el diagrama.
            </figcaption>
        </figure>
    );
}

TopologyPreview.propTypes = {
    /** Respuesta de `POST /api/topology-builder/parse` */
    analysis: PropTypes.shape({
        devices: PropTypes.arrayOf(PropTypes.object).isRequired,
        links: PropTypes.arrayOf(PropTypes.object).isRequired,
        segments: PropTypes.arrayOf(PropTypes.object).isRequired,
    }),
    /** Si el texto cambió desde ese análisis */
    isStale: PropTypes.bool.isRequired,
    /** Si hay equipos acomodados a mano */
    isManual: PropTypes.bool,
    /** Si se dibujan las IP bajo cada equipo */
    showAddresses: PropTypes.bool,
    /** Recibe la línea del equipo elegido */
    onSelectLine: PropTypes.func.isRequired,
    /** Abre la ventana ampliada */
    onExpand: PropTypes.func.isRequired,
};

export default TopologyPreview;
