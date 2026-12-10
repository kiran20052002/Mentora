import { useState } from 'react'
import { Link } from 'react-router-dom'
import { icons } from './navConfig'

const STORAGE_KEY = 'mentora:getting-started-hidden'

const steps = [
  { to: '/contacts', icon: 'contacts', title: 'Add a contact', text: 'Save the parent or guardian who enquired.' },
  { to: '/leads', icon: 'leads', title: 'Create a lead', text: 'Record the student, grade and subject they want.' },
  { to: '/trials', icon: 'trials', title: 'Book a trial class', text: 'Schedule a demo and note how it went.' },
  { to: '/pipeline', icon: 'pipeline', title: 'Enrol the student', text: 'Move the lead to Enrolled in the pipeline.' },
  { to: '/batches', icon: 'batches', title: 'Assign a batch', text: 'Put students into class groups with a tutor.' },
  { to: '/attendance', icon: 'attendance', title: 'Run classes', text: 'Mark attendance and record test marks.' },
  { to: '/fees', icon: 'fees', title: 'Collect fees', text: 'Set fee plans and log payments received.' },
]

function readHidden() {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

export function GettingStarted() {
  const [hidden, setHidden] = useState(readHidden)

  const toggle = (value) => {
    setHidden(value)
    try {
      window.localStorage.setItem(STORAGE_KEY, value ? '1' : '0')
    } catch {
      // Storage unavailable: the choice just won't be remembered.
    }
  }

  if (hidden) {
    return (
      <button
        type="button"
        onClick={() => toggle(false)}
        className="inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-indigo-700 hover:underline"
      >
        {icons.help}
        Show “How Mentora works”
      </button>
    )
  }

  return (
    <section
      aria-labelledby="getting-started-title"
      className="rounded-2xl border border-indigo-100 bg-gradient-to-br from-indigo-50 to-white p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="getting-started-title" className="text-lg font-semibold text-slate-900">
            How Mentora works
          </h2>
          <p className="mt-1 max-w-2xl text-sm text-slate-600">
            Mentora follows a student from first enquiry to fee payment. Work through these steps in order,
            or ask <Link to="/ai" className="font-semibold text-indigo-700 hover:underline">Mentora Agent</Link> to do them for you.
          </p>
        </div>
        <button
          type="button"
          onClick={() => toggle(true)}
          className="cursor-pointer rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-500 hover:bg-white hover:text-slate-800"
        >
          Hide guide
        </button>
      </div>

      <ol className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4 xl:grid-cols-7">
        {steps.map((step, index) => (
          <li key={step.to}>
            <Link
              to={step.to}
              className="flex h-full flex-col rounded-xl border border-slate-200 bg-white p-3.5 transition hover:border-indigo-300 hover:shadow-sm"
            >
              <span className="flex items-center gap-2 text-indigo-700">
                <span className="grid h-6 w-6 place-items-center rounded-full bg-indigo-600 text-xs font-bold text-white">
                  {index + 1}
                </span>
                {icons[step.icon]}
              </span>
              <span className="mt-2.5 text-sm font-semibold text-slate-900">{step.title}</span>
              <span className="mt-1 text-xs leading-relaxed text-slate-500">{step.text}</span>
            </Link>
          </li>
        ))}
      </ol>
    </section>
  )
}
