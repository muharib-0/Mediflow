import { ArrowRight, CalendarCheck, Search, ShieldCheck } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api, getAllPages } from '../api/client';
import DeptBadge from '../components/DeptBadge';
import DoctorCard from '../components/DoctorCard';
import { useAuth } from '../context/AuthContext';
import { useClinic } from '../context/ClinicContext';

// A real sequence, so it stays a numbered list.
const STEPS = [
  {
    title: 'Find',
    text: 'Search in your own words or pick a department. Each department has a colour code you will see again at the clinic.',
  },
  {
    title: 'Book',
    text: 'Pick an open time and confirm. The visit shows up in your appointments straight away.',
  },
  {
    title: 'Visit',
    text: 'Follow the code to the floor and room on your appointment. Your doctor can see the profile you filled in.',
  },
];

function greetingFor(date = new Date()) {
  const hour = date.getHours();
  if (hour < 12) return 'Good morning';
  if (hour < 17) return 'Good afternoon';
  return 'Good evening';
}

export default function Home() {
  const { user } = useAuth();
  const { clinic, isSolo } = useClinic();
  const navigate = useNavigate();
  // A solo practice has one doctor: show them instead of departments and search.
  const [soloDoctors, setSoloDoctors] = useState([]);

  useEffect(() => {
    if (isSolo && user?.role !== 'doctor') getAllPages('/api/doctors/').then(setSoloDoctors).catch(() => {});
  }, [isSolo, user?.role]);
  const [query, setQuery] = useState('');
  const [departments, setDepartments] = useState([]);
  const [departmentsLoading, setDepartmentsLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    api
      .get('/api/departments/')
      .then(({ data }) => {
        if (mounted) setDepartments(Array.isArray(data) ? data : data?.results || []);
      })
      .catch(() => {
        // The tiles are a shortcut; search and "See all doctors" still work without them.
        if (mounted) setDepartments([]);
      })
      .finally(() => {
        if (mounted) setDepartmentsLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  function handleSearch(event) {
    event.preventDefault();
    const text = query.trim();
    navigate(text ? `/doctors?search=${encodeURIComponent(text)}` : '/doctors');
  }

  const isPatient = user?.role === 'patient';

  return (
    <div className="space-y-8">
      <section className="grid gap-6 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,0.75fr)] lg:items-start">
        <div>
          {isPatient ? (
            <p className="mb-2 font-medium text-ink-600">
              {greetingFor()}, {user.first_name}
            </p>
          ) : (
            <p className="eyebrow mb-3">Outpatient care</p>
          )}
          <h1 className="font-display text-4xl font-extrabold leading-[1.04] tracking-tight text-ink-900 sm:text-5xl">
            {isSolo ? `Book a visit at ${clinic.name}` : 'Who would you like to see?'}
          </h1>

          {isSolo ? (
            <div className="mt-6 grid gap-4">
              {soloDoctors.map((doctor) => <DoctorCard key={doctor.id} doctor={doctor} />)}
              {soloDoctors.length === 0 && (
                <p className="panel text-ink-600">The doctor isn&apos;t taking bookings online right now.</p>
              )}
            </div>
          ) : (
          <>
          <form
            role="search"
            onSubmit={handleSearch}
            className="mt-6 flex items-center gap-2 rounded-full border-[1.5px] border-ink-200 bg-white p-1.5 pl-4 shadow-soft transition focus-within:border-go-500 focus-within:ring-4 focus-within:ring-go-100 sm:pl-5"
          >
            <Search size={18} className="shrink-0 text-ink-400" aria-hidden="true" />
            <label htmlFor="home-search" className="sr-only">
              Search doctors or departments
            </label>
            <input
              id="home-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder={'Try "skin", "heart" or a doctor’s name'}
              className="min-w-0 flex-1 bg-transparent py-2 text-base text-ink-900 outline-none placeholder:text-ink-400 focus-visible:ring-0 focus-visible:ring-offset-0"
            />
            <button type="submit" className="btn-ink shrink-0">
              Search
            </button>
          </form>

          <div className="mt-5">
            {departmentsLoading ? (
              <div className="grid gap-2 sm:grid-cols-2" aria-hidden="true">
                {[0, 1, 2, 3].map((item) => (
                  <div key={item} className="h-[58px] animate-pulse rounded-2xl bg-ink-100" />
                ))}
              </div>
            ) : departments.length ? (
              <ul className="grid gap-2 sm:grid-cols-2" aria-label="Departments">
                {departments.map((department) => (
                  <li key={department.id}>
                    <Link
                      to={`/doctors?department=${encodeURIComponent(department.slug)}`}
                      className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 rounded-2xl border border-ink-200 bg-white p-2 pr-3 transition hover:border-ink-300 hover:shadow-soft"
                    >
                      <DeptBadge department={department} size="lg" />
                      <span className="min-w-0">
                        <strong className="block truncate font-bold text-ink-900">
                          {department.patient_label || department.name}
                        </strong>
                        <small className="block truncate text-xs text-ink-500">
                          {[department.name, department.location].filter(Boolean).join(' · ')}
                        </small>
                      </span>
                      <ArrowRight size={16} className="text-ink-400" aria-hidden="true" />
                    </Link>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>

          <p className="mt-4 text-sm text-ink-600">
            {isPatient ? (
              <>
                Not sure where to go?{' '}
                <Link to="/symptom-checker" className="font-semibold text-ink-900 underline underline-offset-4">
                  Try the symptom checker (demo)
                </Link>
                , or{' '}
              </>
            ) : (
              'Not sure where to go? Search in plain words, like "skin", or '
            )}
            <Link to="/doctors" className="font-semibold text-ink-900 underline underline-offset-4">
              see all doctors
            </Link>
            .
          </p>
          </>
          )}
        </div>

        <aside className="card p-6">
          <p className="eyebrow">How it works</p>
          <h2 className="mt-2 font-display text-2xl font-extrabold tracking-tight text-ink-900">
            {isSolo ? 'From booking to your visit' : 'From search to the right room'}
          </h2>
          <ol className="mt-5 space-y-4">
            {(isSolo ? STEPS.slice(1) : STEPS).map((step, index) => (
              <li key={step.title} className="flex gap-3">
                <span
                  className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-ink-900 font-sign text-sm font-extrabold text-white"
                  aria-hidden="true"
                >
                  {index + 1}
                </span>
                <div>
                  <h3 className="font-bold text-ink-900">{step.title}</h3>
                  <p className="mt-0.5 text-sm leading-6 text-ink-600">{step.text}</p>
                </div>
              </li>
            ))}
          </ol>

          {!user && (
            <div className="mt-6 flex flex-wrap gap-2 border-t border-ink-100 pt-5">
              <Link to="/register" className="btn-primary">
                Create account
              </Link>
              <Link to="/login" className="btn-secondary">
                Log in
              </Link>
            </div>
          )}
          {isPatient && (
            <div className="mt-6 border-t border-ink-100 pt-5">
              <Link to="/appointments" className="btn-secondary">
                My appointments
              </Link>
            </div>
          )}
        </aside>
      </section>

      <section className="grid gap-6 rounded-card bg-white p-6 shadow-soft lg:grid-cols-[1fr_0.9fr] lg:p-8">
        <div>
          <p className="eyebrow">Safe by design</p>
          <h2 className="mt-3 font-display text-3xl font-extrabold tracking-tight text-ink-900">
            {isSolo ? 'Your records stay private.' : 'Trusted doctors, protected records.'}
          </h2>
          <p className="mt-4 leading-7 text-ink-600">
            {isSolo
              ? 'Your medical profile is only visible to your doctor, and only for a visit you have booked. Every view is logged.'
              : 'Every doctor is approved by the clinic before patients can find them, and a patient’s medical records are only visible to the doctor treating them. Every view is logged.'}
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-2xl bg-ink-50 p-5">
            <ShieldCheck className="text-go-700" size={22} aria-hidden="true" />
            <h3 className="mt-3 font-bold text-ink-900">{isSolo ? 'Every view logged' : 'Verified doctors'}</h3>
            <p className="mt-2 text-sm leading-6 text-ink-600">
              {isSolo
                ? 'Each time your record is opened, the time and the visit are written to a log that can’t be edited.'
                : 'Doctors appear in search only after the clinic has checked their credentials.'}
            </p>
          </div>
          <div className="rounded-2xl bg-ink-50 p-5">
            <CalendarCheck className="text-go-700" size={22} aria-hidden="true" />
            <h3 className="mt-3 font-bold text-ink-900">No double-booking</h3>
            <p className="mt-2 text-sm leading-6 text-ink-600">
              Each slot is locked while it&apos;s being booked, so two patients can never get the same time.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
