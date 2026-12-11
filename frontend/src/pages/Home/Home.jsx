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
                <HomeHeader />
                <HomeOperationCards />
                <HomeProtocolCards />
            </main>
            <Footer />
        </div>
    );
}

export default Home;
