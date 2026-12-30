import { useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faMagnifyingGlassMinus, faMagnifyingGlassPlus } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';
import ModalCloseButton from '@components/ModalCloseButton';
import { useModalBehavior } from '@/hooks/useModalBehavior';
import TopologyCanvas from '@pages/TopologyBuilder/components/TopologyCanvas';
import { drawingBox, toCanvas } from '@pages/TopologyBuilder/diagramGeometry';

import './TopologyDiagramModal.css';

/** Zoom mínimo, máximo y paso de los botones. */
const MIN_ZOOM = 0.25;
const MAX_ZOOM = 3;
const ZOOM_STEP = 0.25;
/** Lo que mueve una flecha del teclado (Mayús: `KEY_STEP_LARGE`), en píxeles. */
const KEY_STEP = 10;
const KEY_STEP_LARGE = 50;
/** Tope de una coordenada; el backend rechaza lo que pase de aquí. */
const MAX_COORDINATE = 20_000;
const ARROWS = {
    ArrowLeft: [-1, 0],
    ArrowRight: [1, 0],
    ArrowUp: [0, -1],
    ArrowDown: [0, 1],
};
const DISCARD_QUESTION = 'Hay equipos movidos sin guardar. ¿Cerrar y descartar esos cambios?';
const RESET_QUESTION = '¿Volver al acomodo automático? Se pierden las posiciones guardadas y los movimientos sin guardar.';

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const clampCoordinate = (value) => clamp(Math.round(value), -MAX_COORDINATE, MAX_COORDINATE);

/**
 * Zoom para que el dibujo quepa en la ventana al abrirla (sin pasar de 100 %).
 *
 * @param {{width: number, height: number}} box - Parte del lienzo que ocupa el dibujo.
 * @returns {number}
 */
function initialZoom(box) {
    const fit = Math.min(
        (window.innerWidth * 0.9) / box.width,
        (window.innerHeight * 0.7) / box.height,
    );
    return clamp(Math.floor(fit / ZOOM_STEP) * ZOOM_STEP, MIN_ZOOM, 1);
}

/**
 * Componente que renderiza la ventana con el diagrama en grande, donde el
 * alumno acomoda los equipos para que se entienda la forma de la topología.
 *
 * - Los equipos se arrastran con el ratón o el dedo (*pointer events* con
 *   captura del puntero), o con las flechas del teclado. Solo se mueven
 *   los equipos: puertos, redes e IP se recolocan solos.
 * - Mientras se arrastra, la parte visible del lienzo se congela; al
 *   soltar se recalcula para incluir la nueva posición.
 * - «Mostrar IP de las interfaces» muestra u oculta las IP bajo cada
 *   equipo, aquí y en el panel «Diagrama» (el estado vive en la vista).
 * - El zoom cambia el tamaño del SVG dentro de un contenedor con scroll en
 *   los dos ejes.
 * - «Guardar» fija la posición de **todos** los equipos tal como se ven
 *   (así los que no se movieron tampoco cambian) y solo se habilita con
 *   cambios. «Acomodo automático» borra lo guardado.
 * - Cerrar con cambios sin guardar pide confirmación y los descarta.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.analysis - Respuesta de `POST /parse`, con equipos.
 * @param {Object<string, {x: number, y: number}>} props.positions - Posiciones guardadas.
 * @param {boolean} props.showAddresses - Si se ven las IP.
 * @param {function(boolean): void} props.onShowAddressesChange - Cambia la casilla.
 * @param {function(Object): void} props.onSave - Recibe las posiciones de todos los equipos.
 * @param {function(): void} props.onReset - Vuelve al acomodo automático.
 * @param {function(): void} props.onClose - Cierra la ventana.
 * @returns {React.JSX.Element}
 */
