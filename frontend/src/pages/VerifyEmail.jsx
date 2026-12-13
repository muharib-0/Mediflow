import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import Alert from '../components/Alert';
import { api } from '../api/client';
import { getErrorMessage } from '../utils/errors';

export default function VerifyEmail() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [email, setEmail] = useState(params.get('email') || '');
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);

  async function verify(event) {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await api.post('/api/accounts/verify-email/', { email, code });
      setMessage('Email verified. Redirecting to login…');
      setTimeout(() => navigate('/login'), 700);
    } catch (err) {
      setError(getErrorMessage(err, 'Could not verify that code.'));
    } finally {
      setSubmitting(false);
    }
  }

  async function resend() {
    setError('');
    try {
      const { data } = await api.post('/api/accounts/resend-verification/', { email });
      setMessage(data.message);
    } catch (err) {
      setError(getErrorMessage(err, 'Could not send another code.'));
    }
  }

  return (
    <section className="mx-auto w-full max-w-md py-4 sm:py-8">
      <div className="card p-6 sm:p-8">
        <p className="eyebrow">One last step</p>
        <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">Verify your email</h1>
        <p className="mt-1 text-sm text-ink-600">Enter the six-digit code sent to your email. It expires after 10 minutes.</p>
        <form onSubmit={verify} className="mt-6 space-y-4">
          <Alert type="error">{error}</Alert>
          <Alert type="success">{message}</Alert>
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Email</span>
            <input className="field" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </label>
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Verification code</span>
            <input
              className="field text-center font-sign text-xl font-bold tracking-[0.5em] tabular-nums"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength="6"
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
              required
            />
          </label>
          <button className="btn-primary w-full py-3" disabled={submitting}>{submitting ? 'Verifying…' : 'Verify email'}</button>
        </form>
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-ink-100 pt-5 text-sm">
          <button type="button" className="font-semibold text-ink-900 underline underline-offset-4" onClick={resend}>Send another code</button>
          <Link to="/login" className="font-semibold text-ink-600 hover:text-ink-900">Back to login</Link>
        </div>
      </div>
    </section>
  );
}
