import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";

type AdminUser = {
  id: number;
  name: string;
  email: string;
  role: string;
};

type AuditRecord = {
  id: number;
  entity_type: string;
  entity_id: number;
  action: string;
  description?: string | null;
  actor?: string | null;
  created_at: string;
};

type DatabaseHealth = {
  status: string;
  database: string;
};

type DatabaseTables = {
  tables: string[];
  total_tables: number;
};

type AdminData = {
  users: AdminUser[];
  audit: AuditRecord[];
  health: DatabaseHealth | null;
  tables: DatabaseTables | null;
  errors: string[];
};

function formatTimestamp(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export function AdminPage() {
  const { backendMode, user } = useAuth();
  const isAdmin = backendMode && user?.role === "admin";
  const [data, setData] = useState<AdminData | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [usersResult, auditResult, healthResult, tablesResult] = await Promise.allSettled([
        api.get<AdminUser[]>("/api/v1/auth/users"),
        api.get<AuditRecord[]>("/api/v1/audit?limit=50"),
        api.get<DatabaseHealth>("/health/database"),
        api.get<DatabaseTables>("/database/tables"),
      ]);

      const errors: string[] = [];
      const message = (result: PromiseSettledResult<unknown>, label: string) => {
        if (result.status === "rejected") {
          const detail = result.reason instanceof Error ? result.reason.message : "request failed";
          errors.push(`${label}: ${detail}`);
        }
      };

      message(usersResult, "Users");
      message(auditResult, "Audit trail");
      message(healthResult, "Database health");
      message(tablesResult, "Database tables");

      setData({
        users: usersResult.status === "fulfilled" ? usersResult.value : [],
        audit: auditResult.status === "fulfilled" ? auditResult.value : [],
        health: healthResult.status === "fulfilled" ? healthResult.value : null,
        tables: tablesResult.status === "fulfilled" ? tablesResult.value : null,
        errors,
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isAdmin) void load();
  }, [isAdmin, load]);

  if (!isAdmin) {
    return (
      <div className="screen-stack">
        <div className="page-title">
          <div>
            <p>Administration</p>
            <h2>Workspace Admin</h2>
            <span>Restricted to accounts with the administrator role.</span>
          </div>
        </div>
        <article className="surface-panel">
          <div className="panel-heading">
            <div>
              <span>ACCESS CONTROL</span>
              <h3>Administrator role required</h3>
            </div>
            <ShieldAlert size={20} />
          </div>
          <p className="empty-copy">
            {backendMode
              ? `Your current role is "${user?.role ?? "unknown"}". Backend admin endpoints enforce this role; sign in with an administrator account to view users, database health, and the audit trail.`
              : "Administrator controls require backend mode (VITE_API_MODE=backend)."}
          </p>
        </article>
      </div>
    );
  }

  const adminCount = data?.users.filter((entry) => entry.role === "admin").length ?? 0;

  return (
    <div className="screen-stack">
      <div className="page-title">
        <div>
          <p>Administration</p>
          <h2>Workspace Admin</h2>
          <span>Accounts, database health, and audit activity from the live backend.</span>
        </div>
        <button type="button" className="soft-button" onClick={() => void load()} disabled={loading}>
          <RefreshCw size={14} />
          {loading ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      {data?.errors.length ? (
        <article className="surface-panel">
          <div className="panel-heading">
            <div>
              <span>PARTIAL FAILURE</span>
              <h3>Some admin endpoints did not respond</h3>
            </div>
            <ShieldAlert size={18} />
          </div>
          <ul className="empty-copy" style={{ margin: 0, paddingLeft: 18 }}>
            {data.errors.map((error) => <li key={error}>{error}</li>)}
          </ul>
        </article>
      ) : null}

      <section className="insight-kpis">
        <article>
          <span>Registered accounts</span>
          <strong>{data?.users.length ?? "—"}</strong>
          <p>{adminCount} administrator{adminCount === 1 ? "" : "s"}</p>
        </article>
        <article>
          <span>Audit entries</span>
          <strong>{data?.audit.length ?? "—"}</strong>
          <p>Most recent recorded actions</p>
        </article>
        <article>
          <span>Database tables</span>
          <strong>{data?.tables?.total_tables ?? "—"}</strong>
          <p>{data?.health?.status === "connected" ? "Database connected" : data?.health?.status ?? "Checking health…"}</p>
        </article>
      </section>

      <section className="dashboard-grid">
        <article className="surface-panel">
          <div className="panel-heading">
            <div>
              <span>ACCESS CONTROL</span>
              <h3>User accounts</h3>
            </div>
            <ShieldCheck size={17} />
          </div>
          <div className="activity-list">
            {data?.users.length ? data.users.map((entry) => (
              <div className="activity-row" key={entry.id}>
                <div className="activity-icon">{entry.name.slice(0, 1).toUpperCase()}</div>
                <div>
                  <strong style={{ fontSize: 11 }}>{entry.name}</strong>
                  <p className="empty-copy">{entry.email}</p>
                </div>
                <span className="status-badge">{entry.role}</span>
              </div>
            )) : <p className="empty-copy">No user records returned.</p>}
          </div>
        </article>

        <article className="surface-panel">
          <div className="panel-heading">
            <div>
              <span>DATABASE</span>
              <h3>Health &amp; schema</h3>
            </div>
            <span>{data?.health?.status ?? "—"}</span>
          </div>
          <p className="empty-copy" style={{ marginBottom: 12 }}>
            Connection status: <b>{data?.health?.database ?? "unknown"}</b>
          </p>
          <div className="activity-list">
            {data?.tables?.tables.length ? data.tables.tables.map((table) => (
              <div className="activity-row" key={table}>
                <div>
                  <strong style={{ fontSize: 10.5 }}>{table}</strong>
                </div>
              </div>
            )) : <p className="empty-copy">No tables returned.</p>}
          </div>
        </article>
      </section>

      <article className="surface-panel">
        <div className="panel-heading">
          <div>
            <span>AUDIT TRAIL</span>
            <h3>Recent administrative events</h3>
          </div>
          <span>GET /api/v1/audit</span>
        </div>
        <div className="activity-list">
          {data?.audit.length ? data.audit.map((record) => (
            <div className="activity-row" key={record.id}>
              <div className="activity-icon">{record.action.slice(0, 1).toUpperCase()}</div>
              <div>
                <strong style={{ fontSize: 11 }}>{record.action} · {record.entity_type} #{record.entity_id}</strong>
                <p className="empty-copy">{record.description || record.actor || "No description"}</p>
              </div>
              <span className="empty-copy">{formatTimestamp(record.created_at)}</span>
            </div>
          )) : <p className="empty-copy">No audit records yet.</p>}
        </div>
      </article>
    </div>
  );
}
