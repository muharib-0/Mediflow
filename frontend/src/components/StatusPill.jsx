const STYLES = {
  confirmed: ['Confirmed', 'bg-go-100 text-go-800'],
  checked_in: ['Checked in', 'bg-ink-100 text-ink-800'],
  in_progress: ['In consultation', 'bg-warm-100 text-warm-600'],
  completed: ['Completed', 'bg-ink-100 text-ink-600'],
  no_show: ['No-show', 'bg-caution-100 text-caution-700'],
  cancelled: ['Cancelled', 'bg-danger-50 text-danger-600'],
};

export default function StatusPill({ status }) {
  const [label, classes] = STYLES[status] || [status.replace('_', ' '), 'bg-ink-100 text-ink-700'];
  return <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${classes}`}>{label}</span>;
}
