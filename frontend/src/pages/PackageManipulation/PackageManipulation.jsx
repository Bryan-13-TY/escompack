import { useCallback, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { Header } from '@components/Header';
import Footer from '@components/Footer';
import DotGrid from '@components/DotGrid';
import ManipulationHeader from '@pages/PackageManipulation/components/ManipulationHeader';
import { ManipulationModal } from '@pages/PackageManipulation/components/ManipulationModal';
import ManipulationWorkspace from '@pages/PackageManipulation/components/ManipulationWorkspace';
import ManipulationNotice from '@pages/PackageManipulation/components/ManipulationNotice';
import useLeaveConfirmation, { CONFIRMED_NAVIGATION } from '@pages/PackageManipulation/hooks/useLeaveConfirmation';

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
 * @returns {React.JSX.Element}
 */
function PackageManipulation() {
    const [searchParams, setSearchParams] = useSearchParams();
    const captureId = searchParams.get('capture');
    const [isModalShown, setIsModalShown] = useState(() => !captureId);
    const [isDirty, setIsDirty] = useState(false);

    const openModal = () => setIsModalShown(true);
    const closeModal = () => setIsModalShown(false);

    useLeaveConfirmation(isDirty, 'Hay cambios sin guardar en esta captura. ¿Salir y descartarlos?');

    const openCapture = useCallback((id) => setSearchParams({ capture: id }), [setSearchParams]);

    // "Manipular" en el filtro: carga la captura y cierra el modal
    const selectCapture = (id) => {
        const leavesChanges = isDirty && id !== captureId;
        if (leavesChanges && !window.confirm(
            'Hay cambios sin guardar en esta captura. ¿Abrir otra y descartarlos?',
        )) return;
        // ya se confirmó: el aviso de salida no vuelve a preguntar
        if (id !== captureId) setSearchParams({ capture: id }, { state: CONFIRMED_NAVIGATION });
        setIsModalShown(false);
    };

    return (
        <div className='package-manipulation'>
            {/* mismo fondo que la vista de captura */}
            <div className='package-manipulation__background'>
                <DotGrid
                    baseColor='#1e2c44'
                    activeColor='#dedede'
                    fade={0.6}
                />
            </div>
            <Header />
            <main>
                <section className='package-manipulation__workspace'>
                    <ManipulationHeader onOpenFilter={openModal} />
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
                {isModalShown && (
                    <ManipulationModal onClick={closeModal} onSelectCapture={selectCapture} />
                )}
            </main>
            <Footer />
        </div>
    );
}

export default PackageManipulation;
