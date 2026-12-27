import { getSessionUser } from "@/lib/auth";

type Context = { params: Promise<{ path: string[] }> };
const uuid = "[0-9a-fA-F-]{36}";
const getRoutes = [
  /^api\/v1\/scenarios$/,
  /^api\/v1\/investigations$/,
  new RegExp(
    `^api/v1/investigations/${uuid}(?:/evidence|/report\\.md|/approval\\.json|/approval\\.md)?$`,
  ),
  /^api\/v1\/usage-report$/,
];
const postRoutes = [
  /^api\/v1\/scenarios\/[1-8]\/run$/,
  /^api\/v1\/investigations$/,
  new RegExp(`^api/v1/investigations/${uuid}/verify-signature$`),
  new RegExp(`^api/v1/investigations/${uuid}/approval/decision$`),
  new RegExp(`^api/v1/investigations/${uuid}/approval/challenge$`),
];

async function forward(request: Request, context: Context) {
  const { path: parts } = await context.params;
  if (!parts.every((part) => /^[a-zA-Z0-9_.-]+$/.test(part))) {
    return Response.json({ detail: "Invalid API path." }, { status: 400 });
  }
  const path = parts.join("/");
  const publicHealth = request.method === "GET" && path === "health";
  const allowed =
    publicHealth ||
    (request.method === "GET" ? getRoutes : postRoutes).some((rule) =>
      rule.test(path),
    );
  if (!allowed)
    return Response.json({ detail: "Endpoint not found." }, { status: 404 });

  const user = publicHealth ? null : await getSessionUser();
  if (!publicHealth && !user)
    return Response.json(
      { detail: "Sign in to access the API." },
      { status: 401 },
    );
  if (
    request.method === "POST" &&
    user?.role === "auditor" &&
    !path.endsWith("/verify-signature") &&
    !path.endsWith("/approval/challenge")
  ) {
    return Response.json(
      { detail: "Your role cannot start investigations." },
      { status: 403 },
    );
  }

  const backend = process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000";
  const token = process.env.BACKEND_API_TOKEN;
  if (
    process.env.NODE_ENV === "production" &&
    (!token || !process.env.BACKEND_INTERNAL_URL)
  ) {
    return Response.json(
      { detail: "Backend connection is not configured." },
      { status: 503 },
    );
  }
  let body: string | undefined;
  if (request.method === "POST") {
    const contentLength = Number(request.headers.get("content-length") || 0);
    if (contentLength > 512_000)
      return Response.json(
        { detail: "Request is too large." },
        { status: 413 },
      );
    body = await request.text();
    if (body.length > 512_000)
      return Response.json(
        { detail: "Request is too large." },
        { status: 413 },
      );
  }
  try {
    const target = new URL(`/${path}`, backend);
    const response = await fetch(target, {
      method: request.method,
      headers: {
        ...(body !== undefined ? { "content-type": "application/json" } : {}),
        ...(token ? { "x-causalpin-token": token } : {}),
        ...(user
          ? {
              "x-causalpin-actor-id": user.id,
              "x-causalpin-actor-name": user.name,
              "x-causalpin-actor-role": user.role,
            }
          : {}),
      },
      body,
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.timeout(request.method === "POST" ? 180_000 : 20_000),
    });
    return new Response(response.body, {
      status: response.status,
      headers: {
        "content-type":
          response.headers.get("content-type") || "application/json",
        "cache-control": "no-store",
      },
    });
  } catch {
    return Response.json(
      { detail: "The investigation service is temporarily unavailable." },
      { status: 503 },
    );
  }
}

export async function GET(request: Request, context: Context) {
  return forward(request, context);
}

export async function POST(request: Request, context: Context) {
  return forward(request, context);
}
