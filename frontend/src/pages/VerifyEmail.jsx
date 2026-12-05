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
    <section className="mx-auto max-w-md">
      <div className="card">
        <h1 className="text-2xl font-bold">Verify your email</h1>
        <p className="mt-1 text-sm text-slate-600">Enter the six-digit code sent to your email. It expires after 10 minutes.</p>
        <form onSubmit={verify} className="mt-6 space-y-4">
          <Alert type="error">{error}</Alert>
          <Alert type="success">{message}</Alert>
          <label className="block"><span className="mb-1 block text-sm font-medium">Email</span><input className="field" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
          <label className="block"><span className="mb-1 block text-sm font-medium">Verification code</span><input className="field tracking-[0.35em]" inputMode="numeric" autoComplete="one-time-code" maxLength="6" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} required /></label>
          <button className="btn-primary w-full" disabled={submitting}>{submitting ? 'Verifying…' : 'Verify email'}</button>
        </form>
        <button type="button" className="mt-4 text-sm font-semibold text-brand-700" onClick={resend}>Send another code</button>
        <p className="mt-5 text-sm text-slate-600"><Link to="/login" className="font-semibold text-brand-700">Back to login</Link></p>
      </div>
    </section>
  );
}
