import { Activity, AlertTriangle, Boxes, FileText, Gauge } from "lucide-react";
import { NavLink, Route, Routes } from "react-router-dom";

const navigation = [
  { to: "/", label: "Overview", icon: Gauge },
  { to: "/datasets", label: "Datasets", icon: Boxes },
  { to: "/incidents", label: "Incidents", icon: AlertTriangle },
  { to: "/contracts", label: "Contracts", icon: FileText },
];

function Placeholder() {
  return <div className="empty-state"><Activity size={20} /><p>Dashboard views are coming online.</p></div>;
}

export default function App() {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/">
          <span className="brand-mark"><Activity size={18} /></span>
          <span><strong>Datagate</strong><small>QUALITY PLATFORM</small></span>
        </a>
        <div className="nav-label">WORKSPACE</div>
        <nav aria-label="Main navigation">
          {navigation.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}>
              <Icon size={17} strokeWidth={1.8} />{label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer"><span className="status-dot" />API workspace</div>
      </aside>
      <main className="main-area">
        <header className="topbar"><span>Data operations</span><span className="topbar-status"><i className="status-dot" />LOCAL ENVIRONMENT</span></header>
        <div className="page-content"><Routes>
          <Route path="*" element={<Placeholder />} />
        </Routes></div>
      </main>
    </div>
  );
}
