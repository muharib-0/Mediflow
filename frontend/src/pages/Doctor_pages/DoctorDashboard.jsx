import { CalendarClock, CalendarDays, Hourglass, Pencil, Save, Users, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { api, getAllPages } from '../../api/client';
import Alert from '../../components/Alert';
import { WhereLine } from '../../components/DeptBadge';
import StatusPill from '../../components/StatusPill';
import { useAuth } from '../../context/AuthContext';
import { useClinic } from '../../context/ClinicContext';
import { getErrorMessage } from '../../utils/errors';
import { formatDate, formatTime, formatTimeRange, isToday } from '../../utils/format';

function initialsOf(profile) {
  const named = [profile.first_name, profile.last_name].filter(Boolean);
  const parts = named.length ? named : (profile.full_name || '').replace(/^Dr\.?\s*/, '').split(' ');
  return parts.filter(Boolean).slice(0, 2).map((part) => part[0].toUpperCase()).join('') || 'DR';
}

// "Today", "Tomorrow" or "Mon 7 Dec" for the big time block.
function dayLabel(date) {
  if (isToday(date)) return 'Today';
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  const value = new Date(`${date}T00:00:00`);
  if (value.toDateString() === tomorrow.toDateString()) return 'Tomorrow';
  return new Intl.DateTimeFormat(undefined, { weekday: 'short', day: 'numeric', month: 'short' }).format(value);
}

// The edit form's starting values, from the saved profile.
function formFromProfile(profile) {
  return {
    department_id: profile.department?.id != null ? String(profile.department.id) : '',
    room: profile.room || '',
    qualification: profile.qualification === 'Not specified' ? '' : (profile.qualification || ''),
    experience_years: profile.experience_years || 0,
    consultation_fee: profile.consultation_fee || 0,
    bio: profile.bio || '',
    is_available: profile.is_available ?? true,
  };
}

function Field({ label, htmlFor, hint, className = '', children }) {
  return (
    <div className={className}>
      <label htmlFor={htmlFor} className="sign mb-1.5 block text-ink-600">{label}</label>
      {children}
      {hint && <p className="mt-1.5 text-xs text-ink-500">{hint}</p>}
    </div>
  );
}

function Detail({ label, children, className = '' }) {
  return (
    <div className={className}>
      <dt className="sign text-ink-500">{label}</dt>
      <dd className="mt-1 text-sm font-semibold text-ink-900">{children}</dd>
    </div>
  );
}

function AvailabilityPill({ profile }) {
  if (!profile.is_verified) {
    return <span className="rounded-full bg-caution-100 px-2.5 py-1 text-xs font-bold text-caution-700">Pending approval</span>;
  }
  if (profile.is_available) {
    return <span className="rounded-full bg-go-100 px-2.5 py-1 text-xs font-bold text-go-800">Accepting patients</span>;
  }
  return <span className="rounded-full bg-ink-100 px-2.5 py-1 text-xs font-bold text-ink-700">Unavailable</span>;
}

export default function DoctorDashboard() {
  // In a hospital the admin sets department, room and fee; a solo doctor sets their own.
  const { isSolo } = useClinic();
  const [profile, setProfile] = useState(null);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [departments, setDepartments] = useState([]);
  const [departmentsError, setDepartmentsError] = useState('');

  // State for toggling edit mode
  const [isEditing, setIsEditing] = useState(false);
  const [editFormData, setEditFormData] = useState(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const location = useLocation();
  const { user, loadUser } = useAuth();
  const navigate = useNavigate();
  const isSetup = location.pathname === '/doctor/setup';

  const fetchDashboardData = async () => {
    try {
      // Fetch both endpoints concurrently
      const [profileRes, statsRes] = await Promise.all([
        api.get('/api/doctors/me/profile/'),
        api.get('/api/doctors/dashboard/'),
      ]);

      setProfile(profileRes.data);
      setStats(statsRes.data);
      setError('');
    } catch (err) {
      setError('Failed to load doctor dashboard.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
    const refreshTimer = window.setInterval(fetchDashboardData, 15000);
    return () => window.clearInterval(refreshTimer);
  }, []);

  // The department list for the edit form (a plain array of active departments).
  useEffect(() => {
    getAllPages('/api/departments/')
      .then(setDepartments)
      .catch(() => setDepartmentsError('Could not load departments. You can still save the rest of your profile.'));
  }, []);

  // Only auto-open the edit form once: either when explicitly visiting
  // `/doctor/setup` or when the logged-in doctor does not have a profile
  // yet. Use a ref to avoid re-opening when navigating back and forth.
  const _autoOpened = useRef(false);

  useEffect(() => {
    if (!user) return;

    if (location.pathname === '/doctor/setup') {
      setIsEditing(true);
      _autoOpened.current = true;
      return;
    }

    if (!_autoOpened.current && user.has_profile === false) {
      setIsEditing(true);
      _autoOpened.current = true;
    }
  }, [user, location.pathname]);

  // Pre-fill the form when it opens. Doing it here rather than on every fetch
  // means the 15-second refresh doesn't wipe what the doctor is typing.
  const formFilled = useRef(false);

  useEffect(() => {
    if (!isEditing) {
      formFilled.current = false;
      return;
    }
    if (profile && !formFilled.current) {
      setEditFormData(formFromProfile(profile));
      formFilled.current = true;
    }
  }, [isEditing, profile]);

  const handleEditChange = (e) => {
    const { name, value, type, checked } = e.target;
    setEditFormData({
      ...editFormData,
      [name]: type === 'checkbox' ? checked : value,
    });
  };

  const toggleEditing = () => {
    setSaveError('');
    setIsEditing((open) => !open);
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    setSaveError('');

    const payload = { ...editFormData };
    // Send the department only when it changed, so a department that has since
    // been retired doesn't block saving the rest of the profile.
    const currentDepartment = profile.department?.id != null ? String(profile.department.id) : '';
    if (!isSolo) {
      // Set by the clinic admin; the API ignores them from a hospital doctor anyway.
      delete payload.department_id;
      delete payload.room;
      delete payload.consultation_fee;
    } else if (String(payload.department_id) === currentDepartment) {
      delete payload.department_id;
    } else {
      payload.department_id = payload.department_id === '' ? null : Number(payload.department_id);
    }

    try {
      // The backend uses RetrieveUpdateAPIView, so PATCH is best here
      await api.patch('/api/doctors/me/profile/', payload);

      setIsEditing(false);
      await loadUser();
      fetchDashboardData(); // Refresh to show saved changes
      if (location.pathname === '/doctor/setup') {
        navigate('/doctor/dashboard', { replace: true });
      }
    } catch (err) {
      console.error('Failed to update profile', err);
      setSaveError(getErrorMessage(err, 'Could not save your profile. Check the fields and try again.'));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <p className="text-ink-600">Loading your workspace...</p>;
  if (!profile || !stats) return <Alert type="error">{error || 'Failed to load doctor dashboard.'}</Alert>;

  const name = profile.full_name || `Dr. ${profile.first_name} ${profile.last_name}`;
  // Keep the saved department selectable even if it is no longer in the active list.
  const departmentOptions = profile.department && !departments.some((d) => d.id === profile.department.id)
    ? [profile.department, ...departments]
    : departments;
  const selectedDepartment = editFormData
    ? departmentOptions.find((d) => String(d.id) === String(editFormData.department_id))
    : null;
  const nextAppointment = stats.upcoming_appointments?.[0];

  const tiles = [
    { label: 'Patients', value: stats.total_patients, hint: 'With confirmed visits', icon: Users },
    { label: 'Open slots', value: stats.available_slots, hint: 'From today', icon: CalendarDays },
    { label: 'Slots created', value: stats.total_slots, hint: 'All time', icon: CalendarClock },
  ];

  return (
    <div className="space-y-6">
      <Alert type="error">{error}</Alert>

      {/* --- 1. Profile --- */}
      <section className="card sm:p-6">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex min-w-0 items-start gap-4">
            <span
              aria-hidden="true"
              className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-warm-100 font-display text-xl font-extrabold text-warm-600"
            >
              {initialsOf(profile)}
            </span>
            <div className="min-w-0">
              <p className="eyebrow">{isSetup ? 'Finish setting up' : 'Doctor workspace'}</p>
              <h1 className="mt-1 font-display text-2xl font-extrabold tracking-tight text-ink-900 sm:text-3xl">{name}</h1>
              <div className="mt-2">
                {profile.department ? (
                  <WhereLine department={profile.department} room={profile.room} />
                ) : (
                  <span className="sign text-caution-700">
                    {isSolo ? 'No specialty set yet' : 'Your clinic admin will assign your department'}
                    {profile.room ? ` · ${profile.room}` : ''}
                  </span>
                )}
              </div>
              <p className="mt-1.5 break-all text-sm text-ink-600">{profile.email}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 sm:justify-end">
            <AvailabilityPill profile={profile} />
            <button type="button" onClick={toggleEditing} className="btn-secondary px-4 py-2">
              {isEditing ? <><X size={16} aria-hidden="true" /> Cancel</> : <><Pencil size={16} aria-hidden="true" /> Edit profile</>}
            </button>
          </div>
        </div>

        {!profile.is_verified && (
          <div role="status" className="mt-5 flex gap-3 rounded-2xl border border-caution-100 bg-caution-50 px-4 py-3 text-sm text-caution-700">
            <Hourglass size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
            <p>
              <span className="font-bold">Your profile is waiting for approval.</span> Patients can&apos;t see or book
              you until your clinic admin has checked your credentials.
            </p>
          </div>
        )}

        {isEditing && editFormData ? (
          <form onSubmit={handleSaveProfile} className="mt-5 space-y-4 rounded-2xl border border-ink-200 bg-ink-50 p-4 sm:p-5">
            {!isSolo && (
              <div className="rounded-2xl border border-ink-200 bg-white p-4">
                <p className="sign mb-2 text-ink-500">Set by your clinic</p>
                <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-ink-800">
                  {profile.department
                    ? <WhereLine department={profile.department} room={profile.room} />
                    : <span>Department not assigned yet</span>}
                  <span>
                    ₹{profile.consultation_fee} a visit{profile.fee_grade ? ` · ${profile.fee_grade.name}` : ''}
                  </span>
                </div>
                <p className="mt-2 text-xs text-ink-500">Ask your clinic admin if your department, room or fee should change.</p>
              </div>
            )}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {isSolo && (
              <Field
                label="Specialty"
                htmlFor="department_id"
                hint={departmentsError || 'Patients find you by specialty.'}
              >
                <select
                  id="department_id"
                  name="department_id"
                  value={editFormData.department_id}
                  onChange={handleEditChange}
                  className="field"
                >
                  <option value="">Not set yet</option>
                  {departmentOptions.map((department) => (
                    <option key={department.id} value={String(department.id)}>
                      {department.name} ({department.code})
                    </option>
                  ))}
                </select>
              </Field>
              )}
              {isSolo && (
              <Field label="Room" htmlFor="room" hint="Where patients go on the day.">
                <input
                  id="room"
                  type="text"
                  name="room"
                  value={editFormData.room}
                  onChange={handleEditChange}
                  maxLength={40}
                  placeholder="e.g. Room 214"
                  className="field"
                />
              </Field>
              )}
              <Field label="Qualification" htmlFor="qualification">
                <input
                  id="qualification"
                  type="text"
                  name="qualification"
                  value={editFormData.qualification}
                  onChange={handleEditChange}
                  required
                  placeholder="e.g. MBBS, MD (Dermatology)"
                  className="field"
                />
              </Field>
              <Field label="Experience (years)" htmlFor="experience_years">
                <input
                  id="experience_years"
                  type="number"
                  name="experience_years"
                  value={editFormData.experience_years}
                  onChange={handleEditChange}
                  min="0"
                  className="field"
                />
              </Field>
              {isSolo && (
              <Field label="Consultation fee (₹)" htmlFor="consultation_fee">
                <input
                  id="consultation_fee"
                  type="number"
                  step="0.01"
                  name="consultation_fee"
                  value={editFormData.consultation_fee}
                  onChange={handleEditChange}
                  min="0"
                  className="field"
                />
              </Field>
              )}
              {isSolo && selectedDepartment && (
                <div className="self-end pb-1">
                  <p className="sign mb-1.5 text-ink-500">Patients will see</p>
                  <WhereLine department={selectedDepartment} room={editFormData.room} />
                </div>
              )}
            </div>

            <Field label="Bio" htmlFor="bio">
              <textarea id="bio" name="bio" value={editFormData.bio} onChange={handleEditChange} rows="3" className="field" />
            </Field>

            <div className="flex items-center gap-2.5">
              <input
                type="checkbox"
                id="is_available"
                name="is_available"
                checked={editFormData.is_available}
                onChange={handleEditChange}
                className="h-4 w-4 rounded accent-go-600"
              />
              <label htmlFor="is_available" className="text-sm font-medium text-ink-800">
                I am currently available for new appointments
              </label>
            </div>

            <Alert type="error">{saveError}</Alert>

            <div className="flex justify-end border-t border-ink-200 pt-4">
              <button type="submit" className="btn-ink" disabled={saving}>
                <Save size={16} aria-hidden="true" /> {saving ? 'Saving...' : 'Save changes'}
              </button>
            </div>
          </form>
        ) : (
          <dl className="mt-5 grid grid-cols-2 gap-4 rounded-2xl bg-ink-50 p-4 sm:grid-cols-4">
            <Detail label="Qualification">{profile.qualification || 'Not specified'}</Detail>
            <Detail label="Experience">{profile.experience_years} {Number(profile.experience_years) === 1 ? 'year' : 'years'}</Detail>
            <Detail label="Fee a visit">₹{profile.consultation_fee}{profile.fee_grade ? ` · ${profile.fee_grade.name}` : ''}</Detail>
            <Detail label="Room">{profile.room || 'Not set'}</Detail>
            <div className="col-span-2 sm:col-span-4">
              <dt className="sign text-ink-500">Bio</dt>
              <dd className="mt-1 text-sm text-ink-700">{profile.bio || 'No bio provided.'}</dd>
            </div>
          </dl>
        )}
      </section>

      {/* --- 2. Stats --- */}
      <div className="grid gap-4 sm:grid-cols-3">
        {tiles.map(({ label, value, hint, icon: Icon }) => (
          <div key={label} className="card flex items-center gap-4">
            <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-ink-100 text-ink-700">
              <Icon size={20} aria-hidden="true" />
            </span>
            <div>
              <p className="sign text-ink-500">{label}</p>
              <p className="font-display text-3xl font-extrabold tabular-nums leading-tight text-ink-900">{value}</p>
              <p className="text-xs text-ink-500">{hint}</p>
            </div>
          </div>
        ))}
      </div>

      {/* --- 3. Next patient and booked slots --- */}
      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <section className="card">
          <h2 className="font-display text-xl font-extrabold tracking-tight text-ink-900">Next up</h2>
          {nextAppointment ? (
            <div className="mt-4 rounded-2xl bg-go-50 p-4">
              <div className="flex items-start gap-4">
                <div className="shrink-0 rounded-xl bg-white px-3 py-2 text-center">
                  <p className="font-sign text-xl font-extrabold tabular-nums leading-tight text-ink-900">
                    {formatTime(nextAppointment.start_time)}
                  </p>
                  <p className="sign text-ink-600">{dayLabel(nextAppointment.date)}</p>
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-display text-lg font-extrabold text-ink-900">{nextAppointment.patient_name}</p>
                    <StatusPill status={nextAppointment.status} />
                  </div>
                  <p className="text-sm text-ink-700">
                    {formatDate(nextAppointment.date)} · {formatTimeRange(nextAppointment.start_time, nextAppointment.end_time)}
                  </p>
                  {nextAppointment.reason && <p className="mt-1 text-sm text-ink-600">{nextAppointment.reason}</p>}
                  <WhereLine department={nextAppointment.department} room={nextAppointment.room} showName={false} className="mt-2" />
                </div>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <Link className="btn-primary" to={`/doctor/appointments/${nextAppointment.id}/patient`}>
                  View patient details
                </Link>
                <Link className="btn-secondary" to="/appointments">All appointments</Link>
              </div>
            </div>
          ) : (
            <p className="mt-4 rounded-2xl border-2 border-dashed border-ink-200 p-5 text-center text-sm text-ink-500">
              No upcoming appointments found.
            </p>
          )}
        </section>

        <section className="card">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-display text-xl font-extrabold tracking-tight text-ink-900">Booked slots</h2>
            <span className="sign text-ink-500">Updates every 15 seconds</span>
          </div>
          <p className="mt-1 text-sm text-ink-600">Upcoming confirmed appointments.</p>
          {stats.booked_slots?.length ? (
            <ul className="mt-3 divide-y divide-ink-100">
              {stats.booked_slots.map((appointment) => (
                <li key={appointment.id} className="flex flex-col justify-between gap-2 py-3 sm:flex-row sm:items-center">
                  <div className="min-w-0">
                    <p className="font-semibold text-ink-900">{appointment.patient_name}</p>
                    <p className="text-sm text-ink-600">
                      {formatDate(appointment.date)} · {formatTimeRange(appointment.start_time, appointment.end_time)}
                    </p>
                    {appointment.reason && <p className="mt-0.5 text-sm text-ink-500">Reason: {appointment.reason}</p>}
                  </div>
                  <Link
                    className="shrink-0 text-sm font-bold text-go-700 underline-offset-4 hover:underline"
                    to={`/doctor/appointments/${appointment.id}/patient`}
                  >
                    View patient details
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 rounded-2xl border-2 border-dashed border-ink-200 p-5 text-center text-sm text-ink-500">
              No booked slots yet.
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
