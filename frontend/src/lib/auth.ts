import "server-only";

import {
  createHash,
  createHmac,
  randomBytes,
  scryptSync,
  timingSafeEqual,
} from "node:crypto";
import { cookies } from "next/headers";
import { connection } from "next/server";
import { Pool } from "pg";

export type UserRole = "commander" | "qa_reviewer" | "auditor" | "explorer";
export type SessionUser = {
  id: string;
  name: string;
  email: string;
  role: UserRole;
};
type AuthUser = SessionUser & { salt: string; passwordHash: string };

const SESSION_COOKIE = "causalpin_session";
const SESSION_TTL_SECONDS = 60 * 60 * 8;
let cachedUsers: AuthUser[] | null = null;
let authPool: Pool | null = null;

function database() {
  if (!process.env.AUTH_DATABASE_URL) return null;
  authPool ??= new Pool({
    connectionString: process.env.AUTH_DATABASE_URL,
    max: 5,
  });
  return authPool;
}

export function signupAvailable() {
  return Boolean(process.env.AUTH_DATABASE_URL);
}

export function judgeDemoAvailable() {
  return (
    process.env.AUTH_JUDGE_DEMO_ENABLED === "true" &&
    Boolean(process.env.AUTH_JUDGE_EMAIL && process.env.AUTH_JUDGE_PASSWORD)
  );
}

export async function findUserByEmail(email: string): Promise<AuthUser | null> {
  const configured = getUsers().find((item) => item.email === email);
  if (configured) return configured;
  const pool = database();
  if (!pool) return null;
  const result = await pool.query<AuthUser>(
    `SELECT id, name, email, role, salt, password_hash AS "passwordHash"
     FROM auth_accounts WHERE email = $1`,
    [email],
  );
  return result.rows[0] ?? null;
}

export async function findUserById(id: string): Promise<AuthUser | null> {
  const configured = getUsers().find((item) => item.id === id);
  if (configured) return configured;
  const pool = database();
  if (!pool) return null;
  const result = await pool.query<AuthUser>(
    `SELECT id, name, email, role, salt, password_hash AS "passwordHash"
     FROM auth_accounts WHERE id = $1`,
    [id],
  );
  return result.rows[0] ?? null;
}

export async function createExplorer(
  name: string,
  email: string,
  password: string,
) {
  const pool = database();
  if (!pool) throw new Error("Signup is not configured on this deployment.");
  if (getUsers().some((item) => item.email === email)) return null;
  const salt = randomBytes(32).toString("hex");
  const passwordHash = scryptSync(password, salt, 64).toString("hex");
  const id = randomBytes(16).toString("hex");
  const result = await pool.query<AuthUser>(
    `INSERT INTO auth_accounts (id, name, email, role, salt, password_hash)
     VALUES ($1, $2, $3, 'explorer', $4, $5)
     ON CONFLICT (email) DO NOTHING
     RETURNING id, name, email, role, salt, password_hash AS "passwordHash"`,
    [id, name, email, salt, passwordHash],
  );
  return result.rows[0] ?? null;
}

export async function registerPracticeRun(userId: string, runId: string) {
  const pool = database();
  if (!pool) throw new Error("Practice run store is unavailable.");
  await pool.query(
    "INSERT INTO auth_practice_runs (user_id, run_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
    [userId, runId],
  );
}

export async function unregisterPracticeRun(userId: string, runId: string) {
  const pool = database();
  if (!pool) throw new Error("Practice run store is unavailable.");
  await pool.query(
    "DELETE FROM auth_practice_runs WHERE user_id = $1 AND run_id = $2",
    [userId, runId],
  );
}

export async function practiceRunIds(userId: string) {
  const pool = database();
  if (!pool) return new Set<string>();
  const result = await pool.query<{ run_id: string }>(
    "SELECT run_id FROM auth_practice_runs WHERE user_id = $1",
    [userId],
  );
  return new Set(result.rows.map((row) => row.run_id));
}

export async function ownsPracticeRun(userId: string, runId: string) {
  const pool = database();
  if (!pool) return false;
  const result = await pool.query(
    "SELECT 1 FROM auth_practice_runs WHERE user_id = $1 AND run_id = $2",
    [userId, runId],
  );
  return result.rowCount !== 0;
}

