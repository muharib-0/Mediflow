import { Copy } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, getAllPages } from '../api/client';
import Alert from '../components/Alert';
import PageHeader from '../components/PageHeader';
import { clinicUrl } from '../tenant';
import { getErrorMessage } from '../utils/errors';

const STATUS = {
  pending: ['Waiting for setup', 'bg-caution-100 text-caution-700'],
  active: ['Active', 'bg-go-100 text-go-800'],
  suspended: ['Suspended', 'bg-danger-50 text-danger-700'],
};
const TYPE_LABEL = { hospital: 'Hospital', solo: 'Solo practice' };
const dateFmt = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });

const slugify = (text) => text.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40);

function codeMessage(result) {
  return `Your Mediflow account for ${result.name} is ready.\n`
    + `Go to ${result.setup_url} and enter this code: ${result.setup_code}\n`
    + `It works once and expires on ${dateFmt.format(new Date(result.setup_code_expires_at))}.`;
}

/** The code is shown once (only its hash is stored), so make it easy to copy. */
function CodeCard({ result, onDone }) {
  const textRef = useRef(null);
  const [copied, setCopied] = useState('');

  async function copy() {
    try {
      await navigator.clipboard.writeText(codeMessage(result));
      setCopied('Copied. Paste it into your email or WhatsApp to the customer.');
    } catch {
      const range = document.createRange();
      range.selectNodeContents(textRef.current);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      setCopied('Selected. Press Ctrl+C to copy.');
    }
  }

  return (
    <section className="card grid gap-4 border-2 border-go-600" aria-live="polite">
      <div>
        <p className="eyebrow">Send this to {result.contact_email || 'the customer'}</p>
        <h2 className="mt-1 font-display text-xl font-extrabold">{result.name} is ready for setup</h2>
        <p className="mt-1 text-sm text-ink-600">This code is shown only once. If it&apos;s lost, issue a new one from the list.</p>
      </div>
      <div className="grid gap-3 rounded-2xl bg-ink-50 p-4 sm:grid-cols-[auto_1fr] sm:items-center">
        <span className="sign text-ink-500">Setup code</span>
        <span className="font-sign text-2xl font-extrabold tracking-[0.12em] text-ink-900">{result.setup_code}</span>
        <span className="sign text-ink-500">Link</span>
        <span className="break-all font-mono text-sm">{result.setup_url}</span>
      </div>
      <pre ref={textRef} className="whitespace-pre-wrap rounded-2xl border border-ink-200 p-4 font-sans text-sm text-ink-700">{codeMessage(result)}</pre>
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="btn-primary" onClick={copy}><Copy size={16} /> Copy message</button>
        <button type="button" className="btn-secondary" onClick={onDone}>Done</button>
        {copied && <span className="text-sm text-ink-600">{copied}</span>}
      </div>
    </section>
  );
}

function NewCustomerForm({ onCreated, onCancel }) {
  const [form, setForm] = useState({ name: '', slug: '', practice_type: 'hospital', contact_email: '' });
  const [slugEdited, setSlugEdited] = useState(false);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const error = (key) => errors[key] && <span className="mt-1 block text-xs font-medium text-danger-700">{errors[key]}</span>;

  function setName(name) {
    setForm((current) => ({ ...current, name, slug: slugEdited ? current.slug : slugify(name) }));
  }

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    try {
      const { data } = await api.post('/api/provider/clinics/', form);
      onCreated(data);
    } catch (err) {
      const data = err.response?.data;
      setErrors(data && typeof data === 'object' && !data.detail
        ? Object.fromEntries(Object.entries(data).map(([k, v]) => [k, [].concat(v).join(' ')]))
        : { form: getErrorMessage(err, 'Could not create the customer.') });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="card grid gap-4" aria-label="New customer">
      <h2 className="font-display text-xl font-extrabold">New customer</h2>
      <div role="radiogroup" aria-label="Type" className="flex flex-wrap gap-2">
        {Object.entries(TYPE_LABEL).map(([value, label]) => (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={form.practice_type === value}
            className={form.practice_type === value ? 'btn-ink' : 'btn-secondary'}
            onClick={() => setForm({ ...form, practice_type: value })}
          >
            {label}
          </button>
        ))}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">{form.practice_type === 'solo' ? 'Practice name' : 'Hospital name'}</span>
          <input className="field" required maxLength={120} value={form.name} onChange={(e) => setName(e.target.value)}
            placeholder={form.practice_type === 'solo' ? "Dr. Iyer's Skin Clinic" : 'Sunrise Multi-Specialty Hospital'} />
          {error('name')}
        </label>
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Address</span>
          <span className="flex items-center rounded-xl border border-ink-200 bg-white pl-3 focus-within:border-go-500">
            <span className="shrink-0 font-mono text-sm text-ink-500">/c/</span>
            <input className="w-full min-w-0 bg-transparent py-2.5 pr-3 font-mono text-sm outline-none" required pattern="[a-z0-9-]+"
              value={form.slug} onChange={(e) => { setSlugEdited(true); setForm({ ...form, slug: e.target.value.toLowerCase() }); }} />
          </span>
          {errors.slug ? error('slug') : <span className="mt-1 block text-xs text-ink-500">Lowercase letters, numbers and dashes. Patients use this link.</span>}
        </label>
        <label className="block sm:col-span-2">
          <span className="sign mb-1.5 block text-ink-500">Owner&apos;s email</span>
          <input className="field" type="email" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })}
            placeholder="who you'll send the setup code to" />
          {error('contact_email')}
        </label>
      </div>
      <Alert type="error">{errors.form}</Alert>
      <div className="flex flex-wrap gap-2">
        <button className="btn-primary" disabled={saving}>{saving ? 'Creating…' : 'Create and get setup code'}</button>
        <button type="button" className="btn-secondary" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

