import { useState } from "react";
import type { FormEvent } from "react";
import { Activity } from "lucide-react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";

export default function Login() {
  const [search] = useSearchParams();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api.login(String(form.get("username")), String(form.get("password")));
      navigate(search.get("returnTo") || "/", { replace: true });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Sign in failed");
    } finally {
      setBusy(false);
    }
  }

  return <section className="login-shell">
    <div className="login-brand"><span className="brand-symbol"><Activity size={22} /></span><span className="mono-label">DATAGATE / ACCESS</span></div>
    <div className="login-content">
      <p className="mono-label">QUALITY OPERATIONS</p>
      <h1>VERIFY<br />YOUR ACCESS</h1>
      <form className="login-form" onSubmit={signIn}>
        <label htmlFor="username">USERNAME</label>
        <input id="username" name="username" autoComplete="username" required />
        <label htmlFor="password">PASSWORD</label>
        <input id="password" name="password" type="password" autoComplete="current-password" required />
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="pill-button black" type="submit" disabled={busy}>{busy ? "CHECKING ACCESS" : "SIGN IN"}<span aria-hidden="true">↗</span></button>
      </form>
    </div>
    <footer className="login-foot mono-label">DATA CONTRACTS / QUALITY GATES / INCIDENTS</footer>
  </section>;
}
