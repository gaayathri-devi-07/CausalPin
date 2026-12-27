import { Suspense } from "react";

import { requireSession } from "@/lib/require-session";
import { WorkspaceShell } from "@/components/workspace-shell";

export default function UsageLayout({ children }: LayoutProps<"/usage">) {
  return (
    <Suspense
      fallback={<div className="loading-state">Opening usage report…</div>}
    >
      <AuthenticatedUsage>{children}</AuthenticatedUsage>
    </Suspense>
  );
}

async function AuthenticatedUsage({ children }: { children: React.ReactNode }) {
  const user = await requireSession("/usage");
  return <WorkspaceShell user={user}>{children}</WorkspaceShell>;
}
