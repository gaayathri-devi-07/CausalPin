import {
  getSessionUser,
  ownsPracticeRun,
  practiceRunIds,
  registerPracticeRun,
} from "@/lib/auth";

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

  if (
    request.method === "POST" &&
    user?.role === "explorer" &&
    !/^api\/v1\/scenarios\/[1-8]\/run$/.test(path) &&
    !path.endsWith("/verify-signature") &&
    !path.endsWith("/approval/challenge")
  ) {
    return Response.json(
      {
        detail:
          "Explorer accounts can inspect evidence and run practice replays only.",
      },
      { status: 403 },
    );
  }
  if (user?.role === "explorer") {
    if (path === "api/v1/usage-report")
      return Response.json(
        { detail: "Unavailable to explorer accounts." },
        { status: 403 },
      );
    const runMatch = path.match(
      new RegExp(`^api/v1/investigations/(${uuid})(?:/.*)?$`),
    );
    if (runMatch) {
      try {
        if (!(await ownsPracticeRun(user.id, runMatch[1])))
          return Response.json(
            { detail: "Investigation not found." },
            { status: 404 },
          );
      } catch {
        return Response.json(
          { detail: "Practice run store is unavailable." },
          { status: 503 },
        );
      }
    }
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
    if (
      user?.role === "explorer" &&
      /^api\/v1\/scenarios\/[1-8]\/run$/.test(path)
    ) {
      try {
        if (JSON.parse(body).mode !== "replay")
          return Response.json(
            { detail: "Explorer accounts can run practice replays only." },
            { status: 403 },
          );
      } catch {
        return Response.json(
          { detail: "Enter a valid replay request." },
          { status: 400 },
        );
      }
      try {
        if ((await practiceRunIds(user.id)).size >= 24)
          return Response.json(
            { detail: "Practice limit reached for this explorer account." },
            { status: 429 },
          );
      } catch {
        return Response.json(
          { detail: "Practice run store is unavailable." },
          { status: 503 },
        );
      }
    }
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
    if (user?.role === "explorer" && response.ok) {
      if (
        request.method === "POST" &&
        /^api\/v1\/scenarios\/[1-8]\/run$/.test(path)
      ) {
        const result = (await response.json()) as { run_id?: string };
        if (!result.run_id)
          return Response.json(
            { detail: "Practice run response is invalid." },
            { status: 502 },
          );
        await registerPracticeRun(user.id, result.run_id);
        return Response.json(result, {
          status: response.status,
          headers: { "cache-control": "no-store" },
        });
      }
      if (request.method === "GET" && path === "api/v1/investigations") {
        const result = (await response.json()) as {
          items: Array<{ run_id: string }>;
        };
        const ownIds = await practiceRunIds(user.id);
        return Response.json(
          { items: result.items.filter((item) => ownIds.has(item.run_id)) },
          { headers: { "cache-control": "no-store" } },
        );
      }
    }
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
