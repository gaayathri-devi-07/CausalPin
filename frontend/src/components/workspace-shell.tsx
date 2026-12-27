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
  FlaskConical,
  Gauge,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PanelLeft,
  PanelLeftClose,
  Shield,
  Sun,
  X,
} from "lucide-react";

import { APIStatusProvider, useAPIStatus } from "@/components/api-status";
import { useTheme } from "@/components/theme-provider";
import type { SessionUser } from "@/lib/auth";

const issueLinks = [
  ["Frontend & Client", "/scenarios?group=frontend", CircleHelp],
  ["Backend & Infra", "/scenarios?group=backend", Activity],
  ["Data & SQL", "/scenarios?group=data", Database],
  ["Compliance", "/scenarios?group=compliance", Shield],
  ["Triage & Gaps", "/scenarios?group=triage", AlertCircle],
  ["Security", "/scenarios?group=security", FlaskConical],
] as const;

const roleNames = {
  commander: "Incident Commander",
  qa_reviewer: "QA Reviewer",
  auditor: "Read-Only Auditor",
  explorer: "Explorer",
};

export function WorkspaceShell({
  user,
  children,
}: {
  user: SessionUser;
  children: React.ReactNode;
}) {
  return (
    <APIStatusProvider>
      <WorkspaceFrame user={user}>{children}</WorkspaceFrame>
    </APIStatusProvider>
  );
}

function WorkspaceFrame({
  user,
  children,
}: {
  user: SessionUser;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();
  const { connected, checking, retry } = useAPIStatus();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      setSidebarOpen(localStorage.getItem("causalpin-sidebar") !== "collapsed");
    });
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
      localStorage.setItem(
        "causalpin-sidebar",
        current ? "collapsed" : "expanded",
      );
      return !current;
    });
  }

  async function signOut() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
    router.refresh();
  }

  const isScenario = pathname === "/scenarios";
  const isHistory = pathname === "/history";
  const isUsage = pathname === "/usage";
  const breadcrumb = pathname.startsWith("/investigations/")
    ? "Investigation Detail"
    : isScenario
      ? "Scenario Library"
      : isHistory
        ? "Investigation History"
        : isUsage
          ? "Usage & Estimates"
          : "Control Room";
  const canLaunch = user.role !== "auditor" && user.role !== "explorer";

  return (
    <div
      className={`workspace ${sidebarOpen ? "" : "sidebar-collapsed"} ${mobileOpen ? "mobile-sidebar-open" : ""}`}
    >
      {mobileOpen && (
        <button
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}
      <aside className={`workspace-sidebar ${mobileOpen ? "mobile-open" : ""}`}>
        <div className="sidebar-brand">
          <Link href="/dashboard" className="wordmark">
            <span className="wordmark-mark">C</span>
            {sidebarOpen && "CausalPin"}
          </Link>
          <button
            className="icon-button sidebar-collapse-toggle"
            onClick={toggleSidebar}
            aria-label={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
            title={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}
          >
            {sidebarOpen ? (
              <PanelLeftClose size={17} />
            ) : (
              <PanelLeft size={17} />
            )}
          </button>
          <button
            className="icon-button mobile-close"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X size={17} />
          </button>
        </div>
        <nav className="sidebar-nav">
          <p className="sidebar-label">Overview</p>
          <Link
            className={`sidebar-link ${pathname === "/dashboard" ? "active" : ""}`}
            href="/dashboard"
            onClick={() => setMobileOpen(false)}
          >
            <LayoutDashboard size={16} />
            {sidebarOpen && "Control Room"}
          </Link>

          <p className="sidebar-label">Workspace</p>
          <Link
            className={`sidebar-link ${isScenario ? "active" : ""}`}
            href="/scenarios"
            onClick={() => setMobileOpen(false)}
          >
            <FlaskConical size={16} />
            {sidebarOpen && "Scenario Library"}
          </Link>
          <Link
            className={`sidebar-link ${isHistory ? "active" : ""}`}
            href="/history"
            onClick={() => setMobileOpen(false)}
          >
            <Archive size={16} />
            {sidebarOpen && "Investigation History"}
          </Link>
          {user.role !== "explorer" && (
            <Link
              className={`sidebar-link ${isUsage ? "active" : ""}`}
              href="/usage"
              onClick={() => setMobileOpen(false)}
            >
              <Gauge size={16} />
              {sidebarOpen && "Usage & Estimates"}
            </Link>
          )}

          <p className="sidebar-label">Issue groups</p>
          {issueLinks.map(([label, href, Icon]) => (
            <Link
              key={href}
              className="sidebar-link"
              href={href}
              onClick={() => setMobileOpen(false)}
            >
              <Icon size={16} />
              {sidebarOpen && label}
            </Link>
          ))}
        </nav>
        <div className="sidebar-session">
          <span className="user-avatar" aria-hidden="true">
            {user.name.trim().slice(0, 1).toUpperCase()}
          </span>
          {sidebarOpen && (
            <span className="session-person">
              <strong>{user.name}</strong>
              <small>{roleNames[user.role]}</small>
            </span>
          )}
          <button
            className="icon-button"
            onClick={() => void signOut()}
            title="Sign out"
            aria-label="Sign out"
          >
            <LogOut size={16} />
          </button>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="workspace-header">
          <div className="header-leading">
            <button
              className="icon-button mobile-menu-toggle"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={18} />
            </button>
            <span className="breadcrumb">
              <span>Workspace</span>
              <i>/</i>
              {breadcrumb}
            </span>
          </div>
          <div className="header-trailing">
            <button
              className="icon-button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>
            {canLaunch && (
              <Link
                className="button button-primary header-custom"
                href="/dashboard?launch=custom"
              >
                <span className="custom-trigger-desktop">Custom alert</span>
                <span className="custom-trigger-mobile">+ Alert</span>
              </Link>
            )}
          </div>
        </header>
        {!connected && !checking && (
          <div className="offline-banner" role="status">
            <AlertCircle size={16} />
            <span>The investigation service is temporarily unavailable.</span>
            <button className="offline-retry" onClick={() => void retry()}>
              <span className="retry-desktop">Retry</span>
              <span className="retry-mobile">{checking ? "…" : "Retry"}</span>
            </button>
          </div>
        )}
        <div className="workspace-content">{children}</div>
      </div>
    </div>
  );
}
