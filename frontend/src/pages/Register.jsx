import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import Alert from '../components/Alert';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../utils/errors';

const initialForm = {
  email: '',
  username: '',
  first_name: '',
  last_name: '',
  role: 'patient',
  phone_number: '',
  password: '',
  password_confirm: '',
};

// Keep "patient" out of the doctor description: tests find the radio by label text.
const ROLES = [
  { value: 'patient', label: 'Patient', hint: 'Book visits and keep your health record' },
  { value: 'doctor', label: 'Doctor', hint: 'Manage your schedule and consultations' },
];

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState(initialForm);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [submitting, setSubmitting] = useState(false);

  function updateField(field, value) {
    setForm((current) => {
      const nextForm = { ...current, [field]: value };
      // Suggest the email as the username until the user picks one.
      if (field === 'email' && !current.username) {
        nextForm.username = value;
      }
      return nextForm;
    });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setSuccess('');
    setSubmitting(true);

    try {
      await register(form);
      setSuccess('Registration successful. Check your email for the verification code.');
      setTimeout(() => navigate(`/verify-email?email=${encodeURIComponent(form.email)}`), 700);
    } catch (err) {
      setError(getErrorMessage(err, 'Could not create your account.'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="mx-auto w-full max-w-2xl py-4 sm:py-8">
      <div className="card p-6 sm:p-8">
        <p className="eyebrow">New to Mediflow</p>
        <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">Create your account</h1>
        <p className="mt-1 text-sm text-ink-600">Choose your role so the app can route you correctly.</p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <Alert type="error">{error}</Alert>
          <Alert type="success">{success}</Alert>

          <fieldset>
            <legend className="mb-2 block text-sm font-medium text-ink-800">I am a</legend>
            <div className="grid gap-3 sm:grid-cols-2">
              {ROLES.map((role) => {
                const checked = form.role === role.value;
                return (
                  <label
                    key={role.value}
                    className={`flex cursor-pointer items-start gap-3 rounded-2xl border-[1.5px] p-4 transition ${
                      checked ? 'border-ink-900 bg-ink-50' : 'border-ink-200 hover:border-ink-300'
                    }`}
                  >
                    <input
                      className="mt-1 h-4 w-4 accent-ink-900"
                      type="radio"
                      name="role"
                      value={role.value}
                      checked={checked}
                      onChange={() => updateField('role', role.value)}
                    />
                    <span>
                      <span className="block font-bold text-ink-900">{role.label}</span>
                      <span className="block text-sm text-ink-600">{role.hint}</span>
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-ink-800">First name</span>
              <input className="field" autoComplete="given-name" value={form.first_name} onChange={(e) => updateField('first_name', e.target.value)} required />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-ink-800">Last name</span>
              <input className="field" autoComplete="family-name" value={form.last_name} onChange={(e) => updateField('last_name', e.target.value)} required />
            </label>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-ink-800">Email</span>
              <input className="field" type="email" autoComplete="email" value={form.email} onChange={(e) => updateField('email', e.target.value)} required />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-ink-800">Username</span>
              <input className="field" autoComplete="username" value={form.username} onChange={(e) => updateField('username', e.target.value)} required />
            </label>
          </div>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Phone number</span>
            <input className="field" type="tel" autoComplete="tel" value={form.phone_number} onChange={(e) => updateField('phone_number', e.target.value)} />
          </label>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-ink-800">Password</span>
              <input className="field" type="password" autoComplete="new-password" value={form.password} onChange={(e) => updateField('password', e.target.value)} required />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-ink-800">Confirm password</span>
              <input className="field" type="password" autoComplete="new-password" value={form.password_confirm} onChange={(e) => updateField('password_confirm', e.target.value)} required />
            </label>
          </div>

          <button className="btn-primary w-full py-3" disabled={submitting}>
            {submitting ? 'Creating account...' : 'Register'}
          </button>
        </form>

        <p className="mt-6 border-t border-ink-100 pt-5 text-center text-sm text-ink-600">
          Already registered?{' '}
          <Link to="/login" className="font-semibold text-ink-900 underline underline-offset-4">
            Login
          </Link>
        </p>
      </div>
    </section>
  );
}
