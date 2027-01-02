import { Fragment, useId, useState } from 'react';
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

import CapturePanel from '@components/CapturePanel';
import LayerTabs from '@pages/PackageManipulation/components/PacketEditor/components/LayerTabs';
import HeaderCard from '@pages/PackageManipulation/components/PacketEditor/components/HeaderCard';
import IssueList from '@pages/PackageManipulation/components/PacketEditor/components/IssueList';
import HexView from '@pages/PackageManipulation/components/PacketEditor/components/HexView';
import OptionControls from '@pages/PackageManipulation/components/PacketEditor/components/OptionControls';
import { LAYERS } from '@pages/PackageManipulation/layers';
import { formatPacketTime } from '@/utils/captures';
import { optionChangeKey } from '@pages/PackageManipulation/fieldValues';

import './PacketEditor.css';

/** Gravedades que se marcan en las pestañas, de mayor a menor. */
const TAB_SEVERITIES = ['error', 'warning'];

/** Desde cuántos encabezados en una capa sus tarjetas se pueden plegar. */
const COLLAPSIBLE_FROM = 2;

/**
 * Si una tarjeta empieza abierta: el primer encabezado de la capa (el
 * principal, p. ej. TCP antes de sus opciones) y los que tienen cambios,
 * errores o advertencias, para no esconderlos.
 *
 * @param {Object} header - Encabezado de la tarjeta.
 * @param {number} index - Posición del encabezado en su capa.
 * @param {Object} changes - Cambios del paquete (`'encabezado.campo'` → cambio).
 * @param {Array} issues - Problemas del paquete.
 * @returns {boolean}
 */
function opensByDefault(header, index, changes, issues) {
    return index === 0
        || Object.keys(changes).some((key) => key.startsWith(`${header.key}.`))
        || issues.some((issue) => issue.header === header.key
            && TAB_SEVERITIES.includes(issue.severity));
}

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
 * En una capa con dos encabezados o más (p. ej. TCP y sus opciones) las
 * tarjetas son plegables (ver `HeaderList`).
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
 * @param {function} props.onOptionAdd - Recibe `(dueño, tipo)`: agrega una opción de IPv4 o TCP.
 * @param {function} props.onOptionRemove - Recibe la clave de la opción que se quita.
 * @param {function} props.onOptionRestore - Recibe la clave de una opción quitada.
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
    onOptionAdd,
    onOptionRemove,
    onOptionRestore,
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
                    data-tour='manipulation-headers'
                >
                    {/* la key olvida lo abierto o cerrado al cambiar de paquete */}
                    <HeaderList
                        key={packet.number}
                        layerLabel={layerLabel}
                        headers={layer.headers}
                        originalHeaders={originalHeaders}
                        issues={issues}
                        changes={changes}
                        onFieldChange={onFieldChange}
                        onFieldRemove={onFieldRemove}
                        onHighlight={setHighlightedHeader}
                        onOptionAdd={onOptionAdd}
                        onOptionRemove={onOptionRemove}
                        onOptionRestore={onOptionRestore}
                    />
                </div>
                <section className='packet-editor__hex' data-tour='manipulation-hex'>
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
 * Si `header` es `owner` o una de sus opciones (`tcp_opt3`, `tcp_new0`,
 * `tcp_opt_pad`…).
 *
 * @param {Object} header - Encabezado de la capa.
 * @param {Object} owner - Encabezado con lista de opciones (IPv4 o TCP).
 * @returns {boolean}
 */
function belongsTo(header, owner) {
    return header.key === owner.key
        || header.key.startsWith(`${owner.key}_opt`)
        || header.key.startsWith(`${owner.key}_new`);
}

/**
 * Tarjetas de los encabezados de una capa.
 *
 * Con dos encabezados o más (p. ej. TCP y sus opciones) las tarjetas son
 * plegables y arriba aparecen «Expandir todo» y «Contraer todo». Cada
 * tarjeta empieza como dice `opensByDefault` hasta que el usuario la abre
 * o la cierra. Lo elegido se conserva al cambiar de pestaña (la lista no
 * se desmonta, ni con una capa vacía) y se olvida al cambiar de paquete
 * (el componente se monta con su número como `key`).
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.layerLabel - Nombre de la capa, para el aviso de capa vacía.
 * @param {Array} props.headers - Encabezados de la capa, en orden.
 * @param {Map} props.originalHeaders - Encabezados de la captura por clave.
 * @param {Array} props.issues - Problemas del paquete.
 * @param {Object} props.changes - Cambios del paquete (`'encabezado.campo'` → cambio).
 * @param {function} props.onFieldChange - Recibe el cambio de un campo.
 * @param {function} props.onFieldRemove - Quita el cambio de un campo.
 * @param {function} props.onHighlight - Recibe la clave del encabezado señalado.
 * @param {function} props.onOptionAdd - Recibe `(dueño, tipo)` para agregar una opción.
 * @param {function} props.onOptionRemove - Recibe la clave de la opción que se quita.
 * @param {function} props.onOptionRestore - Recibe la clave de una opción quitada.
 * @returns {React.JSX.Element}
 */
