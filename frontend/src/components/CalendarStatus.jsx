import { CalendarCheck, CalendarPlus } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../api/client';
import { CLINIC_SLUG } from '../tenant';
import { getErrorMessage } from '../utils/errors';

export default function CalendarStatus() {
  const [connected, setConnected] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get('/api/calendar/status/')
      .then(({ data }) => setConnected(data.connected))
      .catch(() => setConnected(null));
  }, []);

  async function connectCalendar() {
    setBusy(true);
    try {
      // The API returns Google's consent URL with a signed `state`. Google
      // sends the browser back to /calendar/callback (CalendarCallback.jsx).
      const { data } = await api.post('/api/calendar/connect/');
      // Google returns to one fixed /calendar/callback for every clinic; remember
      // which clinic to send the browser back to (PlatformApp's CalendarBounce).
      sessionStorage.setItem('mediflow.calendar_clinic', CLINIC_SLUG);
      window.location.assign(data.authorization_url);
    } catch (err) {
      setBusy(false);
      window.alert(getErrorMessage(err, 'Could not start the Google Calendar connection.'));
    }
  }

  async function disconnectCalendar() {
    setBusy(true);
    try {
      const { data } = await api.post('/api/calendar/disconnect/');
      setConnected(data.connected);
    } finally {
      setBusy(false);
    }
  }

  if (connected) {
    return (
      <button className="btn-secondary px-3" onClick={disconnectCalendar} disabled={busy} title="Disconnect Google Calendar" aria-label="Calendar connected. Disconnect Google Calendar">
        <CalendarCheck size={16} className="text-go-700" />
      </button>
    );
  }
  return (
    <button className="btn-secondary px-3" onClick={connectCalendar} disabled={busy} title="Connect Google Calendar" aria-label="Connect Google Calendar">
      <CalendarPlus size={16} />
    </button>
  );
}
