import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../api/client';
import Alert from '../../components/Alert';
import PageHeader from '../../components/PageHeader';
import { useClinic } from '../../context/ClinicContext';
import { getErrorMessage } from '../../utils/errors';

const EMPTY_GRADE = { name: '', fee: '', min_experience_years: 0, display_order: 0 };

function fieldErrors(err, fallback) {
  const data = err.response?.data;
  if (data && typeof data === 'object' && !data.detail) {
    return Object.fromEntries(Object.entries(data).map(([k, v]) => [k, [].concat(v).join(' ')]));
  }
  return { form: getErrorMessage(err, fallback) };
}

function GradeForm({ initial, onSaved, onCancel }) {
  const [form, setForm] = useState(initial ?? EMPTY_GRADE);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const editing = Boolean(initial?.id);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    const payload = {
      name: form.name, fee: form.fee,
      min_experience_years: Number(form.min_experience_years) || 0, display_order: Number(form.display_order) || 0,
    };
    try {
      const { data } = editing
        ? await api.patch(`/api/manage/fee-grades/${initial.id}/`, payload)
        : await api.post('/api/manage/fee-grades/', payload);
      onSaved(data, editing);
    } catch (err) {
      setErrors(fieldErrors(err, 'Could not save the grade.'));
    } finally {
      setSaving(false);
    }
  }

  const error = (key) => errors[key] && <span className="mt-1 block text-xs font-medium text-danger-700">{errors[key]}</span>;

  return (
    <form onSubmit={submit} className="grid gap-3 rounded-2xl border border-ink-200 bg-ink-50 p-4 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
      <label className="block">
        <span className="sign mb-1.5 block text-ink-500">Grade name</span>
        <input className="field" required value={form.name} onChange={set('name')} placeholder="Senior Consultant" />
        {error('name')}
      </label>
      <label className="block">
        <span className="sign mb-1.5 block text-ink-500">Fee (₹)</span>
        <input className="field" required type="number" min="0" step="0.01" value={form.fee} onChange={set('fee')} />
        {error('fee')}
      </label>
      <label className="block">
        <span className="sign mb-1.5 block text-ink-500">Suggest from (yrs)</span>
        <input className="field" type="number" min="0" value={form.min_experience_years} onChange={set('min_experience_years')} />
        {error('min_experience_years')}
      </label>
      <div className="flex gap-2">
        <button className="btn-ink" disabled={saving}>{saving ? 'Saving...' : editing ? 'Save' : 'Add'}</button>
        <button type="button" className="btn-secondary" onClick={onCancel}>Cancel</button>
      </div>
      {errors.form && <div className="sm:col-span-4"><Alert type="error">{errors.form}</Alert></div>}
      {editing && initial.doctor_count > 0 && (
        <p className="text-xs text-ink-500 sm:col-span-4">
          Changing the fee re-prices the {initial.doctor_count} {initial.doctor_count === 1 ? 'doctor' : 'doctors'} on this grade.
        </p>
      )}
    </form>
  );
}

