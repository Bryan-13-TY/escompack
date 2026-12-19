import PropTypes from 'prop-types';

import './FieldValue.css';

/**
 * Agrupa una cadena hexadecimal por bytes: `'45000054'` → `'45 00 00 54'`.
 *
 * @param {string} hex - Bytes en hexadecimal, sin separadores.
 * @returns {string}
 */
function groupBytes(hex) {
    return hex.match(/.{1,2}/g)?.join(' ') ?? '';
}

/**
 * Componente que muestra el valor de un campo según su tipo (`kind`):
 * MAC e IPv4 como texto, enteros en decimal (con su hexadecimal al pasar
 * el ratón), banderas como chips y bytes en hexadecimal agrupados. Si el
 * backend conoce el nombre del valor (`hint`, p. ej. «Hello»), se
 * muestra al lado.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.field - Campo: `kind`, `value`, `choices` y `hint`.
 * @returns {React.JSX.Element}
 */
function FieldValue({ field }) {
    const { kind, value, choices, hint } = field;

    let content;
    switch (kind) {
        case 'flags':
            content = (
                <span className='field-value__flags'>
                    {choices.length === 0 && <span className='field-value__muted'>(ninguna)</span>}
                    {choices.map((choice) => {
                        const isSet = value.includes(choice);
                        return (
                            <span
                                key={choice}
                                className={`field-value__flag ${isSet ? 'field-value__flag--set' : ''}`}
                                title={isSet ? 'Activa' : 'Inactiva'}
                            >
                                {choice}
                            </span>
                        );
                    })}
                </span>
            );
            break;
        case 'hex':
            content = value
                ? <code className='field-value__hex'>{groupBytes(value)}</code>
                : <span className='field-value__muted'>(vacío)</span>;
            break;
        case 'uint':
            content = (
                <span className='field-value__text' title={`0x${value.toString(16)}`}>{value}</span>
            );
            break;
        default: // mac, ipv4
            content = <span className='field-value__text'>{String(value)}</span>;
    }

    return (
        <span className='field-value'>
            {content}
            {hint && <span className='field-value__hint'>{hint}</span>}
        </span>
    );
}

FieldValue.propTypes = {
    /** Campo tal como lo devuelve el backend */
    field: PropTypes.shape({
        kind: PropTypes.oneOf(['mac', 'ipv4', 'uint', 'flags', 'hex']).isRequired,
        value: PropTypes.oneOfType([
            PropTypes.string,
            PropTypes.number,
            PropTypes.arrayOf(PropTypes.string),
        ]).isRequired,
        choices: PropTypes.arrayOf(PropTypes.string).isRequired,
        hint: PropTypes.string,
    }).isRequired,
};

export default FieldValue;
