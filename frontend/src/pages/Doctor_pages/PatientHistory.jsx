import { CalendarDays, Clock3, Eye, Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getAllPages } from '../../api/client';
import Alert from '../../components/Alert';
import PageHeader from '../../components/PageHeader';
import StatusPill from '../../components/StatusPill';
import { getErrorMessage } from '../../utils/errors';
import { formatDate, formatTimeRange } from '../../utils/format';

const statusOptions = [
  ['all', 'All statuses'],
  ['confirmed', 'Confirmed'],
  ['checked_in', 'Checked in'],
  ['in_progress', 'In progress'],
  ['completed', 'Completed'],
];

export default function PatientHistory() {
  const [history, setHistory] = useState([]);
  const [filters, setFilters] = useState({ patient: '', status: 'all', date_from: '', date_to: '' });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const params = new URLSearchParams();
    if (filters.patient.trim()) params.set('patient', filters.patient.trim());
    if (filters.status !== 'all') params.set('status', filters.status);
    if (filters.date_from) params.set('date_from', filters.date_from);
    if (filters.date_to) params.set('date_to', filters.date_to);

    setLoading(true);
    setError('');
    getAllPages(`/api/appointments/patient-history/?${params.toString()}`)
      .then(setHistory)
      .catch((err) => setError(getErrorMessage(err, 'Could not load patient history.')))
      .finally(() => setLoading(false));
  }, [filters]);

  function updateFilter(event) {
    const { name, value } = event.target;
    setFilters((current) => ({ ...current, [name]: value }));
  }

  return (
    <>
      <PageHeader
        eyebrow="Patients"
        title="Patient history"
        subtitle="Review consultation records for patients seen by you."
      />

      <section className="card mb-6">
        <div className="mb-4 flex items-center gap-2">
          <Search size={18} className="text-ink-500" aria-hidden="true" />
          <h2 className="font-display text-lg font-extrabold tracking-tight text-ink-900">Find a consultation</h2>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-4">
          <label className="sm:col-span-2">
            <span className="sign mb-1.5 block text-ink-600">Patient</span>
            <input
              name="patient"
              className="field"
              placeholder="Patient name or email"
              value={filters.patient}
              onChange={updateFilter}
            />
          </label>
          <label className="sm:col-span-2">
            <span className="sign mb-1.5 block text-ink-600">Status</span>
            <select name="status" className="field" value={filters.status} onChange={updateFilter}>
              {statusOptions.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label>
            <span className="sign mb-1.5 block text-ink-600">From</span>
            <input type="date" name="date_from" className="field" value={filters.date_from} onChange={updateFilter} />
          </label>
          <label>
            <span className="sign mb-1.5 block text-ink-600">To</span>
            <input type="date" name="date_to" className="field" value={filters.date_to} onChange={updateFilter} />
          </label>
        </div>
      </section>

      <Alert type="error">{error}</Alert>

      {loading ? (
        <p className="text-ink-600">Loading patient history...</p>
      ) : history.length === 0 ? (
        <div className="card text-center text-ink-600">No patient history matches these filters.</div>
      ) : (
        <section className="space-y-3" aria-label="Consultations">
          {history.map((visit) => (
            <article key={visit.id} className="card">
              <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-display text-lg font-extrabold tracking-tight text-ink-900">
                      {visit.patient_name || 'Unnamed patient'}
                    </h2>
                    <StatusPill status={visit.status} />
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-600">
                    <span className="inline-flex items-center gap-1.5">
                      <CalendarDays size={15} aria-hidden="true" /> {formatDate(visit.date)}
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                      <Clock3 size={15} aria-hidden="true" /> {formatTimeRange(visit.start_time, visit.end_time)}
                    </span>
                  </div>
                  {visit.reason && <p className="mt-1 text-sm text-ink-500">{visit.reason}</p>}
                </div>
                <Link className="btn-secondary shrink-0" to={`/doctor/appointments/${visit.id}/patient`}>
                  <Eye size={16} aria-hidden="true" />
                  View details
                </Link>
              </div>
            </article>
          ))}
        </section>
      )}
    </>
  );
}
