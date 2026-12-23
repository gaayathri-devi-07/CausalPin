import "server-only";

import { createHmac, randomBytes, scryptSync, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { connection } from "next/server";

export type UserRole = "commander" | "qa_reviewer" | "auditor";
export type AuthUser = {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  salt: string;
  passwordHash: string;
};
export type SessionUser = Pick<AuthUser, "id" | "name" | "email" | "role">;

const SESSION_COOKIE = "causalpin_session";
const SESSION_TTL_SECONDS = 60 * 60 * 12;

const globalForAuth = globalThis as typeof globalThis & {
  causalpinUsers?: AuthUser[];
};

function hashPassword(password: string, salt: string) {
  return scryptSync(password, salt, 64).toString("hex");
}

function seedUsers(): AuthUser[] {
  return [
    { name: "Incident Commander", email: "commander@causalpin.dev", role: "commander" as const, password: "CausalPin!2026" },
    { name: "QA Reviewer", email: "qa@causalpin.dev", role: "qa_reviewer" as const, password: "Review!2026" },
    { name: "Read-Only Auditor", email: "auditor@causalpin.dev", role: "auditor" as const, password: "Audit!2026" },
  ].map((item) => {
    const salt = randomBytes(16).toString("hex");
    return {
      id: randomBytes(12).toString("hex"),
      name: item.name,
      email: item.email,
      role: item.role,
      salt,
      passwordHash: hashPassword(item.password, salt),
    };
  });
}

export function getUsers() {
  globalForAuth.causalpinUsers ??= seedUsers();
  return globalForAuth.causalpinUsers;
}

export function verifyPassword(user: AuthUser, password: string) {
  const candidate = Buffer.from(hashPassword(password, user.salt), "hex");
  const expected = Buffer.from(user.passwordHash, "hex");
  return candidate.length === expected.length && timingSafeEqual(candidate, expected);
}

export function createUser(name: string, email: string, password: string): SessionUser {
  const users = getUsers();
  const normalizedEmail = email.trim().toLowerCase();
  if (users.some((user) => user.email === normalizedEmail)) {
    throw new Error("An account with this email already exists.");
  }
  const salt = randomBytes(16).toString("hex");
  const user: AuthUser = {
    id: randomBytes(12).toString("hex"),
    name: name.trim(),
    email: normalizedEmail,
    role: "auditor",
    salt,
    passwordHash: hashPassword(password, salt),
  };
  users.push(user);
  return toSessionUser(user);
}

export function toSessionUser(user: AuthUser): SessionUser {
  const { id, name, email, role } = user;
  return { id, name, email, role };
}

function sessionSecret() {
  if (process.env.NODE_ENV === "production" && !process.env.AUTH_SESSION_SECRET) {
    throw new Error("AUTH_SESSION_SECRET must be configured in production.");
  }
  return process.env.AUTH_SESSION_SECRET || "causalpin-local-development-session-secret";
}

function signature(value: string) {
  return createHmac("sha256", sessionSecret()).update(value).digest("base64url");
}

export function createSessionToken(user: SessionUser) {
  const payload = Buffer.from(JSON.stringify({
    ...user,
    expiresAt: Math.floor(Date.now() / 1000) + SESSION_TTL_SECONDS,
  })).toString("base64url");
  return `${payload}.${signature(payload)}`;
}

export function verifySessionToken(token: string | undefined): SessionUser | null {
  if (!token) return null;
  const [payload, suppliedSignature] = token.split(".");
  if (!payload || !suppliedSignature) return null;
  const expected = Buffer.from(signature(payload));
  const supplied = Buffer.from(suppliedSignature);
  if (expected.length !== supplied.length || !timingSafeEqual(expected, supplied)) return null;
  try {
    const parsed = JSON.parse(Buffer.from(payload, "base64url").toString("utf8")) as SessionUser & { expiresAt: number };
    if (parsed.expiresAt <= Math.floor(Date.now() / 1000)) return null;
    return { id: parsed.id, name: parsed.name, email: parsed.email, role: parsed.role };
  } catch {
    return null;
  }
}

export async function getSessionUser() {
  await connection();
  const cookieStore = await cookies();
  return verifySessionToken(cookieStore.get(SESSION_COOKIE)?.value);
}

export async function setSessionCookie(user: SessionUser) {
  const cookieStore = await cookies();
  cookieStore.set(SESSION_COOKIE, createSessionToken(user), {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: SESSION_TTL_SECONDS,
  });
}

export async function clearSessionCookie() {
  const cookieStore = await cookies();
  cookieStore.set(SESSION_COOKIE, "", {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: 0,
  });
}
