import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import ProtectedRoute from './components/ProtectedRoute'
import StaffRoute from './components/StaffRoute'
import DashboardPage from './pages/DashboardPage'
import LoginPage from './pages/LoginPage'
import NotFoundPage from './pages/NotFoundPage'
import RegisterPage from './pages/RegisterPage'
import TeamsPage from './pages/TeamsPage'
import TournamentDetailPage from './pages/TournamentDetailPage'
import TournamentFormPage from './pages/TournamentFormPage'
import TournamentsPage from './pages/TournamentsPage'

function Protected({ children }) {
  return (
    <ProtectedRoute>
      <Layout>{children}</Layout>
    </ProtectedRoute>
  )
}

function OrganizerOnly({ children }) {
  return (
    <Protected>
      <StaffRoute>{children}</StaffRoute>
    </Protected>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route path="/" element={<Navigate to="/tournaments" replace />} />
      <Route
        path="/tournaments"
        element={
          <Protected>
            <TournamentsPage />
          </Protected>
        }
      />
      <Route
        path="/tournaments/new"
        element={
          <OrganizerOnly>
            <TournamentFormPage />
          </OrganizerOnly>
        }
      />
      <Route
        path="/tournaments/:id"
        element={
          <Protected>
            <TournamentDetailPage />
          </Protected>
        }
      />
      <Route
        path="/tournaments/:id/edit"
        element={
          <OrganizerOnly>
            <TournamentFormPage />
          </OrganizerOnly>
        }
      />
      <Route
        path="/teams"
        element={
          <Protected>
            <TeamsPage />
          </Protected>
        }
      />
      <Route
        path="/dashboard"
        element={
          <OrganizerOnly>
            <DashboardPage />
          </OrganizerOnly>
        }
      />

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}
