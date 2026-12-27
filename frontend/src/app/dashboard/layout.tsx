import { Suspense } from "react";

import { requireSession } from "@/lib/require-session";
import { WorkspaceShell } from "@/components/workspace-shell";

export default function DashboardLayout({
  children,
}: LayoutProps<"/dashboard">) {
  return (
    <Suspense
      fallback={<div className="loading-state">Opening control room…</div>}
    >
      <AuthenticatedDashboard>{children}</AuthenticatedDashboard>
    </Suspense>
  );
}

async function AuthenticatedDashboard({
  children,
}: {
  children: React.ReactNode;
}) {
  const user = await requireSession("/dashboard");
  return <WorkspaceShell user={user}>{children}</WorkspaceShell>;
}
