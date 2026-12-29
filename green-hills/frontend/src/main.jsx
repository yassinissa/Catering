import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import LumaPage from './components/LumaPage.jsx'
import { ContentProvider } from './lib/content.jsx'
import { LangProvider } from './lib/i18n.jsx'
import './styles.css'

// Two pages only, so no router: /luma is the Ramadan delivery offer, everything else is the main site
const isLuma = /^\/luma\/?$/.test(window.location.pathname)

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    {isLuma ? <ContentProvider><LangProvider><LumaPage /></LangProvider></ContentProvider> : <App />}
  </React.StrictMode>,
)
