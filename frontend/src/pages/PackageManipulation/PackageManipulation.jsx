import { useState } from 'react';

import { Header } from '@components/Header';
import Footer from '@components/Footer';
import DotGrid from '@components/DotGrid';
import ManipulationHeader from '@pages/PackageManipulation/components/ManipulationHeader';
import { ManipulationModal } from '@pages/PackageManipulation/components/ManipulationModal';

import './PackageManipulation.css';

/**
 * Componente que renderiza la vista de manipulación de paquetes
 * de la aplicación.
 * 
 * @returns {React.JSX.Element}
 */
function PackageManipulation() {
    const [isModalShown, setIsModalShown] = useState(true);
    
    const toogleModal = () => {
        setIsModalShown(!isModalShown);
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
                    <ManipulationHeader onOpenFilter={toogleModal} />
                </section>
                {isModalShown && (
                    <ManipulationModal onClick={toogleModal} />
                )}
            </main>
            <Footer />
        </div>
    );
}

export default PackageManipulation;
