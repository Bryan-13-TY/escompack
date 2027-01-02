import { useId, useState } from 'react';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faPlus, faRotateLeft } from '@fortawesome/free-solid-svg-icons';

import './OptionControls.css';

/**
 * Componente que agrega opciones al final de la lista de IPv4 o TCP y
 * devuelve a la lista las que se quitaron.
 *
 * Va debajo de la última opción del encabezado. El catálogo viene del
 * backend (`addable` del encabezado), con valores por omisión que después
 * se editan en la tarjeta de la opción nueva. Solo trae las opciones que
 * el paquete todavía no tiene (NOP incluida), así que agregar nunca
 * duplica una opción, y cambia con cada vista previa al agregar o quitar.
 *
 * El select empieza en «Seleccionar…», que no se puede volver a elegir
 * (como «Cargar una plantilla…» en Topologías). Si lo elegido deja de
 * ofrecerse (se acaba de agregar), vuelve a «Seleccionar…». Sin opciones
 * por agregar, el select y «Agregar al final» se deshabilitan; se
 * habilitan otra vez cuando una opción vuelve al catálogo.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.owner - Encabezado dueño de la lista: `key`, `label` y `addable` (`[{kind, label}]`).
 * @param {Array} props.removed - Opciones de la captura que se quitaron: `[{key, label}]`.
 * @param {function} props.onAdd - Recibe `(owner.key, kind)`.
 * @param {function} props.onRestore - Recibe la clave de la opción quitada.
 * @returns {React.JSX.Element}
 */
function OptionControls({ owner, removed, onAdd, onRestore }) {
    const selectId = useId();
    const [chosen, setChosen] = useState(null);
    // si lo elegido dejó de ofrecerse (p. ej. se acaba de agregar), nada
    const kind = owner.addable.some((choice) => choice.kind === chosen) ? chosen : null;
    const isEmpty = owner.addable.length === 0;

    return (
        <div className='option-controls'>
            <div className='option-controls__add'>
                <label htmlFor={selectId}>Agregar opción de {owner.label}</label>
                <select
                    id={selectId}
                    className='option-controls__select'
                    value={kind ?? ''}
                    disabled={isEmpty}
                    onChange={(event) => setChosen(Number(event.target.value))}
                >
                    <option value='' disabled>
                        {isEmpty ? 'No quedan opciones por agregar' : 'Seleccionar…'}
                    </option>
                    {owner.addable.map((choice) => (
                        <option key={choice.kind} value={choice.kind}>
                            {choice.label} ({choice.kind})
                        </option>
                    ))}
                </select>
                <button
                    type='button'
                    className='option-controls__button'
                    disabled={kind === null}
                    onClick={() => onAdd(owner.key, kind)}
                >
                    <FontAwesomeIcon icon={faPlus} />
                    Agregar al final
                </button>
            </div>
            {removed.length > 0 && (
                <ul className='option-controls__removed' aria-label={`Opciones de ${owner.label} quitadas`}>
                    {removed.map((option) => (
                        <li key={option.key}>
                            <span className='option-controls__removed-label'>Quitada: {option.label}</span>
                            <button
                                type='button'
                                className='option-controls__button'
                                onClick={() => onRestore(option.key)}
                            >
                                <FontAwesomeIcon icon={faRotateLeft} />
                                Restaurar
                            </button>
                        </li>
                    ))}
                </ul>
            )}
        </div>
    );
}

OptionControls.propTypes = {
    /** Encabezado dueño de la lista de opciones */
    owner: PropTypes.shape({
        key: PropTypes.string.isRequired,
        label: PropTypes.string.isRequired,
        addable: PropTypes.arrayOf(PropTypes.shape({
            kind: PropTypes.number.isRequired,
            label: PropTypes.string.isRequired,
        })).isRequired,
    }).isRequired,

    /** Opciones de la captura que se quitaron */
    removed: PropTypes.arrayOf(PropTypes.shape({
        key: PropTypes.string.isRequired,
        label: PropTypes.string.isRequired,
    })).isRequired,

    /** Agrega una opción */
    onAdd: PropTypes.func.isRequired,

    /** Devuelve una opción quitada */
    onRestore: PropTypes.func.isRequired,
};

export default OptionControls;