function FeeGrades() {
  const [grades, setGrades] = useState([]);
  const [editing, setEditing] = useState(null); // null, {} for new, or a grade
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(() => api.get('/api/manage/fee-grades/').then(({ data }) => setGrades(data))
    .catch((err) => setError(getErrorMessage(err, 'Could not load fee grades.'))), []);
  useEffect(() => { load(); }, [load]);

  function saved(grade, wasEdit) {
    setEditing(null);
    setError('');
    setMessage(wasEdit ? `Saved ${grade.name}.` : `Added ${grade.name}.`);
    load();
  }

  async function remove(grade) {
    setConfirmDelete(null);
    try {
      await api.delete(`/api/manage/fee-grades/${grade.id}/`);
      setError('');
      setMessage(`Deleted ${grade.name}.`);
      load();
    } catch (err) {
      setMessage('');
      setError(getErrorMessage(err, 'Could not delete the grade.'));
    }
  }

  return (
    <section className="card grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-extrabold">Fee grades</h2>
          <p className="mt-1 max-w-2xl text-sm text-ink-600">
            What a visit costs, by designation. You give each doctor a grade on the Doctors page; their years of
            experience suggest one.
          </p>
        </div>
        {!editing && <button className="btn-secondary" onClick={() => { setMessage(''); setEditing({}); }}>Add grade</button>}
      </div>

      <Alert type="success">{message}</Alert>
      <Alert type="error">{error}</Alert>
      {editing && !editing.id && <GradeForm onSaved={saved} onCancel={() => setEditing(null)} />}

      <ul className="divide-y divide-ink-100">
        {grades.map((grade) => (
          <li key={grade.id} className="py-3">
            {editing?.id === grade.id ? (
              <GradeForm initial={grade} onSaved={saved} onCancel={() => setEditing(null)} />
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-bold text-ink-900">{grade.name}</p>
                  <p className="text-sm text-ink-600">
                    Suggested from {grade.min_experience_years} {grade.min_experience_years === 1 ? 'year' : 'years'} ·{' '}
                    {grade.doctor_count} {grade.doctor_count === 1 ? 'doctor' : 'doctors'}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="mr-2 font-sign text-xl font-extrabold tabular-nums text-ink-900">₹{Number(grade.fee).toLocaleString('en-IN')}</span>
                  <button className="btn-secondary" onClick={() => { setMessage(''); setEditing(grade); }}>Edit</button>
                  {confirmDelete === grade.id ? (
                    <>
                      <button className="btn-danger" onClick={() => remove(grade)}>Yes, delete</button>
                      <button className="btn-secondary" onClick={() => setConfirmDelete(null)}>Keep</button>
                    </>
                  ) : (
                    <button className="btn-danger" onClick={() => setConfirmDelete(grade.id)}>Delete</button>
                  )}
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function ManageSettings() {
  const { clinic, isSolo, refreshClinic } = useClinic();
  const [name, setName] = useState(clinic?.name ?? '');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => { if (clinic) setName(clinic.name); }, [clinic]);

  async function saveName(event) {
    event.preventDefault();
    setSaving(true);
    try {
      await api.patch('/api/manage/settings/', { name });
      await refreshClinic();
      setError('');
      setMessage('Saved. The new name shows in the header.');
    } catch (err) {
      setMessage('');
      setError(getErrorMessage(err, 'Could not save the name.'));
    } finally {
      setSaving(false);
    }
  }

  const typeLabel = isSolo ? 'Solo practice' : 'Hospital or clinic with several doctors';

  return (
    <>
      <PageHeader eyebrow={isSolo ? 'Your practice' : 'Clinic admin'} title="Settings" />
      <div className="grid gap-6">
        <section className="card">
          <form onSubmit={saveName} className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
            <label className="block">
              <span className="sign mb-1.5 block text-ink-500">{isSolo ? 'Practice name' : 'Hospital name'}</span>
              <input className="field" required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
            </label>
            <button className="btn-ink" disabled={saving || name === clinic?.name}>{saving ? 'Saving...' : 'Save name'}</button>
          </form>
          <div className="mt-4 grid gap-3">
            <Alert type="success">{message}</Alert>
            <Alert type="error">{error}</Alert>
          </div>
          <p className="mt-4 border-t border-ink-100 pt-4 text-sm text-ink-600">
            <span className="sign mr-2 text-ink-500">Type</span>
            {typeLabel}, at <span className="font-mono">/c/{clinic?.slug}</span>. Mediflow sets these when your account
            is created; contact us to change them.
          </p>
        </section>

        {isSolo ? (
          <section className="card text-sm text-ink-700">
            Your fee, room and specialty are part of your doctor profile.{' '}
            <Link to="/doctor/dashboard" className="font-bold text-go-700 underline underline-offset-4">Edit them in your workspace</Link>.
          </section>
        ) : (
          <FeeGrades />
        )}
      </div>
    </>
  );
}
