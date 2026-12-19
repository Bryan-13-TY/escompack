import PropTypes from 'prop-types';

import FieldValue from '@pages/PackageManipulation/components/PacketEditor/components/FieldValue';

import './HeaderCard.css';

/** Etiqueta que se muestra según el modo del campo; `editable` no lleva. */
const MODE_BADGES = {
    auto: { label: 'auto', title: 'Se recalcula solo al modificar el paquete' },
    readonly: { label: 'solo lectura', title: 'No se puede modificar' },
};

/** Gravedad más alta primero: decide el color de un campo con problemas. */
const SEVERITY_ORDER = ['error', 'warning', 'info'];

/**
 * Componente que renderiza un encabezado del paquete (Ethernet, IPv4, una
 * opción de PIM…) con sus campos. Un campo con problemas se resalta con
 * el color de su problema más grave.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.header - Encabezado: `key`, `label`, `offset`, `length` y `fields`.
 * @param {Array} props.issues - Problemas de este encabezado.
 * @returns {React.JSX.Element}
 */
function HeaderCard({ header, issues }) {
    const severityOf = (fieldKey) => SEVERITY_ORDER.find((severity) =>
        issues.some((issue) => issue.field === fieldKey && issue.severity === severity));

    return (
        <section className='header-card'>
            <header className='header-card__header'>
                <h3 className='header-card__title'>{header.label}</h3>
                <span className='header-card__bytes'>
                    byte {header.offset} · {header.length} {header.length === 1 ? 'byte' : 'bytes'}
                </span>
            </header>
            <dl className='header-card__fields'>
                {header.fields.map((field) => {
                    const badge = MODE_BADGES[field.mode];
                    const severity = severityOf(field.key);
                    return (
                        <div
                            key={field.key}
                            className={`header-card__field ${severity ? `header-card__field--${severity}` : ''}`}
                        >
                            <dt className='header-card__label'>
                                {field.label}
                                {badge && (
                                    <span className='header-card__badge' title={badge.title}>{badge.label}</span>
                                )}
                                {!field.consistent && (
                                    <span
                                        className='header-card__badge header-card__badge--warning'
                                        title='El valor no es el que se calcularía'
                                    >
                                        incoherente
                                    </span>
                                )}
                            </dt>
                            <dd className='header-card__value'>
                                <FieldValue field={field} />
                            </dd>
                        </div>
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

    /** Problemas de este encabezado */
    issues: PropTypes.arrayOf(PropTypes.shape({
        severity: PropTypes.oneOf(['error', 'warning', 'info']).isRequired,
        field: PropTypes.string,
    })).isRequired,
};

export default HeaderCard;
