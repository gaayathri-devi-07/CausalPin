"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  Archive,
  CircleHelp,
  Database,
  FileClock,
  FlaskConical,
  Gauge,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Shield,
  Sun,
  X,
} from "lucide-react";

import { useTheme } from "@/components/theme-provider";
import type { SessionUser } from "@/lib/auth";

const issueLinks = [
  ["Frontend & Client", "/scenarios?group=frontend"],
  ["Backend & Infra", "/scenarios?group=backend"],
  ["Data & SQL Pipeline", "/scenarios?group=data"],
  ["Compliance & Cold Chain", "/scenarios?group=compliance"],
  ["Triage & Gaps", "/scenarios?group=triage"],
  ["Security & TrustGuard", "/scenarios?group=security"],
] as const;

export function WorkspaceShell({ user, children }: { user: SessionUser; children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [apiOnline, setApiOnline] = useState(false);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      setSidebarOpen(localStorage.getItem("causalpin-sidebar") !== "collapsed");
    });
    fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ?? "http://127.0.0.1:8000"}/health`)
      .then((response) => setApiOnline(response.ok))
      .catch(() => setApiOnline(false));
    return () => window.cancelAnimationFrame(frame);
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setMobileOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  function toggleSidebar() {
    setSidebarOpen((current) => {
      localStorage.setItem("causalpin-sidebar", current ? "collapsed" : "expanded");
      return !current;
    });
  }

  async function signOut() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
    router.refresh();
  }

  const breadcrumb = pathname.startsWith("/investigations/")
    ? "Investigation detail"
    : pathname === "/scenarios" ? "Scenario library"
      : pathname === "/usage" ? "Usage & estimates" : "Control room";
  const roleNames = { commander: "Incident Commander", qa_reviewer: "QA Reviewer", auditor: "Read-Only Auditor" };
  const canLaunch = user.role !== "auditor";

  return (
    <div className={`workspace ${sidebarOpen ? "" : "sidebar-collapsed"}`}>
      {mobileOpen && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
      <aside className={`workspace-sidebar ${mobileOpen ? "mobile-open" : ""}`}>
        <div className="sidebar-brand">
          <Link href="/dashboard" className="wordmark"><span className="wordmark-mark">C</span>{sidebarOpen && "CausalPin"}</Link>
          <button className="icon-button mobile-close" onClick={() => setMobileOpen(false)} aria-label="Close navigation"><X size={17} /></button>
        </div>
        <nav className="sidebar-nav">
          <p className="sidebar-label">Overview</p>
          <Link className={`sidebar-link ${pathname === "/dashboard" ? "active" : ""}`} href="/dashboard"><LayoutDashboard size={17} />{sidebarOpen && "Control Room"}</Link>
          <p className="sidebar-label">Issue groups</p>
          {issueLinks.map(([label, href], index) => {
            const icons = [CircleHelp, Activity, Database, Shield, AlertCircle, FlaskConical];
            const Icon = icons[index];
            return <Link key={href} className="sidebar-link" href={href} onClick={() => setMobileOpen(false)}><Icon size={17} />{sidebarOpen && label}</Link>;
          })}
          <p className="sidebar-label">Operations</p>
          <Link className="sidebar-link" href="/dashboard#history"><Archive size={17} />{sidebarOpen && "Investigation history"}</Link>
          <Link className="sidebar-link" href="/scenarios"><FlaskConical size={17} />{sidebarOpen && "Scenario library"}</Link>
          <Link className={`sidebar-link ${pathname === "/usage" ? "active" : ""}`} href="/usage"><Gauge size={17} />{sidebarOpen && "Usage & estimates"}</Link>
          {canLaunch ? <Link className="sidebar-link" href="/dashboard?launch=custom"><Activity size={17} />{sidebarOpen && "Launch custom alert"}</Link> : <span className="sidebar-link disabled" title="Read-only role"><Activity size={17} />{sidebarOpen && "Custom alert · read-only"}</span>}
        </nav>
        <div className="sidebar-session">
          {sidebarOpen && <><span className="user-avatar">{user.name.slice(0, 1)}</span><span className="session-person"><strong>{user.name}</strong><small>{roleNames[user.role]}</small></span></>}
          <button className="icon-button" onClick={() => router.push("/")} title="Replay four-page story" aria-label="Replay story"><FileClock size={17} /></button>
          <button className="icon-button" onClick={() => void signOut()} title="Sign out" aria-label="Sign out"><LogOut size={17} /></button>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="workspace-header">
          <div className="header-leading">
            <button className="icon-button" onClick={() => { if (window.innerWidth < 800) setMobileOpen(true); else toggleSidebar(); }} aria-label="Toggle navigation">
              <Menu size={18} />
            </button>
            <span className="breadcrumb">{breadcrumb}</span>
          </div>
          <div className="header-trailing">
            <span className={`api-presence ${apiOnline ? "is-online" : ""}`}><i />{apiOnline ? "API Connected" : "API Offline"}</span>
            <button className="icon-button" onClick={toggleTheme} aria-label={`Switch theme`}>{theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}</button>
            <span className="role-pill">{roleNames[user.role]}</span>
            {canLaunch && <Link className="button button-primary header-custom" href="/dashboard?launch=custom">Custom alert</Link>}
          </div>
        </header>
        {!apiOnline && <div className="offline-banner"><AlertCircle size={16} /> The local API is offline. Start FastAPI at 127.0.0.1:8000 to load live investigation data.</div>}
        <div className="workspace-content">{children}</div>
      </div>
    </div>
  );
}
