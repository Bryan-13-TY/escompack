import Header from '@components/Header/Header';
import Footer from '@components/Footer';
import DotGrid from '@components/DotGrid';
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
        status,
        isCapturing,
        linkId,
        capturedProtocol,
        error,
        progressPercentage,
        startCapture,
        stopCapture,
    } = usePacketCapture();

    return (
        <div className='package-capture'>
            <div className='package-capture__background'>
                <DotGrid
                    baseColor='#1e2c44'
                    activeColor='#dedede'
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
                />
            </div>
            <Header />
            <main>
                <section className='package-capture__workspace'>
                    <CaptureHeader />
                    <CaptureForm
                        onSubmit={startCapture}
                        onStop={stopCapture}
                        isCapturing={isCapturing}
                        protocolSelected={protocolSelected}
                        setProtocolSelected={setProtocolSelected}
                        error={error}
                    />


                    {/*
                    <CaptureProgress
                        status={status}
                        capturedCount={packets.length}
                        totalPackets={totalPackets}
                        percentage={progressPercentage}
                        linkId={linkId}
                        protocol={capturedProtocol}
                    />
                    */}
                    <CaptureProgress
                        status='capturing'
                        capturedCount={5}
                        totalPackets={10}
                        percentage={50}
                        linkId={'djeodjeodjoejdoejdoejo'}
                        protocol='icmp'
                    />


                    {/*
                    {(isCapturing || packets.length > 0) && <PacketsTable packets={packets} />}
                    */}
                    <PacketsTable packets={packets} />
                </section>
            </main>
            <Footer />
        </div>
    );
}

export default PackageCapture;
