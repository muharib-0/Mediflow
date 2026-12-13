import React, { useState, useEffect } from 'react';
import { Activity, ClipboardList, Pencil, Pill, Save, X } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from '../../api/client';
import Alert from '../../components/Alert';
import { getErrorMessage } from '../../utils/errors';

const BLOOD_TYPES = ['Unknown', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];

// Chart colours taken from the ink tokens in tailwind.config.js.
const CHART = { line: '#15233f', grid: '#eef1f6', axis: '#6b7690' };

function SectionTitle({ icon: Icon, children, action }) {
  return (
    <div className="mb-4 flex items-center justify-between gap-3">
      <div className="flex items-center gap-2">
        <span className="grid h-8 w-8 place-items-center rounded-xl bg-ink-100 text-ink-700">
          <Icon size={17} aria-hidden="true" />
        </span>
        <h2 className="font-display text-lg font-extrabold text-ink-900">{children}</h2>
      </div>
      {action}
    </div>
  );
}

export default function PatientDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [isEditing, setIsEditing] = useState(false);
  const [editFormData, setEditFormData] = useState({});
  const [profileError, setProfileError] = useState('');
  const [showMetricForm, setShowMetricForm] = useState(false);
  const [metricForm, setMetricForm] = useState({ weight_lbs: '', bmi: '' });
  const [metricError, setMetricError] = useState('');

  // Helper function to calculate age from Date of Birth
  const calculateAge = (dob) => {
    if (!dob) return "N/A";
    const birthDate = new Date(dob);
    const today = new Date();
    let age = today.getFullYear() - birthDate.getFullYear();
    const m = today.getMonth() - birthDate.getMonth();
    if (m < 0 || (m === 0 && today.getDate() < birthDate.getDate())) {
        age--;
    }
    return age;
  };

  const fetchDashboardData = async () => {
    try {
      const response = await api.get('/api/patients/dashboard/');
      setData(response.data);

      setEditFormData({
        date_of_birth: response.data.date_of_birth || '',
        blood_type: response.data.blood_type || 'Unknown',
        allergies: response.data.allergies.join(', '),
        chronic_conditions: response.data.chronic_conditions.join(', '),
        family_history: response.data.family_history || ''
      });
    } catch (err) {
      setError('Failed to load dashboard data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const handleEditChange = (e) => {
    setEditFormData({ ...editFormData, [e.target.name]: e.target.value });
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setProfileError('');
    try {
      const payload = {
        ...editFormData,
        allergies: editFormData.allergies.split(',').map(item => item.trim()).filter(Boolean),
        chronic_conditions: editFormData.chronic_conditions.split(',').map(item => item.trim()).filter(Boolean),
      };

      await api.post('/api/patients/profile/', payload);
      setIsEditing(false);
      fetchDashboardData();
    } catch (err) {
      setProfileError(getErrorMessage(err, 'Failed to update profile.'));
    }
  };

  const handleLogMetric = async (e) => {
    e.preventDefault();
    setMetricError('');
    try {
      await api.post('/api/patients/metrics/', metricForm);
      setMetricForm({ weight_lbs: '', bmi: '' });
      setShowMetricForm(false);
      fetchDashboardData();
    } catch (err) {
      setMetricError(getErrorMessage(err, 'Could not save this entry.'));
    }
  };

  if (loading) return <p className="p-6 text-center text-ink-600">Loading...</p>;
  if (!data) return <Alert type="error">{error || 'Failed to load dashboard data.'}</Alert>;

  // DRF sends decimals as strings; the chart needs numbers.
  const chartMetrics = (data.recent_metrics || []).map((m) => ({ ...m, weight_lbs: Number(m.weight_lbs) }));
  const initials = [data.user_info.first_name, data.user_info.last_name]
    .filter(Boolean)
    .map((part) => part[0].toUpperCase())
    .join('');
  const contact = [data.user_info.email, data.user_info.phone_number].filter(Boolean).join(' · ');

  return (
    <div className="space-y-6">
      {/* --- 1. Header & Profile Section --- */}
      <section className="card p-5 sm:p-6">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start">
          <span
            className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-warm-100 font-display text-xl font-extrabold text-warm-600 sm:h-20 sm:w-20 sm:text-2xl"
            aria-hidden="true"
          >
            {initials}
          </span>

          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="eyebrow mb-1">My health</p>
                <h1 className="font-display text-3xl font-extrabold tracking-tight text-ink-900">
                  {data.user_info.first_name} {data.user_info.last_name}
                </h1>
                {contact && <p className="mt-1 break-words text-sm text-ink-600">{contact}</p>}
              </div>
              <button
                type="button"
                onClick={() => {
                  setProfileError('');
                  setIsEditing(!isEditing);
                }}
                className="btn-secondary"
                aria-expanded={isEditing}
              >
                {isEditing ? <><X size={16} aria-hidden="true" /> Cancel</> : <><Pencil size={16} aria-hidden="true" /> Edit Profile</>}
              </button>
            </div>

            <div className="mt-5">
              {isEditing ? (
                <form onSubmit={handleSaveProfile} className="space-y-4 rounded-2xl border border-ink-200 bg-ink-50 p-4">
                  <Alert type="error">{profileError}</Alert>
                  <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                    <label className="block">
                      <span className="mb-1 block text-sm font-medium text-ink-800">Date of birth</span>
                      <input type="date" name="date_of_birth" value={editFormData.date_of_birth} onChange={handleEditChange} className="field" />
                    </label>
                    <label className="block">
                      <span className="mb-1 block text-sm font-medium text-ink-800">Blood type</span>
                      <select name="blood_type" value={editFormData.blood_type} onChange={handleEditChange} className="field">
                        {BLOOD_TYPES.map((type) => <option key={type} value={type}>{type}</option>)}
                      </select>
                    </label>
                    <label className="block">
                      <span className="mb-1 block text-sm font-medium text-ink-800">Allergies <span className="text-ink-400">(comma separated)</span></span>
                      <input type="text" name="allergies" value={editFormData.allergies} onChange={handleEditChange} className="field" />
                    </label>
                    <label className="block">
                      <span className="mb-1 block text-sm font-medium text-ink-800">Conditions <span className="text-ink-400">(comma separated)</span></span>
                      <input type="text" name="chronic_conditions" value={editFormData.chronic_conditions} onChange={handleEditChange} className="field" />
                    </label>
                    <label className="block md:col-span-2">
                      <span className="mb-1 block text-sm font-medium text-ink-800">Family history</span>
                      <textarea name="family_history" value={editFormData.family_history} onChange={handleEditChange} rows="2" className="field" />
                    </label>
                  </div>
                  <div className="flex justify-end">
                    <button type="submit" className="btn-ink">
                      <Save size={16} aria-hidden="true" /> Save Changes
                    </button>
                  </div>
                </form>
              ) : (
                <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
                  <div className="rounded-2xl bg-ink-50 p-3">
                    <dt className="sign text-ink-500">Age</dt>
                    <dd className="mt-1 font-bold text-ink-900">{calculateAge(data.date_of_birth)} yrs</dd>
                  </div>
                  <div className="rounded-2xl bg-ink-50 p-3">
                    <dt className="sign text-ink-500">Date of birth</dt>
                    <dd className="mt-1 font-bold text-ink-900">{data.date_of_birth || 'N/A'}</dd>
                  </div>
                  <div className="rounded-2xl bg-ink-50 p-3">
                    <dt className="sign text-ink-500">Blood type</dt>
                    <dd className="mt-1 font-bold text-danger-600">{data.blood_type}</dd>
                  </div>
                  <div className="rounded-2xl bg-ink-50 p-3">
                    <dt className="sign text-ink-500">Allergies</dt>
                    <dd className="mt-1 flex flex-wrap gap-1">
                      {data.allergies.length > 0 ? data.allergies.map((allergy, i) => (
                        <span key={i} className="rounded-full bg-danger-50 px-2 py-0.5 text-xs font-bold text-danger-700">{allergy}</span>
                      )) : <span className="text-sm text-ink-600">None reported</span>}
                    </dd>
                  </div>
                </dl>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* --- 2. Medical Data & Metrics Dashboard --- */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">

        {/* Left Column: History & Medications */}
        <div className="space-y-6 lg:col-span-1">

          <section className="card">
            <SectionTitle icon={ClipboardList}>Medical History</SectionTitle>
            <div className="space-y-4">
              <div>
                <h3 className="sign mb-2 text-ink-500">Chronic conditions</h3>
                <ul className="list-inside list-disc text-sm text-ink-700">
                  {data.chronic_conditions.length > 0
                    ? data.chronic_conditions.map((cond, i) => <li key={i}>{cond}</li>)
                    : <li>None reported</li>}
                </ul>
              </div>
              <div>
                <h3 className="sign mb-2 text-ink-500">Family history</h3>
                <p className="rounded-2xl bg-ink-50 p-3 text-sm text-ink-700">
                  {data.family_history || "No family medical history provided."}
                </p>
              </div>
            </div>
          </section>

          <section className="card">
            <SectionTitle icon={Pill}>Active Prescriptions</SectionTitle>
            <div className="space-y-3">
              {data.active_medications && data.active_medications.length > 0 ? (
                data.active_medications.map((med) => (
                  <div key={med.id} className="rounded-2xl border border-ink-200 p-3">
                    <p className="font-bold text-ink-900">{med.name} {med.dosage}</p>
                    <p className="mt-1 text-sm text-ink-600">{med.frequency}</p>
                    <p className="sign mt-2 text-ink-500">Dr. {med.prescribed_by}</p>
                  </div>
                ))
              ) : (
                <div className="rounded-2xl border border-dashed border-ink-200 bg-ink-50 py-6 text-center text-ink-500">
                  <Pill size={22} className="mx-auto mb-2 opacity-60" aria-hidden="true" />
                  <p className="text-sm">No active prescriptions</p>
                </div>
              )}
            </div>
          </section>
        </div>

        {/* Right Column: Metrics Chart */}
        <div className="lg:col-span-2">
          <section className="card h-full min-h-[400px]">
            <SectionTitle
              icon={Activity}
              action={(
                <button
                  type="button"
                  className={showMetricForm ? 'btn-secondary' : 'btn-ink'}
                  onClick={() => setShowMetricForm(!showMetricForm)}
                  aria-expanded={showMetricForm}
                >
                  {showMetricForm ? 'Cancel' : '+ Log Weight'}
                </button>
              )}
            >
              Weight Tracking
            </SectionTitle>

            {showMetricForm && (
              <form onSubmit={handleLogMetric} className="mb-6 flex flex-wrap items-end gap-3 rounded-2xl border border-ink-200 bg-ink-50 p-4">
                <label className="block text-sm font-medium text-ink-800">
                  Weight (lbs)
                  <input
                    type="number" step="0.1" min="1" required
                    value={metricForm.weight_lbs}
                    onChange={(e) => setMetricForm({ ...metricForm, weight_lbs: e.target.value })}
                    className="field mt-1 w-32"
                  />
                </label>
                <label className="block text-sm font-medium text-ink-800">
                  BMI
                  <input
                    type="number" step="0.1" min="1" required
                    value={metricForm.bmi}
                    onChange={(e) => setMetricForm({ ...metricForm, bmi: e.target.value })}
                    className="field mt-1 w-24"
                  />
                </label>
                <button type="submit" className="btn-ink">
                  Save
                </button>
                {metricError && <p className="w-full text-sm font-medium text-danger-600" role="alert">{metricError}</p>}
              </form>
            )}

            {chartMetrics.length > 0 ? (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartMetrics} margin={{ top: 5, right: 20, bottom: 5, left: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART.grid} />
                    <XAxis dataKey="date" stroke={CHART.axis} tick={{ fontSize: 12 }} />
                    <YAxis
                      yAxisId="left"
                      stroke={CHART.axis}
                      tick={{ fontSize: 12 }}
                      label={{ value: 'Weight (lbs)', angle: -90, position: 'insideLeft', fill: CHART.axis, fontSize: 12 }}
                    />
                    <Tooltip contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 10px 28px rgba(21, 35, 63, 0.12)' }} />
                    <Line yAxisId="left" type="monotone" dataKey="weight_lbs" stroke={CHART.line} strokeWidth={2} dot={{ r: 3 }} name="Weight" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="flex h-72 w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed border-ink-200 bg-ink-50 text-ink-500">
                <Activity size={30} className="mb-2 text-ink-300" aria-hidden="true" />
                <p>No health metrics logged yet.</p>
              </div>
            )}
          </section>
        </div>

      </div>
    </div>
  );
}
