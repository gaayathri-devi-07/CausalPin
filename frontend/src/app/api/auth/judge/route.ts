import { NextResponse } from "next/server";
import {
  getUsers,
  judgeDemoAvailable,
  practiceRunIds,
  registerPracticeRun,
  unregisterPracticeRun,
  setSessionCookie,
  toSessionUser,
} from "@/lib/auth";
import { sameOrigin } from "@/lib/auth-request";

export async function GET() {
  return NextResponse.json({ available: judgeDemoAvailable() });
}

export async function POST(request: Request) {
  if (!sameOrigin(request))
    return NextResponse.json(
      { error: "Invalid request origin." },
      { status: 403 },
    );
  if (!judgeDemoAvailable())
    return NextResponse.json(
      { error: "Judge demo is unavailable." },
      { status: 404 },
    );
  const user = getUsers().find((item) => item.role === "explorer");
  if (!user)
    return NextResponse.json(
      { error: "Judge demo is not configured." },
      { status: 503 },
    );
  try {
    const existing = await practiceRunIds(user.id);
    const backend = process.env.BACKEND_INTERNAL_URL;
    const token = process.env.BACKEND_API_TOKEN;
    if (!backend || !token) throw new Error("Demo service is not configured.");
    let liveCaseFound = false;
    for (const runId of existing) {
      const result = await fetch(
        new URL(`/api/v1/investigations/${runId}`, backend),
        {
          headers: { "x-causalpin-token": token },
          cache: "no-store",
          signal: AbortSignal.timeout(15_000),
        },
      );
      if (result.ok) {
        liveCaseFound = true;
      } else if (result.status === 404) {
        await unregisterPracticeRun(user.id, runId);
      } else {
        throw new Error("Could not verify the judge case.");
      }
    }
    if (!liveCaseFound) {
      const response = await fetch(
        new URL("/api/v1/scenarios/1/run", backend),
        {
          method: "POST",
          headers: {
            "content-type": "application/json",
            "x-causalpin-token": token,
          },
          body: JSON.stringify({ mode: "replay" }),
          cache: "no-store",
          signal: AbortSignal.timeout(60_000),
        },
      );
      if (!response.ok) throw new Error("Demo case could not be prepared.");
      const result = (await response.json()) as { run_id?: string };
      if (!result.run_id) throw new Error("Demo case response is invalid.");
      await registerPracticeRun(user.id, result.run_id);
    }
  } catch {
    return NextResponse.json(
      { error: "Judge demo is temporarily unavailable." },
      { status: 503 },
    );
  }
  const sessionUser = toSessionUser(user);
  await setSessionCookie(sessionUser);
  return NextResponse.json({ user: sessionUser });
}
