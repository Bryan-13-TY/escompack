import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faDesktop, faServer } from '@fortawesome/free-solid-svg-icons';

import './TopologyDiagram.css';

const NODE_ICONS = {
    pc: faDesktop,
    router: faServer,
};

const NODE_KINDS = {
    pc: 'VPCS',
    router: 'c7200',
};

/**
 * Componente que dibuja dos equipos conectados y resalta el enlace
 * que se debe capturar.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {Object[]} props.nodes - Los dos equipos de la topología.
 * @returns {React.JSX.Element}
 */
function TopologyDiagram({ nodes }) {
    const [first, second] = nodes;
    const linkLabel = `${first.name} ${first.port} ↔ ${second.name} ${second.port}`;

    const renderNode = (node) => (
        <div className='topology-diagram__node'>
            <span className='topology-diagram__node-icon'>
                <FontAwesomeIcon icon={NODE_ICONS[node.kind]} size='xl' />
            </span>
            <strong>{node.name}</strong>
            <span className='topology-diagram__node-kind'>{NODE_KINDS[node.kind]}</span>
            <span className='topology-diagram__node-address'>{node.address}</span>
        </div>
    );

    return (
        <figure className='topology-diagram' aria-label={`Topología: ${linkLabel}`}>
            {renderNode(first)}
            <div className='topology-diagram__link'>
                <div className='topology-diagram__ports'>
                    <span>{first.port}</span>
                    <span>{second.port}</span>
                </div>
                <div className='topology-diagram__line' />
                <span className='topology-diagram__badge'>Captura este enlace</span>
            </div>
            {renderNode(second)}
            <figcaption className='topology-diagram__caption'>
                Elige en Captura el enlace <strong>{linkLabel}</strong>
            </figcaption>
        </figure>
    );
}

TopologyDiagram.propTypes = {
    /** Los dos equipos de la topología */
    nodes: PropTypes.arrayOf(PropTypes.shape({
        name: PropTypes.string.isRequired,
        kind: PropTypes.oneOf(['pc', 'router']).isRequired,
        port: PropTypes.string.isRequired,
        address: PropTypes.string.isRequired,
    })).isRequired,
};

export default TopologyDiagram;
