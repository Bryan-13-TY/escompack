import { useCallback, useState } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faList } from '@fortawesome/free-solid-svg-icons';

import { PROTOCOL_CARDS } from '@constants';
import ProtocolCard from '@components/ProtocolCard';
import TopologyModal from '@components/TopologyModal';

import './HomeProtocolCards.css';

/**
 * Componente que renderiza la sección de las tarjetas de protocolo
 * de la vista principal. Cada tarjeta abre la ventana con la
 * topología de ejemplo para capturar su protocolo.
 * 
 * @returns {React.JSX.Element}
 */
function HomeProtocolCards() {
    const [selectedProtocol, setSelectedProtocol] = useState(null);
    const closeTopology = useCallback(() => setSelectedProtocol(null), []);

    return (
        <section className='home-protocol-cards'>
            <div className='home-protocol-cards__title-section'>
                <div className='home-protocol-cards__title'>
                    <FontAwesomeIcon
                        icon={faList}
                        size='2x'
                    />
                    <h2>Protocolos soportados</h2>
                </div>
                <p>Consulta los protocolos que <span>ESCOM</span>Pack ofrece, así como un ejemplo de una topología en GNS3 por cada uno para observar su comportamiento.</p>
            </div>
            <div className='home-protocol-cards__content-section'>
                {PROTOCOL_CARDS.map((protocol) => (
                    <ProtocolCard
                        key={protocol.acronym}
                        icon={protocol.icon}
                        acronym={protocol.acronym}
                        rep={protocol.rep}
                        description={protocol.description}
                        layer={protocol.layer}
                        layer_icon={protocol.layer_icon}
                        onShowTopology={() => setSelectedProtocol(protocol)}
                    />
                ))}
            </div>
            {selectedProtocol && (
                <TopologyModal
                    key={selectedProtocol.acronym}
                    protocol={selectedProtocol}
                    onClose={closeTopology}
                />
            )}
        </section>
    );
}

export default HomeProtocolCards;
