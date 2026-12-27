import { NextResponse } from "next/server";

import {
  getUsers,
  setSessionCookie,
  toSessionUser,
  verifyPassword,
} from "@/lib/auth";

export async function POST(request: Request) {
  let payload: { email?: unknown; password?: unknown };
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json(
      { error: "Enter a valid JSON request." },
      { status: 400 },
    );
  }
  if (
    typeof payload.email !== "string" ||
    typeof payload.password !== "string"
  ) {
    return NextResponse.json(
      { error: "Email and password are required." },
      { status: 400 },
    );
  }
  const email = payload.email.trim().toLowerCase();
  const user = getUsers().find((item) => item.email === email);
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
