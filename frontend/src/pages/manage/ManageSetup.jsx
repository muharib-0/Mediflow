import { Building2, Stethoscope } from 'lucide-react';
import { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { api } from '../../api/client';
import Alert from '../../components/Alert';
import { useAuth } from '../../context/AuthContext';
import { useClinic } from '../../context/ClinicContext';
import { getErrorMessage } from '../../utils/errors';

const CHOICES = [
  {
    value: 'hospital',
    icon: Building2,
    title: 'A hospital or clinic with several doctors',
    points: [
      'You invite doctors and set their department, room and fee grade',
      'Patients pick a department, then a doctor',
      'You see who opened which patient record',
    ],
    nameLabel: 'Hospital name',
    namePlaceholder: 'Sunrise Multi-Specialty Hospital',
  },
  {
    value: 'solo',
    icon: Stethoscope,
    title: 'My own practice',
    points: [
      'You are the only doctor, and you run the practice',
      'You set your own fee, room and specialty',
      'No departments to manage, no approvals',
    ],
    nameLabel: 'Practice name',
    namePlaceholder: "Dr. Iyer's Skin Clinic",
  },
];

export default function ManageSetup() {
  const { user, loadUser } = useAuth();
  const { clinic, refreshClinic } = useClinic();
  const navigate = useNavigate();
  const [choice, setChoice] = useState('');
  const [form, setForm] = useState({ name: '', first_name: user?.first_name || '', last_name: user?.last_name || '' });
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);

  if (clinic?.is_set_up) return <Navigate to="/manage" replace />;

  const selected = CHOICES.find((c) => c.value === choice);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    try {
      await api.post('/api/manage/setup/', { practice_type: choice, ...form });
      await Promise.all([refreshClinic(), loadUser()]);
      // Solo: you're now the practice's doctor, so finish your doctor profile next.
      navigate(choice === 'solo' ? '/doctor/setup' : '/manage', { replace: true });
    } catch (err) {
      const data = err.response?.data;
      if (data && typeof data === 'object' && !data.detail) {
        setErrors(Object.fromEntries(Object.entries(data).map(([k, v]) => [k, [].concat(v).join(' ')])));
      } else {
        setErrors({ form: getErrorMessage(err, 'Could not finish setup.') });
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <p className="eyebrow mb-2">Welcome to Mediflow</p>
      <h1 className="font-display text-3xl font-extrabold tracking-tight text-ink-900 sm:text-4xl">How will you use Mediflow?</h1>
      <p className="mt-2 text-ink-600">This shapes who can change what. You choose once.</p>

      <form onSubmit={submit} className="mt-7 grid gap-6">
        <div role="radiogroup" aria-label="Practice type" className="grid gap-4 sm:grid-cols-2">
          {CHOICES.map(({ value, icon: Icon, title, points }) => {
            const active = choice === value;
            return (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => setChoice(value)}
                className={`card flex flex-col items-start justify-start text-left transition ${active ? 'ring-2 ring-go-600' : 'hover:shadow-lift'}`}
              >
                <span className={`grid h-11 w-11 place-items-center rounded-xl ${active ? 'bg-go-600 text-white' : 'bg-ink-100 text-ink-700'}`}>
                  <Icon size={22} aria-hidden="true" />
                </span>
                <span className="mt-4 block font-display text-lg font-extrabold leading-snug text-ink-900">{title}</span>
                <ul className="mt-2 grid gap-1.5 text-sm text-ink-600">
                  {points.map((point) => <li key={point}>· {point}</li>)}
                </ul>
              </button>
            );
          })}
        </div>
        {errors.practice_type && <Alert type="error">{errors.practice_type}</Alert>}

        {selected && (
          <div className="card grid gap-4">
            <label className="block">
              <span className="sign mb-1.5 block text-ink-500">{selected.nameLabel}</span>
              <input className="field" required value={form.name} onChange={set('name')} placeholder={selected.namePlaceholder} />
              <span className="mt-1 block text-xs text-ink-500">Shown in the header for patients and staff.</span>
              {errors.name && <span className="mt-1 block text-xs font-medium text-danger-700">{errors.name}</span>}
            </label>

            {choice === 'solo' && (
              <div className="grid gap-4 sm:grid-cols-2">
                <p className="text-sm text-ink-600 sm:col-span-2">
                  You&apos;ll be the practice&apos;s doctor. Your account stays able to change these settings.
                </p>
                <label className="block">
                  <span className="sign mb-1.5 block text-ink-500">Your first name</span>
                  <input className="field" required value={form.first_name} onChange={set('first_name')} />
                  {errors.first_name && <span className="mt-1 block text-xs font-medium text-danger-700">{errors.first_name}</span>}
                </label>
                <label className="block">
                  <span className="sign mb-1.5 block text-ink-500">Your last name</span>
                  <input className="field" required value={form.last_name} onChange={set('last_name')} />
                  {errors.last_name && <span className="mt-1 block text-xs font-medium text-danger-700">{errors.last_name}</span>}
                </label>
              </div>
            )}

            <Alert type="error">{errors.form}</Alert>
            <div>
              <button className="btn-primary" disabled={saving}>{saving ? 'Setting up...' : 'Finish setup'}</button>
            </div>
          </div>
        )}
      </form>
    </div>
  );
}
