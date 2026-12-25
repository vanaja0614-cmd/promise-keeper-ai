import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { usePromiseKeeper } from "../../context/PromiseKeeperContext";
import { Header } from "./Header";
import { Sidebar } from "./Sidebar";

const pageTitles: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/workflow": "PromiseKeeper Workflow",
  "/support": "Customer Support",
  "/customers": "Customer Profiles",
  "/orders": "Orders & Refunds",
  "/commitments": "Commitments",
  "/verification": "Verification",
  "/resolution-intelligence": "Resolution Intelligence",
  "/insights": "Operational Insights",
  "/memory": "Hindsight Memory Center",
  "/settings": "Settings",
  "/admin": "Admin",
};

export function DashboardLayout() {
  const [isSidebarOpen, setSidebarOpen] = useState(false);
  const { pathname } = useLocation();
  const { isWorkspaceLoading, workspaceError, refreshWorkspace } = usePromiseKeeper();

  return (
    <div className="app-shell">
      <Sidebar isOpen={isSidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="app-shell__main">
        <Header
          title={pageTitles[pathname] ?? "PromiseKeeper AI"}
          onMenuClick={() => setSidebarOpen(true)}
        />
        <main className="app-main">
          {workspaceError && (
            <div className="notice" style={{ marginBottom: "1rem", justifyContent: "space-between" }}>
              <span>{workspaceError}</span>
              <button type="button" className="secondary-button" onClick={() => void refreshWorkspace()}>
                Retry
              </button>
            </div>
          )}
          {isWorkspaceLoading ? (
            <div className="empty-screen">
              <h2>Loading workspace…</h2>
              <p>Retrieving authenticated PromiseKeeper records.</p>
            </div>
          ) : (
            <Outlet />
          )}
        </main>
      </div>
    </div>
  );
}