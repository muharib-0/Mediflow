import React, { useState } from 'react';
import { ChevronRight } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../api/client';
import Alert from '../../components/Alert';

const BLOOD_TYPES = ['Unknown', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];

export default function ProfileSetup() {
  const [formData, setFormData] = useState({
    date_of_birth: '',
    blood_type: 'Unknown',
    allergies: '',
    chronic_conditions: '',
    family_history: ''
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    const payload = {
      ...formData,
      allergies: formData.allergies.split(',').map(item => item.trim()).filter(Boolean),
      chronic_conditions: formData.chronic_conditions.split(',').map(item => item.trim()).filter(Boolean),
    };

    try {
      await api.post('/api/patients/profile/', payload);
      navigate('/dashboard');
    } catch (err) {
      setError('Failed to save profile. Please check your inputs.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="mx-auto w-full max-w-2xl">
      <div className="card p-6 sm:p-8">
        <p className="eyebrow">Before your first visit</p>
        <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">Complete your medical profile</h1>
        <p className="mt-2 text-sm text-ink-600">
          Your doctor sees this before your visit. You can change it any time from My health.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-5">
          <Alert type="error">{error}</Alert>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-ink-800">Date of Birth</span>
              <input
                type="date"
                name="date_of_birth"
                required
                value={formData.date_of_birth}
                onChange={handleChange}
                className="field"
              />
            </label>
            <label className="block">
              <span className="mb-1 block text-sm font-medium text-ink-800">Blood Type</span>
              <select name="blood_type" value={formData.blood_type} onChange={handleChange} className="field">
                {BLOOD_TYPES.map((type) => <option key={type} value={type}>{type}</option>)}
              </select>
            </label>
          </div>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Known Allergies</span>
            <input
              type="text"
              name="allergies"
              value={formData.allergies}
              onChange={handleChange}
              placeholder="e.g. Peanuts, Penicillin (comma separated)"
              className="field"
            />
          </label>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Chronic Conditions</span>
            <input
              type="text"
              name="chronic_conditions"
              value={formData.chronic_conditions}
              onChange={handleChange}
              placeholder="e.g. Asthma, Type 2 Diabetes (comma separated)"
              className="field"
            />
          </label>

          <label className="block">
            <span className="mb-1 block text-sm font-medium text-ink-800">Family Medical History</span>
            <textarea
              name="family_history"
              value={formData.family_history}
              onChange={handleChange}
              placeholder="Briefly describe any major conditions in your immediate family..."
              className="field"
              rows="3"
            />
          </label>

          <button type="submit" disabled={loading} className="btn-primary w-full py-3">
            {loading ? 'Saving...' : 'Save & Go to Dashboard'} <ChevronRight size={18} aria-hidden="true" />
          </button>
        </form>
      </div>
    </section>
  );
}
