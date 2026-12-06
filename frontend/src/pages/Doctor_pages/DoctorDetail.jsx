import { ArrowLeft } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { api, getAllPages } from '../../api/client';
import Alert from '../../components/Alert';
import { doctorFacts, doctorInitials } from '../../components/DoctorCard';
import { WhereLine } from '../../components/DeptBadge';
import { useAuth } from '../../context/AuthContext';
import { getErrorMessage } from '../../utils/errors';
import { formatDate, formatTime, formatTimeRange } from '../../utils/format';

/** Open slots grouped by day, earliest first: [{ date, slots: [...] }]. */
function groupByDate(slots) {
  const sorted = [...slots].sort((a, b) =>
    `${a.date}T${a.start_time}`.localeCompare(`${b.date}T${b.start_time}`),
  );
  const groups = [];
  sorted.forEach((slot) => {
    const last = groups[groups.length - 1];
    if (last && last.date === slot.date) last.slots.push(slot);
    else groups.push({ date: slot.date, slots: [slot] });
  });
  return groups;
}

function shortDate(date) {
  if (!date) return '';
  return new Intl.DateTimeFormat(undefined, { weekday: 'short', day: 'numeric', month: 'short' })
    .format(new Date(`${date}T00:00:00`));
}

export default function DoctorDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuth();
  const [doctor, setDoctor] = useState(null);
  const [slots, setSlots] = useState([]);
  const [pickedSlot, setPickedSlot] = useState(null); // highlighted in the grid
  const [selectedSlot, setSelectedSlot] = useState(null); // open in the confirm dialog
  const [bookedSlot, setBookedSlot] = useState(null);
  const [reason, setReason] = useState('');
  const [loading, setLoading] = useState(true);
  const [booking, setBooking] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  useEffect(() => {
    let mounted = true;

    async function load() {
      if (!/^\d+$/.test(String(id))) {
        navigate('/doctors', { replace: true });
        return;
      }

      setLoading(true);
      setError('');
      try {
        const [{ data: doctorData }, slotsData] = await Promise.all([
          api.get(`/api/doctors/${id}/`),
          getAllPages('/api/doctors/availability/', { params: { doctor_id: id } }),
        ]);
        if (!mounted) return;
        setDoctor(doctorData);
        setSlots(slotsData);
      } catch (err) {
        if (mounted) setError(getErrorMessage(err, 'Could not load this doctor’s details.'));
      } finally {
        if (mounted) setLoading(false);
      }
    }

    load();
    return () => {
      mounted = false;
    };
  }, [id, navigate]);

  // Escape closes the confirm dialog (unless a booking is in flight).
  useEffect(() => {
    if (!selectedSlot) return undefined;
    function onKey(event) {
      if (event.key === 'Escape' && !booking) setSelectedSlot(null);
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [selectedSlot, booking]);

  const days = useMemo(() => groupByDate(slots), [slots]);

  function beginBooking(slot) {
    setError('');
    setMessage('');
    setBookedSlot(null);
    if (!user) {
      navigate('/login', { state: { from: location } });
      return;
    }
    setSelectedSlot(slot);
  }

  async function bookSelectedSlot(event) {
    event.preventDefault();
    if (!selectedSlot) return;

    setBooking(true);
    setError('');
    try {
      await api.post(`/api/appointments/book/${selectedSlot.id}/`, { reason });
      setSlots((current) => current.filter((slot) => slot.id !== selectedSlot.id));
      setBookedSlot(selectedSlot);
      setPickedSlot(null);
      setSelectedSlot(null);
      setReason('');
      setMessage('Appointment booked successfully. You can view it in My appointments.');
    } catch (err) {
      setError(getErrorMessage(err, 'Could not book this slot. It may have just been booked by another patient.'));
      setSelectedSlot(null);
    } finally {
      setBooking(false);
    }
  }

  if (loading) return <p className="text-center text-ink-600">Loading doctor details...</p>;
  if (!doctor) return <Alert type="error">{error || 'Doctor not found.'}</Alert>;

  const doctorName = doctor.full_name || `Dr. ${doctor.first_name} ${doctor.last_name}`;
  const department = doctor.department;
  const firstSlot = days[0]?.slots[0];

  return (
    <>
      <Link to="/doctors" className="mb-5 inline-flex items-center gap-1.5 text-sm font-semibold text-ink-600 hover:text-ink-900">
        <ArrowLeft size={16} aria-hidden="true" /> All doctors
      </Link>

      <div className="mb-5 space-y-3">
        <Alert type="error">{error}</Alert>
        <Alert type="success">
          {message && bookedSlot && (
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
              <div className="w-fit rounded-xl bg-white px-4 py-2 text-center">
                <strong className="block font-sign text-2xl font-extrabold leading-tight tabular-nums text-ink-900">
                  {formatTime(bookedSlot.start_time)}
                </strong>
                <span className="sign text-ink-600">{shortDate(bookedSlot.date)}</span>
              </div>
              <div className="min-w-0 flex-1">
                <p className="font-display text-lg font-extrabold text-ink-900">You&apos;re all set</p>
                <p className="mt-0.5 font-normal text-ink-700">
                  {doctorName}, {formatDate(bookedSlot.date)}. {message}
                </p>
                <WhereLine department={department} room={doctor.room} showName={false} className="mt-2" />
              </div>
              <Link className="btn-secondary self-start sm:self-auto" to="/appointments">My appointments</Link>
            </div>
          )}
        </Alert>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:items-start">
        <section className="overflow-hidden rounded-card bg-white shadow-soft">
          <div className="flex min-h-[44px] items-center bg-ink-100 px-5 py-3">
            {department ? (
              <WhereLine department={department} room={doctor.room} />
            ) : (
              <span className="sign text-ink-600">
                {['Department not set', doctor.room && `Room ${doctor.room}`].filter(Boolean).join(' · ')}
              </span>
            )}
          </div>

          <div className="p-5 sm:p-6">
            <div className="flex items-center gap-4">
              <span
                className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-warm-100 font-display text-xl font-extrabold text-warm-600"
                aria-hidden="true"
              >
                {doctorInitials(doctor)}
              </span>
              <div className="min-w-0">
                <h1 className="font-display text-3xl font-extrabold leading-tight tracking-tight text-ink-900">{doctorName}</h1>
                {department && (
                  <p className="mt-0.5 text-ink-600">
                    {[department.patient_label, department.name].filter(Boolean).join(' · ')}
                  </p>
                )}
              </div>
            </div>

            <p className="mt-5 text-sm text-ink-700">{doctorFacts(doctor)}</p>

            <div className="mt-5 border-t border-ink-100 pt-5">
              <h2 className="font-bold text-ink-900">About the doctor</h2>
              <p className="mt-2 whitespace-pre-line leading-7 text-ink-600">{doctor.bio || 'No bio has been added yet.'}</p>
            </div>
          </div>
        </section>

        <section className="card p-5 sm:p-6">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-display text-xl font-extrabold text-ink-900">Available slots</h2>
            {firstSlot && (
              <p className="text-sm font-bold text-warm-600">
                Next free: {shortDate(firstSlot.date)}, {formatTime(firstSlot.start_time)}
              </p>
            )}
          </div>
          <p className="mt-1 text-sm text-ink-600">Choose a time, then confirm your booking.</p>

          {days.length ? (
            <>
              <div className="mt-5 space-y-5">
                {days.map((day) => (
                  <div key={day.date} role="group" aria-labelledby={`day-${day.date}`}>
                    <h3 id={`day-${day.date}`} className="sign mb-2 text-ink-600">{formatDate(day.date)}</h3>
                    <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
                      {day.slots.map((slot) => {
                        const picked = pickedSlot?.id === slot.id;
                        return (
                          <button
                            key={slot.id}
                            type="button"
                            className={`slot ${picked ? 'slot-selected' : ''}`}
                            aria-pressed={picked}
                            aria-label={`${formatDate(slot.date)}, ${formatTimeRange(slot.start_time, slot.end_time)}`}
                            title={formatTimeRange(slot.start_time, slot.end_time)}
                            onClick={() => setPickedSlot(picked ? null : slot)}
                          >
                            {formatTime(slot.start_time)}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>

              <div className="sticky bottom-3 mt-6">
                <button
                  type="button"
                  className="btn-primary w-full py-3 text-base shadow-lift"
                  disabled={!pickedSlot}
                  onClick={() => beginBooking(pickedSlot)}
                >
                  {pickedSlot
                    ? `Book ${formatTime(pickedSlot.start_time)}, ${shortDate(pickedSlot.date)}`
                    : 'Pick a time to book'}
                </button>
              </div>
            </>
          ) : (
            <p className="mt-5 rounded-2xl bg-ink-50 p-4 text-ink-600">No upcoming open slots are available right now.</p>
          )}
        </section>
      </div>

      {selectedSlot && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-ink-900/40 p-4 sm:items-center">
          <form
            onSubmit={bookSelectedSlot}
            role="dialog"
            aria-modal="true"
            aria-labelledby="confirm-title"
            className="w-full max-w-md rounded-card bg-white p-6 shadow-lift"
          >
            <h2 id="confirm-title" className="font-display text-2xl font-extrabold text-ink-900">Confirm appointment</h2>
            <div className="mt-4 flex items-center gap-4 rounded-2xl bg-ink-50 p-3">
              <div className="rounded-xl bg-white px-3 py-2 text-center">
                <strong className="block font-sign text-xl font-extrabold leading-tight tabular-nums text-ink-900">
                  {formatTime(selectedSlot.start_time)}
                </strong>
                <span className="sign text-ink-600">{shortDate(selectedSlot.date)}</span>
              </div>
              <div className="min-w-0">
                <p className="font-bold text-ink-900">{doctorName}</p>
                <p className="text-sm text-ink-600">
                  {formatDate(selectedSlot.date)} · {formatTimeRange(selectedSlot.start_time, selectedSlot.end_time)}
                </p>
                <WhereLine department={department} room={doctor.room} showName={false} className="mt-1" />
              </div>
            </div>
            <label className="mt-5 block">
              <span className="mb-1 block text-sm font-medium text-ink-800">
                Reason for visit <span className="text-ink-400">(optional)</span>
              </span>
              <textarea
                className="field min-h-24"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                placeholder="Briefly describe what you need help with"
                autoFocus
              />
            </label>
            <div className="mt-5 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
              <button type="button" className="btn-secondary" onClick={() => setSelectedSlot(null)} disabled={booking}>Cancel</button>
              <button className="btn-primary" disabled={booking}>{booking ? 'Booking...' : 'Confirm booking'}</button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
