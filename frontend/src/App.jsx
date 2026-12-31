import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { ToastProvider } from './components/ui/ToastProvider'
import { AuthProvider, useAuth } from './context/AuthContext'
import {
  AcceptInvitePage,
  ForgotPasswordPage,
  LoginPage,
  RegisterBusinessPage,
} from './pages/AuthPages'
import { DashboardPage } from './pages/DashboardPage'
import { ExpiryPromotionsPage } from './pages/ExpiryPromotionsPage'
import { ForecastsPage } from './pages/ForecastsPage'
import { InventoryPage } from './pages/InventoryPage'
import { LandingPage } from './pages/LandingPage'
import { RecipesPage } from './pages/RecipesPage'
import { SalesPage } from './pages/SalesPage'
import { SettingsPage } from './pages/SettingsPage'
import { LocationsPage, PlatformAdminPage, TeamRolesPage } from './pages/TeamLocationsPage'
import { ProcurementPage, VendorsPage } from './pages/VendorsProcurementPage'

function ProtectedRoute({ children }) {
  const { accessToken } = useAuth()
  if (!accessToken) {
    return <Navigate to="/login" replace />
  }
  return <Layout>{children}</Layout>
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterBusinessPage />} />
      <Route path="/accept-invite" element={<AcceptInvitePage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />

      <Route path="/app" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
      <Route path="/app/inventory" element={<ProtectedRoute><InventoryPage /></ProtectedRoute>} />
      <Route path="/app/recipes" element={<ProtectedRoute><RecipesPage /></ProtectedRoute>} />
      <Route path="/app/sales" element={<ProtectedRoute><SalesPage /></ProtectedRoute>} />
      <Route path="/app/forecasts" element={<ProtectedRoute><ForecastsPage /></ProtectedRoute>} />
      <Route path="/app/expiry" element={<ProtectedRoute><ExpiryPromotionsPage /></ProtectedRoute>} />
      <Route path="/app/vendors" element={<ProtectedRoute><VendorsPage /></ProtectedRoute>} />
      <Route path="/app/procurement" element={<ProtectedRoute><ProcurementPage /></ProtectedRoute>} />
      <Route path="/app/team" element={<ProtectedRoute><TeamRolesPage /></ProtectedRoute>} />
      <Route path="/app/locations" element={<ProtectedRoute><LocationsPage /></ProtectedRoute>} />
      <Route path="/app/settings" element={<ProtectedRoute><SettingsPage /></ProtectedRoute>} />
      <Route path="/app/platform" element={<ProtectedRoute><PlatformAdminPage /></ProtectedRoute>} />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  )
}
