// GitHub Contents API adapter for src/data/draft_selections.json.
import type { DraftPick, DraftSelectionsFile } from "@/lib/types";
import { DRAFT_SELECTIONS_PATH, type DraftSlotsConfig } from "./config";

export const MAX_RETRIES = 3;

export class StorageNotConfiguredError extends Error {
  constructor() {
    super("GITHUB_CONTENTS_TOKEN is not set");
  }
}
export class StorageConflictError extends Error {
  constructor() {
    super("Could not save: the file kept changing. Try again.");
  }
}
export class StorageError extends Error {}

export interface StorageFile {
  file: DraftSelectionsFile;
  sha: string;
}

/** Return `{ file, message }` to write, or `{ reject }` to stop without writing. */
export type Mutation<R> = (current: DraftSelectionsFile) => { file: DraftSelectionsFile; message: string; result: R } | { reject: R };

export type MutateOutcome<R> = { written: true; result: R } | { written: false; result: R };

export interface DraftStorage {
  read(): Promise<StorageFile>;
  mutate<R>(fn: Mutation<R>): Promise<MutateOutcome<R>>;
}

export const picksFor = (file: DraftSelectionsFile, year: number | string): DraftPick[] =>
  file.seasons[String(year)]?.picks ?? [];

export const withPicks = (
  file: DraftSelectionsFile,
  year: number | string,
  picks: DraftPick[],
): DraftSelectionsFile => ({
  ...file,
  seasons: { ...file.seasons, [String(year)]: { picks } },
});

type Cfg = Pick<DraftSlotsConfig, "token" | "repo" | "branch">;

export function createStorage(cfg: Cfg, fetchImpl: typeof fetch = fetch): DraftStorage {
  if (!cfg.token) throw new StorageNotConfiguredError();
  const url = `https://api.github.com/repos/${cfg.repo}/contents/${DRAFT_SELECTIONS_PATH}`;
  const headers = {
    Authorization: `Bearer ${cfg.token}`,
    Accept: "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "fantasy-hall-of-fame",
  };

  async function read(): Promise<StorageFile> {
    const res = await fetchImpl(`${url}?ref=${encodeURIComponent(cfg.branch)}`, {
      headers,
      cache: "no-store",
    });
    if (!res.ok) throw new StorageError(`GitHub read failed (${res.status})`);
    const body = (await res.json()) as { content?: string; sha?: string };
    if (typeof body.content !== "string" || typeof body.sha !== "string") {
      throw new StorageError("GitHub read returned an unexpected response");
    }
    try {
      const file = JSON.parse(Buffer.from(body.content, "base64").toString("utf8"));
      if (!file || typeof file !== "object" || typeof file.seasons !== "object") throw new Error();
      return { file: file as DraftSelectionsFile, sha: body.sha };
    } catch {
      throw new StorageError("draft_selections.json is not valid");
    }
  }

  async function mutate<R>(fn: Mutation<R>): Promise<MutateOutcome<R>> {
    for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
      const { file, sha } = await read();
      const change = fn(file);
      if ("reject" in change) return { written: false, result: change.reject };
      const res = await fetchImpl(url, {
        method: "PUT",
        headers: { ...headers, "Content-Type": "application/json" },
        cache: "no-store",
        body: JSON.stringify({
          message: change.message,
          content: Buffer.from(`${JSON.stringify(change.file, null, 2)}\n`).toString("base64"),
          sha,
          branch: cfg.branch,
        }),
      });
      if (res.ok) return { written: true, result: change.result };
      if (res.status !== 409 && res.status !== 422) {
        throw new StorageError(`GitHub write failed (${res.status})`);
      }
      // sha is stale (someone else committed): re-read and re-apply the rule check.
    }
    throw new StorageConflictError();
  }

  return { read, mutate };
}
