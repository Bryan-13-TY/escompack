import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faCircleNodes, faDesktop, faNetworkWired, faServer } from '@fortawesome/free-solid-svg-icons';

import {
    ADDRESS_GAP,
    ADDRESS_LINE,
    ICON_SIZE,
    PILL_GAP,
    PILL_PADDING,
    PORT_GAP,
    addressesOf,
    edgeDistance,
    networkLabels,
    pillSize,
} from '@pages/TopologyBuilder/diagramGeometry';

import './TopologyCanvas.css';

const ICONS = {
    router: faServer,
    switch: faNetworkWired,
    hub: faCircleNodes,
    pc: faDesktop,
};
/** Separación de la red bajo el centro del enlace. */
const NETWORK_OFFSET = 18;

/**
 * Componente que dibuja una topología analizada en SVG: cada equipo es una
 * píldora con su ícono y su nombre (el borde indica el tipo), con sus IP
 * debajo si `showAddresses`; cada enlace lleva el puerto en sus extremos,
 * justo afuera de la píldora, y la red del segmento en su centro.
 *
 * Es solo el dibujo: lo usan la vista previa del panel «Diagrama» (clic en
 * un equipo = ir a su línea) y la ventana ampliada (arrastrar equipos).
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object[]} props.devices - Equipos con su `x`, `y` (centro) e interfaces.
 * @param {Object[]} props.links - Enlaces del análisis.
 * @param {Object[]} props.segments - Segmentos del análisis.
 * @param {{x: number, y: number, width: number, height: number}} props.box - Parte del lienzo que se ve (`viewBox`).
 * @param {boolean} [props.showAddresses] - Si se dibujan las IP bajo cada equipo.
 * @param {string} [props.className] - Clase extra del SVG.
 * @param {Object} [props.style] - Estilo del SVG (p. ej. su tamaño con zoom).
 * @param {string} [props.deviceAction] - Qué hace un equipo, para el lector de pantalla.
 * @param {function(Object): void} [props.onDeviceActivate] - Clic, Enter o espacio en un equipo.
 * @param {function(PointerEvent, Object): void} [props.onDevicePointerDown] - Para arrastrar un equipo.
 * @param {function(): void} [props.onBackgroundClick] - Clic fuera de los equipos.
 * @param {React.Ref} [props.ref] - Referencia al SVG.
 * @returns {React.JSX.Element}
 */
function TopologyCanvas({
    devices,
    links,
    segments,
    box,
    showAddresses = true,
    className = '',
    style,
    deviceAction,
    onDeviceActivate,
    onDevicePointerDown,
    onBackgroundClick,
    ref,
}) {
    const byName = new Map(devices.map((device) => [device.name, device]));
    const networks = networkLabels(links, segments);

    return (
        <svg
            ref={ref}
            className={`topology-canvas ${className}`}
            style={style}
            viewBox={`${box.x} ${box.y} ${box.width} ${box.height}`}
            role='img'
            aria-label={`Diagrama: ${devices.length} equipos y ${links.length} enlaces`}
            onClick={(event) => {
                if (onBackgroundClick && !event.target.closest('.topology-canvas__node')) onBackgroundClick();
            }}>
            {links.map((link, index) => {
                const a = byName.get(link.a.device);
                const b = byName.get(link.b.device);
                if (!a || !b) return null;
                const dx = b.x - a.x;
                const dy = b.y - a.y;
                const length = Math.hypot(dx, dy) || 1;
                const ux = dx / length;
                const uy = dy / length;
                const fromA = edgeDistance(pillSize(a.name), ux, uy) + PORT_GAP;
                const fromB = edgeDistance(pillSize(b.name), ux, uy) + PORT_GAP;
                const network = networks.get(index);
                return (
                    <g key={`${link.a.device}-${link.a.port}`} className='topology-canvas__link'>
                        <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} />
                        <text className='topology-canvas__port' x={a.x + ux * fromA} y={a.y + uy * fromA}>
                            {link.a.port}
                        </text>
                        <text className='topology-canvas__port' x={b.x - ux * fromB} y={b.y - uy * fromB}>
                            {link.b.port}
                        </text>
                        {network && (
                            <text
                                className='topology-canvas__network'
                                x={(a.x + b.x) / 2}
                                y={(a.y + b.y) / 2 + NETWORK_OFFSET}>
                                {network}
                            </text>
                        )}
                    </g>
                );
            })}
            {devices.map((device) => {
                const { width, height } = pillSize(device.name);
                const left = -width / 2;
                const addresses = showAddresses ? addressesOf(device) : [];
                const activate = () => onDeviceActivate?.(device);
                return (
                    <g
                        key={device.name}
                        className={`topology-canvas__node topology-canvas__node--${device.kind}`}
                        data-device={device.name}
                        transform={`translate(${device.x} ${device.y})`}
                        role='button'
                        tabIndex={0}
                        aria-label={deviceAction ? `${device.name}: ${deviceAction}` : device.name}
                        onClick={activate}
                        onPointerDown={onDevicePointerDown && ((event) => onDevicePointerDown(event, device))}
                        onKeyDown={(event) => {
                            if (event.key === 'Enter' || event.key === ' ') {
                                event.preventDefault();
                                activate();
                            }
                        }}>
                        <title>{`${device.name} (${device.template}), línea ${device.line}`}</title>
                        <rect x={left} y={-height / 2} width={width} height={height} rx={height / 2} />
                        <FontAwesomeIcon
                            icon={ICONS[device.kind]}
                            x={left + PILL_PADDING}
                            y={-ICON_SIZE / 2}
                            width={ICON_SIZE}
                            height={ICON_SIZE}
                        />
                        <text className='topology-canvas__name' x={left + PILL_PADDING + ICON_SIZE + PILL_GAP}>
                            {device.name}
                        </text>
                        {addresses.map((address, position) => (
                            <text
                                key={address}
                                className='topology-canvas__address'
                                y={height / 2 + ADDRESS_GAP + ADDRESS_LINE * position}>
                                {address}
                            </text>
                        ))}
                    </g>
                );
            })}
        </svg>
    );
}

TopologyCanvas.propTypes = {
    /** Equipos con su `x`, `y` (centro) e interfaces */
    devices: PropTypes.arrayOf(PropTypes.object).isRequired,
    /** Enlaces del análisis */
    links: PropTypes.arrayOf(PropTypes.object).isRequired,
    /** Segmentos del análisis */
    segments: PropTypes.arrayOf(PropTypes.object).isRequired,
    /** Parte del lienzo que se ve (`viewBox`) */
    box: PropTypes.shape({
        x: PropTypes.number.isRequired,
        y: PropTypes.number.isRequired,
        width: PropTypes.number.isRequired,
        height: PropTypes.number.isRequired,
    }).isRequired,
    /** Si se dibujan las IP bajo cada equipo */
    showAddresses: PropTypes.bool,
    /** Clase extra del SVG */
    className: PropTypes.string,
    /** Estilo del SVG */
    style: PropTypes.object,
    /** Qué hace un equipo, para el lector de pantalla */
    deviceAction: PropTypes.string,
    /** Clic, Enter o espacio en un equipo */
    onDeviceActivate: PropTypes.func,
    /** Puntero presionado sobre un equipo (para arrastrarlo) */
    onDevicePointerDown: PropTypes.func,
    /** Clic fuera de los equipos */
    onBackgroundClick: PropTypes.func,
    /** Referencia al SVG */
    ref: PropTypes.oneOfType([PropTypes.func, PropTypes.object]),
};

export default TopologyCanvas;
