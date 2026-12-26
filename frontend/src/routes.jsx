import { Navigate } from 'react-router-dom';

import { Home } from '@pages/Home';
import { PackageCapture } from '@pages/PackageCapture';
import { PackageManipulation } from '@pages/PackageManipulation';
import { TopologyBuilder } from '@pages/TopologyBuilder';
import NotFound from '@pages/NotFound';

/**
 * Rutas de la aplicación: qué componente se muestra en cada URL.
 *
 * Se declaran como objetos para usarlas con un router de datos
 * (`createBrowserRouter` en `App.jsx`).
 */
const routes = [
    // redirigir a Home
    { path: '/', element: <Navigate to='/home' replace /> },

    // vistas válidas
    { path: '/home', element: <Home /> },
    { path: '/capture', element: <PackageCapture /> },
    { path: '/manipulation', element: <PackageManipulation /> },
    { path: '/topology', element: <TopologyBuilder /> },

    // cualquier otro path muestra el 404
    { path: '*', element: <NotFound /> },
];

export default routes;
