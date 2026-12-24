import { useId } from 'react';
import { createPortal } from 'react-dom';
import PropTypes from 'prop-types';

import ModalCloseButton from '@components/ModalCloseButton';
import { useModalBehavior } from '@/hooks/useModalBehavior';

import ForwardForm from './ForwardForm';
import ForwardProgress from './ForwardProgress';

import './ForwardDialog.css';

/**
 * Componente que renderiza la ventana «Reenviar a GNS3» de Manipulación.
 *
 * Sin reenvío en curso muestra el formulario (destino, paquetes y ritmo);
 * con uno en curso o recién terminado, su avance. El reenvío vive en
 * `useForwardJob` (en el área de trabajo), así que cerrar la ventana no lo
 * detiene.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.captureId - Captura abierta.
 * @param {number} props.total - Paquetes de la captura.
 * @param {boolean} props.isDirty - Si hay cambios sin guardar.
 * @param {Object} props.forwarding - Valor devuelto por `useForwardJob()`.
 * @param {function} props.onClose - Cierra la ventana.
 * @returns {React.JSX.Element}
 */
function ForwardDialog({ captureId, total, isDirty, forwarding, onClose }) {
    const titleId = useId();
    const { dialogRef, initialFocusRef } = useModalBehavior(onClose);

    return createPortal(
        <div
            className='forward-dialog'
            onMouseDown={(event) => {
                if (event.target === event.currentTarget) onClose();
            }}
        >
            <div
                ref={dialogRef}
                className='forward-dialog__dialog'
                role='dialog'
                aria-modal='true'
                aria-labelledby={titleId}
            >
                <header className='forward-dialog__header'>
                    <div className='forward-dialog__heading'>
                        <h2 id={titleId}>Reenviar a GNS3</h2>
                        <p>Manda los paquetes de la captura a un puerto libre de tu topología.</p>
                    </div>
                    <ModalCloseButton ref={initialFocusRef} onClick={onClose} />
                </header>

                {forwarding.job ? (
                    <ForwardProgress forwarding={forwarding} onClose={onClose} />
                ) : (
                    <ForwardForm
                        captureId={captureId}
                        total={total}
                        isDirty={isDirty}
                        forwarding={forwarding}
                        onClose={onClose}
                    />
                )}
            </div>
        </div>,
        document.body,
    );
}

ForwardDialog.propTypes = {
    /** Captura abierta */
    captureId: PropTypes.string.isRequired,

    /** Paquetes de la captura */
    total: PropTypes.number.isRequired,

    /** Si hay cambios sin guardar */
    isDirty: PropTypes.bool.isRequired,

    /** Valor devuelto por `useForwardJob()` */
    forwarding: PropTypes.object.isRequired,

    /** Cierra la ventana */
    onClose: PropTypes.func.isRequired,
};

export default ForwardDialog;
