import { useState } from 'react';
import PropTypes from 'prop-types';

import Button from '@components/Button';

import './DeployPanel.css';

const STATE_LABELS = {
    creating: 'Creando la topología en GNS3…',
    starting: 'Arrancando los nodos…',
    finished: 'Topología creada.',
    failed: 'No se pudo crear la topología.',
    cancelled: 'Creación cancelada.',
};

/**
 * Por qué todavía no se puede crear la topología, o `null` si se puede.
 *
 * @param {Object|null} analysis - Último análisis.
 * @param {boolean} isCurrent - Si corresponde al texto actual.
 * @returns {string|null}
 */
function blockedReason(analysis, isCurrent) {
    if (!analysis || !isCurrent) return 'Analizando el texto…';
    if (!analysis.ok) return 'Corrige los errores para poder crearla.';
    return null;
}

/**
 * Componente que crea la topología en GNS3 y muestra el avance.
 *
 * Sin despliegue: la opción de arrancar los nodos y «Crear en GNS3», que
 * solo se habilita si el análisis del texto actual no tiene errores. Con
 * uno en curso: el proyecto, el paso, la barra de avance y «Cancelar». Al
 * terminar: «Ir a Captura» con el proyecto nuevo ya elegido.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object|null} props.analysis - Último análisis.
 * @param {boolean} props.isCurrent - Si el análisis es del texto actual.
 * @param {Object} props.deploy - Valor de `useDeployJob()`.
 * @param {function(boolean): void} props.onDeploy - Recibe si se arrancan los nodos.
 * @param {function(string): void} props.onGoToCapture - Recibe el ID del proyecto.
 * @returns {React.JSX.Element}
 */
function DeployPanel({ analysis, isCurrent, deploy, onDeploy, onGoToCapture }) {
    const [startNodes, setStartNodes] = useState(true);
    const { job, error, isStarting, isCancelling, isActive, cancel, dismiss } = deploy;

    if (!job) {
        const reason = blockedReason(analysis, isCurrent);
        return (
            <section className='deploy-panel' data-tour='topology-deploy' aria-label='Crear en GNS3'>
                <label className='deploy-panel__option'>
                    <input
                        type='checkbox'
                        checked={startNodes}
                        onChange={(event) => setStartNodes(event.target.checked)}
                    />
                    Arrancar los nodos al terminar
                </label>
                <Button
                    buttonText={isStarting ? 'Creando…' : 'Crear en GNS3'}
                    rol='deploy_topology'
                    position='before'
                    disable={Boolean(reason) || isStarting}
                    onClick={() => onDeploy(startNodes)}
                    background_color='elevated'
                />
                <p className='deploy-panel__note'>
                    {reason ?? 'Se creará un proyecto nuevo en GNS3; los demás no se tocan.'}
                </p>
                {error && <p className='deploy-panel__message deploy-panel__message--error' role='alert'>{error}</p>}
            </section>
        );
    }

    const percent = job.total ? Math.round((job.done / job.total) * 100) : 0;
    return (
        <section className='deploy-panel deploy-panel--job' data-tour='topology-deploy' aria-label='Creación en GNS3'>
            <div className='deploy-panel__header'>
                <strong>{STATE_LABELS[job.state]}</strong>
                <span className='deploy-panel__project'>Proyecto: {job.project_name}</span>
            </div>
            <progress className='deploy-panel__progress' max={job.total} value={job.done} />
            <p className='deploy-panel__step' aria-live='polite'>
                {job.step} ({job.done} de {job.total}, {percent} %)
            </p>
            {job.state === 'finished' && startNodes && (
                <p className='deploy-panel__message'>
                    Cada router tarda alrededor de un minuto en cargar IOS: espera antes de capturar.
                </p>
            )}
            {job.error && <p className='deploy-panel__message deploy-panel__message--error' role='alert'>{job.error}</p>}
            {job.warning && <p className='deploy-panel__message deploy-panel__message--warning'>{job.warning}</p>}
            {error && <p className='deploy-panel__message deploy-panel__message--error' role='alert'>{error}</p>}
            <div className='deploy-panel__actions'>
                {isActive && (
                    <Button
                        buttonText={isCancelling ? 'Cancelando…' : 'Cancelar'}
                        rol='stop_capture'
                        position='before'
                        disable={isCancelling}
                        onClick={cancel}
                        background_color='elevated'
                    />
                )}
                {job.state === 'finished' && job.project_id && (
                    <Button
                        buttonText='Ir a Captura'
                        rol='link'
                        animation='right'
                        onClick={() => onGoToCapture(job.project_id)}
                        background_color='elevated'
                    />
                )}
                {!isActive && (
                    <Button
                        buttonText='Preparar otra'
                        rol='reset_filter'
                        position='before'
                        onClick={dismiss}
                        background_color='elevated'
                    />
                )}
            </div>
        </section>
    );
}

DeployPanel.propTypes = {
    /** Último análisis (`AnalysisOut`) */
    analysis: PropTypes.shape({ ok: PropTypes.bool.isRequired }),
    /** Si el análisis corresponde al texto actual */
    isCurrent: PropTypes.bool.isRequired,
    /** Valor de `useDeployJob()` */
    deploy: PropTypes.shape({
        job: PropTypes.object,
        error: PropTypes.string,
        isStarting: PropTypes.bool.isRequired,
        isCancelling: PropTypes.bool.isRequired,
        isActive: PropTypes.bool.isRequired,
        cancel: PropTypes.func.isRequired,
        dismiss: PropTypes.func.isRequired,
    }).isRequired,
    /** Recibe si se arrancan los nodos */
    onDeploy: PropTypes.func.isRequired,
    /** Recibe el ID del proyecto creado */
    onGoToCapture: PropTypes.func.isRequired,
};

export default DeployPanel;
