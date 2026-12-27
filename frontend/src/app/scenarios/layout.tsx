import { Suspense } from "react";

import { requireSession } from "@/lib/require-session";
import { WorkspaceShell } from "@/components/workspace-shell";

export default function ScenariosLayout({
  children,
}: LayoutProps<"/scenarios">) {
  return (
    <Suspense
      fallback={<div className="loading-state">Opening scenario library…</div>}
    >
      <AuthenticatedScenarios>{children}</AuthenticatedScenarios>
    </Suspense>
  );
}

async function AuthenticatedScenarios({
  children,
}: {
  children: React.ReactNode;
}) {
  const user = await requireSession("/scenarios");
  return <WorkspaceShell user={user}>{children}</WorkspaceShell>;
}
