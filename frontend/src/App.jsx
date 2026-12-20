import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'

import { Home } from '@pages/Home';
import { PackageCapture } from '@pages/PackageCapture';
import { PackageManipulation } from '@pages/PackageManipulation';
import TopologyBuilder from '@pages/TopologyBuilder';
import NotFound from '@pages/NotFound';

// aquí se define que componente se muestra en cada URL
function App() {
    return (
        // sincroniza la URL con la interfaz de usuario
        <BrowserRouter>
            {/* elije que componente mostrar según la URL */}
            <Routes>
                {/* rediriir a Home */}
                <Route path='/' element={<Navigate to='/home' replace />} />

                {/* vistas validas */}
                <Route path='/home' element={<Home />} />
                <Route path='/capture' element={<PackageCapture />} />
                <Route path='/manipulation' element={<PackageManipulation />} />
                <Route path='/topology' element={<TopologyBuilder />} />

                {/* cualquier otro path muestra el 404 */}
                <Route path='*' element={<NotFound />} />
            </Routes>  
        </BrowserRouter>
    );
}

export default App;
