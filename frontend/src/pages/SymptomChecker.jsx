import { Bot, Search } from 'lucide-react';
import { Link } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import { useAuth } from '../context/AuthContext';

export default function SymptomChecker() {
  const { user } = useAuth();
  const firstName = user?.first_name || 'there';
  const initials = [user?.first_name, user?.last_name]
    .filter(Boolean)
    .map((part) => part[0].toUpperCase())
    .join('') || 'You';

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <PageHeader
        eyebrow="Demo"
        title="Symptom checker"
        subtitle="Preview of a planned feature. This is a scripted demo, not a real assistant."
      />

      <div role="note" className="rounded-2xl border border-caution-100 bg-caution-50 px-4 py-3 text-sm font-medium text-caution-700">
        Demo only: the conversation below is pre-written and does not analyse anything you type. It is not
        medical advice. For anything urgent, contact a doctor or emergency services.
      </div>

      <section className="flex h-[620px] flex-col overflow-hidden rounded-card bg-white shadow-soft">
        <div className="flex items-center gap-3 border-b border-ink-100 bg-ink-100 px-5 py-4">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-ink-900 text-white">
            <Bot size={20} aria-hidden="true" />
          </span>
          <div>
            <h2 className="font-display text-lg font-extrabold text-ink-900">Symptom Checker (demo)</h2>
            <p className="text-sm text-ink-600">I can help direct you to the right specialist</p>
          </div>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto bg-ink-50 p-4 sm:p-6">
          <div className="flex items-start gap-3">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-ink-900 text-white">
              <Bot size={18} aria-hidden="true" />
            </span>
            <div className="max-w-[85%] rounded-2xl rounded-tl-md bg-white p-4 text-ink-800 shadow-soft">
              Hello {firstName}! Please describe your symptoms, and I&apos;ll recommend which specialist you should consult.
            </div>
          </div>

          <div className="flex flex-row-reverse items-start gap-3">
            <span
              className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-warm-100 font-display text-xs font-extrabold text-warm-600"
              aria-hidden="true"
            >
              {initials}
            </span>
            <div className="max-w-[85%] rounded-2xl rounded-tr-md bg-ink-900 p-4 text-white">
              I&apos;ve been having severe headaches behind my eyes and dizziness for the last three days.
            </div>
          </div>

          <div className="flex items-start gap-3">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-ink-900 text-white">
              <Bot size={18} aria-hidden="true" />
            </span>
            <div className="max-w-[85%] rounded-2xl rounded-tl-md bg-white p-4 text-ink-800 shadow-soft">
              <p>
                Based on severe headaches and dizziness, you should consult a <strong>Neurologist</strong>. Would you
                like to see available neurologists now?
              </p>
              <Link to="/doctors?department=neurology" className="btn-primary mt-4">
                <Search size={16} aria-hidden="true" />
                Find a neurologist
              </Link>
            </div>
          </div>
        </div>

        <div className="border-t border-ink-100 bg-white p-3 sm:p-4">
          <div className="flex gap-2">
            <label htmlFor="symptom-input" className="sr-only">Describe your symptoms (disabled in the demo)</label>
            <input
              id="symptom-input"
              type="text"
              placeholder="Type your symptoms here..."
              className="field flex-1"
              readOnly
            />
            <button className="btn-ink" type="button">
              Send
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
