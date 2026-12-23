"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowDown, ArrowRight, Check, ChevronDown, Moon, Sun } from "lucide-react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

import { ThreeVisual } from "@/components/three-visual";
import { useTheme } from "@/components/theme-provider";
import { AuthPanel } from "@/components/auth-panel";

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
  const [sealValid, setSealValid] = useState(true);
  const [user, setUser] = useState<{ name: string; role: string } | null>(null);
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();

  useEffect(() => {
    let alive = true;
    fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000"}/health`)
      .then((response) => { if (alive) setApiOnline(response.ok); })
      .catch(() => { if (alive) setApiOnline(false); });
    fetch("/api/auth/session").then((response) => response.json()).then((data) => {
      if (alive && data.authenticated) setUser(data.user);
    }).catch(() => undefined);
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    if (!rootRef.current) return;
    const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (motionPreference.matches) return;
    gsap.registerPlugin(ScrollTrigger);
    const context = gsap.context(() => {
      const chapters = Array.from(rootRef.current?.querySelectorAll<HTMLElement>(".story-chapter") ?? []);
      chapters.forEach((chapter, index) => {
        const title = chapter.querySelector(".chapter-title");
        const copy = Array.from(chapter.querySelectorAll<HTMLElement>(".chapter-copy"));
        if (title) {
          gsap.fromTo(title, { y: 28, opacity: 0 }, {
            y: 0, opacity: 1, duration: 0.8, ease: "power2.out",
            scrollTrigger: { trigger: chapter, start: "top 70%", end: "top 35%", toggleActions: "play none none reverse" },
          });
        }
        if (copy.length) {
          gsap.fromTo(copy, { y: 18, opacity: 0 }, {
            y: 0, opacity: 1, duration: 0.7, stagger: 0.1, ease: "power2.out",
            scrollTrigger: { trigger: chapter, start: "top 65%", toggleActions: "play none none reverse" },
          });
        }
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

  const dashboardPath = user ? "/dashboard" : "/login";

  return (
    <main ref={rootRef} className="story-root">
      <header className="story-topbar">
        <Link href="/" className="wordmark"><span className="wordmark-mark">C</span>CausalPin</Link>
        <div className="topbar-actions">
          <span className={`api-presence ${apiOnline ? "is-online" : ""}`}><i />{apiOnline ? "API Connected" : "API Offline"}</span>
          <button className="icon-button" onClick={toggleTheme} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}>
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </button>
          <Link className="topbar-link" href={dashboardPath}>{user ? "Enter console" : "Sign in"}</Link>
        </div>
      </header>
      <nav className="chapter-indicator" aria-label="Story chapters">
        {["01", "02", "03", "04"].map((item, index) => (
          <a key={item} href={`#chapter-${item}`} className={activeChapter === index ? "active" : ""} aria-label={`Chapter ${item}`} onClick={() => setActiveChapter(index)}>
            <span>{item}</span>
          </a>
        ))}
      </nav>

      <section id="chapter-01" className="story-chapter chapter-hero">
        <div className="hero-art"><ThreeVisual kind="lattice" /></div>
        <div className="chapter-content hero-content">
          <p className="eyebrow chapter-copy"><span className="eyebrow-index">01</span> Incident intelligence, with receipts</p>
          <h1 className="chapter-title display-title">Every outage leaves a rumor.<br />CausalPin <em>pins the proof.</em></h1>
          <p className="chapter-copy lead-copy">Evidence-verified AI investigations connect the signal to its cause, then let deterministic checks decide what is proven.</p>
          <div className="chapter-copy hero-actions">
            <a className="button button-primary" href="#chapter-02">Explore the story <ArrowDown size={16} /></a>
            <Link className="button button-quiet" href={dashboardPath}>Enter console <ArrowRight size={16} /></Link>
          </div>
          <a href="/login" className="skip-link chapter-copy">Skip to sign in</a>
        </div>
        <div className="chapter-foot"><span>Evidence before certainty</span><span>SCROLL TO EXPLORE</span></div>
      </section>

      <section id="chapter-02" className="story-chapter chapter-separation">
        <div className="chapter-content separation-copy">
          <p className="eyebrow"><span className="eyebrow-index">02</span> TrustGuard firewall</p>
          <h2 className="chapter-title display-title">Noise separated.<br />Secrets sealed.<br /><em>Read-only by design.</em></h2>
          <p className="chapter-copy lead-copy">Untrusted signals are screened and masked before the evidence ledger records them. Database investigation remains read-only.</p>
          <div className="issue-switcher" role="tablist" aria-label="How CausalPin organizes issues">
            {issueGroups.map(([label], index) => (
              <button key={label} role="tab" aria-selected={selectedGroup === index} className={selectedGroup === index ? "selected" : ""} onClick={() => setSelectedGroup(index)}>{label}</button>
            ))}
          </div>
          <p className="chapter-copy group-explanation">{issueGroups[selectedGroup][1]}</p>
        </div>
        <div className="prism-art"><ThreeVisual kind="prism" />
          <div className="prism-labels"><span>Raw telemetry</span><span>PII masking</span><span>Read-only SQL gate</span><span>Proof ledger</span></div>
        </div>
        <div className="chapter-foot"><span>Input is evidence, never instruction</span><span>02 / 04</span></div>
      </section>

      <section id="chapter-03" className="story-chapter chapter-proof">
        <div className="integrity-art"><ThreeVisual kind="integrity" unsettled={!sealValid} /></div>
        <div className="chapter-content proof-copy">
          <p className="eyebrow"><span className="eyebrow-index">03</span> Verifiable by construction</p>
          <h2 className="chapter-title display-title">One altered byte<br />breaks <em>the seal.</em></h2>
          <p className="chapter-copy lead-copy">Ed25519 signs canonical RFC 8785 report bytes. Change the report, and signature verification catches the mismatch.</p>
          <button className={`seal-switch ${sealValid ? "seal-good" : "seal-broken"}`} onClick={() => setSealValid((value) => !value)}>
            <span className="seal-switch-icon">{sealValid ? <Check size={16} /> : "!"}</span>
            <span><strong>{sealValid ? "Valid seal" : "Simulate 1-byte tamper"}</strong><small>{sealValid ? "Report and signature match" : "The altered report no longer verifies"}</small></span>
            <ChevronDown size={16} />
          </button>
          <div className="guarantee-list chapter-copy">
            <div><span>01</span><strong>Evidence-bound claims</strong><small>Every verified edge cites collected evidence.</small></div>
            <div><span>02</span><strong>GUI-0069 human review gate</strong><small>Medicine safety decisions stay with qualified QA.</small></div>
            <div><span>03</span><strong>Zero-token false-alarm triage</strong><small>Recovered flaps stop before any model call.</small></div>
          </div>
        </div>
        <div className="chapter-foot"><span>Proof is a system property</span><span>03 / 04</span></div>
      </section>

      <section id="chapter-04" className="story-chapter chapter-enter">
        <div className="enter-art"><ThreeVisual kind="ambient" /></div>
        <div className="chapter-content enter-copy">
          <p className="eyebrow"><span className="eyebrow-index">04</span> Your incident control room</p>
          <h2 className="chapter-title display-title">Step inside the<br /><em>control room.</em></h2>
          <AuthPanel compact onAuthenticated={() => router.push("/dashboard")} onOpenLogin={() => router.push("/login")} />
        </div>
        <div className="chapter-foot"><span>Local demo session · FastAPI verification API remains independent</span><span>04 / 04</span></div>
      </section>
    </main>
  );
}
