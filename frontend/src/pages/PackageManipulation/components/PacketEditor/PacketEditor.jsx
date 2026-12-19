import { useId, useState } from 'react';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import {
    faCircleCheck,
    faChevronDown,
    faChevronRight,
    faCircleXmark,
    faLayerGroup,
    faRotateLeft,
    faSpinner,
} from '@fortawesome/free-solid-svg-icons';

import CapturePanel from '@pages/PackageCapture/components/CapturePanel';
import LayerTabs from '@pages/PackageManipulation/components/PacketEditor/components/LayerTabs';
import HeaderCard from '@pages/PackageManipulation/components/PacketEditor/components/HeaderCard';
import IssueList from '@pages/PackageManipulation/components/PacketEditor/components/IssueList';
import HexView from '@pages/PackageManipulation/components/PacketEditor/components/HexView';
import { LAYERS } from '@pages/PackageManipulation/layers';
import { formatPacketTime } from '@/utils/captures';

import './PacketEditor.css';

/** Gravedades que se marcan en las pestañas, de mayor a menor. */
const TAB_SEVERITIES = ['error', 'warning'];

/**
 * Gravedad más alta de los problemas de cada capa, para marcar las
 * pestañas: así se ve un error aunque esté en otra capa.
 *
 * @param {Array} layers - Capas del paquete que se muestra.
 * @param {Array} issues - Problemas del paquete.
 * @returns {Object} `{ [capa]: 'error' | 'warning' }`
 */
function severityByLayer(layers, issues) {
    const result = {};
    for (const layer of layers) {
        const keys = new Set(layer.headers.map((header) => header.key));
        const layerIssues = issues.filter((issue) => keys.has(issue.header));
        const severity = TAB_SEVERITIES.find((item) =>
            layerIssues.some((issue) => issue.severity === item));
        if (severity) result[layer.name] = severity;
    }
    return result;
}

/**
 * Componente que renderiza y edita un paquete por las cuatro capas del
 * modelo TCP/IP: una pestaña por capa y, en cada una, sus encabezados con
 * sus campos. Debajo, los problemas del paquete.
 *
 * Sin cambios se muestra el paquete de la captura. Con cambios se muestra
 * la vista previa del backend (campos automáticos ya recalculados); si la
 * última vista previa tiene errores, se sigue mostrando la última válida.
 * La sección plegable «Ver hexadecimal» muestra los bytes del paquete; al
 * pasar el ratón o el foco por una tarjeta se resaltan sus bytes.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object|null} props.packet - Respuesta de `GET .../packets/{n}`; `null` mientras llega la primera.
 * @param {boolean} props.isLoading - Hay otro paquete en camino; el actual se atenúa.
 * @param {string|null} props.error - Error al pedir el paquete.
 * @param {string} props.activeLayer - Capa de la pestaña abierta.
 * @param {function} props.onLayerChange - Recibe el nombre de la capa elegida.
 * @param {Object} props.changes - Cambios del paquete (`'encabezado.campo'` → cambio).
 * @param {Object} props.preview - Estado de la vista previa (ver `usePacketPreview`).
 * @param {function} props.onFieldChange - Recibe `{header, field, kind, value, manual, original}`.
 * @param {function} props.onFieldRemove - Recibe `(header, field)`.
 * @param {function} props.onReset - Descarta los cambios del paquete.
 * @returns {React.JSX.Element}
 */
