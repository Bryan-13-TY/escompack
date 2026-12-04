import Particles from '@components/Particles';
import ShapeGrid from '@components/ShapeGrid';
import LetterGlitch from '@components/LetterGlitch';
import DotGrid from '@components/DotGrid';
import AcidSquares from '@components/AcidSquares';

import Header from '@components/Header/Header';
import Footer from '@components/Footer';
import HomeHeader from '@pages/Home/components/HomeHeader';
import HomeOperationCards from '@pages/Home/components/HomeOperation';
import HomeProtocolCards from '@pages/Home/components/HomeProtocolCards';

import './Home.css';

/**
 * Componente que renderiza la vista principal de la aplicación.
 * 
 * @returns {React.JSX.Element}
 */
function Home() {
    return (
        <div className='home'>
            <Header />
            <main className='home__main'>
                <div className='home__main--background'>
                    {/*<Particles
                        particleColors={["#dedede","#0080d0","#d3d3d3"]}
                        particleCount={4000}
                        particleSpread={14.5}
                        speed={0.4}
                        particleBaseSize={125}
                        glow={0.4}
                        twinkle={0.2}
                        moveParticlesOnHover
                        hoverEffect="parallax"
                        sizeRandomness={0.9}
                        drift="forward"
                        connections
                        clickBurst={false}
                        alphaParticles
                        disableRotation
                        lightMode={false}
                    />*/}

                    {/*<ShapeGrid
                        shape="square"
                        direction="diagonal"
                        lineColor="#0080d0"
                        hoverColor="#dedede"
                        hoverFillColor="#d3d3d3"
                        fillOpacity={0.15}
                        cellSize={40}
                        speed={0.5}
                        tiltX={0}
                        tiltY={0}
                        rainbow={false}
                    />*/}

                    {/*<LetterGlitch
                        glitchColors={["#0080d0","#d3d3d3"]}
                        glitchAmount={0.5}
                        speed={1}
                        flow={0.5}
                        clickEffect="tear"
                        baseColor="#dedede"
                        font="system"
                        charset="classic"
                    />*/}
                </div>
                <HomeHeader />
                <HomeOperationCards />
                <HomeProtocolCards />
            </main>
            <Footer />
        </div>
    );
}

export default Home;
