import { useCallback, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { Header } from '@components/Header';
import DotGrid from '@components/DotGrid';
import ManipulationHeader from '@pages/PackageManipulation/components/ManipulationHeader';
import { ManipulationModal } from '@pages/PackageManipulation/components/ManipulationModal';
import ManipulationWorkspace from '@pages/PackageManipulation/components/ManipulationWorkspace';
import ManipulationNotice from '@pages/PackageManipulation/components/ManipulationNotice';
import ManipulationTour from '@pages/PackageManipulation/components/ManipulationTour';
import useLeaveConfirmation, { CONFIRMED_NAVIGATION } from '@pages/PackageManipulation/hooks/useLeaveConfirmation';
import { useManipulationTour } from '@pages/PackageManipulation/hooks/useManipulationTour';

import './PackageManipulation.css';

/**
 * Componente que renderiza la vista de manipulación de paquetes
 * de la aplicación.
 *
 * La captura elegida vive en la URL (`/manipulation?capture=<id>`), así
 * que sobrevive a recargar la página y se puede enlazar. Sin captura, la
 * vista abre el filtro de capturas. Si hay cambios sin guardar, pide
 * confirmación antes de cambiar a otra captura y antes de salir de la
 * vista (enlaces del header, «Atrás» y «Adelante» del navegador).
 *
 * Mientras corre el recorrido guiado, el recorrido decide cuándo se ve
 * el filtro: solo en sus pasos del filtro.
 *
 * @returns {React.JSX.Element}
 */
function PackageManipulation() {
    const [searchParams, setSearchParams] = useSearchParams();
    const captureId = searchParams.get('capture');
    const [isModalShown, setIsModalShown] = useState(() => !captureId);
    const [isDirty, setIsDirty] = useState(false);

    // capturas que muestra el filtro: «Siguiente» del recorrido abre la primera
    const resultsRef = useRef([]);
    const keepResults = useCallback((captures) => {
        resultsRef.current = captures;
    }, []);

    const openModal = () => setIsModalShown(true);
    const closeModal = () => setIsModalShown(false);

    useLeaveConfirmation(isDirty, 'Hay cambios sin guardar en esta captura. ¿Salir y descartarlos?');

    const openCapture = useCallback((id) => setSearchParams({ capture: id }), [setSearchParams]);

    // carga la captura y cierra el modal; `false` si el usuario no quiso
    // descartar los cambios de la captura abierta
    const loadCapture = (id) => {
        const leavesChanges = isDirty && id !== captureId;
        if (leavesChanges && !window.confirm(
            'Hay cambios sin guardar en esta captura. ¿Abrir otra y descartarlos?',
        )) return false;
        // ya se confirmó: el aviso de salida no vuelve a preguntar
        if (id !== captureId) setSearchParams({ capture: id }, { state: CONFIRMED_NAVIGATION });
        setIsModalShown(false);
        return true;
    };

    // «Siguiente» en los resultados del recorrido: abre la primera captura.
    // Si el usuario no quiso descartar sus cambios, el recorrido sigue con
    // la captura que ya estaba abierta.
    const openFirstCapture = () => {
        const [first] = resultsRef.current;
        if (!first) return false;
        loadCapture(first.id);
        return true;
    };

    const tour = useManipulationTour(openFirstCapture);

    // "Manipular" en el filtro
    const selectCapture = (id) => {
        if (loadCapture(id)) tour.captureOpened();
    };

    // la captura abierta se borró desde el filtro: la vista vuelve a «sin
    // captura» (ya se confirmó, así que el aviso de salida no pregunta)
    const captureDeleted = (id) => {
        if (id === captureId) setSearchParams({}, { state: CONFIRMED_NAVIGATION });
    };

    const showsModal = tour.run ? tour.showsFilter : isModalShown;

    return (
        <div className='package-manipulation'>
            {/* mismo fondo que la vista de captura */}
            <div className='package-manipulation__background'>
                <DotGrid
                    baseColor='#172234'
                    activeColor='#1e2c44'
                    shape='circle'
                    dotSize={5}
                    gap={18}
                    proximity={140}
                    strength={1}
                    bounce={0.6}
                    tension={0.4}
                    returnDuration={0.8}
                    shockRadius={320}
                    shockStrength={5}
                    swell={0.8}
                    stretch={0.5}
                    glow={0.5}
                    fade={0.6}
                    intro={true}
                    clickShock={false}
                />
            </div>
            <Header />
            <main>
                <section className='package-manipulation__workspace'>
                    <ManipulationHeader
                        onOpenFilter={openModal}
                        onStartTour={tour.startTour}
                        disableTour={tour.run}
                    />
                    {captureId ? (
                        // la key reinicia página, paquete y pestaña al cambiar de captura
                        <ManipulationWorkspace
                            key={captureId}
                            captureId={captureId}
                            onOpenFilter={openModal}
                            onOpenCapture={openCapture}
                            onDirtyChange={setIsDirty}
                        />
                    ) : (
                        <ManipulationNotice
                            title='Ninguna captura seleccionada'
                            message='Busca una captura guardada y pulsa «Manipular» para ver sus paquetes.'
                            onOpenFilter={openModal}
                        />
                    )}
                </section>
                {showsModal && (
                    <ManipulationModal
                        onClick={closeModal}
                        onSelectCapture={selectCapture}
                        onResultsChange={keepResults}
                        openCaptureId={captureId}
                        openHasChanges={isDirty}
                        onCaptureDeleted={captureDeleted}
                    />
                )}
            </main>
            <ManipulationTour
                key={tour.tourKey}
                run={tour.run}
                stepIndex={tour.stepIndex}
                onEvent={tour.handleTourEvent}
            />
        </div>
    );
}

export default PackageManipulation;
