import { useId } from 'react';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faChevronDown, faChevronRight, faTrashCan } from '@fortawesome/free-solid-svg-icons';

import FieldRow from '@pages/PackageManipulation/components/PacketEditor/components/FieldRow';
import { changeKey } from '@pages/PackageManipulation/fieldValues';

import './HeaderCard.css';

/** Gravedad más alta primero: decide el color de un campo con problemas. */
const SEVERITY_ORDER = ['error', 'warning', 'info'];

/**
 * Componente que renderiza un encabezado del paquete (Ethernet, IPv4, una
 * opción de PIM…) con sus campos editables. Un campo con problemas se
 * resalta con el color de su problema más grave.
 *
 * Si es plegable, el título es un botón que muestra u oculta los campos
 * (patrón de acordeón de WAI-ARIA). Cerrada, la tarjeta resume cuántos
 * campos tiene, cuántos se modificaron y cuántos problemas hay, para que
 * nada quede escondido.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.header - Encabezado tal como se ve: `key`, `label`, `offset`, `length` y `fields`.
 * @param {Object} [props.originalHeader] - El mismo encabezado en la captura, para saber los valores originales.
 * @param {Array} props.issues - Problemas de este encabezado.
 * @param {Object} props.changes - Cambios del paquete (`'encabezado.campo'` → cambio).
 * @param {function} props.onFieldChange - Recibe `{header, field, kind, value, manual, original}`.
 * @param {function} [props.onHighlight] - Recibe la clave del encabezado al señalarlo, y `null` al dejarlo.
 * @param {boolean} [props.collapsible] - Se puede plegar.
 * @param {boolean} [props.isOpen] - Muestra sus campos (siempre, si no es plegable).
 * @param {function} [props.onToggle] - Abre o cierra la tarjeta.
 * @param {function} [props.onRemove] - Quita la opción; solo si `header.removable`.
 * @param {boolean} [props.isNew] - Es una opción agregada por el usuario.
 * @returns {React.JSX.Element}
 */
function HeaderCard({
    header,
    originalHeader,
    issues,
    changes,
    onFieldChange,
    onFieldRemove,
    onHighlight = () => {},
    collapsible = false,
    isOpen = true,
    onToggle = () => {},
    onRemove = null,
    isNew = false,
}) {
    const fieldsId = useId();
    const issuesOf = (fieldKey) => issues.filter((issue) => issue.field === fieldKey);
    const severityOf = (fieldIssues) => SEVERITY_ORDER.find((severity) =>
        fieldIssues.some((issue) => issue.severity === severity)) ?? null;

    return (
        <section
            className='header-card'
            // señala sus bytes en la vista hexadecimal, con el ratón o el teclado
            onMouseEnter={() => onHighlight(header.key)}
            onMouseLeave={() => onHighlight(null)}
            onFocus={() => onHighlight(header.key)}
            onBlur={() => onHighlight(null)}
        >
            <header className='header-card__header'>
                <h3 className='header-card__title'>
                    {collapsible ? (
                        <button
                            type='button'
                            className='header-card__toggle'
                            aria-expanded={isOpen}
                            aria-controls={fieldsId}
                            onClick={onToggle}
                        >
                            <FontAwesomeIcon icon={isOpen ? faChevronDown : faChevronRight} fixedWidth />
                            {header.label}
                        </button>
                    ) : header.label}
                </h3>
                <span className='header-card__bytes'>
                    {isNew && <span className='header-card__badge header-card__badge--changed'>nueva</span>}
                    byte {header.offset} · {header.length} {header.length === 1 ? 'byte' : 'bytes'}
                    {header.removable && onRemove && (
                        <button
                            type='button'
                            className='header-card__action header-card__remove'
                            aria-label={`Quitar ${header.label}`}
                            onClick={onRemove}
                        >
                            <FontAwesomeIcon icon={faTrashCan} />
                            Quitar
                        </button>
                    )}
                </span>
                {!isOpen && (
                    <CardSummary
                        fieldCount={header.fields.length}
                        changeCount={header.fields.filter((field) =>
                            changes[changeKey(header.key, field.key)]).length}
                        issues={issues}
                    />
                )}
            </header>
            <dl id={fieldsId} className='header-card__fields' hidden={!isOpen}>
                {header.fields.map((field) => {
                    const fieldIssues = issuesOf(field.key);
                    const original = originalHeader?.fields.find((item) => item.key === field.key)?.value
                        ?? field.value;
                    return (
                        <FieldRow
                            key={field.key}
                            field={field}
                            original={original}
                            change={changes[changeKey(header.key, field.key)]}
                            severity={severityOf(fieldIssues)}
                            serverError={fieldIssues.find((issue) => issue.severity === 'error')?.message ?? null}
                            onChange={({ value, manual }) => onFieldChange({
                                header: header.key,
                                field: field.key,
                                kind: field.kind,
                                value,
                                manual,
                                original,
                            })}
                            onRemove={() => onFieldRemove(header.key, field.key)}
                        />
                    );
                })}
            </dl>
        </section>
    );
}

