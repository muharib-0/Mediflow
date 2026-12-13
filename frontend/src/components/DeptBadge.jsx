// The department code badge: like the coloured lines on a hospital floor, the
// same badge (colour + code from the API) appears in search, on the doctor's
// card and on the appointment, so patients can follow it to the right room.

const SIZES = {
  sm: 'h-5 min-w-[30px] rounded-md px-1 text-[9px]',
  md: 'h-6 min-w-[36px] rounded-[7px] px-1.5 text-[10px]',
  lg: 'h-10 w-10 rounded-[10px] text-[11px]',
};

export default function DeptBadge({ department, size = 'md' }) {
  if (!department) return null;
  return (
    <span
      className={`inline-grid shrink-0 place-items-center font-sign font-extrabold tracking-[0.04em] text-white ${SIZES[size]}`}
      style={{ backgroundColor: department.color }}
      title={department.name}
    >
      {department.code}
    </span>
  );
}

/** "DRM · Block B · Floor 2 · Room 214": where to go, in signage style. */
export function WhereLine({ department, room, showName = true, className = '' }) {
  if (!department) return null;
  const parts = [showName && department.name, department.location, room].filter(Boolean);
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <DeptBadge department={department} size="sm" />
      <span className="sign text-ink-700">{parts.join(' · ')}</span>
    </span>
  );
}
