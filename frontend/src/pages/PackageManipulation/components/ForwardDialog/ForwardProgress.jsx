import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import {
    faCircleCheck,
    faCircleXmark,
    faTriangleExclamation,
} from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';

import { formatDuration } from '@pages/PackageManipulation/forwardSelection';

/** Texto de cada etapa del reenvío. */
const STATE_LABELS = {
    preparing: 'Conectando un Cloud temporal al puerto…',
    sending: 'Enviando paquetes…',
    finished: 'Reenvío terminado',
    failed: 'El reenvío falló',
    cancelled: 'Reenvío cancelado',
};

/**
 * Componente que renderiza el avance de un reenvío y su resultado.
 *
 * Mientras corre ofrece «Cancelar reenvío» (el backend detiene el envío y
 * borra el Cloud temporal) y «Cerrar», que solo cierra la ventana: el
 * reenvío sigue y se puede volver a ver con el botón del resumen. Al
 * terminar ofrece preparar otro.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.forwarding - Valor devuelto por `useForwardJob()`.
 * @param {function} props.onClose - Cierra la ventana.
 * @returns {React.JSX.Element}
 */
function ForwardProgress({ forwarding, onClose }) {
    const { job, isActive, isCancelling, error } = forwarding;
    const percent = job.total ? Math.round((job.sent / job.total) * 100) : 0;

    return (
        <>
            <div className='forward-dialog__body'>
                <dl className='forward-dialog__facts'>
                    <dt>Captura</dt>
                    <dd title={job.filename}>{job.filename}</dd>
                    <dt>Destino</dt>
                    <dd>{job.target}</dd>
                    <dt>Duración prevista</dt>
                    <dd>{formatDuration(job.estimated_seconds)}</dd>
                </dl>

                <div className='forward-dialog__progress'>
                    <p className={`forward-dialog__state forward-dialog__state--${job.state}`} role='status'>
                        {job.state === 'finished' && <FontAwesomeIcon icon={faCircleCheck} />}
                        {job.state === 'failed' && <FontAwesomeIcon icon={faCircleXmark} />}
                        {STATE_LABELS[job.state]}
                    </p>
                    <progress
                        value={job.sent}
                        max={job.total || 1}
                        aria-label='Paquetes enviados'
                    />
                    <p className='forward-dialog__count'>
                        {job.sent} de {job.total} {job.total === 1 ? 'paquete' : 'paquetes'} ({percent} %)
                    </p>
                </div>

                {job.state === 'finished' && (
                    <p className='forward-dialog__help'>
                        Los paquetes ya están en la topología. Puedes verlos capturando en un
                        enlace del destino (módulo de Captura o Wireshark).
                    </p>
                )}
                {isActive && (
                    <p className='forward-dialog__help'>
                        Puedes cerrar esta ventana: el reenvío sigue y su avance se ve en el botón «Reenviar».
                    </p>
                )}
                {job.error && (
                    <div className='forward-dialog__alert' role='alert'>
                        <FontAwesomeIcon icon={faTriangleExclamation} size='lg' />
                        <p>{job.error}</p>
                    </div>
                )}
                {job.warning && (
                    <p className='forward-dialog__notice' role='status'>{job.warning}</p>
                )}
                {error && (
                    <div className='forward-dialog__alert' role='alert'>
                        <FontAwesomeIcon icon={faTriangleExclamation} size='lg' />
                        <p>{error}</p>
                    </div>
                )}
            </div>

            <footer className='forward-dialog__footer'>
                <Button buttonText='Cerrar' icon={false} onClick={onClose} background_color='elevated' />
                {isActive ? (
                    <Button
                        buttonText={isCancelling ? 'Cancelando…' : 'Cancelar reenvío'}
                        rol='stop_capture'
                        position='before'
                        onClick={forwarding.cancel}
                        disable={isCancelling}
                        background_color='elevated'
                    />
                ) : (
                    <Button
                        buttonText='Preparar otro reenvío'
                        rol='forward_capture'
                        position='before'
                        onClick={forwarding.dismiss}
                        background_color='elevated'
                    />
                )}
            </footer>
        </>
    );
}

ForwardProgress.propTypes = {
    /** Valor devuelto por `useForwardJob()` */
    forwarding: PropTypes.shape({
        job: PropTypes.shape({
            filename: PropTypes.string.isRequired,
            target: PropTypes.string.isRequired,
            state: PropTypes.string.isRequired,
            total: PropTypes.number.isRequired,
            sent: PropTypes.number.isRequired,
            estimated_seconds: PropTypes.number.isRequired,
            error: PropTypes.string,
            warning: PropTypes.string,
        }).isRequired,
        error: PropTypes.string,
        isActive: PropTypes.bool.isRequired,
        isCancelling: PropTypes.bool.isRequired,
        cancel: PropTypes.func.isRequired,
        dismiss: PropTypes.func.isRequired,
    }).isRequired,

    /** Cierra la ventana */
    onClose: PropTypes.func.isRequired,
};

export default ForwardProgress;
