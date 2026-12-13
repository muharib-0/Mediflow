import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, getAllPages } from '../api/client';
import Alert from '../components/Alert';
import { WhereLine } from '../components/DeptBadge';
import PageHeader from '../components/PageHeader';
import StatusPill from '../components/StatusPill';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../utils/errors';
import { formatDate, formatTime, formatTimeRange, isToday, slotStart } from '../utils/format';

function isTomorrow(date) {
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  return new Date(`${date}T00:00:00`).toDateString() === tomorrow.toDateString();
}

// "Mon 7 Dec" for the big time block.
function shortDay(date) {
  return new Intl.DateTimeFormat(undefined, { weekday: 'short', day: 'numeric', month: 'short' })
    .format(new Date(`${date}T00:00:00`));
}

function allSetHeading(date) {
  if (isToday(date)) return 'You’re all set for today';
  if (isTomorrow(date)) return 'You’re all set for tomorrow';
  return 'You’re all set';
}

// Department, floor and room. Falls back to the room alone when the doctor
// has no department yet.
function Where({ department, room, className = '' }) {
  if (department) return <WhereLine department={department} room={room} className={className} />;
  if (room) return <span className={`sign block text-ink-700 ${className}`}>{room}</span>;
  return null;
}

export default function AppointmentList() {
  const { user } = useAuth();
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [notesDrafts, setNotesDrafts] = useState({});
  const [prescriptionDrafts, setPrescriptionDrafts] = useState({});
  const [updatingId, setUpdatingId] = useState(null);
  const [prescribingId, setPrescribingId] = useState(null);
  const [expandedId, setExpandedId] = useState(null); // which card's prescription form is open

  async function loadAppointments() {
    setLoading(true);
    setError('');
    try {
      setAppointments(await getAllPages('/api/appointments/mine/'));
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load appointments.'));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAppointments();
  }, []);

  // Past appointments belong in the patient-facing My Care History page.
  // Doctors already have their own Patient History workflow.
  const visibleAppointments = appointments.filter(
    (a) => {
      if (user.role === 'doctor') return !['completed', 'no_show'].includes(a.status);
      return new Date(`${a.date}T${a.end_time}`) > new Date() && a.status !== 'cancelled';
    }
  );

  // Patients see their soonest visit as the green "You're all set" card.
  const featured = user.role === 'patient' && visibleAppointments.length
    ? visibleAppointments.reduce((soonest, a) => (slotStart(a) < slotStart(soonest) ? a : soonest))
    : null;
  const otherAppointments = visibleAppointments.filter((a) => a !== featured);

  async function cancelAppointment(appointmentId) {
    setError('');
    setMessage('');

    try {
      await api.post(`/api/appointments/${appointmentId}/cancel/`);
      setMessage('Appointment cancelled.');
      await loadAppointments();
    } catch (err) {
      setError(getErrorMessage(err, 'Could not cancel this appointment.'));
    }
  }

  // The buttons mirror the server's rules (Appointment.ALLOWED_TRANSITIONS and
  // transition_error): check-in/start only on the day, completed/no-show only
  // after the start time. The API still enforces them; this just avoids
  // offering buttons that can only fail.
  function hasStarted(appointment) {
    return slotStart(appointment) <= new Date();
  }

  async function markStatus(appointmentId, status) {
    setError('');
    setMessage('');
    setUpdatingId(appointmentId);

    try {
      await api.post(`/api/appointments/${appointmentId}/status/`, {
        status,
        notes: notesDrafts[appointmentId] || '',
      });

      const statusMessage = {
        confirmed: 'Appointment confirmed.',
        checked_in: 'Patient checked in.',
        in_progress: 'Consultation started.',
        completed: 'Marked as completed.',
        no_show: 'Marked as no-show.',
      }[status] || 'Appointment updated.';

      setMessage(statusMessage);
      await loadAppointments();
    } catch (err) {
      setError(getErrorMessage(err, 'Could not update this appointment.'));
    } finally {
      setUpdatingId(null);
    }
  }

  function getDoctorActions(appointment) {
    const today = isToday(appointment.date);
    const started = hasStarted(appointment);

    if (appointment.status === 'confirmed') {
      return [
        ...(today ? [{ status: 'checked_in', label: 'Check in' }] : []),
        ...(today ? [{ status: 'in_progress', label: 'Start consultation' }] : []),
        // The patient never arrived.
        ...(started ? [{ status: 'no_show', label: 'Mark no-show' }] : []),
      ];
    }
    if (appointment.status === 'checked_in') {
      return [
        ...(today ? [{ status: 'in_progress', label: 'Start consultation' }] : []),
        ...(started ? [{ status: 'completed', label: 'Mark completed' }] : []),
      ];
    }
    if (appointment.status === 'in_progress') {
      return started ? [{ status: 'completed', label: 'Mark completed' }] : [];
    }
    return [];
  }

  // Opening an existing prescription pre-fills the form, so saving an edit
  // doesn't overwrite it with blanks.
  function togglePrescription(appointment) {
    if (expandedId === appointment.id) {
      setExpandedId(null);
      return;
    }
    const rx = appointment.prescription;
    if (rx && !prescriptionDrafts[appointment.id]) {
      setPrescriptionDrafts((prev) => ({
        ...prev,
        [appointment.id]: {
          diagnosis: rx.diagnosis || '',
          notes: rx.notes || '',
          medications: (rx.medications || [])
            .map((m) => [m.name, m.dosage, m.frequency, m.duration, m.instructions].join(' | '))
            .join('\n'),
        },
      }));
    }
    setExpandedId(appointment.id);
  }

  async function submitPrescription(appointmentId, isUpdate) {
    setError('');
    setMessage('');
    setPrescribingId(appointmentId);

    try {
      const draft = prescriptionDrafts[appointmentId] || {};
      const medicationLines = (draft.medications || '')
        .split('\n')
        .map((line) => line.trim())
        .filter(Boolean);

      const medications = medicationLines.map((line) => {
        const parts = line.split('|').map((item) => item.trim());
        const [name, dosage, frequency, duration, instructions] = parts;

        return {
          name: name || '',
          dosage: dosage || '',
          frequency: frequency || '',
          duration: duration || '',
          instructions: instructions || '',
        };
      }).filter((item) => item.name || item.dosage || item.frequency);

      // POST creates the prescription; PUT corrects an existing one.
      await api[isUpdate ? 'put' : 'post'](`/api/appointments/${appointmentId}/prescription/`, {
        diagnosis: draft.diagnosis || '',
        notes: draft.notes || '',
        medications,
      });

      setMessage(isUpdate ? 'Prescription updated.' : 'Prescription saved.');
      setExpandedId(null);
      await loadAppointments();
    } catch (err) {
      setError(getErrorMessage(err, 'Could not save prescription.'));
    } finally {
      setPrescribingId(null);
    }
  }

  function renderFeatured(appointment) {
    const canCancel = appointment.status === 'confirmed' && !hasStarted(appointment);

    return (
      <article
        key={appointment.id}
        className="card grid items-center gap-4 border border-go-100 bg-go-50 shadow-none sm:grid-cols-[auto_minmax(0,1fr)] lg:grid-cols-[auto_minmax(0,1fr)_auto]"
      >
        <div className="w-fit rounded-xl bg-white px-4 py-2.5 text-center">
          <p className="font-sign text-2xl font-extrabold tabular-nums leading-tight text-ink-900">
            {formatTime(appointment.start_time)}
          </p>
          <p className="sign text-ink-600">{shortDay(appointment.date)}</p>
        </div>

        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-display text-xl font-extrabold tracking-tight text-ink-900">
              {allSetHeading(appointment.date)}
            </h2>
            {appointment.status !== 'confirmed' && <StatusPill status={appointment.status} />}
          </div>
          <p className="mt-1 text-sm text-ink-800">
            <span className="font-semibold">{appointment.doctor_name}</span>.{' '}
            {{
              checked_in: 'You’re checked in. The doctor will call you shortly.',
              in_progress: 'Your consultation is in progress.',
            }[appointment.status] || 'Please arrive 10 minutes early.'}
          </p>
          <p className="mt-0.5 text-sm text-ink-600">
            {formatDate(appointment.date)} · {formatTimeRange(appointment.start_time, appointment.end_time)}
            {appointment.reason && <> · {appointment.reason}</>}
          </p>
          <Where department={appointment.department} room={appointment.room} className="mt-2" />
        </div>

        {canCancel && (
          <div className="flex flex-wrap gap-2 sm:col-span-2 lg:col-span-1 lg:justify-end">
            <button className="btn-danger" onClick={() => cancelAppointment(appointment.id)}>
              Cancel
            </button>
          </div>
        )}
      </article>
    );
  }

  function renderCard(appointment) {
    const doctorActions = user.role === 'doctor' ? getDoctorActions(appointment) : [];
    const canPrescribe = user.role === 'doctor' && ['checked_in', 'in_progress', 'completed'].includes(appointment.status);
    const isExpanded = expandedId === appointment.id;

    return (
      <article key={appointment.id} className="card flex flex-col gap-4">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-start">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-display text-lg font-extrabold tracking-tight text-ink-900">
                {user.role === 'doctor' ? appointment.patient_name : appointment.doctor_name}
              </h2>
              <StatusPill status={appointment.status} />
            </div>
            <p className="mt-1 text-sm font-medium text-ink-700">
              {formatDate(appointment.date)} · {formatTimeRange(appointment.start_time, appointment.end_time)}
            </p>
            {appointment.reason && <p className="mt-0.5 text-sm text-ink-600">{appointment.reason}</p>}
            <Where department={appointment.department} room={appointment.room} className="mt-2" />
          </div>

          <div className="flex flex-wrap gap-2 md:justify-end">
            {appointment.status === 'confirmed' && !hasStarted(appointment) && (
              <button className="btn-danger" onClick={() => cancelAppointment(appointment.id)}>
                Cancel
              </button>
            )}
            {user.role === 'doctor' && appointment.status !== 'cancelled' && (
              <Link className="btn-secondary" to={`/doctor/appointments/${appointment.id}/patient`}>
                View patient details
              </Link>
            )}
            {canPrescribe && (
              <button
                className="btn-secondary"
                aria-expanded={isExpanded}
                onClick={() => togglePrescription(appointment)}
              >
                {appointment.prescription ? 'View/edit prescription' : 'Add prescription'}
              </button>
            )}
          </div>
        </div>

        {doctorActions.length > 0 && (
          <div className="flex flex-col gap-2 rounded-2xl bg-ink-50 p-3 md:flex-row md:items-center">
            <input
              type="text"
              aria-label="Visit notes"
              placeholder="Visit notes (optional)"
              className="field flex-1"
              value={notesDrafts[appointment.id] || ''}
              onChange={(e) => setNotesDrafts((prev) => ({ ...prev, [appointment.id]: e.target.value }))}
            />
            <div className="flex flex-wrap gap-2">
              {doctorActions.map((action) => (
                <button
                  key={action.status}
                  className={action.status === 'completed' ? 'btn-primary' : action.status === 'in_progress' ? 'btn-ink' : 'btn-secondary'}
                  disabled={updatingId === appointment.id}
                  onClick={() => markStatus(appointment.id, action.status)}
                >
                  {action.label}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Everything below is hidden until the doctor explicitly asks
            for it — this is the "click for details" behavior instead
            of dumping notes/prescription text into every card. */}
        {isExpanded && canPrescribe && (
          <div className="border-t border-ink-100 pt-4">
            {appointment.notes && (
              <p className="mb-3 text-sm text-ink-600">
                <span className="sign mr-2 text-ink-500">Visit notes</span>
                {appointment.notes}
              </p>
            )}
            {appointment.prescription && (
              <div className="mb-4 rounded-2xl border border-go-100 bg-go-50 p-4 text-sm text-go-800">
                <p className="sign text-go-700">Current prescription</p>
                <p className="mt-2">Diagnosis: {appointment.prescription.diagnosis || 'Not recorded'}</p>
                {appointment.prescription.notes && <p className="mt-1">Notes: {appointment.prescription.notes}</p>}
                {appointment.prescription.medications?.length > 0 && (
                  <ul className="mt-2 list-disc space-y-0.5 pl-5">
                    {appointment.prescription.medications.map((med, idx) => (
                      <li key={idx}>{med.name} {med.dosage} · {med.frequency} · {med.duration}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            <p className="mb-2 font-display font-extrabold text-ink-900">
              {appointment.prescription ? 'Update prescription' : 'Write prescription'}
            </p>
            <div className="grid gap-2 md:grid-cols-2">
              <input
                type="text"
                className="field"
                aria-label="Diagnosis"
                placeholder="Diagnosis"
                value={prescriptionDrafts[appointment.id]?.diagnosis || ''}
                onChange={(e) => setPrescriptionDrafts((prev) => ({
                  ...prev,
                  [appointment.id]: { ...(prev[appointment.id] || {}), diagnosis: e.target.value },
                }))}
              />
              <textarea
                className="field md:col-span-2"
                rows="3"
                aria-label="Clinical notes"
                placeholder="Clinical notes / advice"
                value={prescriptionDrafts[appointment.id]?.notes || ''}
                onChange={(e) => setPrescriptionDrafts((prev) => ({
                  ...prev,
                  [appointment.id]: { ...(prev[appointment.id] || {}), notes: e.target.value },
                }))}
              />
              <textarea
                className="field md:col-span-2"
                rows="3"
                aria-label="Medications"
                placeholder="Medication list: name | dosage | frequency | duration | instructions (one per line)"
                value={prescriptionDrafts[appointment.id]?.medications || ''}
                onChange={(e) => setPrescriptionDrafts((prev) => ({
                  ...prev,
                  [appointment.id]: { ...(prev[appointment.id] || {}), medications: e.target.value },
                }))}
              />
            </div>
            <div className="mt-3 flex justify-end">
              <button
                className="btn-primary"
                disabled={prescribingId === appointment.id}
                onClick={() => submitPrescription(appointment.id, Boolean(appointment.prescription))}
              >
                {prescribingId === appointment.id ? 'Saving...' : 'Save prescription'}
              </button>
            </div>
          </div>
        )}
      </article>
    );
  }

  return (
    <>
      <PageHeader
        eyebrow={user.role === 'doctor' ? 'Your clinic' : 'Your visits'}
        title="My appointments"
        subtitle={user.role === 'doctor' ? 'Appointments booked with you.' : 'Your upcoming appointments.'}
      />

      <div className="space-y-4">
        <Alert type="error">{error}</Alert>
        <Alert type="success">{message}</Alert>

        {loading ? (
          <p className="text-ink-600">Loading appointments...</p>
        ) : visibleAppointments.length ? (
          <>
            {featured && renderFeatured(featured)}
            {featured && otherAppointments.length > 0 && (
              <h2 className="sign pt-2 text-ink-500">Also coming up</h2>
            )}
            {otherAppointments.map(renderCard)}
          </>
        ) : (
          <div className="card text-center text-ink-600">
            <p>No appointments yet.</p>
            {user.role === 'patient' && (
              <Link to="/doctors" className="btn-primary mt-4">Book a visit</Link>
            )}
          </div>
        )}
      </div>
    </>
  );
}
