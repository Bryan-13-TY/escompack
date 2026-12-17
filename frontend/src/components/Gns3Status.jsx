import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faRotateRight } from '@fortawesome/free-solid-svg-icons';

import { useGns3Status } from '@/hooks/useGns3Status';

import './Gns3Status.css';

const STATUS_TEXT = {
    checking: 'Comprobando la conexión con GNS3…',
    connected: 'GNS3 conectado',
    disconnected: 'GNS3 sin conexión',
};

/**
 * Componente que indica si el backend se comunica con GNS3. Si no hay
 * conexión, ofrece reintentar.
 * 
 * @returns {React.JSX.Element}
 */
function Gns3Status() {
    const { status, version, rechecking, recheck } = useGns3Status();

    return (
        <div className={`gns3-status gns3-status--${status}`}>
            <span className='gns3-status__dot' aria-hidden='true' />
            <span role='status' className='gns3-status__text'>
                {STATUS_TEXT[status]}
                {status === 'connected' && version && (
                    <span className='gns3-status__version'> · versión {version}</span>
                )}
            </span>
            {status === 'disconnected' && (
                <button
                    type='button'
                    className='gns3-status__retry'
                    onClick={recheck}
                    disabled={rechecking}
                    title='Abre GNS3 y revisa GNS3_URL, GNS3_USER y GNS3_PASSWORD en backend/.env'
                >
                    <FontAwesomeIcon icon={faRotateRight} spin={rechecking} />
                    {rechecking ? 'Comprobando…' : 'Reintentar'}
                </button>
            )}
        </div>
    );
}

export default Gns3Status;
