import { Bell, LogOut, Menu } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

type HeaderProps = {
  title: string;
  onMenuClick: () => void;
};

export function Header({ title, onMenuClick }: HeaderProps) {
  const navigate = useNavigate();
  const { user, backendMode, logout } = useAuth();

  const initials = user?.name
    ? user.name
        .split(" ")
        .map((part) => part[0])
        .join("")
        .slice(0, 2)
        .toUpperCase()
    : "PK";

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <header className="app-header">
      <div className="app-header__title-group">
        <button
          className="icon-button app-header__menu"
          type="button"
          aria-label="Open navigation"
          onClick={onMenuClick}
        >
          <Menu size={21} />
        </button>
        <div>
          <p className="app-header__eyebrow">PromiseKeeper AI</p>
          <h1 className="app-header__title">{title}</h1>
        </div>
      </div>
      <div className="app-header__actions">
        <button
          className="icon-button notification-button"
          type="button"
          aria-label="Notifications"
          onClick={() => navigate("/settings")}
        >
          <Bell size={19} strokeWidth={1.8} />
          <span className="notification-button__dot" aria-hidden="true" />
        </button>
        <div className="profile-placeholder" aria-label="Account profile">
          <span className="profile-placeholder__avatar">{initials}</span>
          <span className="profile-placeholder__name">
            {backendMode && user ? `${user.name} (${user.role})` : "Demo account"}
          </span>
        </div>
        {backendMode && user && (
          <button
            className="secondary-button"
            type="button"
            aria-label="Sign out"
            onClick={() => void handleLogout()}
          >
            <LogOut size={15} /> Sign out
          </button>
        )}
      </div>
    </header>
  );
}
