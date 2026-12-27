"use client";

import Link from "next/link";
import { AlertTriangle, RefreshCw } from "lucide-react";

export default function AppError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="route-state">
      <div className="route-state-card">
        <span className="route-state-icon error">
          <AlertTriangle size={20} />
        </span>
        <p className="eyebrow">
          <span className="eyebrow-index">CONTROL ROOM</span> / INTERRUPTION
        </p>
        <h1 className="page-title">The signal was interrupted.</h1>
        <p className="page-subtitle">
          This view could not finish loading. Your stored investigation data has
          not been changed.
        </p>
        <div className="route-state-actions">
          <button className="button button-primary" onClick={reset}>
            <RefreshCw size={15} /> Try again
          </button>
          <Link className="button button-quiet" href="/dashboard">
            Return to dashboard
          </Link>
        </div>
      </div>
    </main>
  );
}
