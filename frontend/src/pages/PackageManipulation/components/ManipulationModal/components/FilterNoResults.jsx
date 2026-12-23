import PropTypes from 'prop-types';
import { useNavigate } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faMagnifyingGlass } from '@fortawesome/free-solid-svg-icons';

import Button from '@components/Button';

import './FilterNoResults.css';

/**
 * Componente que renderiza el aviso cuando ninguna captura coincide
 * con el filtro, o cuando todavía no hay capturas guardadas.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {string} [props.protocol] - Protocolo del filtro.
 * @param {string} [props.date] - Fecha del filtro.
 * @returns {React.JSX.Element}
 */
function FilterNoResults({ protocol = '', date = '' }) {
    const navigate = useNavigate();
    const filters = [protocol.toUpperCase(), date].filter(Boolean);
    const isFiltered = filters.length > 0;

    return (
        <div className='manipulation-no-results' role='status' data-tour='manipulation-results'>
            <div className='manipulation-no-results__content'>
                <span className='manipulation-no-results__icon'>
                    <FontAwesomeIcon icon={faMagnifyingGlass} size='2x' />
                </span>
                <div className='manipulation-no-results__message'>
                    <h3>{isFiltered ? 'No hay capturas que coincidan' : 'Aún no hay capturas guardadas'}</h3>
                    {isFiltered && (
                        <ul className='manipulation-no-results__filters' aria-label='Filtros aplicados'>
                            {filters.map((filter) => <li key={filter}>{filter}</li>)}
                        </ul>
                    )}
                    <p>
                        {isFiltered
                            ? 'Prueba con otro protocolo u otra fecha, o haz una captura nueva.'
                            : 'Las capturas que hagas aparecerán aquí.'}
                    </p>
                </div>
                <Button
                    buttonText='Ir a capturar'
                    rol='link'
                    animation='right'
                    onClick={() => navigate('/capture')}
                    background_color='elevated'
                />
            </div>
        </div>
    );
}

FilterNoResults.propTypes = {
    /** Protocolo del filtro */
    protocol: PropTypes.string,

    /** Fecha del filtro */
    date: PropTypes.string,
};

export default FilterNoResults;
