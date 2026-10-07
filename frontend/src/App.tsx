import { Activity, AlertTriangle, Boxes, FileText, Gauge } from "lucide-react";
import { NavLink, Route, Routes } from "react-router-dom";
import Overview from "./pages/Overview";
import Datasets from "./pages/Datasets";
import Incidents from "./pages/Incidents";
import Contracts from "./pages/Contracts";

const navigation = [
  { to: "/", label: "Overview", icon: Gauge },
  { to: "/datasets", label: "Datasets", icon: Boxes },
  { to: "/incidents", label: "Incidents", icon: AlertTriangle },
  { to: "/contracts", label: "Contracts", icon: FileText },
];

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
          <Route path="/" element={<Overview />} />
          <Route path="/datasets" element={<Datasets />} />
          <Route path="/datasets/:datasetId" element={<Datasets />} />
          <Route path="/incidents" element={<Incidents />} />
          <Route path="/incidents/:incidentId" element={<Incidents />} />
          <Route path="/contracts" element={<Contracts />} />
          <Route path="/contracts/:name/versions/:version" element={<Contracts />} />
          <Route path="*" element={<Overview />} />
        </Routes></div>
      </main>
    </div>
  );
}
