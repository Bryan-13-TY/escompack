import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faCircleCheck, faXmark } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';
import { formatCapturedAt } from '@/utils/captures';

import './SaveResult.css';

/**
 * Componente que renderiza el resultado de guardar: la captura derivada
 * que se creó (nombre, ID, paquetes modificados y fecha) y el botón para
 * abrirla y seguir editándola.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.derived - Respuesta de `POST .../save`.
 * @param {function} props.onOpen - Abre la captura derivada.
 * @param {function} props.onDismiss - Oculta el resultado.
 * @returns {React.JSX.Element}
 */
function SaveResult({ derived, onOpen, onDismiss }) {
    const modified = derived.modified_packets;

    return (
        <div className='save-result' role='status'>
            <FontAwesomeIcon icon={faCircleCheck} size='2x' className='save-result__icon' />
            <div className='save-result__text'>
                <h2 className='save-result__title'>Se creó una captura nueva</h2>
                <p className='save-result__filename' title={derived.filename}>{derived.filename}</p>
                <dl className='save-result__meta'>
                    <div>
                        <dt>ID</dt>
                        <dd className='save-result__id'>{derived.id}</dd>
                    </div>
                    <div>
                        <dt>{modified.length === 1 ? 'Paquete modificado' : 'Paquetes modificados'}</dt>
                        <dd>{modified.map((number) => `#${number}`).join(', ')} de {derived.packet_count}</dd>
                    </div>
                    <div>
                        <dt>Fecha</dt>
                        <dd>{formatCapturedAt(derived.captured_at)}</dd>
                    </div>
                </dl>
                <p className='save-result__note'>
                    La captura original no cambió. Sus cambios se quitaron de esta vista:
                    ahora están en la captura nueva.
                </p>
            </div>
            <div className='save-result__actions'>
                <Button
                    buttonText='Abrir captura nueva'
                    rol='load_capture'
                    position='before'
                    background_color='elevated'
                    onClick={onOpen}
                />
            </div>
            <button
                type='button'
                className='save-result__close'
                onClick={onDismiss}
                aria-label='Cerrar aviso'
            >
                <FontAwesomeIcon icon={faXmark} />
            </button>
        </div>
    );
}

SaveResult.propTypes = {
    /** Respuesta de `POST .../save` */
    derived: PropTypes.shape({
        id: PropTypes.string.isRequired,
        filename: PropTypes.string.isRequired,
        packet_count: PropTypes.number.isRequired,
        captured_at: PropTypes.string.isRequired,
        modified_packets: PropTypes.arrayOf(PropTypes.number).isRequired,
    }).isRequired,

    /** Abre la captura derivada */
    onOpen: PropTypes.func.isRequired,

    /** Oculta el resultado */
    onDismiss: PropTypes.func.isRequired,
};

export default SaveResult;
