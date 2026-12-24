"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Eye, EyeOff, KeyRound, UserRound } from "lucide-react";

type DemoRole = {
  label: string;
  email: string;
  password: string;
  role: string;
};

const demoRoles: DemoRole[] = [
  { label: "Incident Commander", email: "commander@causalpin.dev", password: "CausalPin!2026", role: "Full access" },
  { label: "QA Reviewer", email: "qa@causalpin.dev", password: "Review!2026", role: "Verify and sign off" },
  { label: "Read-Only Auditor", email: "auditor@causalpin.dev", password: "Audit!2026", role: "View and verify" },
];

function displayRole(role: string) {
  if (role === "commander") return "Incident Commander";
  if (role === "qa_reviewer") return "QA Reviewer";
  if (role === "auditor") return "Read-Only Auditor";
  return "Read-Only Auditor";
}

export function AuthPanel({
  compact = false,
  nextPath = "/dashboard",
  onAuthenticated,
  onOpenLogin,
}: {
  compact?: boolean;
  nextPath?: string;
  onAuthenticated?: () => void;
  onOpenLogin?: () => void;
}) {
  const router = useRouter();
  const [signup, setSignup] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [user, setUser] = useState<{ name: string; role: string } | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/auth/session").then((response) => response.json()).then((data) => {
      if (active && data.authenticated) setUser(data.user);
    }).catch(() => undefined);
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (signup && password.length < 10) {
      setError("Use a password with at least 10 characters.");
      return;
    }
    setBusy(true);
    try {
      const response = await fetch(`/api/auth/${signup ? "signup" : "login"}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(signup ? { name, email, password } : { email, password }),
      });
      const result = await response.json() as { user?: { name: string; role: string }; error?: string };
      if (!response.ok || !result.user) throw new Error(result.error ?? "Unable to start your session.");
      setUser(result.user);
      if (onAuthenticated) onAuthenticated();
      else router.push(nextPath);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to start your session.");
    } finally {
      setBusy(false);
    }
  }

  async function quickSignIn(role: DemoRole) {
    setEmail(role.email);
    setPassword(role.password);
    setError("");
    setBusy(true);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: role.email, password: role.password }),
      });
      const result = await response.json() as { user?: { name: string; role: string }; error?: string };
      if (!response.ok || !result.user) throw new Error(result.error ?? "Demo sign-in failed.");
      setUser(result.user);
      if (onAuthenticated) onAuthenticated();
      else router.push(nextPath);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Demo sign-in failed.");
    } finally {
      setBusy(false);
    }
  }

  if (user) {
    return (
      <div className={`auth-card ${compact ? "auth-card-compact" : ""}`}>
        <p className="auth-kicker"><UserRound size={15} /> Active local session</p>
        <h3 className="auth-heading">Welcome back, {user.role === "commander" ? "Commander" : user.name}.</h3>
        <p className="auth-subtitle">{displayRole(user.role)}. Your dashboard is ready.</p>
        <button className="button button-primary auth-submit" onClick={() => (onAuthenticated ? onAuthenticated() : router.push("/dashboard"))}>
          Continue to dashboard <ArrowRight size={16} />
        </button>
        <p className="auth-footnote">Demo auth protects this dashboard session locally; the FastAPI verification API is unchanged and remains independently accessible.</p>
      </div>
    );
  }

  return (
    <div className={`auth-card ${compact ? "auth-card-compact" : ""}`}>
      <div className="auth-card-header">
        <p className="auth-kicker"><KeyRound size={15} /> {signup ? "Create a local account" : "Secure demo access"}</p>
        <h3 className="auth-heading">{signup ? "Start with a clear view." : "Welcome to CausalPin."}</h3>
        <p className="auth-subtitle">A local session for the incident workspace. No external identity provider required.</p>
      </div>
      <div className="auth-switch">
        <button className={!signup ? "active" : ""} onClick={() => { setSignup(false); setError(""); }}>Sign in</button>
        <button className={signup ? "active" : ""} onClick={() => { setSignup(true); setError(""); }}>Create account</button>
      </div>
      <form className="auth-form" onSubmit={(event) => void submit(event)}>
        {signup && (
          <label>Name<input value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" required minLength={2} placeholder="Your name" /></label>
        )}
        <label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" required placeholder="you@company.com" /></label>
        <label>Password
          <span className="password-field">
            <input type={showPassword ? "text" : "password"} value={password} onChange={(event) => setPassword(event.target.value)} autoComplete={signup ? "new-password" : "current-password"} required minLength={signup ? 10 : 1} placeholder={signup ? "At least 10 characters" : "Your password"} />
            <button type="button" className="password-toggle" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword((value) => !value)}>{showPassword ? <EyeOff size={16} /> : <Eye size={16} />}</button>
          </span>
        </label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="button button-primary auth-submit" disabled={busy}>
          {busy ? "Starting session…" : signup ? "Create account" : "Sign in"} <ArrowRight size={16} />
        </button>
      </form>
      {!signup && (
        <details className="demo-roles">
          <summary>Demo roles and one-click sign-in</summary>
          <div className="demo-role-list">
            {demoRoles.map((role) => (
              <button key={role.email} className="demo-role" disabled={busy} onClick={() => void quickSignIn(role)}>
                <span><strong>{role.label}</strong><small>{role.role} · {role.email}</small></span><ArrowRight size={15} />
              </button>
            ))}
          </div>
        </details>
      )}
      <p className="auth-footnote">Demo auth protects the dashboard session locally without altering the open FastAPI verification API.</p>
      {onOpenLogin && <button className="auth-secondary-link" onClick={onOpenLogin}>Open standalone sign in</button>}
    </div>
  );
}
