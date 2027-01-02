import { useState } from 'react';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faTriangleExclamation } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';
import CommandBlock from '@components/CommandBlock';

import { useForwardTargets, portKeyOf } from '@pages/PackageManipulation/hooks/useForwardTargets';
import { useInjectorStatus } from '@pages/PackageManipulation/hooks/useInjectorStatus';
import { MAX_INTERVAL_MS, parseSelection } from '@pages/PackageManipulation/forwardSelection';

/**
 * Componente que renderiza el formulario del reenvío: el estado del
 * inyector, el destino (proyecto, nodo y puerto libre), los paquetes y el
 * ritmo. «Reenviar» solo se habilita cuando todo es válido; el backend
 * vuelve a validar al recibirlo.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.captureId - Captura que se reenvía.
 * @param {number} props.total - Paquetes de la captura.
 * @param {boolean} props.isDirty - Si hay cambios sin guardar (no se envían).
 * @param {Object} props.forwarding - Valor devuelto por `useForwardJob()`.
 * @param {function} props.onClose - Cierra la ventana.
 * @returns {React.JSX.Element}
 */
function ForwardForm({ captureId, total, isDirty, forwarding, onClose }) {
    const injector = useInjectorStatus();
    const targets = useForwardTargets();
    const [usesSelection, setUsesSelection] = useState(false);
    const [selectionText, setSelectionText] = useState('');
    const [timing, setTiming] = useState('original');
    const [intervalText, setIntervalText] = useState('100');

    const selection = usesSelection
        ? parseSelection(selectionText, total)
        : { count: total, error: null };
    const intervalMs = Number(intervalText);
    const intervalError = timing === 'interval'
        && (intervalText.trim() === '' || !Number.isInteger(intervalMs)
            || intervalMs < 0 || intervalMs > MAX_INTERVAL_MS)
        ? `Escribe un número entero de milisegundos, de 0 a ${MAX_INTERVAL_MS}.`
        : null;

    const canSend = injector.running && targets.port !== null
        && !selection.error && !intervalError && !forwarding.isStarting;

    const send = async () => {
        const { status } = await forwarding.start({
            capture_id: captureId,
            project_id: targets.projectId,
            node_id: targets.nodeId,
            adapter_number: targets.port.adapter_number,
            port_number: targets.port.port_number,
            selection: usesSelection ? selectionText : null,
            timing,
            interval_ms: timing === 'interval' ? intervalMs : 100,
        });
        // el destino pudo cambiar en GNS3 (puerto ocupado, nodo detenido)
        if (status === 409 || status === 404) targets.reloadTargets();
        if (status === 503) injector.recheck();
    };

    const sendLabel = forwarding.isStarting
        ? 'Preparando…'
        : `Reenviar ${selection.error ? '' : `${selection.count} `}${selection.count === 1 ? 'paquete' : 'paquetes'}`;

    return (
        <>
            <div className='forward-dialog__body'>
                {isDirty && (
                    <p className='forward-dialog__notice' role='status'>
                        Se reenvía la captura guardada: tus cambios sin guardar no van incluidos.
                        Para incluirlos, guárdalos y reenvía la captura nueva.
                    </p>
                )}

                <InjectorStatus injector={injector} />

                {/* un solo fondo para todo el formulario, como el de Captura */}
                <div className='forward-dialog__form'>
                    <fieldset className='forward-dialog__group'>
                        <legend>Destino en GNS3</legend>
                        <TargetFields targets={targets} />
                    </fieldset>

                    <fieldset className='forward-dialog__group'>
                        <legend>Paquetes</legend>
                        <label className='forward-dialog__choice'>
                            <input
                                type='radio'
                                name='forward-packets'
                                checked={!usesSelection}
                                onChange={() => setUsesSelection(false)}
                            />
                            Toda la captura ({total} {total === 1 ? 'paquete' : 'paquetes'})
                        </label>
                        <label className='forward-dialog__choice'>
                            <input
                                type='radio'
                                name='forward-packets'
                                checked={usesSelection}
                                onChange={() => setUsesSelection(true)}
                            />
                            Solo algunos
                        </label>
                        {usesSelection && (
                            <div className='forward-dialog__field'>
                                <label htmlFor='forward-selection'>Números de paquete</label>
                                <input
                                    id='forward-selection'
                                    type='text'
                                    value={selectionText}
                                    placeholder='Por ejemplo: 1-3, 7'
                                    autoComplete='off'
                                    aria-invalid={Boolean(selection.error)}
                                    aria-describedby='forward-selection-help'
                                    onChange={(event) => setSelectionText(event.target.value)}
                                />
                                <p id='forward-selection-help' className={selection.error ? 'forward-dialog__error-text' : 'forward-dialog__help'}>
                                    {selection.error ?? `Se reenviarán ${selection.count} ${selection.count === 1 ? 'paquete' : 'paquetes'}, en el orden de la captura.`}
                                </p>
                            </div>
                        )}
                    </fieldset>

                    <fieldset className='forward-dialog__group'>
                        <legend>Ritmo</legend>
                        <label className='forward-dialog__choice'>
                            <input
                                type='radio'
                                name='forward-timing'
                                checked={timing === 'original'}
                                onChange={() => setTiming('original')}
                            />
                            Como en la captura (mismas pausas entre paquetes)
                        </label>
                        <label className='forward-dialog__choice'>
                            <input
                                type='radio'
                                name='forward-timing'
                                checked={timing === 'interval'}
                                onChange={() => setTiming('interval')}
                            />
                            Intervalo fijo
                        </label>
                        {timing === 'interval' && (
                            <div className='forward-dialog__field'>
                                <label htmlFor='forward-interval'>Pausa entre paquetes (ms)</label>
                                <input
                                    id='forward-interval'
                                    type='number'
                                    min={0}
                                    max={MAX_INTERVAL_MS}
                                    step={1}
                                    value={intervalText}
                                    aria-invalid={Boolean(intervalError)}
                                    onChange={(event) => setIntervalText(event.target.value)}
                                />
                                {intervalError && <p className='forward-dialog__error-text'>{intervalError}</p>}
                            </div>
                        )}
                    </fieldset>

                    {forwarding.error && (
                        <div className='forward-dialog__alert' role='alert'>
                            <FontAwesomeIcon icon={faTriangleExclamation} size='lg' />
                            <p>{forwarding.error}</p>
                        </div>
                    )}
                </div>
            </div>

            <footer className='forward-dialog__footer'>
                <Button buttonText='Cancelar' rol='back' position='before' icon={false} onClick={onClose} background_color='elevated' />
                <Button
                    buttonText={sendLabel}
                    rol='forward_capture'
                    position='before'
                    onClick={send}
                    disable={!canSend}
                    background_color='elevated'
                />
            </footer>
        </>
    );
}

