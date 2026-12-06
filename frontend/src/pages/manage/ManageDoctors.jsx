import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, getAllPages } from '../../api/client';
import Alert from '../../components/Alert';
import DeptBadge from '../../components/DeptBadge';
import PageHeader from '../../components/PageHeader';
import { useClinic } from '../../context/ClinicContext';
import { getErrorMessage } from '../../utils/errors';

const TABS = [
  ['pending', 'Waiting for approval'],
  ['approved', 'Approved'],
  ['', 'All doctors'],
];

const rupees = (value) => `₹${Number(value).toLocaleString('en-IN')}`;

function StatusBadge({ doctor }) {
  const [label, tone] = doctor.invite_pending
    ? ['Invite sent', 'bg-warm-100 text-warm-600']
    : !doctor.has_completed_setup
      ? ['Profile not finished', 'bg-caution-100 text-caution-700']
      : doctor.is_verified
        ? ['Approved', 'bg-go-100 text-go-800']
        : ['Waiting for approval', 'bg-caution-100 text-caution-700'];
  return <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${tone}`}>{label}</span>;
}

function InviteForm({ departments, grades, onInvited, onCancel }) {
  const [form, setForm] = useState({
    first_name: '', last_name: '', email: '', phone_number: '', department_id: '', fee_grade_id: '', room: '',
  });
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const error = (key) => errors[key] && <span className="mt-1 block text-xs font-medium text-danger-700">{errors[key]}</span>;

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    try {
      const { data } = await api.post('/api/manage/doctors/invite/', {
        ...form, department_id: Number(form.department_id), fee_grade_id: Number(form.fee_grade_id),
      });
      onInvited(data, form.email);
    } catch (err) {
      const data = err.response?.data;
      setErrors(data && typeof data === 'object' && !data.detail
        ? Object.fromEntries(Object.entries(data).map(([k, v]) => [k, [].concat(v).join(' ')]))
        : { form: getErrorMessage(err, 'Could not send the invite.') });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="card grid gap-4" aria-label="Invite a doctor">
      <div>
        <h2 className="font-display text-xl font-extrabold">Invite a doctor</h2>
        <p className="mt-1 text-sm text-ink-600">
          They get an email link to set a password, then fill in their qualification and bio. Patients see them once
          that&apos;s done.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">First name</span>
          <input className="field" required value={form.first_name} onChange={set('first_name')} />
          {error('first_name')}
        </label>
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Last name</span>
          <input className="field" required value={form.last_name} onChange={set('last_name')} />
          {error('last_name')}
        </label>
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Email</span>
          <input className="field" type="email" required value={form.email} onChange={set('email')} />
          {error('email')}
        </label>
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Phone (optional)</span>
          <input className="field" type="tel" value={form.phone_number} onChange={set('phone_number')} />
          {error('phone_number')}
        </label>
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Department</span>
          <select className="field" required value={form.department_id} onChange={set('department_id')}>
            <option value="">Choose a department</option>
            {departments.filter((d) => d.is_active).map((d) => <option key={d.id} value={d.id}>{d.name} ({d.code})</option>)}
          </select>
          {error('department_id')}
        </label>
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Fee grade</span>
          <select className="field" required value={form.fee_grade_id} onChange={set('fee_grade_id')}>
            <option value="">Choose a grade</option>
            {grades.map((g) => <option key={g.id} value={g.id}>{g.name} · {rupees(g.fee)}</option>)}
          </select>
          {error('fee_grade_id')}
        </label>
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Room (optional)</span>
          <input className="field" maxLength={40} value={form.room} onChange={set('room')} placeholder="e.g. Room 214" />
          {error('room')}
        </label>
      </div>
      <Alert type="error">{errors.form}</Alert>
      <div className="flex flex-wrap gap-2">
        <button className="btn-primary" disabled={saving}>{saving ? 'Sending...' : 'Send invite'}</button>
        <button type="button" className="btn-secondary" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

function DoctorRow({ doctor, departments, grades, solo, onChanged, onError }) {
  const [departmentId, setDepartmentId] = useState(doctor.department?.id ?? '');
  const [gradeId, setGradeId] = useState(doctor.fee_grade?.id ?? '');
  const [room, setRoom] = useState(doctor.room || '');
  const [busy, setBusy] = useState(false);
  const dirty = String(departmentId) !== String(doctor.department?.id ?? '')
    || String(gradeId) !== String(doctor.fee_grade?.id ?? '')
    || room !== (doctor.room || '');
  const suggestion = doctor.suggested_fee_grade;

  // Why Approve is locked, if it is. The API enforces the same rules.
  const approveBlocker = !doctor.has_completed_setup
    ? 'This doctor hasn’t finished their profile yet. Approve once their qualification is filled in.'
    : !doctor.department
      ? 'Assign a department before approving, so patients can find this doctor.'
      : !doctor.fee_grade && !solo
        ? 'Pick a fee grade before approving, so patients see the right fee.'
        : '';

  async function run(request, message) {
    setBusy(true);
    try {
      await request();
      onChanged(message);
    } catch (err) {
      onError(getErrorMessage(err, 'That did not work. Please try again.'));
    } finally {
      setBusy(false);
    }
  }

  const save = () => run(
    () => api.patch(`/api/manage/doctors/${doctor.id}/`, {
      department_id: departmentId || null, fee_grade_id: gradeId || null, room,
    }),
    `Saved ${doctor.full_name}'s department, fee grade and room.`,
  );
  const approve = () => run(() => api.post(`/api/manage/doctors/${doctor.id}/approve/`), `${doctor.full_name} is approved and visible to patients.`);
  const revoke = () => run(() => api.post(`/api/manage/doctors/${doctor.id}/revoke/`), `${doctor.full_name} is hidden from patients again.`);
  const resend = () => run(() => api.post(`/api/manage/doctors/${doctor.id}/resend-invite/`), `Sent a new invite to ${doctor.email}. The old link no longer works.`);

  return (
    <li className="card grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-display text-xl font-extrabold">{doctor.full_name}</h2>
            <StatusBadge doctor={doctor} />
          </div>
          <p className="mt-1 text-sm text-ink-600">
            {doctor.has_completed_setup ? doctor.qualification : 'Qualification not filled in yet'}
            {doctor.has_completed_setup && ` · ${doctor.experience_years} yrs`}
            {' · '}{rupees(doctor.consultation_fee)} a visit
          </p>
          <p className="break-all text-sm text-ink-500">{doctor.email}{doctor.phone_number && ` · ${doctor.phone_number}`}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {doctor.invite_pending && <button className="btn-secondary" disabled={busy} onClick={resend}>Resend invite</button>}
          {doctor.is_verified ? (
            <button className="btn-danger" disabled={busy} onClick={revoke}>Revoke approval</button>
          ) : (
            <button className="btn-primary" disabled={busy || Boolean(approveBlocker)} onClick={approve} title={approveBlocker || undefined}>
              Approve
            </button>
          )}
        </div>
      </div>

      <div className="grid gap-3 border-t border-ink-100 pt-4 md:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,150px)_auto] md:items-start">
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Department</span>
          <span className="flex items-center gap-2">
            <DeptBadge department={departments.find((d) => String(d.id) === String(departmentId))} />
            <select id={`dept-${doctor.id}`} className="field" value={departmentId} onChange={(e) => setDepartmentId(e.target.value)}>
              <option value="">No department</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name} ({d.code}){d.is_active ? '' : ' - inactive'}</option>
              ))}
            </select>
          </span>
        </label>
        {!solo && (
          <label className="block">
            <span className="sign mb-1.5 block text-ink-500">Fee grade</span>
            <select id={`grade-${doctor.id}`} className="field" value={gradeId} onChange={(e) => setGradeId(e.target.value)}>
              <option value="">No grade</option>
              {grades.map((g) => <option key={g.id} value={g.id}>{g.name} · {rupees(g.fee)}</option>)}
            </select>
            {suggestion && String(suggestion.id) !== String(gradeId) && (
              <span className="mt-1.5 flex flex-wrap items-center gap-x-2 text-xs text-ink-600">
                Suggested for {doctor.experience_years} yrs: <strong>{suggestion.name}</strong>
                <button type="button" className="font-bold text-go-700 underline underline-offset-2" onClick={() => setGradeId(suggestion.id)}>
                  Use it
                </button>
              </span>
            )}
          </label>
        )}
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Room</span>
          <input id={`room-${doctor.id}`} className="field" value={room} maxLength={40} placeholder="e.g. Room 214" onChange={(e) => setRoom(e.target.value)} />
        </label>
        <button className="btn-ink md:mt-[1.6rem]" disabled={busy || !dirty} onClick={save}>Save</button>
      </div>
      {approveBlocker && !doctor.is_verified && <p className="text-sm text-caution-700">{approveBlocker}</p>}
    </li>
  );
}