function HeaderList({
    layerLabel,
    headers,
    originalHeaders,
    issues,
    changes,
    onFieldChange,
    onFieldRemove,
    onHighlight,
    onOptionAdd,
    onOptionRemove,
    onOptionRestore,
}) {
    // tarjetas que el usuario abrió (`true`) o cerró (`false`)
    const [chosen, setChosen] = useState({});

    const collapsible = headers.length >= COLLAPSIBLE_FROM;
    const isOpen = (header, index) => !collapsible
        || (chosen[header.key] ?? opensByDefault(header, index, changes, issues));
    const setOpen = (keys, open) => setChosen((current) => ({
        ...current,
        ...Object.fromEntries(keys.map((key) => [key, open])),
    }));
    const keys = headers.map((header) => header.key);
    const openCount = headers.filter(isOpen).length;

    // los controles de opciones van tras la última tarjeta de su dueño;
    // `addable` es null sin lista de opciones y [] si ya no queda ninguna
    const owners = headers.filter((header) => Array.isArray(header.addable));
    const controlsAfter = new Map(owners.map((owner) => [
        headers.findLastIndex((header) => belongsTo(header, owner)),
        owner,
    ]));
    const removedOf = (owner) => Object.values(changes)
        .filter((change) => change.action === 'remove' && change.header.startsWith(`${owner.key}_opt`))
        .map((change) => ({
            key: change.header,
            label: originalHeaders.get(change.header)?.label ?? change.header,
        }));

    if (headers.length === 0) {
        return (
            <p className='packet-editor__empty'>
                Este paquete no tiene encabezados en la capa de {layerLabel}.
            </p>
        );
    }

    return (
        <>
            {collapsible && (
                <div className='packet-editor__fold'>
                    <span className='packet-editor__fold-count'>
                        {headers.length} encabezados · {openCount} {openCount === 1 ? 'abierto' : 'abiertos'}
                    </span>
                    <button
                        type='button'
                        className='packet-editor__fold-button'
                        disabled={openCount === headers.length}
                        onClick={() => setOpen(keys, true)}
                    >
                        Expandir todo
                    </button>
                    <button
                        type='button'
                        className='packet-editor__fold-button'
                        disabled={openCount === 0}
                        onClick={() => setOpen(keys, false)}
                    >
                        Contraer todo
                    </button>
                </div>
            )}
            {headers.map((header, index) => (
                <Fragment key={header.key}>
                    <HeaderCard
                        header={header}
                        originalHeader={originalHeaders.get(header.key)}
                        issues={issues.filter((issue) => issue.header === header.key)}
                        changes={changes}
                        onFieldChange={onFieldChange}
                        onFieldRemove={onFieldRemove}
                        onHighlight={onHighlight}
                        collapsible={collapsible}
                        isOpen={isOpen(header, index)}
                        onToggle={() => setOpen([header.key], !isOpen(header, index))}
                        onRemove={() => onOptionRemove(header.key)}
                        isNew={changes[optionChangeKey(header.key)]?.action === 'add'}
                    />
                    {controlsAfter.has(index) && (
                        <OptionControls
                            owner={controlsAfter.get(index)}
                            removed={removedOf(controlsAfter.get(index))}
                            onAdd={onOptionAdd}
                            onRestore={onOptionRestore}
                        />
                    )}
                </Fragment>
            ))}
        </>
    );
}

HeaderList.propTypes = {
    layerLabel: PropTypes.string,
    headers: PropTypes.array.isRequired,
    originalHeaders: PropTypes.instanceOf(Map).isRequired,
    issues: PropTypes.array.isRequired,
    changes: PropTypes.object.isRequired,
    onFieldChange: PropTypes.func.isRequired,
    onFieldRemove: PropTypes.func.isRequired,
    onHighlight: PropTypes.func.isRequired,
    onOptionAdd: PropTypes.func.isRequired,
    onOptionRemove: PropTypes.func.isRequired,
    onOptionRestore: PropTypes.func.isRequired,
};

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

    /** Agrega una opción de IPv4 o TCP */
    onOptionAdd: PropTypes.func.isRequired,

    /** Quita una opción */
    onOptionRemove: PropTypes.func.isRequired,

    /** Devuelve una opción quitada */
    onOptionRestore: PropTypes.func.isRequired,

    /** Descarta los cambios del paquete */
    onReset: PropTypes.func.isRequired,
};

export default PacketEditor;
