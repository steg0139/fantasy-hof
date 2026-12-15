import {
  SESSION_TTL_MS,
  checkPassword,
  isAuthed,
  sessionCookie,
  signSession,
} from "@/lib/draftSlots/auth";
import { getConfig } from "@/lib/draftSlots/config";
import { clientKey, json, loginDelay, loginLimiter } from "@/lib/draftSlots/server";

export const dynamic = "force-dynamic";

const secure = (): boolean => process.env.NODE_ENV === "production";

export async function GET(request: Request): Promise<Response> {
  const cfg = getConfig();
  return json({ configured: cfg.authConfigured, authed: isAuthed(request, cfg.secret) });
}

export async function POST(request: Request): Promise<Response> {
  const cfg = getConfig();
  if (!cfg.authConfigured) return json({ error: "Commissioner login is not configured" }, 503);
  const key = clientKey(request);
  const wait = loginLimiter.retryAfter(key);
  if (wait > 0) {
    return json({ error: "Too many failed attempts. Try again later." }, 429, {
      "Retry-After": String(wait),
    });
  }
  const body = await request.json().catch(() => null);
  const password = body && typeof body === "object" ? (body as { password?: unknown }).password : null;
  if (!checkPassword(password, cfg.password)) {
    loginLimiter.recordFailure(key);
    await loginDelay();
    return json({ error: "Wrong password" }, 401);
  }
  loginLimiter.reset(key);
  return json({ ok: true, authed: true }, 200, {
    "Set-Cookie": sessionCookie(signSession(cfg.secret as string), secure(), SESSION_TTL_MS / 1000),
  });
}

export async function DELETE(): Promise<Response> {
  return json({ ok: true, authed: false }, 200, {
    "Set-Cookie": sessionCookie("", secure(), 0),
  });
}