function TopologyDiagramModal({
    analysis, positions, showAddresses, onShowAddressesChange, onSave, onReset, onClose,
}) {
    const titleId = useId();
    const svgRef = useRef(null);
    const scrollRef = useRef(null);
    const dragRef = useRef(null);
    const [moved, setMoved] = useState({});
    const [frozenBox, setFrozenBox] = useState(null);
    const [zoom, setZoom] = useState(() => initialZoom(drawingBox(analysis.devices, showAddresses)));

    const devices = analysis.devices.map((device) => (
        moved[device.name] ? { ...device, ...moved[device.name] } : device
    ));
    const box = frozenBox ?? drawingBox(devices, showAddresses);
    const isDirty = Object.entries(moved).some(([name, point]) => (
        positions[name]?.x !== point.x || positions[name]?.y !== point.y
    ));
    const hasSaved = Object.keys(positions).length > 0;

    const requestClose = () => {
        if (isDirty && !window.confirm(DISCARD_QUESTION)) return;
        onClose();
    };
    const { dialogRef, initialFocusRef } = useModalBehavior(requestClose);

    const moveTo = (name, x, y) => {
        setMoved((current) => ({ ...current, [name]: { x: clampCoordinate(x), y: clampCoordinate(y) } }));
    };

    const startDrag = (event, device) => {
        if (event.button !== 0 || !svgRef.current) return;
        event.preventDefault(); // sin selección de texto ni scroll al arrastrar
        const rect = svgRef.current.getBoundingClientRect();
        const point = toCanvas(event.clientX, event.clientY, box, rect);
        dragRef.current = { name: device.name, dx: point.x - device.x, dy: point.y - device.y, box, rect };
        setFrozenBox(box);
        svgRef.current.setPointerCapture?.(event.pointerId);
    };

    const drag = (event) => {
        const current = dragRef.current;
        if (!current) return;
        const point = toCanvas(event.clientX, event.clientY, current.box, current.rect);
        moveTo(current.name, point.x - current.dx, point.y - current.dy);
    };

    const endDrag = () => {
        if (!dragRef.current) return;
        dragRef.current = null;
        setFrozenBox(null);
    };

    const moveWithKeys = (event) => {
        const direction = ARROWS[event.key];
        const name = event.target.closest?.('[data-device]')?.dataset.device;
        if (!direction || !name) return;
        event.preventDefault();
        const device = devices.find((item) => item.name === name);
        const step = event.shiftKey ? KEY_STEP_LARGE : KEY_STEP;
        moveTo(name, device.x + direction[0] * step, device.y + direction[1] * step);
    };

    const changeZoom = (delta) => setZoom((current) => clamp(current + delta, MIN_ZOOM, MAX_ZOOM));

    const fitZoom = () => {
        const area = scrollRef.current;
        if (!area) return;
        const fit = Math.min(area.clientWidth / box.width, area.clientHeight / box.height);
        setZoom(clamp(fit, MIN_ZOOM, MAX_ZOOM));
    };

    const save = () => {
        onSave(Object.fromEntries(devices.map((device) => [
            device.name, { x: clampCoordinate(device.x), y: clampCoordinate(device.y) },
        ])));
    };

    const reset = () => {
        if (!window.confirm(RESET_QUESTION)) return;
        setMoved({});
        onReset();
    };

    return createPortal(
        <div
            className='diagram-modal'
            onMouseDown={(event) => {
                if (event.target === event.currentTarget) requestClose();
            }}>
            <div
                ref={dialogRef}
                className='diagram-modal__dialog'
                role='dialog'
                aria-modal='true'
                aria-labelledby={titleId}>
                <header className='diagram-modal__header'>
                    <div className='diagram-modal__heading'>
                        <h2 id={titleId}>Diagrama de la topología</h2>
                        <p>{analysis.name ?? 'Sin nombre'} · arrastra los equipos para acomodarlos</p>
                    </div>
                    <ModalCloseButton ref={initialFocusRef} onClick={requestClose} />
                </header>

                <div className='diagram-modal__toolbar'>
                    <label className='diagram-modal__option'>
                        <input
                            type='checkbox'
                            checked={showAddresses}
                            onChange={(event) => onShowAddressesChange(event.target.checked)}
                        />
                        Mostrar IP de las interfaces
                    </label>
                    <div className='diagram-modal__zoom' role='group' aria-label='Zoom'>
                        <button
                            type='button'
                            className='diagram-modal__tool'
                            onClick={() => changeZoom(-ZOOM_STEP)}
                            disabled={zoom <= MIN_ZOOM}
                            aria-label='Alejar'
                            title='Alejar'>
                            <FontAwesomeIcon icon={faMagnifyingGlassMinus} />
                        </button>
                        <button
                            type='button'
                            className='diagram-modal__tool diagram-modal__tool--text'
                            onClick={fitZoom}
                            title='Ajustar el diagrama a la ventana'>
                            {Math.round(zoom * 100)} %
                        </button>
                        <button
                            type='button'
                            className='diagram-modal__tool'
                            onClick={() => changeZoom(ZOOM_STEP)}
                            disabled={zoom >= MAX_ZOOM}
                            aria-label='Acercar'
                            title='Acercar'>
                            <FontAwesomeIcon icon={faMagnifyingGlassPlus} />
                        </button>
                    </div>
                </div>

                <div
                    ref={scrollRef}
                    className='diagram-modal__canvas-area'
                    onPointerMove={drag}
                    onPointerUp={endDrag}
                    onPointerCancel={endDrag}
                    onKeyDown={moveWithKeys}>
                    <TopologyCanvas
                        ref={svgRef}
                        className='diagram-modal__canvas'
                        style={{ width: box.width * zoom, height: box.height * zoom }}
                        devices={devices}
                        links={analysis.links}
                        segments={analysis.segments}
                        box={box}
                        showAddresses={showAddresses}
                        deviceAction='arrástralo o muévelo con las flechas'
                        onDevicePointerDown={startDrag}
                    />
                </div>

                <footer className='diagram-modal__footer'>
                    <p className='diagram-modal__hint'>
                        {isDirty
                            ? 'Hay cambios sin guardar.'
                            : 'Al guardar, los equipos quedan así en el diagrama y en GNS3.'}
                    </p>
                    <Button
                        buttonText='Acomodo automático'
                        rol='reset_filter'
                        onClick={reset}
                        disable={!hasSaved && !isDirty}
                        background_color='elevated'
                    />
                    <Button
                        buttonText='Guardar'
                        rol='save_changes'
                        onClick={save}
                        disable={!isDirty}
                        background_color='elevated'
                    />
                </footer>
            </div>
        </div>,
        document.body,
    );
}

TopologyDiagramModal.propTypes = {
    /** Respuesta de `POST /api/topology-builder/parse`, con equipos */
    analysis: PropTypes.shape({
        name: PropTypes.string,
        devices: PropTypes.arrayOf(PropTypes.object).isRequired,
        links: PropTypes.arrayOf(PropTypes.object).isRequired,
        segments: PropTypes.arrayOf(PropTypes.object).isRequired,
    }).isRequired,
    /** Posiciones guardadas, por nombre de equipo */
    positions: PropTypes.objectOf(PropTypes.shape({
        x: PropTypes.number.isRequired,
        y: PropTypes.number.isRequired,
    })).isRequired,
    /** Si se ven las IP */
    showAddresses: PropTypes.bool.isRequired,
    /** Cambia la casilla de las IP */
    onShowAddressesChange: PropTypes.func.isRequired,
    /** Recibe las posiciones de todos los equipos */
    onSave: PropTypes.func.isRequired,
    /** Vuelve al acomodo automático */
    onReset: PropTypes.func.isRequired,
    /** Cierra la ventana */
    onClose: PropTypes.func.isRequired,
};

export default TopologyDiagramModal;
