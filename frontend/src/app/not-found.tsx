import Link from "next/link";
import { ArrowLeft, SearchX } from "lucide-react";

export default function NotFound() {
  return (
    <main className="route-state">
      <div className="route-state-card">
        <span className="route-state-icon">
          <SearchX size={20} />
        </span>
        <p className="eyebrow">
          <span className="eyebrow-index">404</span> / NO MATCHING SIGNAL
        </p>
        <h1 className="page-title">This page isn’t in the evidence.</h1>
        <p className="page-subtitle">
          The route may have moved, or the investigation ID may be incorrect.
        </p>
        <div className="route-state-actions">
          <Link className="button button-primary" href="/dashboard">
            <ArrowLeft size={15} /> Control room
          </Link>
          <Link className="button button-quiet" href="/">
            Replay the story
          </Link>
        </div>
      </div>
    </main>
  );
}
