import { useSyncExternalStore } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faVolumeHigh, faVolumeXmark } from '@fortawesome/free-solid-svg-icons';

import { areSoundsMuted, playAppSound, setSoundsMuted, subscribeToMuted } from '@/utils/sounds';

import './SoundToggle.css';

/**
 * Componente que renderiza el botón del header que silencia o activa los
 * sonidos de la aplicación. Al activarlos suena uno, para comprobar el
 * volumen.
 *
 * @returns {React.JSX.Element}
 */
function SoundToggle() {
    const isMuted = useSyncExternalStore(subscribeToMuted, areSoundsMuted);
    const label = isMuted ? 'Activar sonidos' : 'Silenciar sonidos';

    const toggle = () => {
        setSoundsMuted(!isMuted);
        if (isMuted) playAppSound('captureSaved');
    };

    return (
        <button
            type='button'
            className='sound-toggle'
            aria-label={label}
            title={label}
            onClick={toggle}
        >
            <FontAwesomeIcon icon={isMuted ? faVolumeXmark : faVolumeHigh} fixedWidth />
        </button>
    );
}

export default SoundToggle;
