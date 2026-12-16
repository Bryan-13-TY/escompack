import { useEffect, useRef, useState } from 'react';
import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faCheck, faCopy } from '@fortawesome/free-solid-svg-icons';

import './CommandBlock.css';

const COPY_LABELS = {
    idle: 'Copiar',
    copied: 'Copiado',
    failed: 'No se pudo copiar',
};

/**
 * Copia el texto con un área de texto oculta. Respaldo para cuando la
 * app se abre por la IP de otro equipo, sin HTTPS, donde el navegador
 * no ofrece `navigator.clipboard`.
 *
 * @param {string} text - Texto a copiar.
 * @returns {Promise<void>}
 */
function copyWithTextarea(text) {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.setAttribute('readonly', '');
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.select();
    const copied = document.execCommand('copy');
    textarea.remove();
    return copied ? Promise.resolve() : Promise.reject(new Error('No se pudo copiar'));
}

/**
 * Componente que renderiza un bloque de comandos con un botón para
 * copiarlos.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.code - Comandos a mostrar, uno por línea.
 * @param {string} [props.label] - Equipo donde se ejecutan los comandos.
 * @returns {React.JSX.Element}
 */
function CommandBlock({ code, label = '' }) {
    const [copyState, setCopyState] = useState('idle');
    const timeoutRef = useRef(null);

    useEffect(() => () => clearTimeout(timeoutRef.current), []);

    const copy = () => {
        clearTimeout(timeoutRef.current);
        const request = navigator.clipboard
            ? navigator.clipboard.writeText(code)
            : copyWithTextarea(code);

        request
            .then(() => setCopyState('copied'))
            .catch(() => setCopyState('failed'))
            .finally(() => {
                timeoutRef.current = setTimeout(() => setCopyState('idle'), 2000);
            });
    };

    return (
        <div className='command-block'>
            <div className='command-block__bar'>
                <span className='command-block__label'>{label && `En ${label}`}</span>
                <button
                    type='button'
                    className={`command-block__copy command-block__copy--${copyState}`}
                    onClick={copy}
                >
                    <FontAwesomeIcon icon={copyState === 'copied' ? faCheck : faCopy} />
                    <span aria-live='polite'>{COPY_LABELS[copyState]}</span>
                </button>
            </div>
            <pre className='command-block__code'><code>{code}</code></pre>
        </div>
    );
}

CommandBlock.propTypes = {
    /** Comandos a mostrar, uno por línea */
    code: PropTypes.string.isRequired,

    /** Equipo donde se ejecutan los comandos */
    label: PropTypes.string,
};

export default CommandBlock;
