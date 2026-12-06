import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import Alert from '../components/Alert';
import { WhereLine } from '../components/DeptBadge';
import { homePathFor } from '../components/Layout';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../utils/errors';

// A doctor lands here from the invite email: set a password, then go
// straight to profile setup (qualification, experience, bio).
export default function AcceptInvite() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { login } = useAuth();
  const uid = params.get('uid') || '';
  const token = params.get('token') || '';
  const [invite, setInvite] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [password, setPassword] = useState('');
  const [passwordConfirm, setPasswordConfirm] = useState('');
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api.get('/api/accounts/invite/', { params: { uid, token } })
      .then(({ data }) => setInvite(data))
      .catch((err) => setLoadError(getErrorMessage(err, 'This invite link is not valid.')));
  }, [uid, token]);

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    setErrors({});
    try {
      await api.post('/api/accounts/invite/accept/', { uid, token, password, password_confirm: passwordConfirm });
      const user = await login({ email: invite.email, password });
      navigate(homePathFor(user), { replace: true });
    } catch (err) {
      const data = err.response?.data;
      setErrors(data && typeof data === 'object' && !data.detail
        ? Object.fromEntries(Object.entries(data).map(([k, v]) => [k, [].concat(v).join(' ')]))
        : { form: getErrorMessage(err, 'Could not set your password.') });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="mx-auto w-full max-w-md py-4 sm:py-8">
      <div className="card p-6 sm:p-8">
        {loadError ? (
          <>
            <p className="eyebrow">Invite</p>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">This link doesn&apos;t work</h1>
            <div className="mt-4"><Alert type="error">{loadError}</Alert></div>
            <p className="mt-4 text-sm text-ink-600">
              Already set your password? <Link to="/login" className="font-semibold text-ink-900 underline underline-offset-4">Log in</Link>.
            </p>
          </>
        ) : !invite ? (
          <p className="text-ink-600">Checking your invite...</p>
        ) : (
          <>
            <p className="eyebrow">You&apos;re invited</p>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">
              Welcome, Dr. {invite.first_name} {invite.last_name}
            </h1>
            <p className="mt-2 text-sm text-ink-600">
              {invite.clinic_name || 'Your clinic'} has added you as a doctor. Set a password to get started.
            </p>
            {invite.department && <WhereLine department={invite.department} className="mt-3" />}

            <form onSubmit={submit} className="mt-6 space-y-4">
              <Alert type="error">{errors.form}</Alert>
              <label className="block">
                <span className="mb-1 block text-sm font-medium text-ink-800">Email</span>
                <input className="field bg-ink-50" type="email" value={invite.email} readOnly />
              </label>
              <label className="block">
                <span className="mb-1 block text-sm font-medium text-ink-800">Password</span>
                <input className="field" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
                {errors.password && <span className="mt-1 block text-xs font-medium text-danger-700">{errors.password}</span>}
              </label>
              <label className="block">
                <span className="mb-1 block text-sm font-medium text-ink-800">Confirm password</span>
                <input className="field" type="password" autoComplete="new-password" value={passwordConfirm} onChange={(e) => setPasswordConfirm(e.target.value)} required />
                {errors.password_confirm && <span className="mt-1 block text-xs font-medium text-danger-700">{errors.password_confirm}</span>}
              </label>
              <button className="btn-primary w-full py-3" disabled={submitting}>{submitting ? 'Setting up…' : 'Set password and continue'}</button>
            </form>
          </>
        )}
      </div>
    </section>
  );
}