export default function ManageDoctors() {
  const { isSolo } = useClinic();
  const [params, setParams] = useSearchParams();
  const status = params.get('status') ?? 'pending';
  const [search, setSearch] = useState('');
  const [doctors, setDoctors] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [grades, setGrades] = useState([]);
  const [inviting, setInviting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const query = new URLSearchParams();
      if (status) query.set('status', status);
      if (search.trim()) query.set('search', search.trim());
      setDoctors(await getAllPages(`/api/manage/doctors/?${query}`));
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load doctors.'));
    } finally {
      setLoading(false);
    }
  }, [status, search]);

  useEffect(() => {
    api.get('/api/manage/departments/').then(({ data }) => setDepartments(data)).catch(() => {});
    api.get('/api/manage/fee-grades/').then(({ data }) => setGrades(data)).catch(() => {});
  }, []);

  useEffect(() => {
    const timer = setTimeout(load, 250); // small debounce while typing in search
    return () => clearTimeout(timer);
  }, [load]);

  function changed(text) {
    setError('');
    setMessage(text);
    load();
  }

  function invited(doctor, email) {
    setInviting(false);
    setError('');
    setMessage(`Invite sent to ${email}. The link works once and expires in 3 days.`);
    // Invited doctors count as approved, so show everyone to keep the new row in view.
    if (status !== '') setParams({ status: '' });
    else load();
  }

  return (
    <>
      <PageHeader
        eyebrow="Clinic admin"
        title="Doctors"
        subtitle="Invite doctors, set where they sit and what a visit costs. Patients see a doctor once they're approved and their profile is done."
        action={!isSolo && !inviting && (
          <button className="btn-primary" onClick={() => { setMessage(''); setInviting(true); }}>Invite doctor</button>
        )}
      />

      {inviting && (
        <div className="mb-6">
          <InviteForm departments={departments} grades={grades} onInvited={invited} onCancel={() => setInviting(false)} />
        </div>
      )}

      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Filter doctors">
          {TABS.map(([value, label]) => (
            <button
              key={label}
              role="tab"
              aria-selected={status === value}
              className={status === value ? 'btn-ink' : 'btn-secondary'}
              onClick={() => setParams({ status: value })}
            >
              {label}
            </button>
          ))}
        </div>
        <label className="w-full sm:w-72">
          <span className="sr-only">Search doctors</span>
          <input id="doctor-search" className="field" placeholder="Search name, email or qualification" value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
      </div>

      <div className="mb-4 grid gap-3">
        <Alert type="success">{message}</Alert>
        <Alert type="error">{error}</Alert>
      </div>

      {loading ? (
        <p className="text-ink-600">Loading doctors...</p>
      ) : doctors.length === 0 ? (
        <div className="panel text-center text-ink-600">
          {status === 'pending' ? 'No doctors are waiting for approval.' : 'No doctors match.'}
        </div>
      ) : (
        <ul className="grid gap-4">
          {doctors.map((doctor) => (
            <DoctorRow
              key={doctor.id}
              doctor={doctor}
              departments={departments}
              grades={grades}
              solo={isSolo}
              onChanged={changed}
              onError={setError}
            />
          ))}
        </ul>
      )}
    </>
  );
}
