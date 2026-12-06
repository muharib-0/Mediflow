import { Link } from 'react-router-dom';
import DeptBadge from './DeptBadge';

/** "MR" for Dr. Meera Rao; falls back to the full name when first/last are missing. */
export function doctorInitials(doctor) {
  const parts = [doctor.first_name, doctor.last_name].filter(Boolean);
  const source = parts.length ? parts : (doctor.full_name || '').replace(/^Dr\.?\s*/i, '').split(/\s+/);
  return source
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('');
}

/** "MBBS, MD · 8 years' experience · ₹700 a visit" */
export function doctorFacts(doctor) {
  const years = Number(doctor.experience_years);
  const fee = Number(doctor.consultation_fee);
  return [
    doctor.qualification,
    years > 0 && `${years} ${years === 1 ? 'year' : 'years'}’ experience`,
    doctor.consultation_fee != null && doctor.consultation_fee !== '' && Number.isFinite(fee)
      && `₹${Number.isInteger(fee) ? fee : fee.toFixed(2)} a visit`,
  ].filter(Boolean).join(' · ');
}

export default function DoctorCard({ doctor }) {
  const department = doctor.department;

  return (
    <article className="flex h-full flex-col overflow-hidden rounded-card bg-white shadow-soft transition hover:-translate-y-0.5 hover:shadow-lift">
      <div className="flex min-h-[44px] items-center gap-2 bg-ink-100 px-4 py-2.5">
        {department ? (
          <>
            <DeptBadge department={department} />
            <span className="sign truncate text-ink-700">{department.patient_label || department.name}</span>
          </>
        ) : (
          <span className="sign text-ink-500">Department not set</span>
        )}
      </div>

      <div className="flex flex-1 flex-col p-5">
        <div className="flex items-center gap-3">
          <span
            className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-warm-100 font-display font-extrabold text-warm-600"
            aria-hidden="true"
          >
            {doctorInitials(doctor)}
          </span>
          <div className="min-w-0">
            <h2 className="font-display text-lg font-extrabold leading-tight tracking-tight text-ink-900">
              {doctor.full_name}
            </h2>
            {department && <p className="text-sm text-ink-600">{department.name}</p>}
          </div>
        </div>

        <p className="mt-4 text-sm text-ink-700">{doctorFacts(doctor)}</p>
        {doctor.bio && <p className="mt-2 line-clamp-2 text-sm leading-6 text-ink-500">{doctor.bio}</p>}

        <div className="mt-auto pt-5">
          <Link className="btn-primary w-full" to={`/doctors/${doctor.id}`}>
            See times
          </Link>
        </div>
      </div>
    </article>
  );
}