/**
 * Aviso del inyector: comprobando, en ejecución o cómo arrancarlo.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.injector - Valor devuelto por `useInjectorStatus()`.
 * @returns {React.JSX.Element}
 */
function InjectorStatus({ injector }) {
    if (injector.isChecking) {
        return <p className='forward-dialog__help' role='status'>Comprobando el inyector…</p>;
    }
    if (injector.running) {
        return <p className='forward-dialog__ok' role='status'>Inyector en ejecución.</p>;
    }
    return (
        <div className='forward-dialog__injector' role='alert'>
            <p>
                <FontAwesomeIcon icon={faTriangleExclamation} /> {injector.error}
            </p>
            <p className='forward-dialog__help'>
                El inyector manda los paquetes a GNS3 desde WSL. Si instalaste el
                paquete, abre <strong>Inyector.bat</strong> en la carpeta de ESCOMPack y
                deja su ventana abierta. Desde el repositorio, ejecútalo en una
                terminal de WSL, en la carpeta del proyecto:
            </p>
            <CommandBlock code='make inyector' label='WSL' />
            <div>
                <Button buttonText='Comprobar de nuevo' icon={false} onClick={injector.recheck} background_color='elevated' />
            </div>
        </div>
    );
}

/**
 * Selectores de proyecto, nodo y puerto.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.targets - Valor devuelto por `useForwardTargets()`.
 * @returns {React.JSX.Element}
 */
