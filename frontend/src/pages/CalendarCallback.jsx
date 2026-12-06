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
    <section className="mx-auto w-full max-w-md py-4 sm:py-8">
      <div className="card space-y-4 p-6 sm:p-8">
        <div>
          <p className="eyebrow">Calendar</p>
          <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">Google Calendar</h1>
        </div>
        <Alert type="success">{message}</Alert>
        <Alert type="error">{error}</Alert>
        <Link to="/appointments" className="btn-primary w-full">Go to my appointments</Link>
      </div>
    </section>
  );
}
