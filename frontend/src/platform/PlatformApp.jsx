import { LogOut, Plus } from 'lucide-react';
import { useEffect } from 'react';
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import ProviderDashboard from './ProviderDashboard';
import ProviderLogin from './ProviderLogin';
import SetupPage from './SetupPage';

// Mediflow's own pages, outside any clinic: the provider panel (Mediflow staff
// only) and /setup, where a new customer redeems the code we sent them.

function PlatformLayout({ children }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const isStaff = Boolean(user?.is_provider_staff);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-ink-200 bg-white">
        <nav className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <Link to={isStaff ? '/provider' : '/'} className="inline-flex items-center gap-2.5" aria-label="Mediflow home">
            <span className="grid h-8 w-8 place-items-center rounded-[9px] bg-ink-900 text-white"><Plus size={18} strokeWidth={3} /></span>
            <span className="font-display text-xl font-extrabold tracking-tight text-ink-900">mediflow</span>
            {isStaff && <span className="rounded-full bg-warm-100 px-2.5 py-1 text-xs font-bold text-warm-600">Provider</span>}
          </Link>
          {isStaff ? (
            <button type="button" className="btn-secondary" onClick={async () => { await logout(); navigate('/provider/login'); }}>
              <LogOut size={16} /> <span className="hidden sm:inline">Log out</span>
            </button>
          ) : pathname !== '/setup' && (
            <Link to="/setup" className="btn-secondary">I have a setup code</Link>
          )}
        </nav>
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">{children}</main>
      <footer className="border-t border-ink-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-4 text-xs text-ink-500">Mediflow · portfolio project · demo data only</div>
      </footer>
    </div>
  );
}

function PlatformHome() {
  return (
    <section className="mx-auto max-w-3xl py-6">
      <p className="eyebrow">Mediflow</p>
      <h1 className="mt-2 font-display text-4xl font-extrabold leading-tight tracking-tight text-ink-900 sm:text-5xl">
        Appointments and records for hospitals and doctors.
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-ink-600">
        Each hospital and doctor on Mediflow has its own address, like <span className="font-mono text-ink-900">/c/sunrise</span>.
        Patients book there; staff log in there.
      </p>
      <div className="mt-8 grid gap-4 sm:grid-cols-2">
        <div className="card">
          <h2 className="font-display text-lg font-extrabold">Looking to book?</h2>
          <p className="mt-1 text-sm text-ink-600">Open the Mediflow link your hospital or doctor shared with you.</p>
        </div>
        <Link to="/setup" className="card transition hover:shadow-lift">
          <h2 className="font-display text-lg font-extrabold">New customer?</h2>
          <p className="mt-1 text-sm text-ink-600">Enter the setup code we sent you to create your account.</p>
        </Link>
      </div>
      <p className="mt-8 text-sm text-ink-500">
        Mediflow staff: <Link to="/provider/login" className="font-semibold text-ink-900 underline underline-offset-4">provider login</Link>
      </p>
    </section>
  );
}

/** Google sends every clinic back to one fixed /calendar/callback; return to the clinic that started it. */
function CalendarBounce() {
  const slug = sessionStorage.getItem('mediflow.calendar_clinic');
  useEffect(() => {
    if (slug) window.location.replace(`/c/${slug}/calendar/callback${window.location.search}`);
  }, [slug]);
  return <p className="text-ink-600">{slug ? 'Returning to your clinic…' : 'Open Google Calendar connection from your clinic’s page.'}</p>;
}

function ProviderOnly({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <p className="text-ink-600">Checking your session...</p>;
  if (!user?.is_provider_staff) return <Navigate to="/provider/login" replace />;
  return children;
}

export default function PlatformApp() {
  return (
    <PlatformLayout>
      <Routes>
        <Route index element={<PlatformHome />} />
        <Route path="/setup" element={<SetupPage />} />
        <Route path="/provider/login" element={<ProviderLogin />} />
        <Route path="/provider" element={<ProviderOnly><ProviderDashboard /></ProviderOnly>} />
        <Route path="/calendar/callback" element={<CalendarBounce />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </PlatformLayout>
  );
}
