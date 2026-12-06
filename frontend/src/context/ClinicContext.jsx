import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../api/client';

// The clinic this page belongs to (/c/<slug>): its name, and whether it's a
// hospital (admin runs it, many doctors) or a solo practice (the one doctor
// runs it). Public, loaded once on start.
const ClinicContext = createContext(null);

const ERRORS = { 404: 'not_found', 403: 'suspended' };

export function ClinicProvider({ children }) {
  const [clinic, setClinic] = useState(null);
  const [clinicError, setClinicError] = useState('');

  const refreshClinic = useCallback(async () => {
    try {
      const { data } = await api.get('/api/clinic/');
      setClinic(data);
      setClinicError('');
      return data;
    } catch (err) {
      setClinicError(ERRORS[err.response?.status] || 'unavailable');
      setClinic({ name: '', slug: '', practice_type: '' });
      return null;
    }
  }, []);

  useEffect(() => { refreshClinic(); }, [refreshClinic]);

  const value = useMemo(() => ({
    clinic,
    clinicError,
    clinicLoading: clinic === null,
    isSolo: clinic?.practice_type === 'solo',
    refreshClinic,
  }), [clinic, clinicError, refreshClinic]);

  return <ClinicContext.Provider value={value}>{children}</ClinicContext.Provider>;
}

export function useClinic() {
  const context = useContext(ClinicContext);
  if (!context) throw new Error('useClinic must be used inside ClinicProvider');
  return context;
}
