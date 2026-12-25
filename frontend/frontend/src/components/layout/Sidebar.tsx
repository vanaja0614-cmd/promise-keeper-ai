import { Activity, Brain, ChartNoAxesCombined, ClipboardCheck, Headset, LayoutDashboard, LockKeyhole, Package, Settings, ShieldCheck, Users, Workflow, X } from "lucide-react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

type SidebarProps = { isOpen: boolean; onClose: () => void };
const navigation = [
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard },
  { label: "Promise Workflow", to: "/workflow", icon: Workflow },
  { label: "Customer Support", to: "/support", icon: Headset },
  { label: "Customers", to: "/customers", icon: Users },
  { label: "Orders & Refunds", to: "/orders", icon: Package },
  { label: "Commitments", to: "/commitments", icon: ClipboardCheck },
  { label: "Verification", to: "/verification", icon: ShieldCheck },
  { label: "Memory Center", to: "/memory", icon: Activity },
  { label: "Resolution Intelligence", to: "/resolution-intelligence", icon: Brain },
  { label: "Operational Insights", to: "/insights", icon: ChartNoAxesCombined },
  { label: "Settings", to: "/settings", icon: Settings },
];

export function Sidebar({ isOpen, onClose }: SidebarProps) {
  const { backendMode, user } = useAuth();
  const items = backendMode && user?.role === "admin"
    ? [...navigation, { label: "Admin", to: "/admin", icon: LockKeyhole }]
    : navigation;
  return <><button className={`sidebar-backdrop${isOpen ? " sidebar-backdrop--visible" : ""}`} type="button" aria-label="Close navigation" onClick={onClose}/><aside className={`sidebar${isOpen ? " sidebar--open" : ""}`} aria-label="Main navigation"><div className="sidebar__brand"><span className="brand-mark">P</span><span className="brand-name">PromiseKeeper AI</span><button className="icon-button sidebar__close" type="button" aria-label="Close navigation" onClick={onClose}><X size={19}/></button></div><span className="sidebar__section-label">Workspace</span><nav className="sidebar__nav">{items.map(({label,to,icon:Icon})=><NavLink key={to} to={to} onClick={onClose} className={({isActive})=>`sidebar__link${isActive?" sidebar__link--active":""}`}><Icon size={17} strokeWidth={1.8}/><span>{label}</span></NavLink>)}</nav><div className="sidebar__footer"><span className="status-dot"/><span>{backendMode ? "Backend connected" : "Synthetic demo workspace"}</span></div></aside></>;
}