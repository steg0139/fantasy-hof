import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { DraftSelectionsFile } from "@/lib/types";
import { signSession } from "@/lib/draftSlots/auth";

const order = Array.from({ length: 12 }, (_, i) => ({ choice: i + 1, manager: `m${i + 1}`, source: "x", confirmed: false }));

let stored: DraftSelectionsFile;
let storageOn = true;
const fakeStorage = {
  read: async () => ({ file: structuredClone(stored), sha: "s" }),
  mutate: async (fn: (f: DraftSelectionsFile) => { reject: unknown } | { file: DraftSelectionsFile; result: unknown }) => {
    const change = fn(structuredClone(stored));
    if ("reject" in change) return { written: false, result: change.reject };
    stored = change.file;
    return { written: true, result: change.result };
  },
};

vi.mock("@/lib/data", () => ({
  getBracketsFile: () => ({ meta: {}, brackets: { "2025": { draft_order_next: null }, "2026": { draft_order_next: order } } }),
  getDraftSelections: () => ({ seasons: {} }),
}));
vi.mock("@/lib/draftSlots/server", async (orig) => ({
  ...(await orig<typeof import("@/lib/draftSlots/server")>()),
  getStorage: () => (storageOn ? fakeStorage : null),
  loginDelay: vi.fn(async () => {}),
}));

import { GET as getState } from "./route";
import { POST as pick } from "./pick/route";
import { POST as undo } from "./undo/route";
import { GET as sessionGet, POST as login, DELETE as logout } from "./session/route";
import { loginLimiter, loginDelay } from "@/lib/draftSlots/server";

const SECRET = "dummy-secret";
const post = (url: string, body: unknown, cookie?: string, ip = "1.1.1.1") =>
  new Request(`http://x${url}`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-forwarded-for": ip, ...(cookie ? { cookie } : {}) },
    body: JSON.stringify(body),
  });
const authCookie = () => `hof_commissioner=${signSession(SECRET)}`;

beforeEach(() => {
  stored = { seasons: {} };
  storageOn = true;
  vi.stubEnv("COMMISSIONER_PASSWORD", "pw");
  vi.stubEnv("SESSION_SECRET", SECRET);
  vi.stubEnv("GITHUB_CONTENTS_TOKEN", "tok");
});
afterEach(() => {
  vi.unstubAllEnvs();
  loginLimiter.reset("1.1.1.1");
});

describe("pick / undo", () => {
  it("401 with no, bad or tampered cookie", async () => {
    const body = { draftYear: 2027, choice: 1, slot: 1 };
    expect((await pick(post("/p", body))).status).toBe(401);
    expect((await pick(post("/p", body, "hof_commissioner=bad"))).status).toBe(401);
    const [payload] = signSession(SECRET).split(".");
    expect((await pick(post("/p", body, `hof_commissioner=${payload}.AAAA`))).status).toBe(401);
    expect((await pick(post("/p", body, `hof_commissioner=${signSession(SECRET, 0)}`))).status).toBe(401);
    expect((await undo(post("/u", { draftYear: 2027, choice: 1 }))).status).toBe(401);
    expect(stored.seasons).toEqual({});
  });

  it("records a pick, enforces order, taken slot and range", async () => {
    const c = authCookie();
    const ok = await pick(post("/p", { draftYear: 2027, choice: 1, slot: 7 }, c));
    expect(ok.status).toBe(200);
    expect((await ok.json()).onTheClock).toBe(2);
    expect(stored.seasons["2027"].picks[0]).toMatchObject({ choice: 1, manager: "m1", slot: 7 });
    expect((await pick(post("/p", { draftYear: 2027, choice: 3, slot: 1 }, c))).status).toBe(409);
    expect((await pick(post("/p", { draftYear: 2027, choice: 2, slot: 7 }, c))).status).toBe(409);
    expect((await pick(post("/p", { draftYear: 2027, choice: 2, slot: 13 }, c))).status).toBe(400);
    expect((await pick(post("/p", { draftYear: 2026, choice: 2, slot: 1 }, c))).status).toBe(409);
    expect(stored.seasons["2027"].picks).toHaveLength(1);
  });

  it("undoes only the last pick, once, and rejects picks after completion", async () => {
    const c = authCookie();
    for (let i = 1; i <= 12; i++) {
      expect((await pick(post("/p", { draftYear: 2027, choice: i, slot: i }, c))).status).toBe(200);
    }
    expect((await pick(post("/p", { draftYear: 2027, choice: 13, slot: 1 }, c))).status).toBe(409);
    expect((await undo(post("/u", { draftYear: 2027, choice: 11 }, c))).status).toBe(409);
    expect((await undo(post("/u", { draftYear: 2027, choice: 12 }, c))).status).toBe(200);
    expect((await undo(post("/u", { draftYear: 2027, choice: 12 }, c))).status).toBe(409);
    expect(stored.seasons["2027"].picks).toHaveLength(11);
  });

  it("503 when storage is not configured, 400 on a bad body", async () => {
    const c = authCookie();
    expect((await pick(post("/p", "nope", c))).status).toBe(400);
    storageOn = false;
    expect((await pick(post("/p", { draftYear: 2027, choice: 1, slot: 1 }, c))).status).toBe(503);
  });
});

