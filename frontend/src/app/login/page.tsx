"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";

import { AuthPanel } from "@/components/auth-panel";

function LoginContent() {
  const searchParams = useSearchParams();
  const initialMode =
    searchParams.get("mode") === "signup" ? "signup" : "signin";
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
            Find the cause.
            <br />
            <em>See the proof.</em>
          </h1>
          <p className="lead-copy">
            Create an explorer account, sign in to your team workspace, or use
            the judge entry to try guided practice incidents.
          </p>
          <div className="login-proof-points">
            <span>Evidence-bound claims</span>
            <span>Independent verification</span>
            <span>Secure workspace</span>
          </div>
        </div>
        <AuthPanel nextPath={nextPath} initialMode={initialMode} />
      </section>
      <footer className="login-footer">
        Explorer accounts can view their own practice runs. Operational data
        remains available only to authorized team accounts.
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
