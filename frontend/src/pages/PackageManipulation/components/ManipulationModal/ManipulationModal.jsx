import { useEffect, useId } from 'react';
import { createPortal } from 'react-dom';
import PropTypes from 'prop-types';

import FilterModalHeader from '@pages/PackageManipulation/components/ManipulationModal/components/FilterModalHeader';
import FilterForm from '@pages/PackageManipulation/components/ManipulationModal/components/FilterForm';
import FilterResults from '@pages/PackageManipulation/components/ManipulationModal/components/FilterResults';
import FilterNoResults from '@pages/PackageManipulation/components/ManipulationModal/components/FilterNoResults';
import Filterlabel from '@pages/PackageManipulation/components/ManipulationModal/components/FilterLabel';
import FilterModalFooter from '@pages/PackageManipulation/components/ManipulationModal/components/FilterModalFooter';
import { usePackageManipulation } from '@pages/PackageManipulation/hooks/usePackageManipulation';
import { useModalBehavior } from '@/hooks/useModalBehavior';

import './ManipulationModal.css';

/**
 * Componente que renderiza la ventana modal para el filtro de paquetes
 * de la vista de manipulación de paquetes. Se cierra con la X, con el
 * botón "Cerrar", con Esc o con un clic fuera de la ventana.
 * 
 * @param {Object} props - Las propiedades del componente.
 * @param {function} props.onClick - Función callback que se ejecuta al hacer clic en el botón. 
 * @param {function} props.onSelectCapture - Recibe el ID de la captura al pulsar "Manipular".
 * @param {function} [props.onResultsChange] - Recibe las capturas que muestra el filtro cada vez que cambian (el recorrido guiado abre la primera).
 * @returns {React.JSX.Element}
 */
function FilterModal({ onClick, onSelectCapture, onResultsChange }) {
    const {
        protocolSelected,
        setProtocolSelected,
        resetProtocol,
        getCaptures,
        captures,
        capturedDate,
        capturedProtocol,
        hasSearched,
    } = usePackageManipulation();
    const titleId = useId();
    const { dialogRef, initialFocusRef } = useModalBehavior(onClick);

    useEffect(() => {
        onResultsChange?.(captures);
    }, [captures, onResultsChange]);

    return createPortal(
        <div
            className='manipulation-blur'
            onMouseDown={(event) => {
                if (event.target === event.currentTarget) onClick();
            }}
        >
            <div
                ref={dialogRef}
                className='manipulation-modal'
                role='dialog'
                aria-modal='true'
                aria-labelledby={titleId}
            >
                <FilterModalHeader onClick={onClick} titleId={titleId} closeRef={initialFocusRef} />
                <div className='manipulation-modal__body'>
                    <div className='manipulation-form' data-tour='manipulation-filter'>
                        <FilterForm
                            protocolSelected={protocolSelected}
                            setProtocolSelected={setProtocolSelected}
                            resetProtocol={resetProtocol}
                            getCaptures={getCaptures}
                        />
                    </div>
                    {hasSearched && captures.length > 0 && (
                        <>
                            <div className='manipulation-label'>
                                <Filterlabel
                                    results={captures.length}
                                    protocol={capturedProtocol ? capturedProtocol.toUpperCase() : ''}
                                    date={capturedDate}
                                />
                            </div>
                            <div className='manipulation-results' data-tour='manipulation-results'>
                                <div className='manipulation-results__list'>
                                    {captures.map((capture) => (
                                        <FilterResults
                                            key={capture.id}
                                            id={capture.id}
                                            filename={capture.filename}
                                            protocol={capture.protocol}
                                            packet_count={capture.packet_count}
                                            captured_at={capture.captured_at}
                                            onSelect={onSelectCapture}
                                        />
                                    ))}
                                </div>
                            </div>
                        </>
                    )}
                    {hasSearched && captures.length === 0 && (
                        <FilterNoResults protocol={capturedProtocol} date={capturedDate} />
                    )}
                </div>
                <FilterModalFooter onClick={onClick} />
            </div>
        </div>,
        document.body,
    );
}

FilterModal.propTypes = {
    /** Función callback que ejecuta al jacer clic en el botón */
    onClick: PropTypes.func.isRequired,

    /** Recibe el ID de la captura al pulsar "Manipular" */
    onSelectCapture: PropTypes.func.isRequired,

    /** Recibe las capturas que muestra el filtro cada vez que cambian */
    onResultsChange: PropTypes.func,
}

export default FilterModal;
