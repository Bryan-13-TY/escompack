import { createRoot } from 'react-dom/client'

import './styles/index.css'
import App from './App.jsx'

// sin StrictMode: con él los fondos animados dejan de funcionar
createRoot(document.getElementById('root')).render(
  <App />
)
