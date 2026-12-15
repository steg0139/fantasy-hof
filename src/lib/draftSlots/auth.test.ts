import { describe, expect, it } from "vitest";
import {
  SESSION_TTL_MS,
  checkPassword,
  createRateLimiter,
  isAuthed,
  readCookie,
  sessionCookie,
  signSession,
  verifySession,
} from "./auth";

const S = "test-secret";

describe("session cookie", () => {
  it("verifies a fresh token", () => {
    expect(verifySession(S, signSession(S, 1000), 2000)).toBe(true);
  });
  it("rejects missing, malformed and wrong-secret values", () => {
    expect(verifySession(S, null)).toBe(false);
    expect(verifySession(S, "")).toBe(false);
    expect(verifySession(S, "abc")).toBe(false);
    expect(verifySession(S, "a.b.c")).toBe(false);
    expect(verifySession("other", signSession(S, 1000), 2000)).toBe(false);
    expect(verifySession(null, signSession(S, 1000), 2000)).toBe(false);
  });
  it("rejects a tampered payload", () => {
    const [, sig] = signSession(S, 1000).split(".");
    const forged = Buffer.from(JSON.stringify({ exp: 9e15 })).toString("base64url");
    expect(verifySession(S, `${forged}.${sig}`, 2000)).toBe(false);
  });
  it("rejects an expired token", () => {
    const t = signSession(S, 1000);
    expect(verifySession(S, t, 1000 + SESSION_TTL_MS - 1)).toBe(true);
    expect(verifySession(S, t, 1000 + SESSION_TTL_MS)).toBe(false);
  });
  it("reads the cookie from a request", () => {
    const t = signSession(S);
    const req = new Request("http://x", { headers: { cookie: `a=1; hof_commissioner=${t}; b=2` } });
    expect(readCookie(req)).toBe(t);
    expect(isAuthed(req, S)).toBe(true);
    expect(isAuthed(new Request("http://x"), S)).toBe(false);
  });
  it("builds a hardened cookie", () => {
    const c = sessionCookie("v", true, 60);
    expect(c).toContain("HttpOnly");
    expect(c).toContain("SameSite=Strict");
    expect(c).toContain("Secure");
    expect(c).toContain("Path=/");
    expect(sessionCookie("v", false, 60)).not.toContain("Secure");
  });
});

describe("checkPassword", () => {
  it("accepts only the exact password", () => {
    expect(checkPassword("hunter2", "hunter2")).toBe(true);
    expect(checkPassword("hunter", "hunter2")).toBe(false);
    expect(checkPassword("", "hunter2")).toBe(false);
    expect(checkPassword(undefined, "hunter2")).toBe(false);
    expect(checkPassword("x", null)).toBe(false);
  });
});

describe("rate limiter", () => {
  it("blocks after max failures and recovers after the window", () => {
    const rl = createRateLimiter(5, 1000);
    for (let i = 0; i < 4; i++) rl.recordFailure("ip", 0);
    expect(rl.retryAfter("ip", 10)).toBe(0);
    rl.recordFailure("ip", 0);
    expect(rl.retryAfter("ip", 10)).toBeGreaterThan(0);
    expect(rl.retryAfter("other", 10)).toBe(0);
    expect(rl.retryAfter("ip", 1001)).toBe(0);
  });
  it("reset clears failures", () => {
    const rl = createRateLimiter(1, 1000);
    rl.recordFailure("ip", 0);
    rl.reset("ip");
    expect(rl.retryAfter("ip", 1)).toBe(0);
  });
});
