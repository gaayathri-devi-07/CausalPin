"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Moon, Sun } from "lucide-react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

import { ThreeVisual } from "@/components/three-visual";
import { useTheme } from "@/components/theme-provider";

const issueGroups = [
  ["Frontend & Client", "Browser, API contract, and client-side failures."],
  ["Backend & Infra", "Service failures, rate limits, and platform changes."],
  ["Data & SQL", "Schema, transformations, and semantic drift."],
  ["Compliance", "Cold-chain incidents require qualified human review."],
  ["Triage & Gaps", "Suppress recovered flaps and surface missing evidence."],
  ["Security", "Untrusted evidence is screened before proof verification."],
];

export function StoryLanding() {
  const rootRef = useRef<HTMLElement>(null);
  const [activeChapter, setActiveChapter] = useState(0);
  const [apiOnline, setApiOnline] = useState(false);
  const [selectedGroup, setSelectedGroup] = useState(0);
  const [user, setUser] = useState<{ name: string; role: string } | null>(null);
  const { theme, toggleTheme } = useTheme();

  useEffect(() => {
    let alive = true;
    fetch("/api/backend/health")
      .then((response) => {
        if (alive) setApiOnline(response.ok);
      })
      .catch(() => {
        if (alive) setApiOnline(false);
      });
    fetch("/api/auth/session")
      .then((response) => response.json())
      .then((data) => {
        if (alive && data.authenticated) setUser(data.user);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (!rootRef.current) return;
    const motionPreference = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    );
    if (motionPreference.matches) return;
    gsap.registerPlugin(ScrollTrigger);
    const context = gsap.context(() => {
      const chapters = Array.from(
        rootRef.current?.querySelectorAll<HTMLElement>(".story-chapter") ?? [],
      );
      chapters.forEach((chapter, index) => {
        ScrollTrigger.create({
          trigger: chapter,
          start: "top center",
          end: "bottom center",
          onEnter: () => setActiveChapter(index),
          onEnterBack: () => setActiveChapter(index),
        });
      });
    }, rootRef);
    return () => context.revert();
  }, []);

  return (
    <main ref={rootRef} className="story-root">
      <header className="story-topbar">
        <Link href="/" className="wordmark">
          <span className="wordmark-mark">C</span>CausalPin
        </Link>
        <div className="topbar-actions">
          <span className={`api-presence ${apiOnline ? "is-online" : ""}`}>
            <i />
            {apiOnline ? "API Connected" : "API Offline"}
          </span>
          <button
            className="icon-button"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          >
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </button>
          <Link className="topbar-link" href={user ? "/dashboard" : "/login"}>
            {user ? "Enter console" : "Sign in"}
          </Link>
        </div>
      </header>
      <nav className="chapter-indicator" aria-label="Story chapters">
        {["01", "02", "03"].map((item, index) => (
          <a
            key={item}
            href={`#chapter-${item}`}
            className={activeChapter === index ? "active" : ""}
            aria-label={`Chapter ${item}`}
            onClick={() => setActiveChapter(index)}
          >
            <span>{item}</span>
          </a>
        ))}
      </nav>

      <section id="chapter-01" className="story-chapter chapter-hero">
        <div className="chapter-content hero-content">
          <p className="eyebrow chapter-copy">
            <span className="eyebrow-index">01</span> Incident intelligence,
            with receipts
          </p>
          <h1 className="chapter-title display-title">
            Every outage leaves a rumor.
            <br />
            CausalPin <em>pins the proof.</em>
          </h1>
          <p className="chapter-copy lead-copy">
            Evidence-verified AI investigations connect the signal to its cause,
            then let deterministic checks decide what is proven.
          </p>
          <div className="chapter-copy hero-actions">
            <Link
              className="button button-quiet"
              href={user ? "/dashboard" : "/login"}
            >
              Enter console <ArrowRight size={16} />
            </Link>
          </div>
          <a href="/login" className="skip-link chapter-copy">
            Skip to sign in
          </a>
        </div>
        <div className="chapter-foot">
          <span>Evidence before certainty</span>
          <span>SCROLL TO EXPLORE</span>
        </div>
      </section>

      <section id="chapter-02" className="story-chapter chapter-separation">
        <div className="chapter-content separation-copy">
          <p className="eyebrow">
            <span className="eyebrow-index">02</span> TrustGuard firewall
          </p>
          <h2 className="chapter-title display-title">
            Noise separated.
            <br />
            Secrets sealed.
            <br />
            <em>Read-only by design.</em>
          </h2>
          <p className="chapter-copy lead-copy">
            Untrusted signals are screened and masked before the evidence ledger
            records them. Database investigation remains read-only.
          </p>
          <div
            className="issue-switcher"
            role="tablist"
            aria-label="How CausalPin organizes issues"
          >
            {issueGroups.map(([label], index) => (
              <button
                key={label}
                role="tab"
                aria-selected={selectedGroup === index}
                className={selectedGroup === index ? "selected" : ""}
                onClick={() => setSelectedGroup(index)}
              >
                {label}
              </button>
            ))}
          </div>
          <p className="chapter-copy group-explanation">
            {issueGroups[selectedGroup][1]}
          </p>
        </div>
        <div className="prism-art">
          <ThreeVisual kind="lattice" />
          <div className="prism-labels">
            <span>Raw telemetry</span>
            <span>PII masking</span>
            <span>Read-only SQL gate</span>
            <span>Proof ledger</span>
          </div>
        </div>
        <div className="chapter-foot">
          <span>Input is evidence, never instruction</span>
          <span>02 / 03</span>
        </div>
      </section>

      <section id="chapter-03" className="story-chapter chapter-enter">
        <div className="chapter-content enter-copy">
          <p className="eyebrow">
            <span className="eyebrow-index">03</span> CausalPin control room
          </p>
          <h2 className="chapter-title display-title">
            Ready to follow
            <br />
            <em>the proof?</em>
          </h2>
          <Link className="button button-primary login-cta" href="/login">
            Login <ArrowRight size={16} />
          </Link>
        </div>
      </section>
    </main>
  );
}
