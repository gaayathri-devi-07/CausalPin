"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Eye,
  EyeOff,
  KeyRound,
  Sparkles,
  UserRound,
} from "lucide-react";

function displayRole(role: string) {
  if (role === "commander") return "Incident Commander";
  if (role === "qa_reviewer") return "QA Reviewer";
  if (role === "explorer") return "Explorer";
  return "Read-Only Auditor";
}

export function AuthPanel({
  compact = false,
  initialMode = "signin",
  nextPath = "/dashboard",
  onAuthenticated,
  onOpenLogin,
}: {
  compact?: boolean;
  initialMode?: "signin" | "signup";
  nextPath?: string;
  onAuthenticated?: () => void;
  onOpenLogin?: () => void;
}) {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [mode, setMode] = useState<"signin" | "signup">(initialMode);
  const [signupReady, setSignupReady] = useState(false);
  const [judgeReady, setJudgeReady] = useState(false);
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
    fetch("/api/auth/signup")
      .then((response) => response.json())
      .then((result) => {
        if (active) {
          setSignupReady(Boolean(result.available));
          if (!result.available) setMode("signin");
        }
      })
      .catch(() => undefined);
    fetch("/api/auth/judge")
      .then((response) => response.json())
      .then((result) => {
        if (active) setJudgeReady(Boolean(result.available));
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
      const response = await fetch(
        mode === "signup" ? "/api/auth/signup" : "/api/auth/login",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, email, password }),
        },
      );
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

  async function enterJudge() {
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/auth/judge", { method: "POST" });
      const result = await response.json();
      if (!response.ok || !result.user)
        throw new Error(result.error ?? "Judge entry is unavailable.");
      setUser(result.user);
      if (onAuthenticated) onAuthenticated();
      else router.push(nextPath);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Judge entry is unavailable.",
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
        <h3 className="auth-heading">
          {mode === "signup"
            ? "Create your workspace."
            : "Welcome to CausalPin."}
        </h3>
        <p className="auth-subtitle">
          {mode === "signup"
            ? "Explore real investigations and practice replays. Approval stays with your team."
            : "Follow the evidence from the first alert to a clear next step."}
        </p>
      </div>
      {signupReady && (
        <div className="auth-tabs" role="tablist" aria-label="Account access">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "signin"}
            className={mode === "signin" ? "active" : ""}
            onClick={() => {
              setMode("signin");
              setError("");
            }}
          >
            Sign in
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "signup"}
            className={mode === "signup" ? "active" : ""}
            onClick={() => {
              setMode("signup");
              setError("");
            }}
          >
            Create account
          </button>
        </div>
      )}
      <form className="auth-form" onSubmit={(event) => void submit(event)}>
        {mode === "signup" && (
          <label>
            Your name
            <input
              type="text"
              value={name}
              onChange={(event) => setName(event.target.value)}
              autoComplete="name"
              minLength={2}
              maxLength={80}
              required
              placeholder="Your name"
            />
          </label>
        )}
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
              autoComplete={
                mode === "signup" ? "new-password" : "current-password"
              }
              minLength={mode === "signup" ? 12 : undefined}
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
          {busy
            ? "Please wait…"
            : mode === "signup"
              ? "Create account"
              : "Sign in"}{" "}
          <ArrowRight size={16} />
        </button>
      </form>
      {judgeReady && (
        <div className="judge-entry">
          <span>Or step inside instantly</span>
          <button
            type="button"
            className="button judge-button"
            disabled={busy}
            onClick={() => void enterJudge()}
          >
            <Sparkles size={16} /> Explore as a judge <ArrowRight size={16} />
          </button>
          <small>Practice data · evidence view · no approval access</small>
        </div>
      )}
      {onOpenLogin && (
        <button className="auth-secondary-link" onClick={onOpenLogin}>
          Open standalone sign in
        </button>
      )}
    </div>
  );
}
