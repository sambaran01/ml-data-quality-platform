import { Component, lazy, Suspense, useEffect, useState } from "react";
import type { ErrorInfo, ReactNode } from "react";
import { Activity, Menu, X } from "lucide-react";
import { Link, Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { api, clearAccessToken, getAccessToken, getAuthContext } from "./api/client";
import { useQuery } from "@tanstack/react-query";

const Overview = lazy(() => import("./pages/Overview"));
const Datasets = lazy(() => import("./pages/Datasets"));
const Incidents = lazy(() => import("./pages/Incidents"));
const Contracts = lazy(() => import("./pages/Contracts"));
const Login = lazy(() => import("./pages/Login"));

const links = [
  { to: "/", label: "Overview", end: true },
  { to: "/datasets", label: "Datasets" },
  { to: "/incidents", label: "Incidents" },
  { to: "/contracts", label: "Contracts" },
];

class RouteErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean; attempt: number }> {
  state = { failed: false, attempt: 0 };

  static getDerivedStateFromError(): { failed: boolean } { return { failed: true }; }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("Route rendering failed", error, info.componentStack);
  }

  retry = (): void => this.setState(({ attempt }) => ({ failed: false, attempt: attempt + 1 }));

  render(): ReactNode {
    if (this.state.failed) {
      return <section className="route-error"><p className="mono-label">VIEW ERROR</p><h2>THIS PAGE DID NOT LOAD</h2><button className="pill-button black" onClick={this.retry}>RETRY VIEW</button></section>;
    }
    return <div key={this.state.attempt}>{this.props.children}</div>;
  }
}

function LoadingView() {
  return <div className="skeleton-view" aria-label="Loading page" role="status"><i /><i /><i /><i /></div>;
}

function Routed({ children }: { children: ReactNode }) {
  return <RouteErrorBoundary><Suspense fallback={<LoadingView />}>{children}</Suspense></RouteErrorBoundary>;
}

function SignOut({ onSignOut }: { onSignOut: () => void }) {
  return <button className="user-control" onClick={onSignOut} title="Sign out">SIGN OUT <span aria-hidden="true">↗</span></button>;
}

function AppFooter({ role }: { role: string }) {
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 15_000, refetchIntervalInBackground: false, retry: false });
  return <footer className="site-footer"><span className="mono-label">API <b className={health.data?.status === "healthy" ? "health-up" : "health-down"}>{health.data?.status === "healthy" ? "ONLINE" : "OFFLINE"}</b></span><span className="mono-label">BUILD {import.meta.env.VITE_APP_VERSION ?? "LOCAL"}</span><span className="mono-label">ROLE {role.toUpperCase()}</span><Link className="mono-label" to="/contracts">CONTRACTS ↗</Link></footer>;
}

function Workspace({ onSignOut }: { onSignOut: () => void }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useLocation();
  const user = getAuthContext();
  useEffect(() => setMenuOpen(false), [pathname]);

  return <div className="workspace">
    <header className="site-nav-wrap">
      <Link to="/" className="brand-lockup" aria-label="Datagate overview"><span className="brand-symbol"><Activity size={19} strokeWidth={2.8} /></span><span>DATAGATE</span></Link>
      <button className="nav-toggle" aria-expanded={menuOpen} aria-controls="primary-nav" aria-label={menuOpen ? "Close navigation" : "Open navigation"} onClick={() => setMenuOpen((open) => !open)}>{menuOpen ? <X /> : <Menu />}</button>
      <nav id="primary-nav" className={`primary-nav${menuOpen ? " is-open" : ""}`} aria-label="Primary">
        {links.map(({ to, label, end }) => <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}>{label}</NavLink>)}
      </nav>
      <div className="user-strip"><span className="user-id">{user?.subject ? user.subject.slice(0, 8).toUpperCase() : "OPERATOR"}</span><span className="role-tag">{user?.role ?? "UNKNOWN"}</span><SignOut onSignOut={onSignOut} /></div>
    </header>
    <main id="main-content" className="main-content" key={pathname}>
      <Routes>
        <Route path="/" element={<Routed><Overview /></Routed>} />
        <Route path="/datasets" element={<Routed><Datasets /></Routed>} />
        <Route path="/datasets/:datasetId" element={<Routed><Datasets /></Routed>} />
        <Route path="/incidents" element={<Routed><Incidents /></Routed>} />
        <Route path="/incidents/:incidentId" element={<Routed><Incidents /></Routed>} />
        <Route path="/contracts" element={<Routed><Contracts /></Routed>} />
        <Route path="/contracts/:name/versions/:version" element={<Routed><Contracts /></Routed>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </main>
    <AppFooter role={user?.role ?? "unknown"} />
  </div>;
}

export default function App() {
  const [token, setToken] = useState(getAccessToken());
  useEffect(() => {
    const update = () => setToken(getAccessToken());
    window.addEventListener("datagate-auth", update);
    return () => window.removeEventListener("datagate-auth", update);
  }, []);
  const signOut = () => {
    clearAccessToken();
    setToken(null);
    window.history.replaceState(null, "", "/login");
  };
  const location = useLocation();
  if (!token && location.pathname !== "/login") return <Navigate to={`/login?returnTo=${encodeURIComponent(`${location.pathname}${location.search}`)}`} replace />;
  if (!token) return <main className="login-screen"><Suspense fallback={<LoadingView />}><Login /></Suspense></main>;
  return <Workspace onSignOut={signOut} />;
}