function sessionSecret() {
  const value = process.env.AUTH_SESSION_SECRET;
  if (process.env.NODE_ENV === "production" && (!value || value.length < 32)) {
    throw new Error(
      "AUTH_SESSION_SECRET must have at least 32 characters in production.",
    );
  }
  return value || "causalpin-local-development-session-secret";
}

function configuredAccount(
  prefix: string,
  role: UserRole,
  defaultName: string,
): AuthUser | null {
  const email = process.env[`${prefix}_EMAIL`]?.trim().toLowerCase();
  const password = process.env[`${prefix}_PASSWORD`];
  if (!email && !password) return null;
  if (
    !email ||
    !password ||
    !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ||
    password.length < 16
  ) {
    throw new Error(
      `${prefix}_EMAIL and a password of at least 16 characters are required.`,
    );
  }
  const salt = createHmac("sha256", sessionSecret())
    .update(email)
    .digest("hex");
  return {
    id: createHash("sha256").update(email).digest("hex").slice(0, 24),
    name: process.env[`${prefix}_NAME`]?.trim() || defaultName,
    email,
    role,
    salt,
    passwordHash: scryptSync(password, salt, 64).toString("hex"),
  };
}

export function getUsers(): AuthUser[] {
  if (cachedUsers) return cachedUsers;
  const users = [
    configuredAccount("AUTH_ADMIN", "commander", "Incident Commander"),
    configuredAccount("AUTH_REVIEWER", "qa_reviewer", "QA Reviewer"),
    configuredAccount("AUTH_AUDITOR", "auditor", "Auditor"),
    ...(judgeDemoAvailable()
      ? [configuredAccount("AUTH_JUDGE", "explorer", "Judge Explorer")]
      : []),
  ].filter((user): user is AuthUser => user !== null);
  if (
    process.env.NODE_ENV === "production" &&
    !users.some((user) => user.role === "commander")
  ) {
    throw new Error(
      "Configure AUTH_ADMIN_EMAIL and AUTH_ADMIN_PASSWORD before deployment.",
    );
  }
  if (new Set(users.map((user) => user.email)).size !== users.length) {
    throw new Error("Configured accounts must have unique email addresses.");
  }
  cachedUsers = users;
  return users;
}

export function verifyPassword(user: AuthUser, password: string) {
  const candidate = scryptSync(password, user.salt, 64);
  const expected = Buffer.from(user.passwordHash, "hex");
  return (
    candidate.length === expected.length && timingSafeEqual(candidate, expected)
  );
}

export function toSessionUser(user: AuthUser): SessionUser {
  const { id, name, email, role } = user;
  return { id, name, email, role };
}

function signature(value: string) {
  return createHmac("sha256", sessionSecret())
    .update(value)
    .digest("base64url");
}

export function createSessionToken(user: SessionUser) {
  const payload = Buffer.from(
    JSON.stringify({
      ...user,
      expiresAt: Math.floor(Date.now() / 1000) + SESSION_TTL_SECONDS,
    }),
  ).toString("base64url");
  return `${payload}.${signature(payload)}`;
}

export async function verifySessionToken(
  token: string | undefined,
): Promise<SessionUser | null> {
  if (!token) return null;
  const [payload, suppliedSignature] = token.split(".");
  if (!payload || !suppliedSignature) return null;
  const expected = Buffer.from(signature(payload));
  const supplied = Buffer.from(suppliedSignature);
  if (
    expected.length !== supplied.length ||
    !timingSafeEqual(expected, supplied)
  )
    return null;
  try {
    const parsed = JSON.parse(
      Buffer.from(payload, "base64url").toString("utf8"),
    ) as SessionUser & { expiresAt: number };
    if (
      typeof parsed.expiresAt !== "number" ||
      parsed.expiresAt <= Math.floor(Date.now() / 1000)
    )
      return null;
    const user = await findUserById(parsed.id);
    if (user?.email !== parsed.email || user?.role !== parsed.role) return null;
    return user ? toSessionUser(user) : null;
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
    secure:
      process.env.NODE_ENV === "production" &&
      process.env.AUTH_COOKIE_SECURE !== "false",
    path: "/",
    maxAge: SESSION_TTL_SECONDS,
  });
}

export async function clearSessionCookie() {
  const cookieStore = await cookies();
  cookieStore.set(SESSION_COOKIE, "", {
    httpOnly: true,
    sameSite: "lax",
    secure:
      process.env.NODE_ENV === "production" &&
      process.env.AUTH_COOKIE_SECURE !== "false",
    path: "/",
    maxAge: 0,
  });
}
