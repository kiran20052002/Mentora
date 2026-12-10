// Shared navigation structure: groups the app's sections in the order a
// coaching institute actually works (enquiry -> admission -> classes -> fees).

const icon = (path) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-[18px] w-[18px] shrink-0" aria-hidden="true">
    {path}
  </svg>
)

export const icons = {
  agent: icon(<><path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9z" /><path d="M19 15l.8 1.9 1.9.8-1.9.8L19 20.4l-.8-1.9-1.9-.8 1.9-.8z" /></>),
  dashboard: icon(<><rect x="3" y="3" width="7" height="9" rx="1.5" /><rect x="14" y="3" width="7" height="5" rx="1.5" /><rect x="14" y="12" width="7" height="9" rx="1.5" /><rect x="3" y="16" width="7" height="5" rx="1.5" /></>),
  contacts: icon(<><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20a6.5 6.5 0 0113 0" /><path d="M16 4.5a3.5 3.5 0 010 7M21.5 20a6.5 6.5 0 00-4-6" /></>),
  leads: icon(<><path d="M4 4h16l-6 8v6l-4 2v-8z" /></>),
  pipeline: icon(<><rect x="3" y="4" width="5" height="16" rx="1.5" /><rect x="10" y="4" width="5" height="11" rx="1.5" /><rect x="17" y="4" width="4" height="7" rx="1.5" /></>),
  trials: icon(<><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /><path d="M9 15l2 2 4-4" /></>),
  students: icon(<><path d="M2 9l10-5 10 5-10 5z" /><path d="M6 11v5c0 1.5 2.7 3 6 3s6-1.5 6-3v-5" /></>),
  batches: icon(<><path d="M12 3l9 5-9 5-9-5z" /><path d="M3 13l9 5 9-5" /></>),
  attendance: icon(<><rect x="4" y="3" width="16" height="18" rx="2" /><path d="M8 8h8M8 12h5" /><path d="M9 16.5l1.5 1.5 3-3" /></>),
  academics: icon(<><path d="M4 19V5a2 2 0 012-2h12v18H6a2 2 0 01-2-2z" /><path d="M8 7h6M8 11h6" /></>),
  fees: icon(<><rect x="2.5" y="6" width="19" height="13" rx="2" /><circle cx="12" cy="12.5" r="2.5" /><path d="M6 6V4.5h12V6" /></>),
  reports: icon(<><path d="M4 20V10M10 20V4M16 20v-7M21 20H3" /></>),
  notifications: icon(<><path d="M6 9a6 6 0 1112 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9z" /><path d="M10 20a2 2 0 004 0" /></>),
  organization: icon(<><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z" /></>),
  menu: icon(<path d="M4 6h16M4 12h16M4 18h16" />),
  close: icon(<path d="M6 6l12 12M18 6L6 18" />),
  help: icon(<><circle cx="12" cy="12" r="9" /><path d="M9.5 9.5a2.5 2.5 0 114 2c-.9.6-1.5 1.1-1.5 2.2M12 17h.01" /></>),
}

export const navGroups = [
  {
    label: 'Start here',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: 'dashboard', hint: 'Your institute at a glance' },
      { to: '/ai', label: 'Mentora Agent', icon: 'agent', hint: 'Ask the AI assistant to do tasks for you' },
    ],
  },
  {
    label: 'Admissions',
    items: [
      { to: '/contacts', label: 'Contacts', icon: 'contacts', hint: 'Parents and guardians who reached out' },
      { to: '/leads', label: 'Leads', icon: 'leads', hint: 'Prospective students and their enquiries' },
      { to: '/pipeline', label: 'Pipeline', icon: 'pipeline', hint: 'Move leads through admission stages' },
      { to: '/trials', label: 'Trial classes', icon: 'trials', hint: 'Schedule demo classes and record outcomes' },
    ],
  },
  {
    label: 'Teaching',
    items: [
      { to: '/students', label: 'Students', icon: 'students', hint: 'Enrolled students' },
      { to: '/batches', label: 'Batches', icon: 'batches', hint: 'Class groups by subject, grade and tutor' },
      { to: '/attendance', label: 'Attendance', icon: 'attendance', hint: 'Mark and review class attendance' },
      { to: '/academics', label: 'Tests & marks', icon: 'academics', hint: 'Assessments and student performance' },
    ],
  },
  {
    label: 'Money & insights',
    items: [
      { to: '/fees', label: 'Fees', icon: 'fees', hint: 'Fee plans and payments received' },
      { to: '/reports', label: 'Reports', icon: 'reports', hint: 'Detailed analytics and exports' },
    ],
  },
  {
    label: 'Settings',
    items: [
      { to: '/notifications', label: 'Notifications', icon: 'notifications', hint: 'Reminders and system updates' },
      { to: '/settings/organization', label: 'Organization', icon: 'organization', hint: 'Institute details and preferences' },
    ],
  },
]

export function findNavItem(pathname) {
  for (const group of navGroups) {
    for (const item of group.items) {
      if (pathname === item.to || pathname.startsWith(`${item.to}/`)) {
        return { group, item }
      }
    }
  }
  return null
}
