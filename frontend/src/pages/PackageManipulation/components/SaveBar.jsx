import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faCircleXmark, faPen } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';

import './SaveBar.css';

/**
 * Componente que renderiza la barra para guardar los cambios de la
 * captura: cuántos paquetes cambiaron, cuáles tienen errores (con enlace
 * a cada uno) y los botones «Descartar todo» y «Guardar cambios».
 *
 * Guardar se deshabilita mientras haya paquetes con errores conocidos;
 * aun así el backend vuelve a validar todo al guardar.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {number[]} props.editedNumbers - Paquetes con cambios, en orden.
 * @param {number[]} props.invalidNumbers - Paquetes con cambios que tienen errores, en orden.
 * @param {boolean} props.isSaving - Hay un guardado en curso.
 * @param {string|null} props.error - Error del último guardado.
 * @param {function} props.onSave - Guarda los cambios.
 * @param {function} props.onDiscard - Descarta los cambios de todos los paquetes.
 * @param {function} props.onGoToPacket - Recibe el número de un paquete para mostrarlo.
 * @returns {React.JSX.Element}
 */
function SaveBar({ editedNumbers, invalidNumbers, isSaving, error, onSave, onDiscard, onGoToPacket }) {
    const count = editedNumbers.length;
    const hasErrors = invalidNumbers.length > 0;

    return (
        <div className={`save-bar ${hasErrors || error ? 'save-bar--error' : ''}`}>
            <div className='save-bar__info'>
                <p className='save-bar__count'>
                    <FontAwesomeIcon icon={faPen} />
                    {count} {count === 1 ? 'paquete modificado' : 'paquetes modificados'}
                    {!hasErrors && ': se guardarán en una captura nueva; la original no cambia.'}
                </p>
                {hasErrors && (
                    <p className='save-bar__errors'>
                        <FontAwesomeIcon icon={faCircleXmark} />
                        Corrige los errores para guardar:
                        {invalidNumbers.map((number) => (
                            <button
                                key={number}
                                type='button'
                                className='save-bar__packet'
                                onClick={() => onGoToPacket(number)}
                            >
                                #{number}
                            </button>
                        ))}
                    </p>
                )}
                {error && <p className='save-bar__message' role='alert'>{error}</p>}
            </div>
            <div className='save-bar__actions'>
                <Button
                    buttonText='Descartar todo'
                    rol='discard_changes'
                    position='before'
                    background_color='elevated'
                    onClick={onDiscard}
                    disable={isSaving}
                />
                <Button
                    buttonText={isSaving ? 'Guardando…' : 'Guardar cambios'}
                    rol='save_changes'
                    position='before'
                    background_color='elevated'
                    onClick={onSave}
                    disable={isSaving || hasErrors}
                />
            </div>
        </div>
    );
}

SaveBar.propTypes = {
    /** Paquetes con cambios */
    editedNumbers: PropTypes.arrayOf(PropTypes.number).isRequired,

    /** Paquetes con cambios que tienen errores */
    invalidNumbers: PropTypes.arrayOf(PropTypes.number).isRequired,

    /** Hay un guardado en curso */
    isSaving: PropTypes.bool.isRequired,

    /** Error del último guardado */
    error: PropTypes.string,

    /** Guarda los cambios */
    onSave: PropTypes.func.isRequired,

    /** Descarta los cambios de todos los paquetes */
    onDiscard: PropTypes.func.isRequired,

    /** Muestra un paquete */
    onGoToPacket: PropTypes.func.isRequired,
};

export default SaveBar;
