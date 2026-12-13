// Display helpers for the API's dates ("2026-12-06") and times ("22:00:00").
// Slots are stored in the clinic's local time, so these format the values as-is
// instead of converting time zones.

export function formatDate(date) {
  if (!date) return '';
  return new Intl.DateTimeFormat(undefined, {
    weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
  }).format(new Date(`${date}T00:00:00`));
}

export function formatTime(time) {
  if (!time) return '';
  const [hours, minutes] = time.split(':').map(Number);
  return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' })
    .format(new Date(2000, 0, 1, hours, minutes));
}

export function formatTimeRange(start, end) {
  return `${formatTime(start)} – ${formatTime(end)}`;
}

// When a slot starts / ends, as a Date in the browser's clock.
export function slotStart(item) {
  return new Date(`${item.date}T${item.start_time}`);
}

export function isToday(date) {
  const now = new Date();
  const local = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
  return date === local;
}
