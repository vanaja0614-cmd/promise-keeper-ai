import { useEffect, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, Bell, Check, LockKeyhole, RotateCcw, UserRound } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { usePromiseKeeper } from "../context/PromiseKeeperContext";
import { api } from "../services/api";

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { backendMode, isAuthenticated, login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const destination = (location.state as { from?: string } | null)?.from || "/dashboard";

  useEffect(() => {
    if (backendMode && isAuthenticated) {
      navigate(destination, { replace: true });
    }
  }, [backendMode, isAuthenticated, navigate, destination]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (mode === "register" && backendMode) {
        await register(name.trim(), email.trim(), password);
      } else {
        await login(email.trim(), password);
      }
      navigate(destination, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to sign in.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-brand">
          <span>P</span>
          <b>PromiseKeeper AI</b>
        </div>
        <div className="login-copy">
          <span>{backendMode ? "SECURE WORKSPACE AUTH" : "WORKSPACE DEMO"}</span>
          <h1>{mode === "register" && backendMode ? "Create account." : "Welcome back."}</h1>
          <p>
            {backendMode
              ? "Sign in with your PromiseKeeper AI credentials."
              : "Enter your details to open the PromiseKeeper demo workspace."}
          </p>
        </div>
        <form onSubmit={submit}>
          {mode === "register" && backendMode && (
            <label>
              Full name
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Maya Patel"
                minLength={2}
                required
              />
            </label>
          )}
          <label>
            Email address
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="maya@promise.ai"
              autoComplete="email"
              required
            />
          </label>
          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={backendMode ? "Enter password (min 8 chars to register)" : "Enter demo password"}
              autoComplete={mode === "register" ? "new-password" : "current-password"}
              minLength={mode === "register" && backendMode ? 8 : 1}
              required
            />
          </label>
          {error && <p className="login-error">{error}</p>}
          <button type="submit" disabled={loading} className="login-button">
            {loading ? "Authenticating…" : mode === "register" && backendMode ? "Create account" : "Continue to workspace"}{" "}
            <ArrowRight size={17} />
          </button>
        </form>
        {backendMode && (
          <div style={{ marginTop: "0.75rem" }}>
            <button
              type="button"
              className="text-button"
              onClick={() => {
                setError("");
                setMode(mode === "login" ? "register" : "login");
              }}
            >
              {mode === "login" ? "Need an agent account? Register" : "Already have an account? Sign in"}
            </button>
          </div>
        )}
        <div className="demo-note">
          <LockKeyhole size={14} />
          <span>
            {backendMode
              ? "Authenticated via backend JWT + Argon2 password hashing."
              : "Demo login only. No account or real authentication is used."}
          </span>
        </div>
      </section>
      <aside className="login-aside">
        <span>COMPLAINT → PROMISE → VERIFY → RETAIN → RECALL → REFLECT</span>
        <div className="login-visual">
          <i />
          <i />
          <i />
          <div>
            <b>Resolve with evidence.</b>
            <p>Keep promises accountable and improve the next recommendation.</p>
          </div>
        </div>
      </aside>
    </main>
  );
}

type PreferencePayload = {
  display_name: string;
  role: string;
  email: string;
  notifications: boolean;
  weekly_summary: boolean;
};

export function SettingsPage() {
  const { resetDemo } = usePromiseKeeper();
  const { backendMode, user } = useAuth();
  const [notifications, setNotifications] = useState(() => localStorage.getItem("pk_notifications") !== "off");
  const [weekly, setWeekly] = useState(() => localStorage.getItem("pk_weekly") === "on");
  const [displayName, setDisplayName] = useState(() => user?.name || localStorage.getItem("pk_display_name") || "Maya Patel");
  const [role, setRole] = useState(() => user?.role || localStorage.getItem("pk_role") || "Customer Operations");
  const [email, setEmail] = useState(() => user?.email || localStorage.getItem("pk_email") || "maya.patel@promise.ai");
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!backendMode) return;
    api
      .get<PreferencePayload>("/api/v1/settings/preferences")
      .then((prefs) => {
        setDisplayName(prefs.display_name);
        setRole(prefs.role);
        setEmail(prefs.email);
        setNotifications(prefs.notifications);
        setWeekly(prefs.weekly_summary);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Unable to load preferences.");
      });
  }, [backendMode]);

  const handleSave = async () => {
    setError("");
    setSaved(false);
    if (!displayName.trim() || !email.trim()) {
      setError("Display name and email are required.");
      return;
    }
    setSaving(true);
    try {
      if (backendMode) {
        await api.put<PreferencePayload>("/api/v1/settings/preferences", {
          display_name: displayName.trim(),
          role: role.trim(),
          email: email.trim(),
          notifications,
          weekly_summary: weekly,
        });
      } else {
        localStorage.setItem("pk_notifications", notifications ? "on" : "off");
        localStorage.setItem("pk_weekly", weekly ? "on" : "off");
        localStorage.setItem("pk_display_name", displayName.trim());
        localStorage.setItem("pk_role", role.trim());
        localStorage.setItem("pk_email", email.trim());
      }
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferences.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="screen-stack">
      <div className="settings-heading">
        <div>
          <span>Workspace preferences</span>
          <h2>Settings</h2>
        </div>
        {saved && (
          <div className="saved-state">
            <Check size={14} /> Preferences saved
          </div>
        )}
      </div>
      <section className="settings-layout">
        <aside className="settings-nav">
          <button className="active">
            <UserRound size={16} />
            Profile
          </button>
          <button>
            <Bell size={16} />
            Notifications
          </button>
        </aside>
        <main className="settings-main">
          <article className="surface-panel">
            <div className="panel-heading">
              <div>
                <span>PROFILE</span>
                <h3>{backendMode ? "Authenticated account" : "Demo account"}</h3>
              </div>
            </div>
            <div className="settings-profile">
              <span className="avatar avatar--brown avatar--large">
                {(displayName || "PK")
                  .split(" ")
                  .map((p) => p[0])
                  .join("")
                  .slice(0, 2)
                  .toUpperCase()}
              </span>
              <div>
                <b>{displayName}</b>
                <p>{email}</p>
              </div>
            </div>
            <div className="form-grid">
              <div className="form-two">
                <label>
                  Display name
                  <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
                </label>
                <label>
                  Role
                  <input value={role} onChange={(e) => setRole(e.target.value)} readOnly={backendMode} />
                </label>
              </div>
              <label>
                Email
                <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" />
              </label>
            </div>
          </article>
          <article className="surface-panel">
            <div className="panel-heading">
              <div>
                <span>NOTIFICATIONS</span>
                <h3>Stay informed</h3>
              </div>
            </div>
            <div className="toggle-row">
              <div>
                <b>Commitment alerts</b>
                <p>Notify when a commitment is overdue or needs verification.</p>
              </div>
              <button
                className={`toggle ${notifications ? "on" : ""}`}
                role="switch"
                aria-checked={notifications}
                onClick={() => setNotifications(!notifications)}
              >
                <i />
              </button>
            </div>
            <div className="toggle-row">
              <div>
                <b>Weekly operational summary</b>
                <p>Send a synthetic summary of resolution patterns.</p>
              </div>
              <button
                className={`toggle ${weekly ? "on" : ""}`}
                role="switch"
                aria-checked={weekly}
                onClick={() => setWeekly(!weekly)}
              >
                <i />
              </button>
            </div>
          </article>
          <article className="surface-panel">
            <div className="panel-heading">
              <div>
                <span>PROFILE & NOTIFICATIONS</span>
                <h3>Save preferences</h3>
              </div>
            </div>
            <button className="primary-button" disabled={saving} onClick={() => void handleSave()}>
              {saving ? "Saving…" : "Save preferences"}
            </button>
            {error && <p className="login-error">{error}</p>}
          </article>
          {!backendMode && (
            <article className="surface-panel">
              <div className="panel-heading">
                <div>
                  <span>DEMO DATA</span>
                  <h3>Reset workspace</h3>
                </div>
              </div>
              <p className="settings-reset-copy">
                Restore original synthetic customers, orders, tickets, commitments, memories and activity.
              </p>
              <button
                className="secondary-button danger"
                onClick={() => {
                  resetDemo();
                  setSaved(true);
                }}
              >
                <RotateCcw size={15} /> Reset demo data
              </button>
            </article>
          )}
        </main>
      </section>
    </div>
  );
}
