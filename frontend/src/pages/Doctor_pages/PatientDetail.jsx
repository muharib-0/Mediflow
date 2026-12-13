import { ArrowLeft, Clock3 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../../api/client';
import Alert from '../../components/Alert';
import PageHeader from '../../components/PageHeader';
import StatusPill from '../../components/StatusPill';
import { getErrorMessage } from '../../utils/errors';
import { formatDate, formatTimeRange } from '../../utils/format';

function Info({ label, children, className = '' }) {
  return (
    <div className={className}>
      <dt className="sign text-ink-500">{label}</dt>
      <dd className="mt-1 text-ink-900">{children}</dd>
    </div>
  );
}

function Chips({ values, tone = 'neutral', empty = 'None reported' }) {
  if (!values?.length) return <span className="text-ink-500">{empty}</span>;
  const classes = tone === 'danger'
    ? 'border border-danger-100 bg-danger-50 text-danger-700'
    : 'bg-ink-100 text-ink-800';
  return (
    <ul className="flex flex-wrap gap-2">
      {values.map((value, index) => (
        <li key={`${value}-${index}`} className={`rounded-full px-3 py-1 text-sm font-semibold ${classes}`}>{value}</li>
      ))}
    </ul>
  );
}

const backLink = (
  <Link to="/appointments" className="btn-secondary">
    <ArrowLeft size={16} aria-hidden="true" />
    Appointments
  </Link>
);

export default function PatientDetail() {
  const { appointmentId } = useParams();
  const [patient, setPatient] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([
      api.get(`/api/appointments/${appointmentId}/patient/`),
      api.get(`/api/appointments/${appointmentId}/history/`),
    ])
      .then(([patientResponse, historyResponse]) => {
        setPatient(patientResponse.data);
        setHistory(historyResponse.data.history || []);
      })
      .catch((err) => {
        setError(err.response?.status === 404
          ? 'This appointment isn’t available. It may have been cancelled, or it isn’t booked with you.'
          : getErrorMessage(err, 'Could not load this patient’s details.'));
      })
      .finally(() => {
        setLoading(false);
      });
  }, [appointmentId]);

  if (error) {
    return (
      <div className="space-y-4">
        <Alert type="error">{error}</Alert>
        {backLink}
      </div>
    );
  }
  if (loading || !patient) return <p className="text-ink-600">Loading patient details...</p>;

  return (
    <>
      <PageHeader
        eyebrow="Patient record"
        title={patient.patient_name || 'Patient details'}
        subtitle="Medical information and previous consultations for this patient."
        action={backLink}
      />

      <section className="card sm:p-6">
        <dl className="grid gap-5 sm:grid-cols-3">
          <Info label="Age">
            <span className="font-display text-2xl font-extrabold">{patient.age ?? 'Not provided'}</span>
          </Info>
          <Info label="Blood group">
            <span className="font-display text-2xl font-extrabold">{patient.blood_type || 'Not provided'}</span>
          </Info>
          <Info label="Contact">
            <span className="break-all text-sm font-semibold">{patient.phone_number || patient.email}</span>
            {patient.phone_number && patient.email && (
              <span className="block break-all text-sm text-ink-600">{patient.email}</span>
            )}
          </Info>
          <Info label="Allergies" className="sm:col-span-3">
            <Chips values={patient.allergies} tone="danger" />
          </Info>
          <Info label="Chronic conditions" className="sm:col-span-3">
            <Chips values={patient.chronic_conditions} />
          </Info>
          <Info label="Family history" className="sm:col-span-3">
            <p className="whitespace-pre-line text-sm">{patient.family_history || 'None reported'}</p>
          </Info>
        </dl>
      </section>

      <section className="card mt-6 sm:p-6">
        <div className="mb-4 flex items-center gap-2">
          <Clock3 size={18} className="text-ink-500" aria-hidden="true" />
          <h2 className="font-display text-xl font-extrabold tracking-tight text-ink-900">Consultation history</h2>
        </div>

        {history.length === 0 ? (
          <p className="text-ink-600">No previous consultations recorded for this patient yet.</p>
        ) : (
          <div className="space-y-3">
            {history.map((visit) => (
              <div key={visit.appointment_id} className="panel">
                <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
                  <div>
                    <p className="font-semibold text-ink-900">{formatDate(visit.date)} · {formatTimeRange(visit.start_time, visit.end_time)}</p>
                    <p className="text-sm text-ink-600">{visit.reason || 'Consultation visit'}</p>
                  </div>
                  <StatusPill status={visit.status} />
                </div>

                {visit.notes && (
                  <p className="mt-3 text-sm text-ink-700">
                    <span className="sign mr-2 text-ink-500">Visit notes</span>
                    {visit.notes}
                  </p>
                )}

                {visit.diagnosis && (
                  <p className="mt-3 text-sm text-ink-800">
                    <span className="font-semibold">Diagnosis:</span> {visit.diagnosis}
                  </p>
                )}

                {visit.prescription?.notes && (
                  <p className="mt-2 text-sm text-ink-700">Prescription notes: {visit.prescription.notes}</p>
                )}

                {visit.prescription?.medications?.length > 0 && (
                  <div className="mt-3 rounded-xl bg-ink-50 p-3">
                    <p className="sign text-ink-500">Medications</p>
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-ink-800">
                      {visit.prescription.medications.map((med, idx) => (
                        <li key={`${visit.appointment_id}-${idx}`}>
                          {med.name} {med.dosage ? `· ${med.dosage}` : ''}
                          {med.frequency ? ` · ${med.frequency}` : ''}
                          {med.duration ? ` · ${med.duration}` : ''}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </>
  );
}
