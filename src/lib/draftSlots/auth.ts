// Commissioner auth: signed cookie, constant-time password check, in-memory login rate limiter.
import { createHash, createHmac, timingSafeEqual } from "node:crypto";

export const COOKIE_NAME = "hof_commissioner";
export const SESSION_TTL_MS = 12 * 60 * 60 * 1000;

const b64url = (buf: Buffer | string): string => Buffer.from(buf).toString("base64url");

const hmac = (secret: string, data: string): string =>
  createHmac("sha256", secret).update(data).digest("base64url");

export function signSession(secret: string, now: number = Date.now()): string {
  const payload = b64url(JSON.stringify({ exp: now + SESSION_TTL_MS }));
  return `${payload}.${hmac(secret, payload)}`;
}

export function verifySession(
  secret: string | null,
  value: string | null | undefined,
  now: number = Date.now(),
): boolean {
  if (!secret || !value) return false;
  const parts = value.split(".");
  if (parts.length !== 2) return false;
  const [payload, sig] = parts;
  const expected = Buffer.from(hmac(secret, payload));
  const given = Buffer.from(sig);
  if (expected.length !== given.length || !timingSafeEqual(expected, given)) return false;
  try {
    const { exp } = JSON.parse(Buffer.from(payload, "base64url").toString("utf8"));
    return typeof exp === "number" && exp > now;
  } catch {
    return false;
  }
}

/** Compares SHA-256 digests so length differences do not leak through timing. */
export function checkPassword(input: unknown, expected: string | null): boolean {
  if (typeof input !== "string" || !expected) return false;
  const a = createHash("sha256").update(input).digest();
  const b = createHash("sha256").update(expected).digest();
  return timingSafeEqual(a, b);
}

export function readCookie(request: Request, name: string = COOKIE_NAME): string | null {
  const header = request.headers.get("cookie");
  if (!header) return null;
  for (const part of header.split(";")) {
    const i = part.indexOf("=");
    if (i < 0) continue;
    if (part.slice(0, i).trim() === name) return part.slice(i + 1).trim();
  }
  return null;
}

export const isAuthed = (request: Request, secret: string | null, now?: number): boolean =>
  verifySession(secret, readCookie(request), now);

export function sessionCookie(value: string, secure: boolean, maxAgeSeconds: number): string {
  return [
    `${COOKIE_NAME}=${value}`,
    "Path=/",
    "HttpOnly",
    "SameSite=Strict",
    `Max-Age=${maxAgeSeconds}`,
    ...(secure ? ["Secure"] : []),
  ].join("; ");
}

export interface RateLimiter {
  /** Seconds until the key may try again, or 0 when it is not blocked. */
  retryAfter(key: string, now?: number): number;
  recordFailure(key: string, now?: number): void;
  reset(key: string): void;
}

/** Best effort: state lives in one server instance's memory. */
export function createRateLimiter(max = 5, windowMs = 15 * 60 * 1000): RateLimiter {
  const failures = new Map<string, number[]>();
  const recent = (key: string, now: number): number[] => {
    const list = (failures.get(key) ?? []).filter((t) => now - t < windowMs);
    if (list.length) failures.set(key, list);
    else failures.delete(key);
    return list;
  };
  return {
    retryAfter(key, now = Date.now()) {
      const list = recent(key, now);
      if (list.length < max) return 0;
      return Math.max(1, Math.ceil((list[0] + windowMs - now) / 1000));
    },
    recordFailure(key, now = Date.now()) {
      const list = recent(key, now);
      list.push(now);
      failures.set(key, list);
    },
    reset(key) {
      failures.delete(key);
    },
  };
}