describe("session", () => {
  it("reports configured/authed", async () => {
    const res = await sessionGet(new Request("http://x", { headers: { cookie: authCookie() } }));
    expect(await res.json()).toEqual({ configured: true, authed: true });
    vi.stubEnv("COMMISSIONER_PASSWORD", "");
    expect(await (await sessionGet(new Request("http://x"))).json()).toEqual({ configured: false, authed: false });
  });

  it("logs in with a hardened cookie, and logs out", async () => {
    const res = await login(post("/s", { password: "pw" }));
    expect(res.status).toBe(200);
    const cookie = res.headers.get("set-cookie") ?? "";
    expect(cookie).toContain("hof_commissioner=");
    expect(cookie).toContain("HttpOnly");
    expect(cookie).toContain("SameSite=Strict");
    expect((await logout()).headers.get("set-cookie")).toContain("Max-Age=0");
  });

  it("delays wrong passwords and returns 429 after 5 failures", async () => {
    for (let i = 0; i < 5; i++) expect((await login(post("/s", { password: "x" }))).status).toBe(401);
    expect(loginDelay).toHaveBeenCalledTimes(5);
    const blocked = await login(post("/s", { password: "pw" }));
    expect(blocked.status).toBe(429);
    expect(blocked.headers.get("retry-after")).toBeTruthy();
    expect((await login(post("/s", { password: "x" }, undefined, "2.2.2.2"))).status).toBe(401);
  });

  it("503 on login when not configured", async () => {
    vi.stubEnv("SESSION_SECRET", "");
    expect((await login(post("/s", { password: "pw" }))).status).toBe(503);
  });
});

describe("GET /api/draft-slots", () => {
  it("reads live from storage when configured", async () => {
    stored = { seasons: { "2027": { picks: [{ choice: 1, manager: "m1", slot: 4, picked_at: "t" }] } } };
    const res = await getState();
    const body = await res.json();
    expect(body).toMatchObject({ configured: true, source: "github", draftYear: 2027, onTheClock: 2, updatedAt: "t" });
    expect(res.headers.get("cache-control")).toContain("s-maxage=3");
  });

  it("falls back to build data with no token", async () => {
    vi.stubEnv("GITHUB_CONTENTS_TOKEN", "");
    storageOn = false;
    const body = await (await getState()).json();
    expect(body).toMatchObject({ configured: false, source: "build", draftYear: 2027, picks: [], onTheClock: 1 });
  });

  it("falls back to build data when GitHub fails", async () => {
    const orig = fakeStorage.read;
    fakeStorage.read = async () => {
      throw new Error("down");
    };
    const body = await (await getState()).json();
    fakeStorage.read = orig;
    expect(body).toMatchObject({ source: "build", picks: [] });
  });
});
