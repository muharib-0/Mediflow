import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, getAllPages } from '../../api/client';
import Alert from '../../components/Alert';
import DeptBadge from '../../components/DeptBadge';
import PageHeader from '../../components/PageHeader';
import { getErrorMessage } from '../../utils/errors';

const TABS = [
  ['pending', 'Waiting for approval'],
  ['approved', 'Approved'],
  ['', 'All doctors'],
];

function DoctorRow({ doctor, departments, onChanged, onError }) {
  const [departmentId, setDepartmentId] = useState(doctor.department?.id ?? '');
  const [room, setRoom] = useState(doctor.room || '');
  const [busy, setBusy] = useState(false);
  // Why Approve is locked, if it is. The API enforces the same two rules.
  const approveBlocker = !doctor.has_completed_setup
    ? 'This doctor hasn’t finished their profile yet. Approve once their qualification is filled in.'
    : !doctor.department
      ? 'Assign a department before approving, so patients can find this doctor.'
      : '';
  const dirty = String(departmentId) !== String(doctor.department?.id ?? '') || room !== (doctor.room || '');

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
    () => api.patch(`/api/manage/doctors/${doctor.id}/`, { department_id: departmentId || null, room }),
    `Saved ${doctor.full_name}'s department and room.`,
  );
  const approve = () => run(() => api.post(`/api/manage/doctors/${doctor.id}/approve/`), `${doctor.full_name} is approved and visible to patients.`);
  const revoke = () => run(() => api.post(`/api/manage/doctors/${doctor.id}/revoke/`), `${doctor.full_name} is hidden from patients again.`);

  return (
    <li className="card grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-display text-xl font-extrabold">{doctor.full_name}</h2>
            {doctor.is_verified
              ? <span className="rounded-full bg-go-100 px-2.5 py-1 text-xs font-bold text-go-800">Approved</span>
              : <span className="rounded-full bg-caution-100 px-2.5 py-1 text-xs font-bold text-caution-700">Waiting for approval</span>}
          </div>
          <p className="mt-1 text-sm text-ink-600">
            {doctor.qualification === 'Not specified' ? 'Qualification not filled in yet' : doctor.qualification}
            {' · '}{doctor.experience_years} yrs · ₹{doctor.consultation_fee}
          </p>
          <p className="text-sm text-ink-500">{doctor.email}{doctor.phone_number && ` · ${doctor.phone_number}`}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {doctor.is_verified ? (
            <button className="btn-danger" disabled={busy} onClick={revoke}>Revoke approval</button>
          ) : (
            <button
              className="btn-primary"
              disabled={busy || !doctor.department || !doctor.has_completed_setup}
              onClick={approve}
              title={approveBlocker || undefined}
            >
              Approve
            </button>
          )}
        </div>
      </div>

      <div className="grid gap-3 border-t border-ink-100 pt-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,180px)_auto] sm:items-end">
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Department</span>
          <span className="flex items-center gap-2">
            <DeptBadge department={departments.find((d) => String(d.id) === String(departmentId))} />
            <select id={`dept-${doctor.id}`} className="field" value={departmentId} onChange={(e) => setDepartmentId(e.target.value)}>
              <option value="">No department</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name} ({d.code}){d.is_active ? "" : " - inactive"}</option>
              ))}
            </select>
          </span>
        </label>
        <label className="block">
          <span className="sign mb-1.5 block text-ink-500">Room</span>
          <input id={`room-${doctor.id}`} className="field" value={room} placeholder="e.g. Room 214" onChange={(e) => setRoom(e.target.value)} />
        </label>
        <button className="btn-ink" disabled={busy || !dirty} onClick={save}>Save</button>
      </div>
      {approveBlocker && !doctor.is_verified && <p className="text-sm text-caution-700">{approveBlocker}</p>}
    </li>
  );
}

export default function ManageDoctors() {
  const [params, setParams] = useSearchParams();
  const status = params.get('status') ?? 'pending';
  const [search, setSearch] = useState('');
  const [doctors, setDoctors] = useState([]);
  const [departments, setDepartments] = useState([]);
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

  return (
    <>
      <PageHeader eyebrow="Clinic admin" title="Doctors" subtitle="Check credentials, assign a department and room, then approve. Only approved doctors appear to patients." />

      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Filter doctors">
          {TABS.map(([value, label]) => (
            <button
              key={label}
              role="tab"
              aria-selected={status === value}
              className={status === value ? 'btn-ink' : 'btn-secondary'}
              onClick={() => setParams(value ? { status: value } : { status: '' })}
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
            <DoctorRow key={doctor.id} doctor={doctor} departments={departments} onChanged={changed} onError={setError} />
          ))}
        </ul>
      )}
    </>
  );
}
