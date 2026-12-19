import { useId } from 'react';
import PropTypes from 'prop-types';
import { faLayerGroup } from '@fortawesome/free-solid-svg-icons';

import CapturePanel from '@pages/PackageCapture/components/CapturePanel';
import LayerTabs from '@pages/PackageManipulation/components/PacketEditor/components/LayerTabs';
import HeaderCard from '@pages/PackageManipulation/components/PacketEditor/components/HeaderCard';
import IssueList from '@pages/PackageManipulation/components/PacketEditor/components/IssueList';
import { LAYERS } from '@pages/PackageManipulation/layers';
import { formatPacketTime } from '@/utils/captures';

import './PacketEditor.css';

/**
 * Componente que renderiza un paquete por las cuatro capas del modelo
 * TCP/IP: una pestaña por capa y, en cada una, sus encabezados con sus
 * campos. Debajo, los problemas que el backend encontró en el paquete.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object|null} props.packet - Respuesta de `GET .../packets/{n}`; `null` mientras llega la primera.
 * @param {boolean} props.isLoading - Hay otro paquete en camino; el actual se atenúa.
 * @param {string|null} props.error - Error al pedir el paquete.
 * @param {string} props.activeLayer - Capa de la pestaña abierta.
 * @param {function} props.onLayerChange - Recibe el nombre de la capa elegida.
 * @returns {React.JSX.Element}
 */
function PacketEditor({ packet, isLoading, error, activeLayer, onLayerChange }) {
    const panelId = useId();

    const title = packet ? `Paquete #${packet.number}` : 'Paquete';
    const indicator = packet && (
        <span className='packet-editor__time'>{formatPacketTime(packet.timestamp)}</span>
    );

    let content;
    if (error) {
        content = <p className='packet-editor__error' role='alert'>{error}</p>;
    } else if (!packet) {
        content = <p className='packet-editor__empty'>Cargando el paquete…</p>;
    } else {
        const layers = packet.packet.layers;
        const layer = layers.find((item) => item.name === activeLayer) ?? layers[0];
        const layerLabel = LAYERS.find((item) => item.name === layer.name)?.label;

        content = (
            <div className={`packet-editor__content ${isLoading ? 'packet-editor__content--loading' : ''}`}>
                <LayerTabs
                    layers={layers}
                    activeLayer={layer.name}
                    onLayerChange={onLayerChange}
                    panelId={panelId}
                />
                <div
                    id={panelId}
                    role='tabpanel'
                    className='packet-editor__panel'
                    aria-busy={isLoading}
                >
                    {layer.headers.length === 0 ? (
                        <p className='packet-editor__empty'>
                            Este paquete no tiene encabezados en la capa de {layerLabel}.
                        </p>
                    ) : (
                        layer.headers.map((header) => (
                            <HeaderCard
                                key={header.key}
                                header={header}
                                issues={packet.issues.filter((issue) => issue.header === header.key)}
                            />
                        ))
                    )}
                </div>
                <IssueList issues={packet.issues} />
            </div>
        );
    }

    return (
        <CapturePanel title={title} icon={faLayerGroup} indicator={indicator} className='packet-editor'>
            {content}
        </CapturePanel>
    );
}

PacketEditor.propTypes = {
    /** Respuesta de `GET .../packets/{n}` */
    packet: PropTypes.shape({
        number: PropTypes.number.isRequired,
        timestamp: PropTypes.number.isRequired,
        issues: PropTypes.array.isRequired,
        packet: PropTypes.shape({
            layers: PropTypes.array.isRequired,
            hex: PropTypes.string.isRequired,
        }).isRequired,
    }),

    /** Hay otro paquete en camino */
    isLoading: PropTypes.bool.isRequired,

    /** Error al pedir el paquete */
    error: PropTypes.string,

    /** Capa de la pestaña abierta */
    activeLayer: PropTypes.string.isRequired,

    /** Recibe el nombre de la capa elegida */
    onLayerChange: PropTypes.func.isRequired,
};

export default PacketEditor;
