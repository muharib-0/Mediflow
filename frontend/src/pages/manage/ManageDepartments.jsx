import { useCallback, useEffect, useState } from 'react';
import { api } from '../../api/client';
import Alert from '../../components/Alert';
import DeptBadge from '../../components/DeptBadge';
import PageHeader from '../../components/PageHeader';
import { getErrorMessage } from '../../utils/errors';

const EMPTY = {
  name: '', code: '', color: '#1f6feb', patient_label: '', location: '', description: '', display_order: 0, is_active: true,
};

// Same rule as the backend (WCAG AA, 4.5:1): the badge puts white text on this colour.
function contrastWithWhite(hex) {
  if (!/^#[0-9a-fA-F]{6}$/.test(hex)) return null;
  const channel = (i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  const luminance = 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5);
  return 1.05 / (luminance + 0.05);
}

function Field({ label, hint, error, children }) {
  return (
    <label className="block">
      <span className="sign mb-1.5 block text-ink-500">{label}</span>
      {children}
      {hint && !error && <span className="mt-1 block text-xs text-ink-500">{hint}</span>}
      {error && <span className="mt-1 block text-xs font-medium text-danger-700">{error}</span>}
    </label>
  );
}

function DepartmentForm({ initial, onSaved, onCancel }) {
  const [form, setForm] = useState(initial ?? EMPTY);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const editing = Boolean(initial?.id);
  const ratio = contrastWithWhite(form.color);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    const payload = { ...form, code: form.code.trim().toUpperCase(), display_order: Number(form.display_order) || 0 };
    try {
      const { data } = editing
        ? await api.patch(`/api/manage/departments/${initial.id}/`, payload)
        : await api.post('/api/manage/departments/', payload);
      onSaved(data, editing);
    } catch (err) {
      const data = err.response?.data;
      if (data && typeof data === 'object' && !data.detail) {
        setErrors(Object.fromEntries(Object.entries(data).map(([k, v]) => [k, [].concat(v).join(' ')])));
      } else {
        setErrors({ non_field_errors: getErrorMessage(err, 'Could not save the department.') });
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="card grid gap-4" aria-label={editing ? `Edit ${initial.name}` : 'New department'}>
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-display text-xl font-extrabold">{editing ? `Edit ${initial.name}` : 'New department'}</h2>
        <DeptBadge department={{ ...form, code: form.code.toUpperCase() || '???', name: form.name }} size="lg" />
      </div>

      <Alert type="error">{errors.non_field_errors || errors.slug}</Alert>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Name" error={errors.name}>
          <input className="field" required value={form.name} onChange={set('name')} placeholder="Dermatology" />
        </Field>
        <Field label="Badge code" hint="2 to 4 letters, shown on signs and badges" error={errors.code}>
          <input className="field uppercase" required maxLength={4} value={form.code} onChange={set('code')} placeholder="DRM" />
        </Field>
        <Field
          label="Badge colour"
          error={errors.color}
          hint={ratio === null ? 'Use a hex colour like #a15c07' : ratio >= 4.5
            ? `White text contrast ${ratio.toFixed(1)}:1, readable`
            : `White text contrast ${ratio.toFixed(1)}:1, too light (needs 4.5:1)`}
        >
          <span className="flex items-center gap-2">
            <input
              type="color"
              aria-label="Pick colour"
              className="h-11 w-14 shrink-0 cursor-pointer rounded-xl border border-ink-200 bg-white p-1"
              value={/^#[0-9a-fA-F]{6}$/.test(form.color) ? form.color : '#000000'}
              onChange={set('color')}
            />
            <input className="field font-mono" required value={form.color} onChange={set('color')} />
          </span>
        </Field>
        <Field label="Plain-language label" hint="What patients search for, e.g. Skin & hair" error={errors.patient_label}>
          <input className="field" value={form.patient_label} onChange={set('patient_label')} placeholder="Skin & hair" />
        </Field>
        <Field label="Location" hint="Shown on appointments, e.g. Block B · Floor 2" error={errors.location}>
          <input className="field" value={form.location} onChange={set('location')} placeholder="Block B · Floor 2" />
        </Field>
        <Field label="Display order" hint="Lower numbers appear first" error={errors.display_order}>
          <input className="field" type="number" min={0} value={form.display_order} onChange={set('display_order')} />
        </Field>
      </div>
      <Field label="Description" error={errors.description}>
        <textarea className="field min-h-[80px]" value={form.description} onChange={set('description')} />
      </Field>
      <label className="flex items-center gap-2 text-sm font-medium">
        <input type="checkbox" className="h-4 w-4 accent-go-600" checked={form.is_active} onChange={set('is_active')} />
        Active (patients can see and book this department)
      </label>

      <div className="flex flex-wrap gap-2">
        <button className="btn-primary" disabled={saving}>{saving ? 'Saving...' : editing ? 'Save changes' : 'Create department'}</button>
        <button type="button" className="btn-secondary" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

function DepartmentRow({ department, onEdit, onToggle, onDelete }) {
  const [confirming, setConfirming] = useState(false);
  return (
    <li className={`card flex flex-wrap items-center justify-between gap-4 ${department.is_active ? '' : 'opacity-70'}`}>
      <div className="flex min-w-0 items-center gap-3">
        <DeptBadge department={department} size="lg" />
        <div className="min-w-0">
          <p className="font-display text-lg font-extrabold leading-tight">
            {department.name}
            {!department.is_active && <span className="ml-2 rounded-full bg-ink-100 px-2 py-0.5 align-middle text-xs font-bold text-ink-600">Inactive</span>}
          </p>
          <p className="truncate text-sm text-ink-600">
            {[department.patient_label, department.location].filter(Boolean).join(' · ') || 'No label or location yet'}
          </p>
          <p className="text-xs text-ink-500">{department.doctor_count} {department.doctor_count === 1 ? 'doctor' : 'doctors'}</p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <button className="btn-secondary" onClick={() => onEdit(department)}>Edit</button>
        <button className="btn-secondary" onClick={() => onToggle(department)}>{department.is_active ? 'Deactivate' : 'Activate'}</button>
        {confirming ? (
          <>
            <button className="btn-danger" onClick={() => onDelete(department)}>Yes, delete</button>
            <button className="btn-secondary" onClick={() => setConfirming(false)}>Keep</button>
          </>
        ) : (
          <button className="btn-danger" onClick={() => setConfirming(true)}>Delete</button>
        )}
      </div>
    </li>
  );
}

export default function ManageDepartments() {
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(null); // null = closed, {} = new, department = edit
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/api/manage/departments/');
      setDepartments(data);
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load departments.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  function notify(text) {
    setError('');
    setMessage(text);
  }

  function saved(department, wasEdit) {
    setEditing(null);
    notify(wasEdit ? `Saved ${department.name}.` : `Created ${department.name}.`);
    load();
  }

  async function toggle(department) {
    try {
      await api.patch(`/api/manage/departments/${department.id}/`, { is_active: !department.is_active });
      notify(department.is_active
        ? `${department.name} is hidden from patients. Its doctors keep their appointments.`
        : `${department.name} is visible to patients again.`);
      load();
    } catch (err) {
      setError(getErrorMessage(err, 'Could not change the department.'));
    }
  }

  async function remove(department) {
    try {
      await api.delete(`/api/manage/departments/${department.id}/`);
      notify(`Deleted ${department.name}.`);
      load();
    } catch (err) {
      setMessage('');
      setError(getErrorMessage(err, 'Could not delete the department.'));
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Clinic admin"
        title="Departments"
        subtitle="Each department gets a code and colour. Patients see the same badge in search, on the doctor's page and on their appointment."
        action={!editing && <button className="btn-primary" onClick={() => { setMessage(''); setEditing({}); }}>New department</button>}
      />

      <div className="mb-4 grid gap-3">
        <Alert type="success">{message}</Alert>
        <Alert type="error">{error}</Alert>
      </div>

      {editing && (
        <div className="mb-6">
          <DepartmentForm
            key={editing.id ?? 'new'}
            initial={editing.id ? editing : null}
            onSaved={saved}
            onCancel={() => setEditing(null)}
          />
        </div>
      )}

      {loading ? (
        <p className="text-ink-600">Loading departments...</p>
      ) : departments.length === 0 ? (
        <div className="panel text-center text-ink-600">No departments yet. Create the first one.</div>
      ) : (
        <ul className="grid gap-3">
          {departments.map((department) => (
            <DepartmentRow
              key={department.id}
              department={department}
              onEdit={(d) => { setMessage(''); setEditing(d); window.scrollTo({ top: 0, behavior: 'smooth' }); }}
              onToggle={toggle}
              onDelete={remove}
            />
          ))}
        </ul>
      )}
    </>
  );
}
