const STYLES = {
  info: 'border-ink-200 bg-white text-ink-800',
  success: 'border-go-100 bg-go-50 text-go-800',
  error: 'border-danger-100 bg-danger-50 text-danger-700',
  warning: 'border-caution-100 bg-caution-50 text-caution-700',
};

export default function Alert({ type = 'info', children }) {
  if (!children) return null;
  return (
    <div role={type === 'error' ? 'alert' : 'status'} className={`rounded-2xl border px-4 py-3 text-sm font-medium ${STYLES[type]}`}>
      {children}
    </div>
  );
}
