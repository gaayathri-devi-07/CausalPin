"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import { AuthPanel } from "@/components/auth-panel";

function LoginContent() {
  const searchParams = useSearchParams();
  const requestedNext = searchParams.get("next") ?? "/dashboard";
  const nextPath =
    requestedNext.startsWith("/") && !requestedNext.startsWith("//")
      ? requestedNext
      : "/dashboard";
  return (
    <main className="login-page">
      <header className="login-header">
        <Link href="/" className="wordmark">
          <span className="wordmark-mark">C</span>CausalPin
        </Link>
        <Link href="/" className="topbar-link">
          <ArrowLeft size={15} /> Return to story
        </Link>
      </header>
      <section className="login-layout">
        <div className="login-intro">
          <p className="eyebrow">
            <span className="eyebrow-index">CONTROL ROOM</span>
          </p>
          <h1 className="display-title">
            The signal is yours.
            <br />
            <em>Follow the proof.</em>
          </h1>
          <p className="lead-copy">
            Sign in to inspect evidence-backed investigations, test report
            seals, and replay incident scenarios.
          </p>
          <div className="login-proof-points">
            <span>Evidence-bound claims</span>
            <span>Independent verification</span>
            <span>Secure workspace</span>
          </div>
        </div>
        <AuthPanel nextPath={nextPath} />
      </section>
      <footer className="login-footer">
        Authorized team access only. API requests are checked before they reach
        the backend.
      </footer>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<main className="login-page" />}>
      <LoginContent />
    </Suspense>
  );
}
