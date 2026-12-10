const features = [
  { title: 'Admissions', text: 'Track every parent enquiry, book trial classes and convert leads into students.' },
  { title: 'Classes', text: 'Organise batches, mark attendance and record test marks in one place.' },
  { title: 'Fees', text: 'Set fee plans, log payments and see what is still outstanding.' },
  { title: 'AI assistant', text: 'Ask Mentora Agent in plain language to find, update or summarise anything.' },
]

export function AuthShell({ children }) {
  return (
    <div className="min-h-screen bg-slate-50 lg:grid lg:grid-cols-2">
      <aside className="hidden flex-col justify-between bg-gradient-to-br from-indigo-700 via-indigo-600 to-violet-600 p-12 text-white lg:flex">
        <div className="flex items-center gap-2.5">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-white/15 text-base font-bold">M</span>
          <span className="text-xl font-bold">Mentora</span>
        </div>
        <div className="max-w-md">
          <h2 className="text-3xl font-bold leading-tight">Run your coaching institute from one simple workspace.</h2>
          <p className="mt-3 text-indigo-100">
            Mentora follows each student from their first enquiry to admission, classes and fees.
          </p>
          <ul className="mt-8 space-y-4">
            {features.map((feature) => (
              <li key={feature.title} className="flex gap-3">
                <span className="mt-1 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-white/20 text-xs">✓</span>
                <span>
                  <span className="font-semibold">{feature.title}.</span>{' '}
                  <span className="text-indigo-100">{feature.text}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-indigo-200">Built for tutors, coaching centres and academies.</p>
      </aside>

      <div className="flex min-h-screen flex-col items-center justify-center p-4 lg:min-h-0">
        <div className="mb-6 text-center lg:hidden">
          <p className="text-2xl font-bold text-indigo-600">Mentora</p>
          <p className="mt-1 text-sm text-slate-600">Admissions, classes and fees for coaching institutes</p>
        </div>
        {children}
      </div>
    </div>
  )
}
