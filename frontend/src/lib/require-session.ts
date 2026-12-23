import "server-only";

import { redirect } from "next/navigation";

import { getSessionUser } from "@/lib/auth";

export async function requireSession(path: string) {
  const user = await getSessionUser();
  if (!user) redirect(`/login?next=${encodeURIComponent(path)}`);
  return user;
}
