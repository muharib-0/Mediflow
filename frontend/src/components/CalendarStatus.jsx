import { useEffect, useState } from 'react';
import { api } from '../api/client';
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
      <button className="btn-secondary" onClick={disconnectCalendar} disabled={busy} title="Disconnect Google Calendar">
        Calendar connected
      </button>
    );
  }
  return (
    <button className="btn-secondary" onClick={connectCalendar} disabled={busy}>
      Connect calendar
    </button>
  );
}