function TargetFields({ targets }) {
    const projectsDisabled = targets.loadingProjects || targets.opening;
    const nodesDisabled = !targets.isOpen || targets.loadingTargets;
    const isClosed = targets.project?.status === 'closed';
    const noNodes = targets.isOpen && !targets.loadingTargets && targets.nodes.length === 0;

    return (
        <>
            <div className='forward-dialog__field'>
                <label htmlFor='forward-project'>Proyecto</label>
                <div className='forward-dialog__row'>
                    <select
                        id='forward-project'
                        value={targets.projectId}
                        disabled={projectsDisabled}
                        onChange={(event) => targets.selectProject(event.target.value)}
                    >
                        <option value=''>
                            {targets.loadingProjects ? 'Cargando proyectos…' : 'Selecciona un proyecto'}
                        </option>
                        {targets.projects.map((project) => (
                            <option key={project.project_id} value={project.project_id}>
                                {project.name}{project.status === 'closed' ? ' (cerrado)' : ''}
                            </option>
                        ))}
                    </select>
                    <RefreshButton label='Actualizar proyectos' onClick={targets.reloadProjects} disabled={projectsDisabled} />
                </div>
            </div>

            {isClosed && (
                <div className='forward-dialog__notice forward-dialog__notice--row' role='status'>
                    <p>Este proyecto está cerrado.</p>
                    <Button
                        buttonText={targets.opening ? 'Abriendo…' : 'Abrir proyecto'}
                        icon={false}
                        onClick={targets.openProject}
                        disable={targets.opening}
                        background_color='elevated'
                    />
                </div>
            )}

            <div className='forward-dialog__field'>
                <label htmlFor='forward-node'>Nodo</label>
                <div className='forward-dialog__row'>
                    <select
                        id='forward-node'
                        value={targets.nodeId}
                        disabled={nodesDisabled}
                        onChange={(event) => targets.selectNode(event.target.value)}
                    >
                        <option value=''>
                            {targets.loadingTargets ? 'Cargando nodos…' : 'Selecciona un nodo'}
                        </option>
                        {targets.nodes.map((node) => {
                            const hasFreePort = node.ports.some((port) => port.free);
                            const reason = !node.started
                                ? ' — detenido'
                                : !hasFreePort ? ' — sin puertos libres' : '';
                            return (
                                <option key={node.node_id} value={node.node_id} disabled={Boolean(reason)}>
                                    {node.name}{reason}
                                </option>
                            );
                        })}
                    </select>
                    <RefreshButton
                        label='Actualizar nodos (útil tras iniciar nodos en GNS3)'
                        onClick={targets.reloadTargets}
                        disabled={nodesDisabled}
                    />
                </div>
            </div>
            {noNodes && (
                <p className='forward-dialog__help'>Este proyecto no tiene nodos con puertos Ethernet.</p>
            )}

            <div className='forward-dialog__field'>
                <label htmlFor='forward-port'>Puerto libre</label>
                <select
                    id='forward-port'
                    value={targets.portKey}
                    disabled={!targets.node}
                    onChange={(event) => targets.selectPort(event.target.value)}
                >
                    <option value=''>Selecciona un puerto</option>
                    {targets.node?.ports.map((port) => (
                        <option key={portKeyOf(port)} value={portKeyOf(port)} disabled={!port.free}>
                            {port.name}{port.free ? '' : ' — ocupado'}
                        </option>
                    ))}
                </select>
                <p className='forward-dialog__help'>
                    Se conecta un nodo Cloud temporal a este puerto y se borra al terminar.
                </p>
            </div>

            {targets.error && (
                <div className='forward-dialog__alert' role='alert'>
                    <FontAwesomeIcon icon={faTriangleExclamation} size='lg' />
                    <p>{targets.error}</p>
                </div>
            )}
        </>
    );
}

/**
 * Botón ↻ para volver a consultar una lista.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.label - Texto para lectores de pantalla y tooltip.
 * @param {function} props.onClick - Vuelve a consultar.
 * @param {boolean} props.disabled - Si está deshabilitado.
 * @returns {React.JSX.Element}
 */
function RefreshButton({ label, onClick, disabled }) {
    return (
        <button
            type='button'
            className='forward-dialog__refresh'
            onClick={onClick}
            disabled={disabled}
            aria-label={label}
            title={label}
        >
            ↻
        </button>
    );
}

ForwardForm.propTypes = {
    /** Captura que se reenvía */
    captureId: PropTypes.string.isRequired,

    /** Paquetes de la captura */
    total: PropTypes.number.isRequired,

    /** Si hay cambios sin guardar */
    isDirty: PropTypes.bool.isRequired,

    /** Valor devuelto por `useForwardJob()` */
    forwarding: PropTypes.shape({
        error: PropTypes.string,
        isStarting: PropTypes.bool.isRequired,
        start: PropTypes.func.isRequired,
    }).isRequired,

    /** Cierra la ventana */
    onClose: PropTypes.func.isRequired,
};

InjectorStatus.propTypes = {
    /** Valor devuelto por `useInjectorStatus()` */
    injector: PropTypes.shape({
        isChecking: PropTypes.bool.isRequired,
        running: PropTypes.bool.isRequired,
        error: PropTypes.string,
        recheck: PropTypes.func.isRequired,
    }).isRequired,
};

TargetFields.propTypes = {
    /** Valor devuelto por `useForwardTargets()` */
    targets: PropTypes.object.isRequired,
};

RefreshButton.propTypes = {
    /** Texto para lectores de pantalla y tooltip */
    label: PropTypes.string.isRequired,

    /** Vuelve a consultar */
    onClick: PropTypes.func.isRequired,

    /** Si está deshabilitado */
    disabled: PropTypes.bool.isRequired,
};

export default ForwardForm;
