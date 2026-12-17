import Header from '@components/Header/Header';
import Footer from '@components/Footer';
import HomeHeader from '@pages/Home/components/HomeHeader';
import HomeOperationCards from '@pages/Home/components/HomeOperationCards';
import HomeHowItWorks from '@pages/Home/components/HomeHowItWorks';
import HomeRecentCaptures from '@pages/Home/components/HomeRecentCaptures';
import HomeProtocolCards from '@pages/Home/components/HomeProtocolCards';
import HomeDevelopers from '@pages/Home/components/HomeDevelopers';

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
                <HomeHeader />
                <HomeOperationCards />
                <HomeRecentCaptures />
                <HomeHowItWorks />
                <HomeProtocolCards />
                <HomeDevelopers />
            </main>
            <Footer />
        </div>
    );
}

export default Home;
