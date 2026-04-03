import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useTheme } from '@/hooks/use-theme'
import { useAppStore } from '@/stores/app-store'
import { ToastProvider } from '@/components/ui/toast'
import { ErrorBoundary } from '@/components/shared/error-boundary'
import { AppLayout } from '@/components/layout/app-layout'
import UnlockPage from '@/pages/unlock'
import OnboardingPage from '@/pages/onboarding'
import DashboardPage from '@/pages/dashboard'
import EmailConfigPage from '@/pages/email-config'
import PortalManagementPage from '@/pages/portal-management'
import PortalWizardPage from '@/pages/portal-wizard'
import InvoiceBrowserPage from '@/pages/invoice-browser'
import FixedCostsPage from '@/pages/fixed-costs'
import CaptchaServicesPage from '@/pages/captcha-services'
import YukiPage from '@/pages/yuki'
import SettingsPage from '@/pages/settings'

function AuthGuard({ children }: { children: React.ReactNode }) {
  const isUnlocked = useAppStore((s) => s.isUnlocked)
  if (!isUnlocked) return <Navigate to="/unlock" replace />
  return <>{children}</>
}

function SetupGuard({ children }: { children: React.ReactNode }) {
  const isFirstRun = useAppStore((s) => s.isFirstRun)
  if (isFirstRun) return <Navigate to="/setup" replace />
  return <>{children}</>
}

function ThemeInit() {
  useTheme()
  return null
}

function App() {
  return (
    <ToastProvider>
      <ThemeInit />
      <BrowserRouter>
        <Routes>
          <Route path="/unlock" element={<UnlockPage />} />
          <Route
            path="/setup"
            element={
              <AuthGuard>
                <OnboardingPage />
              </AuthGuard>
            }
          />
          <Route
            element={
              <AuthGuard>
                <SetupGuard>
                  <ErrorBoundary>
                    <AppLayout />
                  </ErrorBoundary>
                </SetupGuard>
              </AuthGuard>
            }
          >
            <Route index element={<DashboardPage />} />
            <Route path="email" element={<EmailConfigPage />} />
            <Route path="portals" element={<PortalManagementPage />} />
            <Route path="portals/new" element={<PortalWizardPage />} />
            <Route path="portals/:id/edit" element={<PortalWizardPage />} />
            <Route path="fixed-costs" element={<FixedCostsPage />} />
            <Route path="yuki" element={<YukiPage />} />
            <Route path="captcha" element={<CaptchaServicesPage />} />
            <Route path="invoices" element={<InvoiceBrowserPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </ToastProvider>
  )
}

export default App
