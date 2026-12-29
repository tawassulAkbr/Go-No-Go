import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/manrope'
import App from './App'
import './workspace.css'
import './screens.css'

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
