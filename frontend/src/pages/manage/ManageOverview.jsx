import { useEffect, useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { api } from '../../api/client';
import Alert from '../../components/Alert';
import DeptBadge from '../../components/DeptBadge';
import PageHeader from '../../components/PageHeader';
import { useClinic } from '../../context/ClinicContext';
import { getErrorMessage } from '../../utils/errors';

const TILES = [
  ['appointments_today', 'Appointments today'],
  ['appointments_next_7_days', 'Next 7 days'],
  ['active_doctors', 'Doctors taking bookings'],
  ['patients', 'Patients'],
  ['no_shows_30_days', 'No-shows, last 30 days'],
  ['cancellations_30_days', 'Cancellations, last 30 days'],
];

export default function ManageOverview() {
  const { clinic } = useClinic();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.get('/api/manage/overview/')
      .then(({ data: overview }) => setData(overview))
      .catch((err) => setError(getErrorMessage(err, 'Could not load the overview.')));
  }, []);

  // First run: decide hospital or solo practice before anything else.
  if (clinic && !clinic.is_set_up) return <Navigate to="/manage/setup" replace />;
  if (error) return <Alert type="error">{error}</Alert>;
  if (!data) return <p className="text-ink-600">Loading overview...</p>;

  const departments = [...data.upcoming_by_department].sort((a, b) => b.upcoming - a.upcoming);
  const maxUpcoming = Math.max(1, ...departments.map((d) => d.upcoming));

  return (
    <>
      <PageHeader eyebrow="Clinic admin" title="Overview" subtitle="Today's bookings, doctors waiting for approval, and where next week's visits are." />

      <div className="grid gap-6">
        {data.pending_doctors > 0 && (
          <Link
            to="/manage/doctors?status=pending"
            className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-caution-100 bg-caution-50 px-5 py-4 text-caution-700 transition hover:border-caution-600"
          >
            <span>
              <strong className="font-display text-lg">
                {data.pending_doctors} {data.pending_doctors === 1 ? 'doctor is' : 'doctors are'} waiting for approval
              </strong>
              <span className="block text-sm">Patients can&apos;t see or book them until you check their credentials.</span>
            </span>
            <span className="btn-ink">Review now</span>
          </Link>
        )}

        <section aria-label="Key numbers" className="grid grid-cols-2 gap-3 md:grid-cols-3">
          {TILES.map(([key, label]) => (
            <div key={key} className="card">
              <p className="sign text-ink-500">{label}</p>
              <p className="mt-2 font-sign text-3xl font-extrabold tabular-nums text-ink-900">{data[key]}</p>
            </div>
          ))}
        </section>

        <section className="card">
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-display text-xl font-extrabold">Visits in the next 7 days, by department</h2>
            <Link to="/manage/departments" className="text-sm font-bold text-go-700 underline underline-offset-4">Manage departments</Link>
          </div>
          {departments.every((d) => d.upcoming === 0) ? (
            <p className="text-ink-600">No visits booked for the next 7 days yet.</p>
          ) : (
            <ul className="grid gap-3">
              {departments.map((dept) => (
                <li key={dept.id} className="grid grid-cols-[minmax(0,180px)_minmax(0,1fr)_3ch] items-center gap-3">
                  <span className="flex min-w-0 items-center gap-2">
                    <DeptBadge department={dept} size="sm" />
                    <span className="truncate text-sm font-medium">{dept.name}</span>
                  </span>
                  <span className="h-2.5 overflow-hidden rounded-full bg-ink-100" aria-hidden="true">
                    <span
                      className="block h-full rounded-full"
                      style={{ width: `${(dept.upcoming / maxUpcoming) * 100}%`, backgroundColor: dept.color }}
                    />
                  </span>
                  <span className="text-right font-sign text-sm font-bold tabular-nums">{dept.upcoming}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </>
  );
}
