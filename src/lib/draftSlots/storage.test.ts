import { describe, expect, it, vi } from "vitest";
import {
  MAX_RETRIES,
  StorageConflictError,
  StorageError,
  StorageNotConfiguredError,
  createStorage,
  picksFor,
  withPicks,
} from "./storage";
import type { DraftSelectionsFile } from "@/lib/types";

const cfg = { token: "tok", repo: "o/r", branch: "main" };
const file = (n: number): DraftSelectionsFile => ({
  seasons: { "2027": { picks: Array.from({ length: n }, (_, i) => ({ choice: i + 1, manager: "m", slot: i + 1, picked_at: "t" })) } },
});
const getRes = (f: DraftSelectionsFile, sha: string) =>
  new Response(JSON.stringify({ sha, content: Buffer.from(JSON.stringify(f)).toString("base64") }));
const mutation = () => (cur: DraftSelectionsFile) => ({
  file: withPicks(cur, 2027, [...picksFor(cur, 2027), { choice: 1, manager: "m", slot: 1, picked_at: "t" }]),
  message: "msg",
  result: "done",
});

describe("createStorage", () => {
  it("throws without a token", () => {
    expect(() => createStorage({ ...cfg, token: null })).toThrow(StorageNotConfiguredError);
  });

  it("reads and decodes the file with auth headers", async () => {
    const f = vi.fn().mockResolvedValue(getRes(file(2), "s1"));
    const r = await createStorage(cfg, f as unknown as typeof fetch).read();
    expect(r.sha).toBe("s1");
    expect(picksFor(r.file, 2027)).toHaveLength(2);
    const [url, init] = f.mock.calls[0];
    expect(url).toContain("repos/o/r/contents/src/data/draft_selections.json?ref=main");
    expect(init.headers.Authorization).toBe("Bearer tok");
  });

  it("writes with the sha and branch", async () => {
    const f = vi.fn().mockResolvedValueOnce(getRes(file(0), "s1")).mockResolvedValueOnce(new Response("{}", { status: 200 }));
    const out = await createStorage(cfg, f as unknown as typeof fetch).mutate(mutation());
    expect(out).toEqual({ written: true, result: "done" });
    const body = JSON.parse(f.mock.calls[1][1].body);
    expect(body).toMatchObject({ sha: "s1", branch: "main", message: "msg" });
    expect(JSON.parse(Buffer.from(body.content, "base64").toString())).toEqual(
      withPicks(file(0), 2027, [{ choice: 1, manager: "m", slot: 1, picked_at: "t" }]),
    );
  });

  it("retries on a sha conflict then succeeds, re-reading each time", async () => {
    const f = vi
      .fn()
      .mockResolvedValueOnce(getRes(file(0), "s1"))
      .mockResolvedValueOnce(new Response("", { status: 409 }))
      .mockResolvedValueOnce(getRes(file(0), "s2"))
      .mockResolvedValueOnce(new Response("", { status: 422 }))
      .mockResolvedValueOnce(getRes(file(0), "s3"))
      .mockResolvedValueOnce(new Response("{}", { status: 200 }));
    const out = await createStorage(cfg, f as unknown as typeof fetch).mutate(mutation());
    expect(out.written).toBe(true);
    expect(JSON.parse(f.mock.calls[5][1].body).sha).toBe("s3");
  });

  it("fails cleanly when retries run out", async () => {
    const f = vi.fn().mockImplementation(async (_u: string, init?: RequestInit) =>
      init?.method === "PUT" ? new Response("", { status: 409 }) : getRes(file(0), "s"),
    );
    const s = createStorage(cfg, f as unknown as typeof fetch);
    await expect(s.mutate(mutation())).rejects.toBeInstanceOf(StorageConflictError);
    expect(f.mock.calls.filter((c) => c[1]?.method === "PUT")).toHaveLength(MAX_RETRIES + 1);
  });

  it("does not write when the rule check rejects, and re-checks against fresh data after a conflict", async () => {
    const f = vi.fn().mockResolvedValueOnce(getRes(file(0), "s1")).mockResolvedValueOnce(new Response("", { status: 409 })).mockResolvedValueOnce(getRes(file(1), "s2"));
    const fn = (cur: DraftSelectionsFile) =>
      picksFor(cur, 2027).length ? { reject: "taken" } : { file: cur, message: "m", result: "ok" };
    const out = await createStorage(cfg, f as unknown as typeof fetch).mutate(fn);
    expect(out).toEqual({ written: false, result: "taken" });
    expect(f).toHaveBeenCalledTimes(3);
  });

  it("surfaces other GitHub errors without retrying", async () => {
    const f = vi.fn().mockResolvedValueOnce(getRes(file(0), "s1")).mockResolvedValueOnce(new Response("", { status: 403 }));
    await expect(createStorage(cfg, f as unknown as typeof fetch).mutate(mutation())).rejects.toBeInstanceOf(StorageError);
    expect(f).toHaveBeenCalledTimes(2);
  });

  it("fails on a failed read", async () => {
    const f = vi.fn().mockResolvedValue(new Response("", { status: 500 }));
    await expect(createStorage(cfg, f as unknown as typeof fetch).read()).rejects.toBeInstanceOf(StorageError);
  });
});
