import { Navigate, Route, Routes } from 'react-router-dom';
import ClinicUnavailable from './components/ClinicUnavailable';
import Layout from './components/Layout';
import { useClinic } from './context/ClinicContext';
import DoctorDirectoryRoute from './components/DoctorDirectoryRoute';
import ProtectedRoute from './components/ProtectedRoute';
import AppointmentList from './pages/AppointmentList';
import CalendarCallback from './pages/CalendarCallback';
import PatientCareHistory from './pages/patients_pages/PatientCareHistory';
import DoctorAvailability from './pages/Doctor_pages/DoctorAvailability';
import DoctorDetail from './pages/Doctor_pages/DoctorDetail';
import DoctorDashboard from './pages/Doctor_pages/DoctorDashboard';
import DoctorList from './pages/Doctor_pages/DoctorList';
import PatientDetail from './pages/Doctor_pages/PatientDetail';
import PatientHistory from './pages/Doctor_pages/PatientHistory';
import Home from './pages/Home';
import Login from './pages/Login';
import AcceptInvite from './pages/AcceptInvite';
import AuditLog from './pages/manage/AuditLog';
import ManageDepartments from './pages/manage/ManageDepartments';
import ManageDoctors from './pages/manage/ManageDoctors';
import ManageOverview from './pages/manage/ManageOverview';
import ManageSettings from './pages/manage/ManageSettings';
import PatientDashboard from './pages/patients_pages/PatientDashboard';
import ProfileSetup from './pages/patients_pages/ProfileSetup';
import Register from './pages/Register';
import SymptomChecker from './pages/SymptomChecker';
import VerifyEmail from './pages/VerifyEmail';

// The app for one clinic, served at /c/<slug>/ (see tenant.js and main.jsx).
export default function App() {
  const { clinicError } = useClinic();
  if (clinicError) return <ClinicUnavailable reason={clinicError} />;

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/verify-email" element={<VerifyEmail />} />
        <Route path="/accept-invite" element={<AcceptInvite />} />
        <Route path="/calendar/callback" element={<ProtectedRoute><CalendarCallback /></ProtectedRoute>} />
        <Route path="/doctors" element={<DoctorDirectoryRoute><DoctorList /></DoctorDirectoryRoute>} />
        <Route path="/doctors/:id" element={<DoctorDirectoryRoute><DoctorDetail /></DoctorDirectoryRoute>} />
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute role="patient">
              <PatientDashboard />
            </ProtectedRoute>
          }
        />
        <Route
          path="/symptom-checker"
          element={
            <ProtectedRoute role="patient">
              <SymptomChecker />
            </ProtectedRoute>
          }
        />
        <Route
          path="/profile/setup"
          element={
            <ProtectedRoute>
              <ProfileSetup />
            </ProtectedRoute>
          }
        />
        <Route
          path="/appointments"
          element={
            <ProtectedRoute>
              <AppointmentList />
            </ProtectedRoute>
          }
        />
        <Route
          path="/care-history"
          element={
            <ProtectedRoute role="patient">
              <PatientCareHistory />
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/setup"
          element={
            <ProtectedRoute role="doctor" setupOnly>
              <DoctorDashboard />
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/dashboard"
          element={
            <ProtectedRoute role="doctor" redirectIncompleteDoctor>
              <DoctorDashboard />
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/availability"
          element={
            <ProtectedRoute role="doctor">
              <DoctorAvailability />
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/patient-history"
          element={<ProtectedRoute role="doctor"><PatientHistory /></ProtectedRoute>}
        />
        <Route
          path="/doctor/appointments/:appointmentId/patient"
          element={<ProtectedRoute role="doctor"><PatientDetail /></ProtectedRoute>}
        />
        <Route path="/manage" element={<ProtectedRoute role="admin"><ManageOverview /></ProtectedRoute>} />
        <Route path="/manage/doctors" element={<ProtectedRoute role="admin"><ManageDoctors /></ProtectedRoute>} />
        <Route path="/manage/departments" element={<ProtectedRoute role="admin"><ManageDepartments /></ProtectedRoute>} />
        <Route path="/manage/audit" element={<ProtectedRoute role="admin"><AuditLog /></ProtectedRoute>} />
        <Route path="/manage/settings" element={<ProtectedRoute clinicAdmin><ManageSettings /></ProtectedRoute>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
