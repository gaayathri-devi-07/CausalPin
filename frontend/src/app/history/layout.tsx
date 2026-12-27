import { Suspense } from "react";

import { WorkspaceShell } from "@/components/workspace-shell";
import { requireSession } from "@/lib/require-session";

export default function HistoryLayout({ children }: LayoutProps<"/history">) {
  return (
    <Suspense
      fallback={
        <div className="loading-state">Opening investigation history…</div>
      }
    >
      <AuthenticatedHistory>{children}</AuthenticatedHistory>
    </Suspense>
  );
}

async function AuthenticatedHistory({
  children,
}: {
  children: React.ReactNode;
}) {
  const user = await requireSession("/history");
  return <WorkspaceShell user={user}>{children}</WorkspaceShell>;
}
