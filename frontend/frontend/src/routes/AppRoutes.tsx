import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { DashboardLayout } from "../components/layout/DashboardLayout";
import { useAuth } from "../context/AuthContext";
import { LoginPage, SettingsPage } from "../pages/LoginSettings";
import { DashboardPage, SupportPage, CustomerProfilesPage, OrdersPage, CommitmentsPage, NotFoundPage } from "../pages/AllPages";
import { WorkflowPage, MemoryCenterPage, ResolutionIntelligencePage, OperationalInsightsPage } from "../pages/WorkflowPages";
import { AdminPage } from "../pages/Admin";

function ProtectedRoute() {
  const { backendMode, isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (!backendMode) {
    return <Outlet />;
  }

  if (isLoading) {
    return (
      <main className="empty-screen">
        <h2>Verifying session…</h2>
        <p>Checking your authentication status with the backend.</p>
      </main>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  return <Outlet />;
}

export function AppRoutes() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<DashboardLayout />}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="promises" element={<CommitmentsPage />} />
            <Route path="operations" element={<OperationalInsightsPage />} />
            <Route path="" element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="workflow" element={<WorkflowPage />} />
            <Route path="support" element={<SupportPage />} />
            <Route path="customers" element={<CustomerProfilesPage />} />
            <Route path="orders" element={<OrdersPage />} />
            <Route path="commitments" element={<CommitmentsPage />} />
            <Route path="verification" element={<WorkflowPage initialStage={2} />} />
            <Route path="resolution-intelligence" element={<ResolutionIntelligencePage />} />
            <Route path="insights" element={<OperationalInsightsPage />} />
            <Route path="memory" element={<MemoryCenterPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="admin" element={<AdminPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
