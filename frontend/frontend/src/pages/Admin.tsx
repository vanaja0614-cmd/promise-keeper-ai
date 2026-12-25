import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { RefreshCw, Save, ShieldAlert, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { usePromiseKeeper } from "../context/PromiseKeeperContext";
import { api } from "../services/api";
import { broadcastWorkspaceChange } from "../services/workspaceSync";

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

type EntityKind = "commitment" | "ticket" | "order" | "customer";
type FieldSpec = {
  key: string;
  label: string;
  options?: string[];
};

const entityConfig: Record<EntityKind, { label: string; method: "patch" | "put"; path: (id: string) => string; fields: FieldSpec[] }> = {
  commitment: {
    label: "Commitments",
    method: "patch",
    path: (id) => `/api/v1/commitments/${encodeURIComponent(id)}`,
    fields: [
      { key: "status", label: "Status", options: ["Pending", "In Progress", "Overdue"] },
      { key: "owner", label: "Owner" },
      { key: "department", label: "Department", options: ["Logistics", "Customer Care", "Billing"] },
      { key: "promise", label: "Promise" },
    ],
  },
  ticket: {
    label: "Tickets",
    method: "patch",
    path: (id) => `/api/v1/tickets/${encodeURIComponent(id)}`,
    fields: [
      { key: "status", label: "Status", options: ["Open", "In Progress", "Resolved"] },
      { key: "priority", label: "Priority", options: ["Low", "Medium", "High"] },
    ],
  },
  order: {
    label: "Orders",
    method: "patch",
    path: (id) => `/api/v1/orders/${encodeURIComponent(id)}`,
    fields: [
      { key: "delivery_status", label: "Delivery status", options: ["Delivered", "In Transit", "Delayed", "Refunded", "Processing"] },
      { key: "refund_status", label: "Refund status", options: ["None", "Requested", "Approved", "Completed"] },
      { key: "replacement_status", label: "Replacement status", options: ["None", "Requested", "Shipped"] },
    ],
  },
  customer: {
    label: "Customers",
    method: "put",
    path: (id) => `/api/customers/${encodeURIComponent(id)}`,
    fields: [
      { key: "name", label: "Name" },
      { key: "email", label: "Email" },
      { key: "phone", label: "Phone" },
      { key: "location", label: "Location" },
      { key: "segment", label: "Segment", options: ["Regular", "Premium"] },
      { key: "risk", label: "Risk", options: ["Low", "Medium", "High"] },
    ],
  },
};

function formatTimestamp(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export function AdminPage() {
  const { backendMode, user } = useAuth();
  const workspace = usePromiseKeeper();
  const isAdmin = backendMode && user?.role === "admin";
  const [data, setData] = useState<AdminData | null>(null);
  const [loading, setLoading] = useState(false);
  const [entity, setEntity] = useState<EntityKind>("commitment");
  const [selectedId, setSelectedId] = useState("");
  const [form, setForm] = useState<Record<string, string>>({});
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveNotice, setSaveNotice] = useState<{ ok: boolean; text: string } | null>(null);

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

  const records = useMemo<Array<{ id: string; label: string; values: Record<string, string> }>>(() => {
    switch (entity) {
      case "commitment":
        return workspace.commitments.map((item) => ({ id: item.id, label: `${item.id} · ${item.promise.slice(0, 64)}`, values: {
          status: item.status, owner: item.owner, department: item.department, promise: item.promise,
        } }));
      case "ticket":
        return workspace.tickets.map((item) => ({ id: item.id, label: `${item.id} · ${item.description.slice(0, 64)}`, values: {
          status: item.status, priority: item.priority,
        } }));
      case "order":
        return workspace.orders.map((item) => ({ id: item.id, label: `${item.id} · ${item.items.join(", ")}`, values: {
          delivery_status: item.status, refund_status: item.refundStatus, replacement_status: item.replacementStatus,
        } }));
      case "customer":
        return workspace.customers.map((item) => ({ id: item.id, label: `${item.id} · ${item.name}`, values: {
          name: item.name, email: item.email, phone: item.phone, location: item.location, segment: item.segment, risk: item.risk,
        } }));
    }
  }, [entity, workspace.commitments, workspace.tickets, workspace.orders, workspace.customers]);

  const selected = records.find((record) => record.id === selectedId) ?? records[0] ?? null;

  useEffect(() => {
    if (!selected) {
      setSelectedId("");
      setForm({});
      setDirty(false);
      return;
    }
    if (selected.id !== selectedId) {
      setSelectedId(selected.id);
      setForm(selected.values);
      setDirty(false);
    } else if (!dirty) {
      setForm(selected.values);
    }
  }, [selected, selectedId, dirty]);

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
              ? `Your current role is "${user?.role ?? "unknown"}". Backend admin endpoints enforce this role; sign in with an administrator account to manage records, database health, and the audit trail.`
              : "Administrator controls require backend mode (VITE_API_MODE=backend)."}
          </p>
        </article>
      </div>
    );
  }

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    const config = entityConfig[entity];
    const payload: Record<string, string> = {};
    for (const field of config.fields) {
      const next = (form[field.key] ?? "").trim();
      if (next !== (selected.values[field.key] ?? "").trim()) payload[field.key] = next;
    }
    if (!Object.keys(payload).length) {
      setSaveNotice({ ok: true, text: "No changes to save." });
      return;
    }

    setSaving(true);
    setSaveNotice(null);
    try {
      await api[config.method](config.path(selected.id), payload);
      setDirty(false);
      broadcastWorkspaceChange();
      await workspace.refreshWorkspace(true);
      await load();
      setSaveNotice({ ok: true, text: "Saved to the backend — changes are now reflected across the workspace." });
    } catch (err) {
      setSaveNotice({ ok: false, text: err instanceof Error ? err.message : "Unable to save changes." });
    } finally {
      setSaving(false);
    }
  };

  const adminCount = data?.users.filter((entry) => entry.role === "admin").length ?? 0;

  return (
    <div className="screen-stack">
      <div className="page-title">
        <div>
          <p>Administration</p>
          <h2>Workspace Admin</h2>
          <span>Edit backend records here; changes refresh every connected frontend view.</span>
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

      <article className="surface-panel">
        <div className="panel-heading">
          <div>
            <span>BACKEND CONTROL PANEL</span>
            <h3>Update live records</h3>
          </div>
          <ShieldCheck size={17} />
        </div>
        <div className="segmented" style={{ marginBottom: 16 }}>
          {(Object.keys(entityConfig) as EntityKind[]).map((kind) => (
            <button key={kind} type="button" className={entity === kind ? "active" : ""} onClick={() => {
              setEntity(kind);
              setSelectedId("");
              setForm({});
              setDirty(false);
              setSaveNotice(null);
            }}>
              {entityConfig[kind].label}
            </button>
          ))}
        </div>
        {selected ? (
          <form onSubmit={save} className="form-grid">
            <label>
              Record
              <select value={selected.id} onChange={(e) => {
                setSelectedId(e.target.value);
                setDirty(false);
              }}>
                {records.map((record) => <option key={record.id} value={record.id}>{record.label}</option>)}
              </select>
            </label>
            {entityConfig[entity].fields.map((field) => (
              <label key={field.key}>
                {field.label}
                {field.options ? (
                  <select
                    value={form[field.key] ?? ""}
                    onChange={(e) => {
                      setForm((current) => ({ ...current, [field.key]: e.target.value }));
                      setDirty(true);
                    }}
                  >
                    {!field.options.includes(form[field.key] ?? "") && <option value={form[field.key] ?? ""}>{form[field.key]}</option>}
                    {field.options.map((option) => <option key={option} value={option}>{option}</option>)}
                  </select>
                ) : (
                  <input
                    type="text"
                    value={form[field.key] ?? ""}
                    onChange={(e) => {
                      setForm((current) => ({ ...current, [field.key]: e.target.value }));
                      setDirty(true);
                    }}
                    required={field.key === "name" || field.key === "email"}
                  />
                )}
              </label>
            ))}
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <button type="submit" className="primary-button" disabled={saving}>
                <Save size={14} />
                {saving ? "Saving…" : "Save to backend"}
              </button>
              {saveNotice && <span className="empty-copy" style={{ color: saveNotice.ok ? "#50674A" : "#B3402F" }}>{saveNotice.text}</span>}
            </div>
          </form>
        ) : <p className="empty-copy">No records available for this section.</p>}
      </article>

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
