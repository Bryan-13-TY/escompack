import { useId } from 'react';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faLock, faLockOpen } from '@fortawesome/free-solid-svg-icons';

import FieldValue from '@pages/PackageManipulation/components/PacketEditor/components/FieldValue';
import FieldInput from '@pages/PackageManipulation/components/PacketEditor/components/FieldInput';
import { groupBytes, uintError } from '@pages/PackageManipulation/fieldValues';

/** Etiqueta que se muestra según el modo del campo; `editable` no lleva. */
const MODE_BADGES = {
    auto: { label: 'auto', title: 'Se recalcula solo al modificar el paquete' },
    readonly: { label: 'solo lectura', title: 'No se puede modificar' },
};

/**
 * Valor que se muestra en el control cuando el campo no tiene cambios.
 *
 * @param {Object} field - Campo del backend.
 * @returns {string|string[]}
 */
function initialText(field) {
    if (field.kind === 'flags') return field.value;
    if (field.kind === 'hex') return groupBytes(field.value);
    return String(field.value);
}

/**
 * Componente que renderiza un campo de un encabezado:
 *
 * - `readonly`: solo su valor.
 * - `auto`: su valor (recalculado en la vista previa) y el botón «Fijar»,
 *   que lo vuelve editable y manda el cambio con `manual: true`;
 *   «Recalcular» deshace eso.
 * - `editable`: un control según su tipo.
 *
 * El error de un entero que no cabe en sus bits se muestra al instante;
 * los demás errores llegan con la vista previa.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.field - Campo tal como se ve (vista previa u original).
 * @param {any} props.original - Valor del campo en la captura.
 * @param {Object} [props.change] - Cambio del usuario sobre el campo.
 * @param {string|null} props.severity - Gravedad más alta de sus problemas.
 * @param {string|null} props.serverError - Mensaje de error de la vista previa.
 * @param {function} props.onChange - Recibe `{value, manual}`.
 * @param {function} props.onRemove - Quita el cambio del campo.
 * @returns {React.JSX.Element}
 */
function FieldRow({ field, original, change, severity, serverError, onChange, onRemove }) {
    const id = useId();
    const labelId = `${id}-label`;
    const messageId = `${id}-message`;

    const isManual = change?.manual ?? false;
    const isEditable = field.mode === 'editable' || isManual;
    const badge = MODE_BADGES[field.mode];

    const text = change ? change.value : initialText(field);
    const clientError = isEditable && field.kind === 'uint' && field.bits
        ? uintError(text, field.bits)
        : null;
    const error = clientError ?? serverError;
    const help = field.kind === 'uint' && field.bits ? `0 – ${2 ** field.bits - 1}` : null;

    const rowSeverity = clientError ? 'error' : severity;

    return (
        <div className={`header-card__field ${rowSeverity ? `header-card__field--${rowSeverity}` : ''}`}>
            <dt className='header-card__label'>
                {isEditable && field.kind !== 'flags'
                    ? <label id={labelId} htmlFor={id}>{field.label}</label>
                    : <span id={labelId}>{field.label}</span>}
                {badge && !isManual && (
                    <span className='header-card__badge' title={badge.title}>{badge.label}</span>
                )}
                {isManual && (
                    <span className='header-card__badge header-card__badge--warning' title='No se recalculará'>
                        fijado
                    </span>
                )}
                {change && !isManual && (
                    <span className='header-card__badge header-card__badge--changed'>modificado</span>
                )}
                {!field.consistent && !isManual && (
                    <span
                        className='header-card__badge header-card__badge--warning'
                        title='El valor no es el que se calcularía'
                    >
                        incoherente
                    </span>
                )}
            </dt>
            <dd className='header-card__value'>
                {isEditable ? (
                    <FieldInput
                        id={id}
                        labelId={labelId}
                        kind={field.kind}
                        value={text}
                        choices={field.choices}
                        invalid={Boolean(error)}
                        describedBy={error || help ? messageId : undefined}
                        onValue={(value) => onChange({ value, manual: isManual, original })}
                    />
                ) : (
                    <FieldValue field={field} />
                )}
                {error && (
                    <span id={messageId} className='header-card__message header-card__message--error'>{error}</span>
                )}
                {!error && isEditable && help && (
                    <span id={messageId} className='header-card__message'>{help}</span>
                )}
                {field.mode === 'auto' && (
                    <button
                        type='button'
                        className='header-card__action'
                        onClick={isManual
                            ? onRemove
                            : () => onChange({ value: initialText(field), manual: true, original })}
                        title={isManual
                            ? 'Vuelve a calcular el valor automáticamente'
                            : 'Permite escribir un valor propio, aunque sea incoherente'}
                    >
                        <FontAwesomeIcon icon={isManual ? faLockOpen : faLock} />
                        {isManual ? 'Recalcular' : 'Fijar a mano'}
                    </button>
                )}
                {change && !isManual && (
                    <button type='button' className='header-card__action' onClick={onRemove}>
                        Deshacer
                    </button>
                )}
            </dd>
        </div>
    );
}

FieldRow.propTypes = {
    /** Campo tal como se ve */
    field: PropTypes.shape({
        key: PropTypes.string.isRequired,
        label: PropTypes.string.isRequired,
        kind: PropTypes.string.isRequired,
        mode: PropTypes.oneOf(['editable', 'auto', 'readonly']).isRequired,
        value: PropTypes.any.isRequired,
        consistent: PropTypes.bool.isRequired,
        choices: PropTypes.arrayOf(PropTypes.string).isRequired,
        bits: PropTypes.number,
    }).isRequired,

    /** Valor del campo en la captura */
    original: PropTypes.any,

    /** Cambio del usuario sobre el campo */
    change: PropTypes.shape({
        value: PropTypes.any.isRequired,
        manual: PropTypes.bool.isRequired,
    }),

    /** Gravedad más alta de sus problemas */
    severity: PropTypes.oneOf(['error', 'warning', 'info']),

    /** Mensaje de error de la vista previa */
    serverError: PropTypes.string,

    /** Recibe `{value, manual}` */
    onChange: PropTypes.func.isRequired,

    /** Quita el cambio del campo */
    onRemove: PropTypes.func.isRequired,
};

export default FieldRow;
