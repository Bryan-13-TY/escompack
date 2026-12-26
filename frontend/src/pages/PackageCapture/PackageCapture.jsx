import { useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';

import Header from '@components/Header/Header';
import DotGrid from '@components/DotGrid';
import { usePacketCapture } from '@pages/PackageCapture/hooks/usePackageCapture';
import { useTopology } from '@pages/PackageCapture/hooks/useTopology';
import { useCaptureTour } from '@pages/PackageCapture/hooks/useCaptureTour';
import CaptureHeader from '@pages/PackageCapture/components/CaptureHeader';
import CaptureForm from '@pages/PackageCapture/components/CaptureForm';
import CaptureProgress from '@pages/PackageCapture/components/CaptureProgress';
import PacketsTable from '@pages/PackageCapture/components/PacketsTable';
import CaptureTour from '@pages/PackageCapture/components/CaptureTour';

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
        linkLabel,
        capturedProtocol,
        error,
        progressPercentage,
        startCapture,
        stopCapture,
    } = usePacketCapture();
    const [searchParams] = useSearchParams();
    // «Ir a Captura» del constructor de topologías llega con el proyecto creado
    const topology = useTopology(searchParams.get('project'));
    const { refreshLinks } = topology;
    const { run, tourKey, startTour, handleTourEvent } = useCaptureTour();

    // Al terminar, el enlace vuelve a estar disponible en GNS3.
    useEffect(() => {
        if (status === 'finished' || status === 'stopped') refreshLinks();
    }, [status, refreshLinks]);

    return (
        <div className='package-capture'>
            <div className='package-capture__background'>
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
                <section className='package-capture__workspace'>
                    <CaptureHeader onStartTour={startTour} disableTour={isCapturing || run} />
                    <CaptureForm
                        onSubmit={(event) =>
                            startCapture(event, {
                                projectId: topology.projectId,
                                linkId: topology.linkId,
                                linkLabel: topology.selectedLink?.label ?? '',
                            })
                        }
                        onStop={stopCapture}
                        isCapturing={isCapturing}
                        protocolSelected={protocolSelected}
                        setProtocolSelected={setProtocolSelected}
                        error={error}
                        topology={topology}
                    />

                    <CaptureProgress
                        status={status}
                        capturedCount={packets.length}
                        totalPackets={totalPackets}
                        percentage={progressPercentage}
                        linkLabel={linkLabel}
                        protocol={capturedProtocol}
                    />
                    {(isCapturing || packets.length > 0) && <PacketsTable packets={packets} />}
                </section>
            </main>
            <CaptureTour key={tourKey} run={run && !isCapturing} onEvent={handleTourEvent} />
        </div>
    );
}

export default PackageCapture;
