import { NextResponse } from "next/server";

import {
  findUserByEmail,
  setSessionCookie,
  toSessionUser,
  verifyPassword,
} from "@/lib/auth";
import { authPayload, rateLimited, sameOrigin } from "@/lib/auth-request";

export async function POST(request: Request) {
  if (!sameOrigin(request))
    return NextResponse.json(
      { error: "Invalid request origin." },
      { status: 403 },
    );
  if (Number(request.headers.get("content-length") ?? 0) > 4096)
    return NextResponse.json(
      { error: "Request is too large." },
      { status: 413 },
    );
  let payload: { email?: unknown; password?: unknown };
  try {
    payload = await authPayload(request);
  } catch {
    return NextResponse.json(
      { error: "Enter a valid JSON request." },
      { status: 400 },
    );
  }
  if (
    typeof payload.email !== "string" ||
    typeof payload.password !== "string" ||
    payload.email.length > 254 ||
    payload.password.length > 128
  ) {
    return NextResponse.json(
      { error: "Email and password are required." },
      { status: 400 },
    );
  }
  const email = payload.email.trim().toLowerCase();
  if (rateLimited(request, "login", email))
    return NextResponse.json(
      { error: "Too many attempts. Try again in 15 minutes." },
      { status: 429 },
    );
  let user;
  try {
    user = await findUserByEmail(email);
  } catch {
    return NextResponse.json(
      { error: "Sign in is temporarily unavailable." },
      { status: 503 },
    );
  }
  if (!user || !verifyPassword(user, payload.password)) {
    return NextResponse.json(
      { error: "Email or password is incorrect." },
      { status: 401 },
    );
  }
  const sessionUser = toSessionUser(user);
  await setSessionCookie(sessionUser);
  return NextResponse.json({ user: sessionUser });
}
