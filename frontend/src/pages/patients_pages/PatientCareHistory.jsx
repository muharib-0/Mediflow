import { useEffect, useState } from 'react';
import { ChevronDown, ChevronUp, ClipboardList, Pill } from 'lucide-react';
import { getAllPages } from '../../api/client';
import Alert from '../../components/Alert';
import { WhereLine } from '../../components/DeptBadge';
import PageHeader from '../../components/PageHeader';
import StatusPill from '../../components/StatusPill';
import { getErrorMessage } from '../../utils/errors';
import { formatDate, formatTimeRange } from '../../utils/format';

export default function PatientCareHistory() {
  const [checkups, setCheckups] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    async function loadHistory() {
      try {
        setCheckups(await getAllPages('/api/appointments/care-history/'));
      } catch (err) {
        setError(getErrorMessage(err, 'Could not load your care history.'));
      } finally {
        setLoading(false);
      }
    }

    loadHistory();
  }, []);

  return (
    <>
      <PageHeader
        eyebrow="Care history"
        title="My Care History"
        subtitle="Review your previous checkups, doctor notes, and prescriptions."
      />

      <div className="space-y-4">
        <Alert type="error">{error}</Alert>

        {loading ? (
          <p className="text-ink-600">Loading your care history...</p>
        ) : checkups.length ? (
          checkups.map((checkup) => {
            const isExpanded = expandedId === checkup.id;
            const prescription = checkup.prescription;
            const detailsId = `checkup-${checkup.id}-details`;

            return (
              <article key={checkup.id} className="card">
                <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
                  <div className="min-w-0">
                    {(checkup.department || checkup.room) && (
                      <div className="mb-2">
                        {checkup.department ? (
                          <WhereLine department={checkup.department} room={checkup.room} />
                        ) : (
                          <span className="sign text-ink-600">Room {checkup.room}</span>
                        )}
                      </div>
                    )}
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-display text-lg font-extrabold text-ink-900">{checkup.doctor_name}</h2>
                      {checkup.status && <StatusPill status={checkup.status} />}
                    </div>
                    <p className="mt-1 text-sm text-ink-600">
                      {formatDate(checkup.date)} · {formatTimeRange(checkup.start_time, checkup.end_time)}
                    </p>
                    {checkup.reason && <p className="mt-1 text-sm text-ink-600">Reason: {checkup.reason}</p>}
                  </div>

                  <button
                    type="button"
                    className="btn-secondary self-start md:self-auto"
                    onClick={() => setExpandedId(isExpanded ? null : checkup.id)}
                    aria-expanded={isExpanded}
                    aria-controls={detailsId}
                  >
                    {isExpanded ? <ChevronUp size={16} aria-hidden="true" /> : <ChevronDown size={16} aria-hidden="true" />}
                    {isExpanded ? 'Hide details' : 'View checkup'}
                  </button>
                </div>

                {isExpanded && (
                  <div id={detailsId} className="mt-4 space-y-4 border-t border-ink-100 pt-4">
                    {checkup.notes && (
                      <section>
                        <h3 className="sign text-ink-500">Doctor&apos;s notes</h3>
                        <p className="mt-1 whitespace-pre-wrap text-sm text-ink-700">{checkup.notes}</p>
                      </section>
                    )}

                    {prescription ? (
                      <section className="rounded-2xl border border-ink-200 bg-ink-50 p-4">
                        <div className="flex items-center gap-2 text-ink-900">
                          <Pill size={18} aria-hidden="true" />
                          <h3 className="font-display font-extrabold">Prescription</h3>
                        </div>
                        {prescription.diagnosis && <p className="mt-3 text-sm text-ink-700"><strong>Diagnosis:</strong> {prescription.diagnosis}</p>}
                        {prescription.notes && <p className="mt-2 whitespace-pre-wrap text-sm text-ink-700"><strong>Instructions:</strong> {prescription.notes}</p>}
                        {prescription.medications?.length > 0 ? (
                          <>
                            <h4 className="sign mt-4 text-ink-500">Medications</h4>
                            <ul className="mt-2 space-y-2">
                              {prescription.medications.map((medication, index) => (
                                <li key={`${checkup.id}-${index}`} className="rounded-xl bg-white p-3 text-sm text-ink-700">
                                  <span className="font-semibold text-ink-900">
                                    {[
                                      medication.name,
                                      medication.dosage,
                                      medication.frequency,
                                      medication.duration,
                                    ].filter(Boolean).join(' · ')}
                                  </span>
                                  {medication.instructions && (
                                    <p className="mt-1 text-ink-600">Instructions: {medication.instructions}</p>
                                  )}
                                </li>
                              ))}
                            </ul>
                          </>
                        ) : (
                          <p className="mt-3 text-sm text-ink-600">No medications were recorded for this prescription.</p>
                        )}
                      </section>
                    ) : (
                      <div className="flex items-center gap-2 rounded-2xl border border-ink-200 bg-ink-50 p-4 text-sm text-ink-600">
                        <ClipboardList size={18} aria-hidden="true" />
                        No prescription was recorded for this checkup.
                      </div>
                    )}
                  </div>
                )}
              </article>
            );
          })
        ) : (
          <div className="card text-center text-ink-600">No previous checkups yet.</div>
        )}
      </div>
    </>
  );
}
