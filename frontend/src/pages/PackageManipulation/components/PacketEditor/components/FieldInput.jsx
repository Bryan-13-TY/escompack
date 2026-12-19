import PropTypes from 'prop-types';

import './FieldInput.css';

/** Ejemplo de formato que se muestra en los campos de texto vacíos. */
const PLACEHOLDERS = {
    mac: '00:11:22:aa:bb:cc',
    ipv4: '192.168.1.1',
    uint: '0',
    hex: '45 00 00 54…',
};

/**
 * Componente que renderiza el control para editar un campo según su
 * tipo (`kind`): chips que se activan y desactivan para las banderas, un
 * área de texto para los bytes en hexadecimal y un campo de texto para
 * MAC, IPv4 y enteros (los enteros aceptan decimal o `0x…`).
 *
 * El valor es controlado: lo que escribe el usuario se guarda como un
 * cambio aunque todavía no sea válido, y el error se muestra debajo.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.id - ID del control, para su `<label>`.
 * @param {string} props.labelId - ID del texto de la etiqueta (grupo de banderas).
 * @param {string} props.kind - Tipo del campo.
 * @param {string|string[]} props.value - Valor que se muestra.
 * @param {string[]} props.choices - Banderas posibles (solo `flags`).
 * @param {boolean} props.invalid - El valor tiene un error.
 * @param {string} [props.describedBy] - ID del mensaje de ayuda o de error.
 * @param {function} props.onValue - Recibe el nuevo valor.
 * @returns {React.JSX.Element}
 */
function FieldInput({ id, labelId, kind, value, choices, invalid, describedBy, onValue }) {
    if (kind === 'flags') {
        const toggle = (choice) => onValue(
            value.includes(choice) ? value.filter((item) => item !== choice) : [...value, choice],
        );
        return (
            <div id={id} className='field-input__flags' role='group' aria-labelledby={labelId}>
                {choices.map((choice) => {
                    const isSet = value.includes(choice);
                    return (
                        <button
                            key={choice}
                            type='button'
                            className={`field-input__flag ${isSet ? 'field-input__flag--set' : ''}`}
                            aria-pressed={isSet}
                            onClick={() => toggle(choice)}
                        >
                            {choice}
                        </button>
                    );
                })}
            </div>
        );
    }

    const common = {
        id,
        value,
        className: `field-input__control ${invalid ? 'field-input__control--invalid' : ''}`,
        'aria-invalid': invalid,
        'aria-describedby': describedBy,
        placeholder: PLACEHOLDERS[kind],
        spellCheck: false,
        autoComplete: 'off',
        onChange: (event) => onValue(event.target.value),
    };

    if (kind === 'hex') {
        return <textarea {...common} rows={3} className={`${common.className} field-input__control--hex`} />;
    }

    return <input {...common} type='text' inputMode={kind === 'uint' ? 'numeric' : undefined} />;
}

FieldInput.propTypes = {
    /** ID del control, para su `<label>` */
    id: PropTypes.string.isRequired,

    /** ID del texto de la etiqueta */
    labelId: PropTypes.string.isRequired,

    /** Tipo del campo */
    kind: PropTypes.oneOf(['mac', 'ipv4', 'uint', 'flags', 'hex']).isRequired,

    /** Valor que se muestra */
    value: PropTypes.oneOfType([
        PropTypes.string,
        PropTypes.arrayOf(PropTypes.string),
    ]).isRequired,

    /** Banderas posibles */
    choices: PropTypes.arrayOf(PropTypes.string).isRequired,

    /** El valor tiene un error */
    invalid: PropTypes.bool.isRequired,

    /** ID del mensaje de ayuda o de error */
    describedBy: PropTypes.string,

    /** Recibe el nuevo valor */
    onValue: PropTypes.func.isRequired,
};

export default FieldInput;
