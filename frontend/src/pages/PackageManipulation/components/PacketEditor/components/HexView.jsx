import { useMemo } from 'react';
import PropTypes from 'prop-types';

import { LAYERS } from '@pages/PackageManipulation/layers';

import './HexView.css';

/** Bytes por fila, como en Wireshark o `xxd`. */
const BYTES_PER_ROW = 16;

/**
 * Separa una cadena hexadecimal en bytes: `'4500'` → `['45', '00']`.
 *
 * @param {string} hex - Bytes en hexadecimal, sin separadores.
 * @returns {string[]}
 */
function splitBytes(hex) {
    return hex.match(/.{2}/g) ?? [];
}

/**
 * Dueño de cada byte: el encabezado (con su capa) que lo contiene. Si dos
 * encabezados se enciman (p. ej. una entrada dentro de un TLV de MSDP),
 * gana el más chico, que es el más específico. Los bytes sin dueño
 * (relleno de Ethernet) quedan en `null`.
 *
 * @param {number} size - Bytes del paquete.
 * @param {Array} layers - Capas del paquete, con sus encabezados.
 * @returns {Array<{key: string, label: string, layer: string}|null>}
 */
function byteOwners(size, layers) {
    const owners = new Array(size).fill(null);
    const headers = layers
        .flatMap((layer) => layer.headers.map((header) => ({ ...header, layer: layer.name })))
        .sort((a, b) => b.length - a.length); // los más chicos se escriben al final y ganan

    for (const header of headers) {
        const end = Math.min(header.offset + header.length, size);
        for (let index = header.offset; index < end; index += 1) {
            owners[index] = { key: header.key, label: header.label, layer: header.layer };
        }
    }
    return owners;
}

/**
 * Carácter ASCII de un byte, o un punto si no se puede imprimir.
 *
 * @param {string} byte - Byte en hexadecimal.
 * @returns {string}
 */
function asciiOf(byte) {
    const code = parseInt(byte, 16);
    return code >= 0x20 && code <= 0x7e ? String.fromCharCode(code) : '.';
}

/**
 * Componente que renderiza los bytes del paquete en hexadecimal, en
 * filas de 16 con su posición y su texto ASCII, como un volcado de
 * Wireshark.
 *
 * Cada byte se colorea según la capa del encabezado que lo contiene. Se
 * resaltan los bytes de la pestaña abierta, o solo los del encabezado
 * señalado (al pasar el ratón o el foco por su tarjeta). Los bytes que
 * cambiaron respecto a la captura original se marcan aparte; si el
 * paquete cambió de tamaño, los bytes de más cuentan como cambiados.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {string} props.hex - Bytes del paquete que se muestra (vista previa u original).
 * @param {string} props.originalHex - Bytes del paquete en la captura.
 * @param {Array} props.layers - Capas del paquete que se muestra.
 * @param {string} props.activeLayer - Capa de la pestaña abierta.
 * @param {string|null} props.highlightedHeader - Encabezado señalado, o `null`.
 * @returns {React.JSX.Element}
 */
function HexView({ hex, originalHex, layers, activeLayer, highlightedHeader }) {
    const bytes = useMemo(() => splitBytes(hex), [hex]);
    const original = useMemo(() => splitBytes(originalHex), [originalHex]);
    const owners = useMemo(() => byteOwners(bytes.length, layers), [bytes.length, layers]);

    const changedCount = bytes.filter((byte, index) => byte !== original[index]).length;
    const sizeChange = bytes.length - original.length;

    const isFocused = (owner) => (highlightedHeader
        ? owner?.key === highlightedHeader
        : owner?.layer === activeLayer);

    const rows = [];
    for (let start = 0; start < bytes.length; start += BYTES_PER_ROW) {
        rows.push(start);
    }

    const byteProps = (index) => {
        const owner = owners[index];
        const byte = bytes[index];
        const changed = byte !== original[index];
        const className = [
            'hex-view__byte',
            owner ? `hex-view__byte--${owner.layer}` : 'hex-view__byte--none',
            isFocused(owner) && 'hex-view__byte--focused',
            changed && 'hex-view__byte--changed',
        ].filter(Boolean).join(' ');
        const before = original[index] === undefined ? 'no existía' : `antes 0x${original[index]}`;
        const title = `Byte ${index} · ${owner ? owner.label : 'sin encabezado (relleno)'}`
            + (changed ? ` · ${before}` : '');
        return { className, title };
    };

    return (
        <div className='hex-view'>
            <div className='hex-view__summary'>
                <span>{bytes.length} bytes</span>
                {changedCount > 0 && (
                    <span className='hex-view__summary-changed'>
                        {changedCount} {changedCount === 1 ? 'byte cambiado' : 'bytes cambiados'}
                    </span>
                )}
                {sizeChange !== 0 && (
                    <span>
                        {sizeChange > 0 ? `+${sizeChange}` : sizeChange} bytes respecto a la captura
                    </span>
                )}
            </div>
            <ul className='hex-view__legend' aria-label='Colores de las capas'>
                {LAYERS.map((layer) => (
                    <li key={layer.name}>
                        <span className={`hex-view__swatch hex-view__byte--${layer.name}`} />
                        {layer.label}
                    </li>
                ))}
                <li>
                    <span className='hex-view__swatch hex-view__swatch--changed' />
                    Cambiado
                </li>
            </ul>
            <div className='hex-view__dump' role='group' aria-label='Bytes del paquete en hexadecimal'>
                {rows.map((start) => {
                    const indexes = Array.from(
                        { length: Math.min(BYTES_PER_ROW, bytes.length - start) },
                        (_, offset) => start + offset,
                    );
                    return (
                        <div key={start} className='hex-view__row'>
                            <span className='hex-view__offset'>{start.toString(16).padStart(4, '0')}</span>
                            <span className='hex-view__hex'>
                                {indexes.map((index) => (
                                    <span key={index} {...byteProps(index)}>{bytes[index]}</span>
                                ))}
                            </span>
                            <span className='hex-view__ascii' aria-hidden='true'>
                                {indexes.map((index) => (
                                    <span key={index} {...byteProps(index)}>{asciiOf(bytes[index])}</span>
                                ))}
                            </span>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

HexView.propTypes = {
    /** Bytes del paquete que se muestra */
    hex: PropTypes.string.isRequired,

    /** Bytes del paquete en la captura */
    originalHex: PropTypes.string.isRequired,

    /** Capas del paquete que se muestra */
    layers: PropTypes.arrayOf(PropTypes.shape({
        name: PropTypes.string.isRequired,
        headers: PropTypes.arrayOf(PropTypes.shape({
            key: PropTypes.string.isRequired,
            label: PropTypes.string.isRequired,
            offset: PropTypes.number.isRequired,
            length: PropTypes.number.isRequired,
        })).isRequired,
    })).isRequired,

    /** Capa de la pestaña abierta */
    activeLayer: PropTypes.string.isRequired,

    /** Encabezado señalado */
    highlightedHeader: PropTypes.string,
};

export default HexView;
