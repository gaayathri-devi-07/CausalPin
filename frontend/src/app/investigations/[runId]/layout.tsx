import { Suspense } from "react";

import { requireSession } from "@/lib/require-session";
import { WorkspaceShell } from "@/components/workspace-shell";

export default function InvestigationLayout({
  children,
  params,
}: LayoutProps<"/investigations/[runId]">) {
  return (
    <Suspense
      fallback={<div className="loading-state">Opening investigation…</div>}
    >
      <AuthenticatedInvestigation params={params}>
        {children}
      </AuthenticatedInvestigation>
    </Suspense>
  );
}

async function AuthenticatedInvestigation({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ runId: string }>;
}) {
  const { runId } = await params;
  const user = await requireSession(`/investigations/${runId}`);
  return <WorkspaceShell user={user}>{children}</WorkspaceShell>;
}
