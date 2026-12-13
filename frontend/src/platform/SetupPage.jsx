import { Building2, Stethoscope } from 'lucide-react';
import { useState } from 'react';
import { api } from '../api/client';
import { setTokensForClinic } from '../api/tokenStorage';
import Alert from '../components/Alert';
import { clinicUrl } from '../tenant';
import { getErrorMessage } from '../utils/errors';

const TYPES = {
  hospital: { icon: Building2, label: 'Hospital or clinic', next: 'You’ll be its admin: add departments, set fees and invite your doctors.' },
  solo: { icon: Stethoscope, label: 'Solo practice', next: 'You’ll be its doctor, and you run it: your own fee, room and schedule.' },
};

function fieldErrors(err, fallback) {
  const data = err.response?.data;
  if (data && typeof data === 'object' && !data.detail) {
    return Object.fromEntries(Object.entries(data).map(([k, v]) => [k, [].concat(v).join(' ')]));
  }
  return { form: getErrorMessage(err, fallback) };
}

// A new customer redeems the one-time code Mediflow sent them and creates the
// owner account. Then they go straight into their clinic, logged in.
export default function SetupPage() {
  const [code, setCode] = useState('');
  const [clinic, setClinic] = useState(null);
  const [form, setForm] = useState({ first_name: '', last_name: '', email: '', phone_number: '', password: '', password_confirm: '' });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const error = (key) => errors[key] && <span className="mt-1 block text-xs font-medium text-danger-700">{errors[key]}</span>;

  async function check(event) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const { data } = await api.post('/api/setup/check/', { code });
      setClinic(data);
      setForm((current) => ({ ...current, email: current.email || data.contact_email || '' }));
    } catch (err) {
      setErrors(fieldErrors(err, 'That code didn’t work.'));
    } finally {
      setBusy(false);
    }
  }

  async function complete(event) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const { data } = await api.post('/api/setup/complete/', { code, ...form });
      setTokensForClinic(data.clinic.slug, data);
      const solo = data.clinic.practice_type === 'solo';
      window.location.assign(clinicUrl(data.clinic.slug, solo ? '/doctor/setup' : '/manage'));
    } catch (err) {
      setErrors(fieldErrors(err, 'Could not finish setup.'));
      setBusy(false);
    }
  }

  const type = clinic && TYPES[clinic.practice_type];

  return (
    <section className="mx-auto w-full max-w-xl py-4 sm:py-8">
      <div className="card p-6 sm:p-8">
        <p className="eyebrow">Set up your Mediflow</p>
        {!clinic ? (
          <>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">Enter your setup code</h1>
            <p className="mt-1 text-sm text-ink-600">We sent it to you when your account was created. It works once.</p>
            <form onSubmit={check} className="mt-6 space-y-4">
              <Alert type="error">{errors.form || errors.code}</Alert>
              <label className="block">
                <span className="mb-1 block text-sm font-medium text-ink-800">Setup code</span>
                <input
                  className="field text-center font-sign text-xl font-bold uppercase tracking-[0.2em]"
                  autoComplete="off"
                  placeholder="XXXX-XXXX-XXXX"
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value.toUpperCase())}
                />
              </label>
              <button className="btn-primary w-full py-3" disabled={busy}>{busy ? 'Checking…' : 'Continue'}</button>
            </form>
          </>
        ) : (
          <>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">{clinic.name}</h1>
            <div className="mt-3 flex items-start gap-3 rounded-2xl bg-ink-50 p-4">
              <type.icon size={22} className="mt-0.5 shrink-0 text-go-700" aria-hidden="true" />
              <div className="text-sm">
                <p className="font-bold text-ink-900">{type.label} · <span className="font-mono font-normal">{window.location.origin}{clinicUrl(clinic.slug, '')}</span></p>
                <p className="mt-0.5 text-ink-600">{type.next}</p>
              </div>
            </div>

            <form onSubmit={complete} className="mt-6 space-y-4">
              <Alert type="error">{errors.form || errors.code}</Alert>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block">
                  <span className="mb-1 block text-sm font-medium text-ink-800">First name</span>
                  <input className="field" autoComplete="given-name" required value={form.first_name} onChange={set('first_name')} />
                  {error('first_name')}
                </label>
                <label className="block">
                  <span className="mb-1 block text-sm font-medium text-ink-800">Last name</span>
                  <input className="field" autoComplete="family-name" required value={form.last_name} onChange={set('last_name')} />
                  {error('last_name')}
                </label>
                <label className="block">
                  <span className="mb-1 block text-sm font-medium text-ink-800">Email</span>
                  <input className="field" type="email" autoComplete="email" required value={form.email} onChange={set('email')} />
                  {error('email')}
                </label>
                <label className="block">
                  <span className="mb-1 block text-sm font-medium text-ink-800">Phone (optional)</span>
                  <input className="field" type="tel" autoComplete="tel" value={form.phone_number} onChange={set('phone_number')} />
                </label>
                <label className="block">
                  <span className="mb-1 block text-sm font-medium text-ink-800">Password</span>
                  <input className="field" type="password" autoComplete="new-password" required value={form.password} onChange={set('password')} />
                  {error('password')}
                </label>
                <label className="block">
                  <span className="mb-1 block text-sm font-medium text-ink-800">Confirm password</span>
                  <input className="field" type="password" autoComplete="new-password" required value={form.password_confirm} onChange={set('password_confirm')} />
                  {error('password_confirm')}
                </label>
              </div>
              <button className="btn-primary w-full py-3" disabled={busy}>{busy ? 'Creating your account…' : 'Create account and open'}</button>
            </form>
          </>
        )}
      </div>
    </section>
  );
}
