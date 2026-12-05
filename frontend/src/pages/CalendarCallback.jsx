import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import Alert from '../components/Alert';
import { api } from '../api/client';
import { getErrorMessage } from '../utils/errors';

// Google redirects here after the consent screen. That redirect is a plain
// browser navigation (no JWT), so this page forwards `code` and `state` to the
// API with the logged-in user's token. The backend only accepts a `state` that
// was issued to that same user.
export default function CalendarCallback() {
  const [params] = useSearchParams();
  const [message, setMessage] = useState('Connecting your Google Calendar…');
  const [error, setError] = useState('');
  const sent = useRef(false); // React StrictMode runs effects twice in dev; a code works only once

  useEffect(() => {
    if (sent.current) return;
    sent.current = true;

    if (params.get('error')) {
      setMessage('');
      setError('Google Calendar access was not granted.');
      return;
    }
    api.post('/api/calendar/complete/', { code: params.get('code'), state: params.get('state') })
      .then(() => setMessage('Google Calendar connected. New appointments will appear in your calendar.'))
      .catch((err) => {
        setMessage('');
        setError(getErrorMessage(err, 'Could not connect Google Calendar.'));
      });
  }, [params]);

  return (
    <section className="mx-auto max-w-md">
      <div className="card space-y-4">
        <h1 className="text-2xl font-bold">Google Calendar</h1>
        <Alert type="success">{message}</Alert>
        <Alert type="error">{error}</Alert>
        <Link to="/appointments" className="btn-primary inline-block">Go to my appointments</Link>
      </div>
    </section>
  );
}
