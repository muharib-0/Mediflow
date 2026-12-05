import { useEffect, useState } from 'react';
import { ChevronDown, ChevronUp, ClipboardList, Pill } from 'lucide-react';
import { api } from '../../api/client';
import Alert from '../../components/Alert';
import PageHeader from '../../components/PageHeader';
import { getErrorMessage, unwrapResults } from '../../utils/errors';

function formatDate(date) {
  return new Intl.DateTimeFormat(undefined, {
    day: 'numeric', month: 'short', year: 'numeric',
  }).format(new Date(`${date}T00:00:00`));
}

export default function PatientCareHistory() {
  const [checkups, setCheckups] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    async function loadHistory() {
      try {
        const { data } = await api.get('/api/appointments/care-history/');
        setCheckups(unwrapResults(data));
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
        title="My Care History"
        subtitle="Review your previous checkups, doctor notes, and prescriptions."
      />

      <div className="space-y-4">
        <Alert type="error">{error}</Alert>

        {loading ? (
          <p className="text-slate-600">Loading your care history...</p>
        ) : checkups.length ? (
          checkups.map((checkup) => {
            const isExpanded = expandedId === checkup.id;
            const prescription = checkup.prescription;

            return (
              <article key={checkup.id} className="card">
                <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-bold text-slate-900">{checkup.doctor_name}</h2>
                      <span className="rounded-full bg-emerald-50 px-2 py-1 text-xs font-semibold capitalize text-emerald-700">
                        {checkup.status.replace('_', ' ')}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-slate-600">
                      {formatDate(checkup.date)} | {checkup.start_time} - {checkup.end_time}
                    </p>
                    {checkup.reason && <p className="mt-1 text-sm text-slate-600">Reason: {checkup.reason}</p>}
                  </div>

                  <button
                    className="btn-secondary self-start md:self-auto"
                    onClick={() => setExpandedId(isExpanded ? null : checkup.id)}
                    aria-expanded={isExpanded}
                  >
                    {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                    {isExpanded ? 'Hide details' : 'View checkup'}
                  </button>
                </div>

                {isExpanded && (
                  <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
                    {checkup.notes && (
                      <section>
                        <h3 className="text-sm font-semibold text-slate-800">Doctor's notes</h3>
                        <p className="mt-1 whitespace-pre-wrap text-sm text-slate-600">{checkup.notes}</p>
                      </section>
                    )}

                    {prescription ? (
                      <section className="rounded-xl border border-sky-100 bg-sky-50 p-4">
                        <div className="flex items-center gap-2 text-sky-800">
                          <Pill size={18} />
                          <h3 className="font-semibold">Prescription</h3>
                        </div>
                        {prescription.diagnosis && <p className="mt-3 text-sm text-slate-700"><strong>Diagnosis:</strong> {prescription.diagnosis}</p>}
                        {prescription.notes && <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700"><strong>Instructions:</strong> {prescription.notes}</p>}
                        {prescription.medications?.length > 0 ? (
                          <>
                            <h4 className="mt-3 font-semibold text-slate-800">Medications</h4>
                            <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
                              {prescription.medications.map((medication, index) => (
                                <li key={`${checkup.id}-${index}`}>
                                  <span>
                                    {[
                                      medication.name,
                                      medication.dosage,
                                      medication.frequency,
                                      medication.duration,
                                    ].filter(Boolean).join(' • ')}
                                  </span>
                                  {medication.instructions && (
                                    <p className="mt-1 text-slate-600">Instructions: {medication.instructions}</p>
                                  )}
                                </li>
                              ))}
                            </ul>
                          </>
                        ) : (
                          <p className="mt-3 text-sm text-slate-600">No medications were recorded for this prescription.</p>
                        )}
                      </section>
                    ) : (
                      <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">
                        <ClipboardList size={18} />
                        No prescription was recorded for this checkup.
                      </div>
                    )}
                  </div>
                )}
              </article>
            );
          })
        ) : (
          <div className="card text-center text-slate-600">No previous checkups yet.</div>
        )}
      </div>
    </>
  );
}
