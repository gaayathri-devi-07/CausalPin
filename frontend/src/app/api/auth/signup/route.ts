import { NextResponse } from "next/server";
import {
  createExplorer,
  setSessionCookie,
  signupAvailable,
  toSessionUser,
} from "@/lib/auth";
import { authPayload, rateLimited, sameOrigin } from "@/lib/auth-request";

export async function GET() {
  return NextResponse.json({ available: signupAvailable() });
}

export async function POST(request: Request) {
  if (!sameOrigin(request))
    return NextResponse.json(
      { error: "Invalid request origin." },
      { status: 403 },
    );
  if (!signupAvailable())
    return NextResponse.json(
      { error: "Signup is not configured on this deployment." },
      { status: 503 },
    );
  if (Number(request.headers.get("content-length") ?? 0) > 4096)
    return NextResponse.json(
      { error: "Request is too large." },
      { status: 413 },
    );
  let payload: Record<string, unknown>;
  try {
    payload = await authPayload(request);
  } catch {
    return NextResponse.json(
      { error: "Enter a valid request." },
      { status: 400 },
    );
  }
  const name = typeof payload.name === "string" ? payload.name.trim() : "";
  const email =
    typeof payload.email === "string" ? payload.email.trim().toLowerCase() : "";
  const password = payload.password;
  if (
    name.length < 2 ||
    name.length > 80 ||
    !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ||
    email.length > 254 ||
    typeof password !== "string" ||
    password.length < 12 ||
    password.length > 128
  ) {
    return NextResponse.json(
      {
        error:
          "Enter your name, a valid email, and a password of 12–128 characters.",
      },
      { status: 400 },
    );
  }
  if (rateLimited(request, "signup", email))
    return NextResponse.json(
      { error: "Too many attempts. Try again in 15 minutes." },
      { status: 429 },
    );
  try {
    const user = await createExplorer(name, email, password);
    if (!user)
      return NextResponse.json(
        { error: "An account with this email already exists." },
        { status: 409 },
      );
    const sessionUser = toSessionUser(user);
    await setSessionCookie(sessionUser);
    return NextResponse.json({ user: sessionUser }, { status: 201 });
  } catch {
    return NextResponse.json(
      { error: "Signup is temporarily unavailable." },
      { status: 503 },
    );
  }
}
