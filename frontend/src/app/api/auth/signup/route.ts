import { NextResponse } from "next/server";

import { createUser, setSessionCookie } from "@/lib/auth";

export async function POST(request: Request) {
  let payload: { name?: unknown; email?: unknown; password?: unknown };
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json({ error: "Enter a valid JSON request." }, { status: 400 });
  }
  if (
    typeof payload.name !== "string" || payload.name.trim().length < 2 ||
    typeof payload.email !== "string" || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email) ||
    typeof payload.password !== "string" || payload.password.length < 10
  ) {
    return NextResponse.json(
      { error: "Provide a name, valid email, and password with at least 10 characters." },
      { status: 400 },
    );
  }
  try {
    const user = createUser(payload.name, payload.email, payload.password);
    await setSessionCookie(user);
    return NextResponse.json({ user }, { status: 201 });
  } catch (error) {
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Account creation failed." },
      { status: 409 },
    );
  }
}
