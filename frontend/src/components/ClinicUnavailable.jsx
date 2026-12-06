const MESSAGES = {
  not_found: ['No clinic here', "There's no clinic at this address. Check the link your clinic gave you."],
  suspended: ['Temporarily unavailable', "This clinic's online booking is paused. Please contact the clinic directly."],
  unavailable: ['Can’t reach Mediflow', 'Something went wrong loading this page. Please try again in a moment.'],
};

export default function ClinicUnavailable({ reason }) {
  const [title, text] = MESSAGES[reason] || MESSAGES.unavailable;
  return (
    <main className="grid min-h-screen place-items-center px-4">
      <div className="card max-w-md text-center">
        <p className="eyebrow">Mediflow</p>
        <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-ink-900">{title}</h1>
        <p className="mt-3 text-ink-600">{text}</p>
        {reason === 'unavailable' && (
          <button type="button" className="btn-secondary mt-5" onClick={() => window.location.reload()}>Try again</button>
        )}
      </div>
    </main>
  );
}
