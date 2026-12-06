import { Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, getAllPages } from '../../api/client';
import Alert from '../../components/Alert';
import DeptBadge from '../../components/DeptBadge';
import DoctorCard from '../../components/DoctorCard';
import { useClinic } from '../../context/ClinicContext';
import PageHeader from '../../components/PageHeader';
import { getErrorMessage } from '../../utils/errors';

function chipClass(active) {
  return `chip transition ${
    active ? 'bg-ink-900 text-white shadow-none' : 'ring-1 ring-ink-200 hover:bg-ink-100'
  }`;
}

export default function DoctorList() {
  const { isSolo } = useClinic(); // one doctor: no department filter
  // The URL is the source of truth, so /doctors?department=dermatology&search=skin
  // links (from the home page and the symptom checker) open pre-filtered.
  const [params, setParams] = useSearchParams();
  const department = params.get('department') || '';
  const search = params.get('search') || '';

  const [searchInput, setSearchInput] = useState(search);
  const [departments, setDepartments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  function updateParams(changes, options) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      Object.entries(changes).forEach(([key, value]) => {
        if (value) next.set(key, value);
        else next.delete(key);
      });
      return next;
    }, options);
  }

  // Back/forward or a new link changes the URL: show that search in the box.
  useEffect(() => {
    setSearchInput(search);
  }, [search]);

  // Typing updates the URL after a short pause instead of on every key.
  useEffect(() => {
    if (searchInput === search) return undefined;
    const timer = setTimeout(() => updateParams({ search: searchInput }, { replace: true }), 300);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchInput]);

  useEffect(() => {
    let mounted = true;
    api
      .get('/api/departments/')
      .then(({ data }) => {
        if (mounted) setDepartments(Array.isArray(data) ? data : data?.results || []);
      })
      .catch(() => {
        // Filtering by department is optional; the directory still works without the chips.
      });
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();

    async function loadDoctors() {
      setLoading(true);
      setError('');
      const query = {};
      if (department) query.department = department;
      if (search.trim()) query.search = search.trim();
      try {
        setDoctors(await getAllPages('/api/doctors/', {
          params: query,
          signal: controller.signal,
        }));
      } catch (err) {
        if (err.name !== 'CanceledError') {
          setError(getErrorMessage(err, 'Could not load doctors.'));
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    loadDoctors();
    return () => controller.abort();
  }, [department, search]);

  const activeDepartment = departments.find((item) => item.slug === department);

  return (
    <>
      <PageHeader
        eyebrow="Find care"
        title="Find a doctor"
        subtitle="Search by name or in your own words, or pick a department."
      />

      <div className="mb-6 space-y-4">
        <form
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            updateParams({ search: searchInput }, { replace: true });
          }}
          className="flex items-center gap-2 rounded-full border-[1.5px] border-ink-200 bg-white p-1.5 pl-4 shadow-soft transition focus-within:border-go-500 focus-within:ring-4 focus-within:ring-go-100 sm:pl-5"
        >
          <Search size={18} className="shrink-0 text-ink-400" aria-hidden="true" />
          <label htmlFor="doctor-search" className="sr-only">
            Search doctors
          </label>
          <input
            id="doctor-search"
            type="search"
            className="min-w-0 flex-1 bg-transparent py-2 text-base text-ink-900 outline-none placeholder:text-ink-400 focus-visible:ring-0 focus-visible:ring-offset-0"
            placeholder={'Try "skin", "heart" or a doctor’s name'}
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
          />
          <button type="submit" className="btn-ink shrink-0">
            Search
          </button>
        </form>

        {!isSolo && (
        <div role="group" aria-label="Filter by department" className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto whitespace-nowrap px-4 py-1 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:whitespace-normal sm:px-0">
          <button
            type="button"
            className={chipClass(!department)}
            aria-pressed={!department}
            onClick={() => updateParams({ department: '' })}
          >
            All
          </button>
          {departments.map((item) => (
            <button
              key={item.id}
              type="button"
              className={chipClass(department === item.slug)}
              aria-pressed={department === item.slug}
              onClick={() => updateParams({ department: item.slug })}
              title={item.name}
            >
              <DeptBadge department={item} size="sm" />
              {item.patient_label || item.name}
            </button>
          ))}
        </div>
        )}
      </div>

      <Alert type="error">{error}</Alert>
      {loading ? (
        <p className="text-ink-600">Loading doctors...</p>
      ) : doctors.length ? (
        <>
          <p className="mb-4 text-sm text-ink-600" aria-live="polite">
            {doctors.length} {doctors.length === 1 ? 'doctor' : 'doctors'}
            {activeDepartment && (
              <>
                {' '}in <span className="font-semibold text-ink-900">{activeDepartment.name}</span>
                {activeDepartment.location && <> · {activeDepartment.location}</>}
              </>
            )}
          </p>
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {doctors.map((doctor) => (
              <DoctorCard key={doctor.id} doctor={doctor} />
            ))}
          </div>
        </>
      ) : (
        <div className="card text-center text-ink-600">
          <p>No doctors match your filters yet.</p>
          {(department || search) && (
            <button
              type="button"
              className="btn-secondary mt-4"
              onClick={() => {
                setSearchInput('');
                updateParams({ department: '', search: '' });
              }}
            >
              Clear filters
            </button>
          )}
        </div>
      )}
    </>
  );
}
