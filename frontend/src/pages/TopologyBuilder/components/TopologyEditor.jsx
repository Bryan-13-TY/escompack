import { useImperativeHandle, useRef } from 'react';
import PropTypes from 'prop-types';

import './TopologyEditor.css';

/** Orden de gravedad: la marca de una línea es la de su peor problema. */
const SEVERITY_RANK = { info: 1, warning: 2, error: 3 };

/**
 * Peor gravedad de cada línea con problemas.
 *
 * @param {Object[]} issues - Problemas del análisis (`line`, `severity`).
 * @returns {Map<number, string>}
 */
function worstByLine(issues) {
    const marks = new Map();
    for (const { line, severity } of issues) {
        if (!line) continue;
        const current = marks.get(line);
        if (!current || SEVERITY_RANK[severity] > SEVERITY_RANK[current]) marks.set(line, severity);
    }
    return marks;
}

/**
 * Componente que renderiza el editor del lenguaje de topologías: un área
 * de texto sin dependencias, con números de línea y, en el margen, una
 * marca del color del peor problema de cada línea.
 *
 * Las líneas no se ajustan (`wrap='off'`) para que cada número quede a la
 * altura de su línea; el margen se desplaza junto con el texto. Expone
 * `focusLine(n)` por `ref`, para que la lista de problemas y el diagrama
 * lleven a una línea.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.text - El texto.
 * @param {function(string): void} props.onChange - Recibe el texto nuevo.
 * @param {Object[]} props.issues - Problemas del último análisis.
 * @param {Object} [props.ref] - Recibe `{ focusLine }`.
 * @returns {React.JSX.Element}
 */
function TopologyEditor({ text, onChange, issues, ref }) {
    const textareaRef = useRef(null);
    const gutterRef = useRef(null);
    const lineCount = text.split('\n').length;
    const marks = worstByLine(issues);

    useImperativeHandle(ref, () => ({
        /**
         * Selecciona una línea, la deja a la vista y le da el foco.
         *
         * @param {number} line - Número de línea, desde 1.
         */
        focusLine(line) {
            const textarea = textareaRef.current;
            if (!textarea) return;
            const lines = textarea.value.split('\n');
            const index = Math.min(Math.max(line, 1), lines.length) - 1;
            const start = lines.slice(0, index).reduce((sum, item) => sum + item.length + 1, 0);
            textarea.focus();
            textarea.setSelectionRange(start, start + lines[index].length);
            const lineHeight = parseFloat(window.getComputedStyle(textarea).lineHeight) || 24;
            textarea.scrollTop = Math.max(0, index * lineHeight - textarea.clientHeight / 3);
            if (gutterRef.current) gutterRef.current.scrollTop = textarea.scrollTop;
        },
    }), []);

    const syncGutter = (event) => {
        if (gutterRef.current) gutterRef.current.scrollTop = event.target.scrollTop;
    };

    return (
        <div className='topology-editor' data-tour='topology-editor'>
            <div className='topology-editor__gutter' ref={gutterRef} aria-hidden='true'>
                {Array.from({ length: lineCount }, (_, position) => {
                    const severity = marks.get(position + 1);
                    return (
                        <span
                            key={position}
                            className={`topology-editor__number${severity ? ` topology-editor__number--${severity}` : ''}`}>
                            {position + 1}
                        </span>
                    );
                })}
            </div>
            <textarea
                ref={textareaRef}
                className='topology-editor__text'
                value={text}
                onChange={(event) => onChange(event.target.value)}
                onScroll={syncGutter}
                wrap='off'
                spellCheck={false}
                autoCapitalize='off'
                autoComplete='off'
                autoCorrect='off'
                aria-label='Texto de la topología'
            />
        </div>
    );
}

TopologyEditor.propTypes = {
    /** El texto de la topología */
    text: PropTypes.string.isRequired,
    /** Recibe el texto nuevo */
    onChange: PropTypes.func.isRequired,
    /** Problemas del último análisis */
    issues: PropTypes.arrayOf(PropTypes.shape({
        line: PropTypes.number,
        severity: PropTypes.oneOf(['error', 'warning', 'info']).isRequired,
    })).isRequired,
    /** Recibe `{ focusLine }` */
    ref: PropTypes.oneOfType([PropTypes.func, PropTypes.object]),
};

export default TopologyEditor;
