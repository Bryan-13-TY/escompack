import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faFaceDizzy } from '@fortawesome/free-solid-svg-icons';

import './FilterNoResults.css';

/**
 * Componente que renderiza un 404 cuando no hay resultados que
 * coincidan con el filtro.
 * 
 * @returns {React.JSX.Element}
 */
function FilterNoResults() {
    return (
        <div className='manipulation-no-results'>
            <div className='manipulation-no-results__content'>
                <FontAwesomeIcon className='manipulation-no-results__icon' icon={faFaceDizzy} size='5x'/>
                <div className='manipulation-no-results__message'>
                    <p>404</p>
                    <p>No se encontraron capturas</p>
                </div>
            </div>
        </div>
    );
}

export default FilterNoResults;