function CustomerRow({ clinic, onChanged, onCode, onError }) {
  const [busy, setBusy] = useState(false);
  const [label, tone] = STATUS[clinic.status];

  async function run(path, after) {
    setBusy(true);
    try {
      const { data } = await api.post(`/api/provider/clinics/${clinic.id}/${path}/`);
      after(data);
    } catch (err) {
      onError(getErrorMessage(err, 'That did not work.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="card grid gap-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-display text-lg font-extrabold">{clinic.name}</h3>
            <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${tone}`}>{label}</span>
            <span className="chip">{TYPE_LABEL[clinic.practice_type]}</span>
          </div>
          <a href={clinicUrl(clinic.slug)} target="_blank" rel="noreferrer" className="mt-1 inline-block break-all font-mono text-sm text-go-700 underline underline-offset-2">
            /c/{clinic.slug}
          </a>
          <p className="mt-1 text-sm text-ink-600">
            {clinic.status === 'pending'
              ? `Code sent to ${clinic.contact_email || 'customer'} · expires ${clinic.setup_code_expires_at ? dateFmt.format(new Date(clinic.setup_code_expires_at)) : '—'}`
              : `Owner ${clinic.owner_email || '—'} · since ${clinic.activated_at ? dateFmt.format(new Date(clinic.activated_at)) : '—'}`}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {clinic.status === 'pending' && (
            <button className="btn-secondary" disabled={busy} onClick={() => run('new-code', onCode)}>New setup code</button>
          )}
          {clinic.status === 'suspended' ? (
            <button className="btn-secondary" disabled={busy} onClick={() => run('reactivate', () => onChanged(`${clinic.name} is back online.`))}>Reactivate</button>
          ) : (
            <button className="btn-danger" disabled={busy} onClick={() => run('suspend', () => onChanged(`${clinic.name} is suspended: its pages and logins are closed.`))}>Suspend</button>
          )}
        </div>
      </div>
      <dl className="grid grid-cols-3 gap-3 border-t border-ink-100 pt-3 text-sm">
        {[['Doctors', clinic.doctors], ['Patients', clinic.patients], ['Visits, 30 days', clinic.appointments_30_days]].map(([name, value]) => (
          <div key={name}>
            <dt className="sign text-ink-500">{name}</dt>
            <dd className="mt-0.5 font-sign text-xl font-extrabold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
    </li>
  );
}

export default function ProviderDashboard() {
  const [clinics, setClinics] = useState([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [codeResult, setCodeResult] = useState(null);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      setClinics(await getAllPages('/api/provider/clinics/'));
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load customers.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  function showCode(result) {
    setCreating(false);
    setMessage('');
    setError('');
    setCodeResult(result);
    load();
  }

  const counts = clinics.reduce((acc, c) => ({ ...acc, [c.status]: (acc[c.status] || 0) + 1 }), {});

  return (
    <>
      <PageHeader
        eyebrow="Provider panel"
        title="Customers"
        subtitle="Hospitals and doctors on Mediflow. You see accounts and counts here, never patients' medical records."
        action={!creating && !codeResult && (
          <button className="btn-primary" onClick={() => { setMessage(''); setCreating(true); }}>New customer</button>
        )}
      />

      <div className="grid gap-6">
        {creating && <NewCustomerForm onCreated={showCode} onCancel={() => setCreating(false)} />}
        {codeResult && <CodeCard result={codeResult} onDone={() => setCodeResult(null)} />}

        <div className="grid gap-3">
          <Alert type="success">{message}</Alert>
          <Alert type="error">{error}</Alert>
        </div>

        {!loading && clinics.length > 0 && (
          <p className="text-sm text-ink-600">
            {clinics.length} {clinics.length === 1 ? 'customer' : 'customers'} · {counts.active || 0} active ·{' '}
            {counts.pending || 0} waiting for setup · {counts.suspended || 0} suspended
          </p>
        )}

        {loading ? (
          <p className="text-ink-600">Loading customers...</p>
        ) : clinics.length === 0 ? (
          <div className="panel text-center text-ink-600">No customers yet. Create the first one.</div>
        ) : (
          <ul className="grid gap-4">
            {clinics.map((clinic) => (
              <CustomerRow
                key={clinic.id}
                clinic={clinic}
                onCode={showCode}
                onChanged={(text) => { setError(''); setMessage(text); load(); }}
                onError={setError}
              />
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
