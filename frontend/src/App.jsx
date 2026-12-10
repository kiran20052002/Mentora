import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/AppLayout'
import { ProtectedRoute } from './components/ProtectedRoute'
import { AuthProvider } from './context/AuthContext'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'

// Pages behind login are split into their own chunks so the first load
// (login/register) stays small and each page downloads only when visited.
function lazyPage(loader, exportName) {
  const Page = lazy(() => loader().then((module) => ({ default: module[exportName] })))
  // A boundary per page keeps the app layout (sidebar, header) on screen
  // while the page chunk loads.
  return function LazyPage(props) {
    return (
      <Suspense fallback={<PageFallback />}>
        <Page {...props} />
      </Suspense>
    )
  }
}

const AcademicsPage = lazyPage(() => import('./pages/AcademicsPage'), 'AcademicsPage')
const AIAssistantPage = lazyPage(() => import('./pages/AIAssistantPage'), 'AIAssistantPage')
const AttendancePage = lazyPage(() => import('./pages/AttendancePage'), 'AttendancePage')
const BatchesPage = lazyPage(() => import('./pages/BatchesPage'), 'BatchesPage')
const ContactDetailPage = lazyPage(() => import('./pages/ContactDetailPage'), 'ContactDetailPage')
const ContactsPage = lazyPage(() => import('./pages/ContactsPage'), 'ContactsPage')
const DashboardPage = lazyPage(() => import('./pages/DashboardPage'), 'DashboardPage')
const FeesPage = lazyPage(() => import('./pages/FeesPage'), 'FeesPage')
const LeadDetailPage = lazyPage(() => import('./pages/LeadDetailPage'), 'LeadDetailPage')
const LeadsPage = lazyPage(() => import('./pages/LeadsPage'), 'LeadsPage')
const NotificationsPage = lazyPage(() => import('./pages/NotificationsPage'), 'NotificationsPage')
const OrganizationSettingsPage = lazyPage(
  () => import('./pages/OrganizationSettingsPage'),
  'OrganizationSettingsPage'
)
const PipelinePage = lazyPage(() => import('./pages/PipelinePage'), 'PipelinePage')
const ReportsPage = lazyPage(() => import('./pages/ReportsPage'), 'ReportsPage')
const StudentsPage = lazyPage(() => import('./pages/StudentsPage'), 'StudentsPage')
const TrialsPage = lazyPage(() => import('./pages/TrialsPage'), 'TrialsPage')

function PageFallback() {
  return (
    <div className="flex items-center justify-center py-16">
      <p className="text-sm font-medium text-slate-600">Loading...</p>
    </div>
  )
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          <Route element={<ProtectedRoute />}>
            {/* The agent opens as its own full-screen workspace, outside the app shell. */}
            <Route path="/ai" element={<AIAssistantPage />} />
            <Route element={<AppLayout />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/contacts" element={<ContactsPage />} />
              <Route path="/contacts/:contactId" element={<ContactDetailPage />} />
              <Route path="/leads" element={<LeadsPage />} />
              <Route path="/leads/:leadId" element={<LeadDetailPage />} />
              <Route path="/pipeline" element={<PipelinePage />} />
              <Route path="/trials" element={<TrialsPage />} />
              <Route path="/students" element={<StudentsPage />} />
              <Route path="/batches" element={<BatchesPage />} />
              <Route path="/attendance" element={<AttendancePage />} />
              <Route path="/academics" element={<AcademicsPage />} />
              <Route path="/fees" element={<FeesPage />} />
              <Route path="/reports" element={<ReportsPage />} />
              <Route path="/students/:studentId/fees" element={<FeesPage />} />
              <Route
                path="/settings/organization"
                element={<OrganizationSettingsPage />}
              />
              <Route path="/notifications" element={<NotificationsPage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}

export default App
