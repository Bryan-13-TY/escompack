import PropTypes from 'prop-types';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import {
    faChevronLeft,
    faChevronRight,
    faCircleXmark,
    faList,
    faPen,
} from '@fortawesome/free-solid-svg-icons';

import CapturePanel from '@pages/PackageCapture/components/CapturePanel';

import './PacketList.css';

/**
 * Componente que renderiza una página de la lista de paquetes de una
 * captura, con su paginación. Una fila se elige con un clic o con
 * Enter/Espacio. Los paquetes con cambios llevan un lápiz, y los que no
 * se pueden construir con sus cambios, una marca de error.
 *
 * @param {Object} props - Las propiedades del componente.
 * @param {Object} props.page - Página que devuelve `GET /api/manipulation/captures/{id}/packets`.
 * @param {boolean} props.isLoading - Hay otra página en camino; la actual se atenúa.
 * @param {string|null} props.error - Error al pedir la página.
 * @param {number} props.selectedNumber - Paquete elegido (desde 1).
 * @param {function} props.onSelect - Recibe el número del paquete elegido.
 * @param {function} props.onPageChange - Recibe el `offset` de la nueva página.
 * @param {Set<number>} props.editedNumbers - Paquetes con cambios.
 * @param {Set<number>} props.invalidNumbers - Paquetes con cambios que tienen errores.
 * @returns {React.JSX.Element}
 */
function PacketList({
    page,
    isLoading,
    error,
    selectedNumber,
    onSelect,
    onPageChange,
    editedNumbers,
    invalidNumbers,
}) {
    const { total, offset, limit, packets } = page;
    const currentPage = Math.floor(offset / limit) + 1;
    const pageCount = Math.max(1, Math.ceil(total / limit));
    const first = total === 0 ? 0 : offset + 1;
    const last = offset + packets.length;

    const handleKeyDown = (event, number) => {
        if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault(); // Espacio no hace scroll
            onSelect(number);
        }
    };

    return (
        <CapturePanel
            title='Paquetes'
            icon={faList}
            className='packet-list'
            tourId='manipulation-packets'
            indicator={<span className='packet-list__range'>{first}–{last} de {total}</span>}
        >
            {error && <p className='packet-list__error' role='alert'>{error}</p>}
            <div className={`packet-list__wrapper ${isLoading ? 'packet-list__wrapper--loading' : ''}`}>
                <table aria-busy={isLoading}>
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>Origen</th>
                            <th>Destino</th>
                            <th>Protocolo</th>
                            <th>Long.</th>
                        </tr>
                    </thead>
                    <tbody>
                        {packets.map((pkt) => {
                            const isSelected = pkt.number === selectedNumber;
                            return (
                                <tr
                                    key={pkt.number}
                                    className={isSelected ? 'packet-list__row--selected' : ''}
                                    tabIndex={0}
                                    aria-selected={isSelected}
                                    title={pkt.summary}
                                    onClick={() => onSelect(pkt.number)}
                                    onKeyDown={(event) => handleKeyDown(event, pkt.number)}
                                >
                                    <td className='packet-list__number'>
                                        {pkt.number}
                                        {invalidNumbers.has(pkt.number) ? (
                                            <FontAwesomeIcon
                                                icon={faCircleXmark}
                                                className='packet-list__mark packet-list__mark--error'
                                                title='Sus cambios tienen errores'
                                            />
                                        ) : editedNumbers.has(pkt.number) && (
                                            <FontAwesomeIcon
                                                icon={faPen}
                                                className='packet-list__mark'
                                                title='Modificado'
                                            />
                                        )}
                                    </td>
                                    <td>{pkt.source ?? '-'}</td>
                                    <td>{pkt.destination ?? '-'}</td>
                                    <td><span className='packet-list__protocol'>{pkt.protocol.toUpperCase()}</span></td>
                                    <td>{pkt.length}</td>
                                </tr>
                            );
                        })}
                    </tbody>
                </table>
            </div>
            {pageCount > 1 && (
                <nav className='packet-list__pagination' aria-label='Páginas de paquetes'>
                    <button
                        type='button'
                        className='packet-list__page-btn'
                        onClick={() => onPageChange(offset - limit)}
                        disabled={currentPage === 1 || isLoading}
                        aria-label='Página anterior'
                    >
                        <FontAwesomeIcon icon={faChevronLeft} />
                    </button>
                    <span className='packet-list__page'>Página {currentPage} de {pageCount}</span>
                    <button
                        type='button'
                        className='packet-list__page-btn'
                        onClick={() => onPageChange(offset + limit)}
                        disabled={currentPage === pageCount || isLoading}
                        aria-label='Página siguiente'
                    >
                        <FontAwesomeIcon icon={faChevronRight} />
                    </button>
                </nav>
            )}
        </CapturePanel>
    );
}

PacketList.propTypes = {
    /** Página que devuelve el backend */
    page: PropTypes.shape({
        total: PropTypes.number.isRequired,
        offset: PropTypes.number.isRequired,
        limit: PropTypes.number.isRequired,
        packets: PropTypes.arrayOf(PropTypes.shape({
            number: PropTypes.number.isRequired,
            source: PropTypes.string,
            destination: PropTypes.string,
            protocol: PropTypes.string.isRequired,
            length: PropTypes.number.isRequired,
            summary: PropTypes.string.isRequired,
        })).isRequired,
    }).isRequired,

    /** Hay otra página en camino */
    isLoading: PropTypes.bool.isRequired,

    /** Error al pedir la página */
    error: PropTypes.string,

    /** Paquete elegido (desde 1) */
    selectedNumber: PropTypes.number.isRequired,

    /** Recibe el número del paquete elegido */
    onSelect: PropTypes.func.isRequired,

    /** Recibe el offset de la nueva página */
    onPageChange: PropTypes.func.isRequired,

    /** Paquetes con cambios */
    editedNumbers: PropTypes.instanceOf(Set).isRequired,

    /** Paquetes con cambios que tienen errores */
    invalidNumbers: PropTypes.instanceOf(Set).isRequired,
};

export default PacketList;
