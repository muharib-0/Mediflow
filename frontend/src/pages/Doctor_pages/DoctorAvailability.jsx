import { CalendarPlus, Layers, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api, getAllPages } from '../../api/client';
import Alert from '../../components/Alert';
import PageHeader from '../../components/PageHeader';
import { getErrorMessage } from '../../utils/errors';
import { formatDate, formatTimeRange } from '../../utils/format';

const emptySlot = { date: '', start_time: '', end_time: '' };
const emptyBulkSlot = { date: '', start_time: '', end_time: '', slot_duration: '30' };

function FieldLabel({ children }) {
  return <span className="sign mb-1.5 block text-ink-600">{children}</span>;
}

// Slots grouped under their date, keeping the API's order.
function groupByDate(slots) {
  const groups = new Map();
  slots.forEach((slot) => {
    if (!groups.has(slot.date)) groups.set(slot.date, []);
    groups.get(slot.date).push(slot);
  });
  return [...groups.entries()];
}

export default function DoctorAvailability() {
  const [slots, setSlots] = useState([]);
  const [singleSlot, setSingleSlot] = useState(emptySlot);
  const [bulkSlot, setBulkSlot] = useState(emptyBulkSlot);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  async function loadSlots() {
    setLoading(true);
    setError('');
    try {
      setSlots(await getAllPages('/api/doctors/me/availability/'));
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load your availability.'));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSlots();
  }, []);

  async function createSingleSlot(event) {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    setMessage('');

    try {
      await api.post('/api/doctors/me/availability/', singleSlot);
      setSingleSlot(emptySlot);
      setMessage('Availability slot added.');
      await loadSlots();
    } catch (err) {
      setError(getErrorMessage(err, 'Could not add this slot.'));
    } finally {
      setSubmitting(false);
    }
  }

  async function createBulkSlots(event) {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    setMessage('');

    try {
      const { data } = await api.post('/api/doctors/me/availability/bulk/', bulkSlot);
      setBulkSlot(emptyBulkSlot);
      setMessage(`Created ${data.created_count} slot(s).${data.skipped_count ? ` ${data.skipped_count} existing or overlapping slot(s) skipped.` : ''}`);
      await loadSlots();
    } catch (err) {
      setError(getErrorMessage(err, 'Could not generate availability slots. Check the selected date and times.'));
    } finally {
      setSubmitting(false);
    }
  }

  async function deleteSlot(slotId) {
    setError('');
    setMessage('');

    try {
      await api.delete(`/api/doctors/me/availability/${slotId}/`);
      setMessage('Slot deleted.');
      await loadSlots();
    } catch (err) {
      setError(getErrorMessage(err, 'Could not delete this slot. It may already have an appointment booked.'));
    }
  }

  const bookedCount = slots.filter((slot) => slot.is_booked).length;

  return (
    <>
      <PageHeader
        eyebrow="Your schedule"
        title="Availability"
        subtitle="Create one slot or generate a complete schedule from a date and time range."
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-ink-100 text-ink-700">
              <CalendarPlus size={18} aria-hidden="true" />
            </span>
            <h2 className="font-display text-xl font-extrabold tracking-tight text-ink-900">Add one slot</h2>
          </div>
          <form onSubmit={createSingleSlot} className="mt-5 grid gap-4 sm:grid-cols-3">
            <label>
              <FieldLabel>Date</FieldLabel>
              <input className="field" type="date" value={singleSlot.date} onChange={(e) => setSingleSlot({ ...singleSlot, date: e.target.value })} required />
            </label>
            <label>
              <FieldLabel>Start</FieldLabel>
              <input className="field" type="time" value={singleSlot.start_time} onChange={(e) => setSingleSlot({ ...singleSlot, start_time: e.target.value })} required />
            </label>
            <label>
              <FieldLabel>End</FieldLabel>
              <input className="field" type="time" value={singleSlot.end_time} onChange={(e) => setSingleSlot({ ...singleSlot, end_time: e.target.value })} required />
            </label>
            <button className="btn-ink sm:col-span-3" disabled={submitting}>
              Add slot
            </button>
          </form>
        </section>

        <section className="card">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-go-50 text-go-700">
              <Layers size={18} aria-hidden="true" />
            </span>
            <h2 className="font-display text-xl font-extrabold tracking-tight text-ink-900">Generate multiple slots</h2>
          </div>
          <p className="mt-2 text-sm text-ink-600">Select a working period and appointment length. We create every slot automatically.</p>
          <form onSubmit={createBulkSlots} className="mt-4 grid gap-4 sm:grid-cols-2">
            <label>
              <FieldLabel>Date</FieldLabel>
              <input className="field" type="date" value={bulkSlot.date} onChange={(e) => setBulkSlot({ ...bulkSlot, date: e.target.value })} required />
            </label>
            <label>
              <FieldLabel>Appointment length</FieldLabel>
              <select className="field" value={bulkSlot.slot_duration} onChange={(e) => setBulkSlot({ ...bulkSlot, slot_duration: e.target.value })}>
                <option value="15">15 minutes</option>
                <option value="30">30 minutes</option>
                <option value="45">45 minutes</option>
                <option value="60">60 minutes</option>
              </select>
            </label>
            <label>
              <FieldLabel>From</FieldLabel>
              <input className="field" type="time" value={bulkSlot.start_time} onChange={(e) => setBulkSlot({ ...bulkSlot, start_time: e.target.value })} required />
            </label>
            <label>
              <FieldLabel>Until</FieldLabel>
              <input className="field" type="time" value={bulkSlot.end_time} onChange={(e) => setBulkSlot({ ...bulkSlot, end_time: e.target.value })} required />
            </label>
            <button className="btn-primary sm:col-span-2" disabled={submitting}>
              Generate slots
            </button>
          </form>
        </section>
      </div>

      <div className="mt-6 space-y-4">
        <Alert type="error">{error}</Alert>
        <Alert type="success">{message}</Alert>

        <section className="card">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-display text-xl font-extrabold tracking-tight text-ink-900">Your slots</h2>
            {!loading && slots.length > 0 && (
              <span className="sign text-ink-500">
                {slots.length - bookedCount} open · {bookedCount} booked
              </span>
            )}
          </div>
          {loading ? (
            <p className="mt-4 text-ink-600">Loading slots...</p>
          ) : slots.length ? (
            <div className="mt-4 space-y-5">
              {groupByDate(slots).map(([date, daySlots]) => (
                <div key={date}>
                  <h3 className="sign border-b border-ink-100 pb-2 text-ink-700">{formatDate(date)}</h3>
                  <ul className="divide-y divide-ink-100">
                    {daySlots.map((slot) => (
                      <li key={slot.id} className="flex items-center justify-between gap-3 py-2.5">
                        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
                          <span className="font-sign text-sm font-bold tabular-nums text-ink-900">
                            {formatTimeRange(slot.start_time, slot.end_time)}
                          </span>
                          {slot.is_booked ? (
                            <span className="rounded-full bg-ink-100 px-2.5 py-0.5 text-xs font-bold text-ink-700">Booked</span>
                          ) : (
                            <span className="rounded-full bg-go-100 px-2.5 py-0.5 text-xs font-bold text-go-800">Open</span>
                          )}
                        </div>
                        <button
                          type="button"
                          className="btn-danger shrink-0 px-3 py-1.5 text-xs"
                          onClick={() => deleteSlot(slot.id)}
                          disabled={slot.is_booked}
                          title={slot.is_booked ? 'Booked slots can’t be deleted' : undefined}
                          aria-label={`Delete slot ${formatDate(slot.date)} ${formatTimeRange(slot.start_time, slot.end_time)}`}
                        >
                          <Trash2 size={14} aria-hidden="true" />
                          Delete
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-4 rounded-2xl border-2 border-dashed border-ink-200 p-5 text-center text-sm text-ink-500">
              No availability slots yet.
            </p>
          )}
        </section>
      </div>
    </>
  );
}
