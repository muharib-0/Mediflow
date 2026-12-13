import { LogOut, Plus } from 'lucide-react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useClinic } from '../context/ClinicContext';
import CalendarStatus from './CalendarStatus';

const navLinkClass = ({ isActive }) =>
  `rounded-full px-3 py-2 text-sm font-medium transition ${
    isActive ? 'bg-ink-100 text-ink-900' : 'text-ink-600 hover:bg-ink-50 hover:text-ink-900'
  }`;

// What each role sees in the top bar. `end` stops "/manage" matching every admin page.
const NAV = {
  patient: [
    { to: '/doctors', label: 'Find care' },
    { to: '/dashboard', label: 'My health' },
    { to: '/appointments', label: 'Appointments' },
    { to: '/care-history', label: 'Care history' },
    { to: '/symptom-checker', label: 'Symptom checker' },
  ],
  doctor: [
    { to: '/doctor/dashboard', label: 'Workspace' },
    { to: '/appointments', label: 'Appointments' },
    { to: '/doctor/patient-history', label: 'Patients' },
    { to: '/doctor/availability', label: 'Availability' },
  ],
  admin: [
    { to: '/manage', label: 'Overview', end: true },
    { to: '/manage/doctors', label: 'Doctors' },
    { to: '/manage/departments', label: 'Departments' },
    { to: '/manage/audit', label: 'Record access' },
    { to: '/manage/settings', label: 'Settings' },
  ],
};

function navFor(user) {
  if (!user) return [{ to: '/doctors', label: 'Find care' }];
  const links = NAV[user.role] || [];
  // A solo practice's doctor also runs it.
  if (user.role === 'doctor' && user.is_clinic_admin) return [...links, { to: '/manage/settings', label: 'Practice' }];
  return links;
}

export function homePathFor(user) {
  if (!user) return '/';
  if (user.role === 'admin') return '/manage';
  if (user.role === 'doctor') return user.has_profile ? '/doctor/dashboard' : '/doctor/setup';
  return user.has_profile ? '/dashboard' : '/profile/setup';
}

export default function Layout() {
  const { user, loading, logout } = useAuth();
  const { clinic } = useClinic();
  const navigate = useNavigate();
  const links = navFor(user);
  const brand = clinic?.name || 'mediflow';

  async function handleLogout() {
    await logout(); // waits for the server to revoke the refresh token
    navigate('/login');
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-50 border-b border-ink-200 bg-white/95 backdrop-blur">
        <nav className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-3 gap-y-2 px-4 py-3">
          <Link to={homePathFor(user)} className="inline-flex items-center gap-2.5" aria-label="Mediflow home">
            <span className="grid h-8 w-8 place-items-center rounded-[9px] bg-ink-900 text-white">
              <Plus size={18} strokeWidth={3} />
            </span>
            <span className="max-w-[11rem] truncate font-display text-xl font-extrabold tracking-tight text-ink-900 sm:max-w-xs">{brand}</span>
          </Link>

          {/* Below xl the links get their own row (scrolls sideways on phones); xl and up: one row. */}
          <div className="no-scrollbar order-3 -mx-4 flex w-[calc(100%+2rem)] items-center gap-1 overflow-x-auto whitespace-nowrap px-4 xl:order-2 xl:mx-0 xl:w-auto xl:px-0">
            {links.map((link) => (
              <NavLink key={link.to} to={link.to} end={link.end} className={navLinkClass}>
                {link.label}
              </NavLink>
            ))}
          </div>

          {/* While the session check runs, show nothing rather than flashing Login/Register. */}
          {!loading && (
            <div className="order-2 flex items-center gap-2 xl:order-3">
              {!user ? (
                <>
                  <NavLink to="/login" className={navLinkClass}>Log in</NavLink>
                  <Link to="/register" className="btn-primary">
                    <span className="sm:hidden">Sign up</span>
                    <span className="hidden sm:inline">Create account</span>
                  </Link>
                </>
              ) : (
                <>
                  {/* On phones "Find care" in the nav row does the same job. */}
                  {user.role === 'patient' && <Link to="/doctors" className="btn-primary hidden sm:inline-flex">Book a visit</Link>}
                  {user.role !== 'admin' && <CalendarStatus />}
                  <button onClick={handleLogout} className="btn-secondary" aria-label="Log out">
                    <LogOut size={16} />
                    <span className="hidden sm:inline">Log out</span>
                  </button>
                </>
              )}
            </div>
          )}
        </nav>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
        <Outlet />
      </main>

      <footer className="border-t border-ink-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-4 text-xs text-ink-500">
          <span>{clinic?.name ? `${clinic.name} · runs on Mediflow` : 'Mediflow'} · portfolio project</span>
          <span>Demo data only. Please don&apos;t enter real medical information.</span>
        </div>
      </footer>
    </div>
  );
}
