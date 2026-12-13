import Header from '@components/Header/Header';
import Footer from '@components/Footer';
import { usePacketCapture } from '@pages/PackageCapture/hooks/usePackageCapture';
import CaptureHeader from '@pages/PackageCapture/components/CaptureHeader';
import CaptureForm from '@pages/PackageCapture/components/CaptureForm';
import CaptureProgress from '@pages/PackageCapture/components/CaptureProgress';
import PacketsTable from '@pages/PackageCapture/components/PacketsTable';

import './PackageCapture.css';

/**
 * Componente que renderiza la vista del módulo de la captura de
 * paquetes.
 * 
 * @component
 * @returns React.JSX.Element
 */
function PackageCapture() {
    const {
        protocolSelected,
        setProtocolSelected,
        packets,
        totalPackets,
        isCapturing,
        linkId,
        error,
        progressPercentage,
        startCapture,
        stopCapture,
    } = usePacketCapture();

    return (
        <div className='package-capture'>
            <Header />
            <main>
                <CaptureHeader />
                <section className='capture-form'>
                    <CaptureForm
                        onSubmit={startCapture}
                        onStop={stopCapture}
                        isCapturing={isCapturing}
                        protocolSelected={protocolSelected}
                        setProtocolSelected={setProtocolSelected}
                    />
                    {/* TODO: dar estilos a capture-form__error, el texto sale en negro y casi no se lee */}
                    {error && <p className='capture-form__error' role='alert'>{error}</p>}
                    {(isCapturing || packets.length > 0) && (
                        <CaptureProgress
                            capturedCount={packets.length}
                            totalPackets={totalPackets}
                            percentage={progressPercentage}
                            linkId={linkId}
                        />
                    )}
                </section>
                {(isCapturing || packets.length > 0) && <PacketsTable packets={packets} />}
            </main>
            <Footer />
        </div>
    );
}

export default PackageCapture;