/** Texto de cada gravedad en el resumen, en singular y plural. */
const SUMMARY_SEVERITIES = [
    { severity: 'error', one: 'error', many: 'errores' },
    { severity: 'warning', one: 'advertencia', many: 'advertencias' },
];

/**
 * Resumen de una tarjeta cerrada: campos, cambios y problemas.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {number} props.fieldCount - Campos del encabezado.
 * @param {number} props.changeCount - Campos modificados.
 * @param {Array} props.issues - Problemas del encabezado.
 * @returns {React.JSX.Element}
 */
function CardSummary({ fieldCount, changeCount, issues }) {
    return (
        <p className='header-card__summary'>
            <span>{fieldCount} {fieldCount === 1 ? 'campo' : 'campos'}</span>
            {changeCount > 0 && (
                <span className='header-card__badge header-card__badge--changed'>
                    {changeCount} {changeCount === 1 ? 'modificado' : 'modificados'}
                </span>
            )}
            {SUMMARY_SEVERITIES.map(({ severity, one, many }) => {
                const count = issues.filter((issue) => issue.severity === severity).length;
                return count > 0 && (
                    <span key={severity} className={`header-card__badge header-card__badge--${severity}`}>
                        {count} {count === 1 ? one : many}
                    </span>
                );
            })}
        </p>
    );
}

CardSummary.propTypes = {
    fieldCount: PropTypes.number.isRequired,
    changeCount: PropTypes.number.isRequired,
    issues: PropTypes.array.isRequired,
};

HeaderCard.propTypes = {
    /** Encabezado con sus campos */
    header: PropTypes.shape({
        key: PropTypes.string.isRequired,
        label: PropTypes.string.isRequired,
        offset: PropTypes.number.isRequired,
        length: PropTypes.number.isRequired,
        fields: PropTypes.array.isRequired,
        removable: PropTypes.bool,
    }).isRequired,

    /** El mismo encabezado en la captura */
    originalHeader: PropTypes.shape({
        fields: PropTypes.array.isRequired,
    }),

    /** Problemas de este encabezado */
    issues: PropTypes.arrayOf(PropTypes.shape({
        severity: PropTypes.oneOf(['error', 'warning', 'info']).isRequired,
        field: PropTypes.string,
        message: PropTypes.string.isRequired,
    })).isRequired,

    /** Cambios del paquete */
    changes: PropTypes.object.isRequired,

    /** Recibe el cambio de un campo */
    onFieldChange: PropTypes.func.isRequired,

    /** Quita el cambio de un campo */
    onFieldRemove: PropTypes.func.isRequired,

    /** Recibe la clave del encabezado al señalarlo */
    onHighlight: PropTypes.func,

    /** Se puede plegar */
    collapsible: PropTypes.bool,

    /** Muestra sus campos */
    isOpen: PropTypes.bool,

    /** Abre o cierra la tarjeta */
    onToggle: PropTypes.func,

    /** Quita la opción */
    onRemove: PropTypes.func,

    /** Es una opción agregada */
    isNew: PropTypes.bool,
};

export default HeaderCard;
