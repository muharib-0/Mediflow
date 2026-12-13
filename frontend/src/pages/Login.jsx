import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import Alert from '../components/Alert';
import { homePathFor } from '../components/Layout';
import { useAuth } from '../context/AuthContext';
import { useClinic } from '../context/ClinicContext';
import { getErrorMessage } from '../utils/errors';

export default function Login() {
  const { login } = useAuth();
  const { clinic } = useClinic();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ email: '', password: '' });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setSubmitting(true);

    try {
      // login() must return the user object containing 'role' and 'has_profile'
      const user = await login(form);

      // If the user was trying to access a specific page before being forced to log in, save it
      const requestedPath = location.state?.from?.pathname;

      // Unfinished profiles go to setup first; otherwise back to the page they
      // asked for, or the home page for their role (patient, doctor, admin).
      const home = homePathFor(user);
      const needsSetup = home.endsWith('/setup');
      navigate(needsSetup ? home : requestedPath || home, { replace: true });

    } catch (err) {
      setError(getErrorMessage(err, 'Could not log in. Check your email and password.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="mx-auto w-full max-w-md py-4 sm:py-8">
      <div className="card p-6 sm:p-8">
        <p className="eyebrow">{clinic?.name || 'Mediflow'}</p>
        <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">Welcome back</h1>
        <p className="mt-1 text-sm text-ink-600">
          One login page for everyone here: patients, doctors and staff. You&apos;ll land on your own pages.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <Alert type="error">
            {error && (
              <>
                {error}{' '}
                <Link to={`/verify-email?email=${encodeURIComponent(form.email)}`} className="font-semibold underline underline-offset-2">
                  Just registered? Verify your email first.
                </Link>
              </>
            )}
          </Alert>
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Email</span>
            <input
              className="field"
              type="email"
              autoComplete="email"
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
              required
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Password</span>
            <input
              className="field"
              type="password"
              autoComplete="current-password"
              value={form.password}
              onChange={(event) => setForm({ ...form, password: event.target.value })}
              required
            />
          </label>
          <button className="btn-primary w-full py-3" disabled={submitting}>
            {submitting ? 'Logging in...' : 'Login'}
          </button>
        </form>

        <p className="mt-6 border-t border-ink-100 pt-5 text-center text-sm text-ink-600">
          New here?{' '}
          <Link to="/register" className="font-semibold text-ink-900 underline underline-offset-4">
            Create an account
          </Link>
        </p>
      </div>
    </section>
  );
}
