import { useState } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faGear, faRotateRight } from '@fortawesome/free-solid-svg-icons';

import Gns3ConnectionDialog from '@components/Gns3ConnectionDialog';
import { useGns3Status } from '@/hooks/useGns3Status';

import './Gns3Status.css';

const STATUS_TEXT = {
    checking: 'Comprobando la conexión con GNS3…',
    connected: 'GNS3 conectado',
    disconnected: 'GNS3 sin conexión',
    rejected: 'GNS3 rechazó el usuario o la contraseña',
};

/**
 * Componente que indica si el backend se comunica con GNS3. Si no hay
 * conexión, ofrece reintentar; «Configurar» abre la ventana «Conexión con
 * GNS3» (URL, usuario y contraseña), y al guardar se vuelve a comprobar.
 * 
 * @returns {React.JSX.Element}
 */
function Gns3Status() {
    const { status, version, rejected, rechecking, recheck } = useGns3Status();
    const [configuring, setConfiguring] = useState(false);

    return (
        <div className={`gns3-status gns3-status--${status}`}>
            <span className='gns3-status__dot' aria-hidden='true' />
            <span role='status' className='gns3-status__text'>
                {STATUS_TEXT[rejected ? 'rejected' : status]}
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
                    title='Abre GNS3 o revisa los datos en «Configurar»'
                >
                    <FontAwesomeIcon icon={faRotateRight} spin={rechecking} />
                    {rechecking ? 'Comprobando…' : 'Reintentar'}
                </button>
            )}
            <button
                type='button'
                className='gns3-status__retry'
                onClick={() => setConfiguring(true)}
                title='URL, usuario y contraseña del servidor de GNS3'
            >
                <FontAwesomeIcon icon={faGear} />
                Configurar
            </button>
            {configuring && (
                <Gns3ConnectionDialog onClose={() => setConfiguring(false)} onSaved={recheck} />
            )}
        </div>
    );
}

export default Gns3Status;
