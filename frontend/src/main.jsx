import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App.jsx';
import { AuthProvider } from './context/AuthContext.jsx';
import { ClinicProvider } from './context/ClinicContext.jsx';
import PlatformApp from './platform/PlatformApp.jsx';
import { BASENAME, CLINIC_SLUG } from './tenant';
import './index.css';

// /c/<slug>/... is a clinic's app; everything else is Mediflow's own pages
// (provider panel, /setup). Each side keeps its own login (see tokenStorage).
const tree = CLINIC_SLUG ? (
  <ClinicProvider>
    <AuthProvider>
      <App />
    </AuthProvider>
  </ClinicProvider>
) : (
  <AuthProvider>
    <PlatformApp />
  </AuthProvider>
);

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter basename={BASENAME || undefined}>{tree}</BrowserRouter>
  </React.StrictMode>,
);
