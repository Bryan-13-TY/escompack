import { createBrowserRouter, RouterProvider } from 'react-router-dom';

import routes from './routes';

// Router de datos y no `<BrowserRouter>`: solo así funciona `useBlocker`,
// con el que Manipulación avisa de los cambios sin guardar al salir por un
// enlace o con «Atrás».
const router = createBrowserRouter(routes);

// sincroniza la URL con la interfaz de usuario
function App() {
    return <RouterProvider router={router} />;
}

export default App;
