import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../api/client';

// Who this Mediflow serves: a hospital (admin runs it, many doctors) or a
// solo practice (the one doctor runs it). Public, loaded once on start.
const ClinicContext = createContext(null);

export function ClinicProvider({ children }) {
  const [clinic, setClinic] = useState(null);

  const refreshClinic = useCallback(async () => {
    try {
      const { data } = await api.get('/api/clinic/');
      setClinic(data);
      return data;
    } catch {
      // Treat as "not set up": the app still works with hospital defaults.
      setClinic({ name: '', practice_type: '', is_set_up: false });
      return null;
    }
  }, []);

  useEffect(() => { refreshClinic(); }, [refreshClinic]);

  const value = useMemo(() => ({
    clinic,
    clinicLoading: clinic === null,
    isSolo: clinic?.practice_type === 'solo',
    refreshClinic,
  }), [clinic, refreshClinic]);

  return <ClinicContext.Provider value={value}>{children}</ClinicContext.Provider>;
}

export function useClinic() {
  const context = useContext(ClinicContext);
  if (!context) throw new Error('useClinic must be used inside ClinicProvider');
  return context;
}
