import PropTypes from 'prop-types';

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
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.header - Encabezado tal como se ve: `key`, `label`, `offset`, `length` y `fields`.
 * @param {Object} [props.originalHeader] - El mismo encabezado en la captura, para saber los valores originales.
 * @param {Array} props.issues - Problemas de este encabezado.
 * @param {Object} props.changes - Cambios del paquete (`'encabezado.campo'` → cambio).
 * @param {function} props.onFieldChange - Recibe `{header, field, kind, value, manual, original}`.
 * @param {function} [props.onHighlight] - Recibe la clave del encabezado al señalarlo, y `null` al dejarlo.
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
}) {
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
                <h3 className='header-card__title'>{header.label}</h3>
                <span className='header-card__bytes'>
                    byte {header.offset} · {header.length} {header.length === 1 ? 'byte' : 'bytes'}
                </span>
            </header>
            <dl className='header-card__fields'>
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

HeaderCard.propTypes = {
    /** Encabezado con sus campos */
    header: PropTypes.shape({
        key: PropTypes.string.isRequired,
        label: PropTypes.string.isRequired,
        offset: PropTypes.number.isRequired,
        length: PropTypes.number.isRequired,
        fields: PropTypes.array.isRequired,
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
};

export default HeaderCard;