function PacketEditor({
    packet,
    isLoading,
    error,
    activeLayer,
    onLayerChange,
    changes,
    preview,
    onFieldChange,
    onFieldRemove,
    onReset,
}) {
    const panelId = useId();
    const hexId = useId();
    const [isHexOpen, setIsHexOpen] = useState(false);
    const [highlightedHeader, setHighlightedHeader] = useState(null);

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
        const changeCount = Object.keys(changes).length;
        const result = changeCount > 0 ? preview.result : null;
        const shown = (result?.valid && result.packet)
            || (changeCount > 0 && preview.lastValidPacket)
            || packet.packet;
        const issues = result ? result.issues : packet.issues;

        const originalHeaders = new Map(
            packet.packet.layers.flatMap((item) => item.headers).map((header) => [header.key, header]),
        );
        const layers = shown.layers;
        const layer = layers.find((item) => item.name === activeLayer) ?? layers[0];
        const layerLabel = LAYERS.find((item) => item.name === layer.name)?.label;

        content = (
            <div className={`packet-editor__content ${isLoading ? 'packet-editor__content--loading' : ''}`}>
                {changeCount > 0 && (
                    <PreviewStatus
                        changeCount={changeCount}
                        isPending={preview.isPending}
                        isValid={result?.valid ?? null}
                        error={preview.error}
                        onReset={onReset}
                    />
                )}
                <LayerTabs
                    layers={layers}
                    activeLayer={layer.name}
                    onLayerChange={onLayerChange}
                    panelId={panelId}
                    severities={severityByLayer(layers, issues)}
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
                                originalHeader={originalHeaders.get(header.key)}
                                issues={issues.filter((issue) => issue.header === header.key)}
                                changes={changes}
                                onFieldChange={onFieldChange}
                                onFieldRemove={onFieldRemove}
                                onHighlight={setHighlightedHeader}
                            />
                        ))
                    )}
                </div>
                <section className='packet-editor__hex'>
                    <button
                        type='button'
                        className='packet-editor__hex-toggle'
                        aria-expanded={isHexOpen}
                        aria-controls={hexId}
                        onClick={() => setIsHexOpen((open) => !open)}
                    >
                        <FontAwesomeIcon icon={isHexOpen ? faChevronDown : faChevronRight} />
                        {isHexOpen ? 'Ocultar hexadecimal' : 'Ver hexadecimal'}
                    </button>
                    {isHexOpen && (
                        <div id={hexId}>
                            <HexView
                                hex={shown.hex}
                                originalHex={packet.packet.hex}
                                layers={layers}
                                activeLayer={layer.name}
                                highlightedHeader={highlightedHeader}
                            />
                        </div>
                    )}
                </section>
                <IssueList issues={issues} />
            </div>
        );
    }

    return (
        <CapturePanel title={title} icon={faLayerGroup} indicator={indicator} className='packet-editor'>
            {content}
        </CapturePanel>
    );
}

/**
 * Barra con el número de cambios del paquete, el estado de su vista
 * previa y el botón para descartarlos.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {number} props.changeCount - Campos cambiados.
 * @param {boolean} props.isPending - La vista previa está en camino.
 * @param {boolean|null} props.isValid - Resultado de la última vista previa.
 * @param {string|null} props.error - Error de red al pedir la vista previa.
 * @param {function} props.onReset - Descarta los cambios del paquete.
 * @returns {React.JSX.Element}
 */
function PreviewStatus({ changeCount, isPending, isValid, error, onReset }) {
    let state;
    if (error) {
        state = { icon: faCircleXmark, text: error, modifier: 'error' };
    } else if (isPending) {
        state = { icon: faSpinner, text: 'Calculando la vista previa…', modifier: 'pending' };
    } else if (isValid === false) {
        state = { icon: faCircleXmark, text: 'Hay errores: el paquete no se puede construir', modifier: 'error' };
    } else {
        state = { icon: faCircleCheck, text: 'Vista previa al día', modifier: 'ok' };
    }

    return (
        <div className={`packet-editor__status packet-editor__status--${state.modifier}`}>
            <span className='packet-editor__status-text' role='status'>
                <FontAwesomeIcon icon={state.icon} spin={state.modifier === 'pending'} />
                {changeCount} {changeCount === 1 ? 'campo modificado' : 'campos modificados'} · {state.text}
            </span>
            <button type='button' className='packet-editor__reset' onClick={onReset}>
                <FontAwesomeIcon icon={faRotateLeft} />
                Restablecer paquete
            </button>
        </div>
    );
}

PreviewStatus.propTypes = {
    changeCount: PropTypes.number.isRequired,
    isPending: PropTypes.bool.isRequired,
    isValid: PropTypes.bool,
    error: PropTypes.string,
    onReset: PropTypes.func.isRequired,
};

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

    /** Cambios del paquete */
    changes: PropTypes.object.isRequired,

    /** Estado de la vista previa */
    preview: PropTypes.shape({
        result: PropTypes.object,
        lastValidPacket: PropTypes.object,
        isPending: PropTypes.bool.isRequired,
        error: PropTypes.string,
    }).isRequired,

    /** Recibe el cambio de un campo */
    onFieldChange: PropTypes.func.isRequired,

    /** Quita el cambio de un campo */
    onFieldRemove: PropTypes.func.isRequired,

    /** Descarta los cambios del paquete */
    onReset: PropTypes.func.isRequired,
};

export default PacketEditor;
