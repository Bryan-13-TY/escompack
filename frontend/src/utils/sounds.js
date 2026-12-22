import chime from '@components/sounds/chime';
import plug from '@components/sounds/plug';
import { playSound, setSoundMuted, setSoundVolume } from '@components/sounds/react-bits-sound';
import seal from '@components/sounds/seal';
import shrug from '@components/sounds/shrug';

/**
 * Sonidos de la aplicación: qué suena en cada momento y el silencio, que
 * se recuerda en el `localStorage` del navegador.
 *
 * Un sonido solo acompaña a un mensaje que ya se ve en pantalla; nunca es
 * el único aviso.
 */

// momento de la aplicación → sonido de React Bits
const SOUNDS = {
    captureStarted: plug,
    captureFinished: chime,
    captureSaved: seal,
    error: shrug,
};

const VOLUME = 0.6; // de 0 a 1
const MUTED_KEY = 'escompack.soundsMuted';

const listeners = new Set();
let muted = readMuted();

setSoundVolume(VOLUME);
setSoundMuted(muted);

function readMuted() {
    try {
        return localStorage.getItem(MUTED_KEY) === 'true';
    } catch {
        return false; // sin almacenamiento, los sonidos empiezan activos
    }
}

/**
 * Reproduce el sonido de un momento de la aplicación. Si está en silencio
 * o el navegador no puede reproducirlo, no hace nada.
 *
 * @param {'captureStarted'|'captureFinished'|'captureSaved'|'error'} name - Momento.
 */
export function playAppSound(name) {
    // un fallo del audio no debe afectar a la captura ni al guardado
    playSound(SOUNDS[name]).catch(() => {});
}

/**
 * Indica si los sonidos están en silencio.
 *
 * @returns {boolean}
 */
export function areSoundsMuted() {
    return muted;
}

/**
 * Silencia o activa los sonidos y recuerda la elección.
 *
 * @param {boolean} value - `true` para silenciar.
 */
export function setSoundsMuted(value) {
    muted = value;
    setSoundMuted(value);
    try {
        localStorage.setItem(MUTED_KEY, String(value));
    } catch {
        // si no se puede guardar, la elección dura hasta recargar
    }
    listeners.forEach((listener) => listener());
}

/**
 * Avisa cuando cambia el silencio (para `useSyncExternalStore`).
 *
 * @param {function} listener - Se llama en cada cambio.
 * @returns {function} Cancela la suscripción.
 */
export function subscribeToMuted(listener) {
    listeners.add(listener);
    return () => listeners.delete(listener);
}
