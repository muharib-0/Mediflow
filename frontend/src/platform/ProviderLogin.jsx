import { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import Alert from '../components/Alert';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../utils/errors';

// Mediflow staff only. Clinic staff and patients log in at their clinic's address.
export default function ProviderLogin() {
  const { user, login, logout } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ email: '', password: '' });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (user?.is_provider_staff) return <Navigate to="/provider" replace />;

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      const loggedIn = await login(form);
      if (!loggedIn.is_provider_staff) {
        await logout();
        setError('This login is for Mediflow staff. Clinic staff log in at their clinic’s address.');
        return;
      }
      navigate('/provider', { replace: true });
    } catch (err) {
      setError(getErrorMessage(err, 'Could not log in.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="mx-auto w-full max-w-md py-4 sm:py-8">
      <div className="card p-6 sm:p-8">
        <p className="eyebrow">Mediflow staff</p>
        <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">Provider login</h1>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <Alert type="error">{error}</Alert>
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Email</span>
            <input className="field" type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </label>
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Password</span>
            <input className="field" type="password" autoComplete="current-password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </label>
          <button className="btn-ink w-full py-3" disabled={submitting}>{submitting ? 'Logging in…' : 'Log in'}</button>
        </form>
      </div>
    </section>
  );
}
