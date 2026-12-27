"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowDown,
  ArrowRight,
  Check,
  Fingerprint,
  Play,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ThreeVisual } from "@/components/three-visual";

const steps = [
  { id: "signal", label: "The signal" },
  { id: "chain", label: "The chain" },
  { id: "proof", label: "The proof" },
  { id: "plan", label: "The plan" },
  { id: "decision", label: "Your call" },
];

export function StoryLanding() {
  const rootRef = useRef<HTMLElement>(null);
  const [active, setActive] = useState(0);
  const [user, setUser] = useState(false);
  const [judgeReady, setJudgeReady] = useState(false);

  useEffect(() => {
    let alive = true;
    fetch("/api/auth/session")
      .then((response) => response.json())
      .then((data) => {
        if (alive) setUser(Boolean(data.authenticated));
      })
      .catch(() => undefined);
    fetch("/api/auth/judge")
      .then((response) => response.json())
      .then((data) => {
        if (alive) setJudgeReady(Boolean(data.available));
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (!rootRef.current) return;
    gsap.registerPlugin(ScrollTrigger);
    const reduceMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    const context = gsap.context(() => {
      const sections = gsap.utils.toArray<HTMLElement>(".narrative-step");
      sections.forEach((section, index) => {
        ScrollTrigger.create({
          trigger: section,
          start: "top center",
          end: "bottom center",
          onEnter: () => setActive(index),
          onEnterBack: () => setActive(index),
        });
        if (reduceMotion || index === 0) return;
        gsap.fromTo(
          section.querySelectorAll(".reveal"),
          { y: 44 },
          {
            y: 0,
            duration: 1,
            stagger: 0.14,
            ease: "power3.out",
            scrollTrigger: { trigger: section, start: "top 82%", once: true },
          },
        );
      });
      if (reduceMotion) return;
      gsap.to(".story-portal", {
        scale: 2.7,
        xPercent: -16,
        rotateY: -18,
        opacity: 0,
        ease: "none",
        scrollTrigger: {
          trigger: "#story-signal",
          start: "top top",
          end: "bottom top",
          scrub: 1,
        },
      });
      gsap.fromTo(
        ".cause-map",
        { scale: 0.55, rotateY: 25, opacity: 0 },
        {
          scale: 1,
          rotateY: 0,
          opacity: 1,
          ease: "none",
          scrollTrigger: {
            trigger: "#story-chain",
            start: "top bottom",
            end: "top 20%",
            scrub: 1,
          },
        },
      );
      gsap.fromTo(
        ".evidence-stack",
        { y: 100, rotateX: 22 },
        {
          y: 0,
          rotateX: 0,
          ease: "none",
          scrollTrigger: {
            trigger: "#story-proof",
            start: "top bottom",
            end: "top 20%",
            scrub: 1,
          },
        },
      );
    }, rootRef);
    return () => context.revert();
  }, []);

  async function enterJudge() {
    const response = await fetch("/api/auth/judge", { method: "POST" });
    window.location.href = response.ok ? "/dashboard" : "/login";
  }

  return (
    <main ref={rootRef} className="narrative-root">
      <a className="narrative-skip" href="#story-plan">
        Skip the story
      </a>
      <header className="narrative-header">
        <Link href="/" className="wordmark">
          <span className="wordmark-mark">C</span>CausalPin
        </Link>
        <span className="narrative-header-note">
          <span className="live-dot" /> Evidence-led incident intelligence
        </span>
        <div className="narrative-header-actions">
          <Link href={user ? "/dashboard" : "/login"}>
            {user ? "Open workspace" : "Sign in"}
          </Link>
          <Link
            className="narrative-header-cta"
            href={user ? "/dashboard" : "/login?mode=signup"}
          >
            {user ? "Explore" : "Get started"} <ArrowRight size={15} />
          </Link>
        </div>
      </header>
      <nav className="narrative-nav" aria-label="Story chapters">
        {steps.map((step, index) => (
          <a
            href={`#story-${step.id}`}
            key={step.id}
            className={active === index ? "active" : ""}
            aria-label={`Step ${index + 1}: ${step.label}`}
          >
            <i /> <span>{String(index + 1).padStart(2, "0")}</span>
          </a>
        ))}
      </nav>

      <section id="story-signal" className="narrative-step narrative-hero">
        <div className="narrative-grid" aria-hidden="true" />
        <div className="narrative-copy">
          <p className="narrative-eyebrow reveal">01 / When something breaks</p>
          <h1 className="reveal">
            An alert tells you <em>what happened.</em>
            <br />
            We help you find <em>why.</em>
          </h1>
          <p className="narrative-lead reveal">
            When a service slows down or data goes stale, the first warning is
            rarely the whole story. CausalPin follows the trail and shows the
            evidence behind the answer.
          </p>
          <div className="narrative-actions reveal">
            <Link
              className="narrative-primary"
              href={user ? "/dashboard" : "/login?mode=signup"}
            >
              Explore CausalPin <ArrowRight size={17} />
            </Link>
            <a href="#story-chain" className="narrative-text-link">
              See how it works <ArrowDown size={15} />
            </a>
          </div>
        </div>
        <div
          className="story-portal"
          aria-label="Illustration of an alert becoming an investigation"
        >
          <div className="portal-halo" />
          <div className="portal-shell">
            <div className="portal-top">
              <span>
                <i /> LIVE SIGNAL
              </span>
              <span>09:42:17</span>
            </div>
            <div className="portal-alert">
              <span className="portal-icon">!</span>
              <div>
                <small>ORDERS PLATFORM</small>
                <strong>Order data is 27 minutes behind</strong>
                <span>Customers may see outdated availability.</span>
              </div>
            </div>
            <div className="portal-thread">
              <span />
              <span />
              <span />
            </div>
            <div className="portal-bottom">
              One symptom. Several possible causes. <ArrowRight size={14} />
            </div>
          </div>
        </div>
        <div className="narrative-scroll-note">
          SCROLL TO FOLLOW THE SIGNAL <ArrowDown size={15} />
        </div>
      </section>

      <section id="story-chain" className="narrative-step narrative-chain">
        <div className="narrative-grid" aria-hidden="true" />
        <div className="narrative-copy">
          <p className="narrative-eyebrow reveal">02 / Connect the dots</p>
          <h2 className="reveal">
            See the chain <em>behind the symptom.</em>
          </h2>
          <p className="narrative-lead reveal">
            A slow page may begin with a database change, a queue backlog, or a
            failing service. CausalPin connects the events in order, so your
            team can work on the cause instead of chasing the noise.
          </p>
          <div className="narrative-step-tag reveal">
            <span>01</span> Alert <ArrowRight size={14} /> <span>02</span>{" "}
            Evidence <ArrowRight size={14} /> <span>03</span> Root cause
          </div>
        </div>
        <div className="cause-map">
          <ThreeVisual kind="lattice" appearance="dark" />
          <div className="cause-map-caption">
            <span className="map-pulse" /> A failure chain, made visible
          </div>
        </div>
      </section>

      <section id="story-proof" className="narrative-step narrative-proof">
        <div className="narrative-copy">
          <p className="narrative-eyebrow reveal">03 / Check the facts</p>
          <h2 className="reveal">
            Every claim comes with <em>a receipt.</em>
          </h2>
          <p className="narrative-lead reveal">
            The investigation points to the logs, metrics, and records it used.
            An independent check tests whether those sources really support the
            conclusion. If the proof is missing, CausalPin says so.
          </p>
          <div className="proof-points reveal">
            <span>
              <Fingerprint size={17} /> Traceable sources
            </span>
            <span>
              <ShieldCheck size={17} /> Independent verification
            </span>
            <span>
              <Check size={17} /> Signed report
            </span>
          </div>
        </div>
        <div className="evidence-stack" aria-label="Example evidence cards">
          <div className="evidence-card evidence-back">
            <small>METRIC / 09:39</small>
            <strong>Queue delay rises</strong>
            <span>+24 min over normal</span>
          </div>
          <div className="evidence-card evidence-mid">
            <small>DATABASE / 09:41</small>
            <strong>Inventory sync falls behind</strong>
            <span>Read-only source record</span>
          </div>
          <div className="evidence-card evidence-front">
            <div className="evidence-verified">
              <ShieldCheck size={15} /> VERIFIED CONNECTION
            </div>
            <h3>The delay began upstream.</h3>
            <p>Three independent records support this finding.</p>
            <div className="evidence-signature">
              Proof sealed · report signed
            </div>
          </div>
        </div>
      </section>

      <section id="story-plan" className="narrative-step narrative-plan">
        <div className="narrative-copy">
          <p className="narrative-eyebrow reveal">
            04 / Make the next step safer
          </p>
          <h2 className="reveal">
            A plan you can <em>inspect before acting.</em>
          </h2>
          <p className="narrative-lead reveal">
            CausalPin proposes a specific fix, the risks to watch, how to
            confirm it worked, and how to roll back. It never changes your
            systems on its own.
          </p>
        </div>
        <div className="plan-card">
          <div className="plan-card-heading">
            <span>PROPOSED RESPONSE</span>
            <span>REVIEW REQUIRED</span>
          </div>
          <h3>Restore the delayed order pipeline</h3>
          <div className="plan-rows">
            <div>
              <b>01</b>
              <span>What to change</span>
              <strong>Review the upstream sync configuration</strong>
            </div>
            <div>
              <b>02</b>
              <span>How to verify</span>
              <strong>Watch freshness and queue delay recover</strong>
            </div>
            <div>
              <b>03</b>
              <span>If it fails</span>
              <strong>Revert to the last known good setting</strong>
            </div>
          </div>
          <div className="plan-card-foot">
            <ShieldCheck size={16} /> Human approval before any action
          </div>
        </div>
      </section>

      <section
        id="story-decision"
        className="narrative-step narrative-decision"
      >
        <div className="decision-glow" />
        <div className="decision-content">
          <p className="narrative-eyebrow reveal">
            05 / The decision stays with you
          </p>
          <h2 className="reveal">
            From confusion to <em>confidence.</em>
          </h2>
          <p className="narrative-lead reveal">
            See what happened, why it happened, and what to do next. Your team
            keeps the final say.
          </p>
          <div className="narrative-actions reveal">
            <Link
              className="narrative-primary"
              href={user ? "/dashboard" : "/login?mode=signup"}
            >
              {user ? "Open your workspace" : "Create your account"}{" "}
              <ArrowRight size={17} />
            </Link>
            {judgeReady && (
              <button
                type="button"
                className="narrative-judge"
                onClick={() => void enterJudge()}
              >
                <Play size={15} /> Enter judge demo
              </button>
            )}
          </div>
          <p className="decision-note reveal">
            <Sparkles size={14} /> Try eight guided practice incidents in the
            workspace.
          </p>
        </div>
      </section>
      <footer className="narrative-footer">
        <span>© CausalPin · Evidence before certainty</span>
        <Link href="/login">
          Workspace <ArrowRight size={14} />
        </Link>
      </footer>
    </main>
  );
}
