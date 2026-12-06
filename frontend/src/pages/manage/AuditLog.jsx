import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import Alert from '../../components/Alert';
import PageHeader from '../../components/PageHeader';
import { getErrorMessage } from '../../utils/errors';

const stamp = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' });

export default function AuditLog() {
  const [rows, setRows] = useState([]);
  const [next, setNext] = useState('/api/manage/audit/');
  const [count, setCount] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function loadMore(url = next, { replace = false } = {}) {
    if (!url) return;
    setLoading(true);
    try {
      const { data } = await api.get(url);
      // replace on the first load, so StrictMode's double effect can't duplicate rows
      setRows((current) => (replace ? data.results : [...current, ...data.results]));
      setNext(data.next);
      setCount(data.count);
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load the access log.'));
    } finally {
      setLoading(false);
    }
  }

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { loadMore('/api/manage/audit/', { replace: true }); }, []);

  return (
    <>
      <PageHeader
        eyebrow="Clinic admin"
        title="Record access"
        subtitle="Every time a doctor opens a patient's medical profile or visit history, it's logged here. The log can't be edited."
      />

      <Alert type="error">{error}</Alert>

      {count === 0 ? (
        <div className="panel text-center text-ink-600">No one has opened a patient record yet.</div>
      ) : (
        <div className="card overflow-x-auto p-0">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="border-b border-ink-100">
              <tr>
                {['When', 'Doctor', 'Patient', 'Record', 'Visit'].map((h) => (
                  <th key={h} scope="col" className="sign px-5 py-3 text-ink-500">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-100">
              {rows.map((row) => (
                <tr key={row.id}>
                  <td className="whitespace-nowrap px-5 py-3 tabular-nums text-ink-700">{stamp.format(new Date(row.accessed_at))}</td>
                  <td className="px-5 py-3 font-medium">{row.doctor_name}</td>
                  <td className="px-5 py-3">{row.patient_name}</td>
                  <td className="px-5 py-3">
                    <span className="chip">{row.record_label}</span>
                  </td>
                  <td className="px-5 py-3 font-sign tabular-nums text-ink-600">{row.appointment_id ? `#${row.appointment_id}` : '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {loading && <p className="px-5 py-4 text-ink-600">Loading...</p>}
        </div>
      )}

      {count !== null && count > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-ink-600">
          <span>Showing {rows.length} of {count}</span>
          {next && <button className="btn-secondary" disabled={loading} onClick={() => loadMore()}>Load older entries</button>}
        </div>
      )}
    </>
  );
}
