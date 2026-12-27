"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Eye, EyeOff, KeyRound, UserRound } from "lucide-react";

function displayRole(role: string) {
  if (role === "commander") return "Incident Commander";
  if (role === "qa_reviewer") return "QA Reviewer";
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
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [user, setUser] = useState<{ name: string; role: string } | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/auth/session")
      .then((response) => response.json())
      .then((result) => {
        if (active && result.authenticated) setUser(result.user);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const result = (await response.json()) as {
        user?: { name: string; role: string };
        error?: string;
      };
      if (!response.ok || !result.user)
        throw new Error(result.error ?? "Unable to start your session.");
      setUser(result.user);
      if (onAuthenticated) onAuthenticated();
      else router.push(nextPath);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to start your session.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (user) {
    return (
      <div className={`auth-card ${compact ? "auth-card-compact" : ""}`}>
        <p className="auth-kicker">
          <UserRound size={15} /> Active session
        </p>
        <h3 className="auth-heading">Welcome back, {user.name}.</h3>
        <p className="auth-subtitle">
          {displayRole(user.role)}. Your dashboard is ready.
        </p>
        <button
          className="button button-primary auth-submit"
          onClick={() =>
            onAuthenticated ? onAuthenticated() : router.push("/dashboard")
          }
        >
          Continue to dashboard <ArrowRight size={16} />
        </button>
      </div>
    );
  }

  return (
    <div className={`auth-card ${compact ? "auth-card-compact" : ""}`}>
      <div className="auth-card-header">
        <p className="auth-kicker">
          <KeyRound size={15} /> Secure access
        </p>
        <h3 className="auth-heading">Welcome to CausalPin.</h3>
        <p className="auth-subtitle">
          Sign in with an account configured by your deployment administrator.
        </p>
      </div>
      <form className="auth-form" onSubmit={(event) => void submit(event)}>
        <label>
          Email
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="email"
            required
            placeholder="you@company.com"
          />
        </label>
        <label>
          Password
          <span className="password-field">
            <input
              type={showPassword ? "text" : "password"}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              required
              placeholder="Your password"
            />
            <button
              type="button"
              className="password-toggle"
              aria-label={showPassword ? "Hide password" : "Show password"}
              onClick={() => setShowPassword((value) => !value)}
            >
              {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </span>
        </label>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button className="button button-primary auth-submit" disabled={busy}>
          {busy ? "Starting session…" : "Sign in"} <ArrowRight size={16} />
        </button>
      </form>
      {onOpenLogin && (
        <button className="auth-secondary-link" onClick={onOpenLogin}>
          Open standalone sign in
        </button>
      )}
    </div>
  );
}
