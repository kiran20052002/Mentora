import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/AppLayout'
import { AcademicsPage } from './pages/AcademicsPage'
import { AIAssistantPage } from './pages/AIAssistantPage'
import { AttendancePage } from './pages/AttendancePage'
import { BatchesPage } from './pages/BatchesPage'
import { ProtectedRoute } from './components/ProtectedRoute'
import { AuthProvider } from './context/AuthContext'
import { ContactDetailPage } from './pages/ContactDetailPage'
import { ContactsPage } from './pages/ContactsPage'
import { DashboardPage } from './pages/DashboardPage'
import { FeesPage } from './pages/FeesPage'
import { LeadDetailPage } from './pages/LeadDetailPage'
import { LeadsPage } from './pages/LeadsPage'
import { LoginPage } from './pages/LoginPage'
import { OrganizationSettingsPage } from './pages/OrganizationSettingsPage'
import { NotificationsPage } from './pages/NotificationsPage'
import { PipelinePage } from './pages/PipelinePage'
import { RegisterPage } from './pages/RegisterPage'
import { ReportsPage } from './pages/ReportsPage'
import { StudentsPage } from './pages/StudentsPage'
import { TrialsPage } from './pages/TrialsPage'

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          <Route element={<ProtectedRoute />}>
            <Route element={<AppLayout />}>
              <Route path="/ai" element={<AIAssistantPage />} />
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
