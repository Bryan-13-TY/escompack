import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faCircleNodes, faDesktop, faNetworkWired, faServer } from '@fortawesome/free-solid-svg-icons';

import './TopologyPreview.css';

const ICONS = {
    router: faServer,
    switch: faNetworkWired,
    hub: faCircleNodes,
    pc: faDesktop,
};
const NODE_RADIUS = 28;
const ICON_SIZE = 26;
/** Distancia del centro del equipo a la etiqueta del puerto, sobre el enlace. */
const PORT_OFFSET = 50;
const LABEL_LINE = 15;
/** Márgenes del dibujo, para que quepan las etiquetas bajo los equipos. */
const PADDING = { x: 120, top: 60, bottom: 110 };

/**
 * Red de cada segmento, una sola vez: en el primer enlace que lo toca.
 *
 * @param {Object[]} links - Enlaces del análisis.
 * @param {Object[]} segments - Segmentos del análisis.
 * @returns {Map<number, string>} Red por índice de enlace.
 */
function networkLabels(links, segments) {
    const segmentOf = new Map();
    segments.forEach((segment, index) => {
        for (const member of segment.members) segmentOf.set(`${member.device}:${member.port}`, index);
    });
    const labels = new Map();
    const labelled = new Set();
    links.forEach((link, index) => {
        const segment = [link.a, link.b]
            .map((end) => segmentOf.get(`${end.device}:${end.port}`))
            .find((found) => found !== undefined);
        if (segment === undefined || labelled.has(segment) || !segments[segment].network) return;
        labelled.add(segment);
        labels.set(index, segments[segment].network);
    });
    return labels;
}

/**
 * Componente que dibuja la topología analizada: equipos con su icono,
 * nombre e IP, enlaces con el puerto en cada extremo y la red de cada
 * segmento.
 *
 * Las posiciones vienen del backend (disposición de Fruchterman-Reingold),
 * las mismas que tendrán los nodos en GNS3; el dibujo se escala para
 * caber. Hacer clic en un equipo lleva a la línea donde se declaró.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object|null} props.analysis - Respuesta de `POST /parse`.
 * @param {boolean} props.isStale - Si el texto cambió desde ese análisis.
 * @param {function(number): void} props.onSelectLine - Recibe la línea.
 * @returns {React.JSX.Element}
 */
function TopologyPreview({ analysis, isStale, onSelectLine }) {
    const devices = analysis?.devices ?? [];
    if (devices.length === 0) {
        return (
            <div className='topology-preview topology-preview--empty' data-tour='topology-preview'>
                <p>Declara equipos para ver aquí el diagrama.</p>
            </div>
        );
    }

    const byName = new Map(devices.map((device) => [device.name, device]));
    const xs = devices.map((device) => device.x);
    const ys = devices.map((device) => device.y);
    const minX = Math.min(...xs) - PADDING.x;
    const minY = Math.min(...ys) - PADDING.top;
    const width = Math.max(...xs) - Math.min(...xs) + 2 * PADDING.x;
    const height = Math.max(...ys) - Math.min(...ys) + PADDING.top + PADDING.bottom;
    const networks = networkLabels(analysis.links, analysis.segments);

    return (
        <figure
            className={`topology-preview${isStale ? ' topology-preview--stale' : ''}`}
            data-tour='topology-preview'>
            <svg
                className='topology-preview__canvas'
                viewBox={`${minX} ${minY} ${width} ${height}`}
                role='img'
                aria-label={`Diagrama: ${devices.length} equipos y ${analysis.links.length} enlaces`}>
                {analysis.links.map((link, index) => {
                    const a = byName.get(link.a.device);
                    const b = byName.get(link.b.device);
                    const dx = b.x - a.x;
                    const dy = b.y - a.y;
                    const length = Math.hypot(dx, dy) || 1;
                    const ux = dx / length;
                    const uy = dy / length;
                    const network = networks.get(index);
                    return (
                        <g key={`${link.a.device}-${link.a.port}`} className='topology-preview__link'>
                            <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} />
                            <text
                                className='topology-preview__port'
                                x={a.x + ux * PORT_OFFSET}
                                y={a.y + uy * PORT_OFFSET - 6}>
                                {link.a.port}
                            </text>
                            <text
                                className='topology-preview__port'
                                x={b.x - ux * PORT_OFFSET}
                                y={b.y - uy * PORT_OFFSET - 6}>
                                {link.b.port}
                            </text>
                            {network && (
                                <text
                                    className='topology-preview__network'
                                    x={(a.x + b.x) / 2}
                                    y={(a.y + b.y) / 2 + 18}>
                                    {network}
                                </text>
                            )}
                        </g>
                    );
                })}
                {devices.map((device) => {
                    const addresses = device.interfaces
                        .filter((iface) => iface.address)
                        .map((iface) => iface.address);
                    const select = () => onSelectLine(device.line);
                    return (
                        <g
                            key={device.name}
                            className={`topology-preview__node topology-preview__node--${device.kind}`}
                            transform={`translate(${device.x} ${device.y})`}
                            role='button'
                            tabIndex={0}
                            aria-label={`${device.name}: ir a la línea ${device.line}`}
                            onClick={select}
                            onKeyDown={(event) => {
                                if (event.key === 'Enter' || event.key === ' ') {
                                    event.preventDefault();
                                    select();
                                }
                            }}>
                            <title>{`${device.name} (${device.template}), línea ${device.line}`}</title>
                            <circle r={NODE_RADIUS} />
                            <FontAwesomeIcon
                                icon={ICONS[device.kind]}
                                x={-ICON_SIZE / 2}
                                y={-ICON_SIZE / 2}
                                width={ICON_SIZE}
                                height={ICON_SIZE}
                            />
                            <text className='topology-preview__name' y={NODE_RADIUS + 18}>
                                {device.name}
                            </text>
                            {addresses.map((address, position) => (
                                <text
                                    key={address}
                                    className='topology-preview__address'
                                    y={NODE_RADIUS + 18 + LABEL_LINE * (position + 1)}>
                                    {address}
                                </text>
                            ))}
                        </g>
                    );
                })}
            </svg>
            <figcaption className='topology-preview__caption'>
                Así quedarán los equipos en GNS3. Haz clic en uno para ir a su línea.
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
    /** Recibe la línea del equipo elegido */
    onSelectLine: PropTypes.func.isRequired,
};

export default TopologyPreview;
