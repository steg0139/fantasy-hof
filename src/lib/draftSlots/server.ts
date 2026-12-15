// Wiring shared by the /api/draft-slots routes. Tests mock this module's getStorage and loginDelay.
import { getBracketsFile, getDraftSelections } from "@/lib/data";
import { createRateLimiter } from "./auth";
import { getConfig } from "./config";
import { picksFor, createStorage, type DraftStorage } from "./storage";
import { buildDraftState, currentDraft, type CurrentDraft } from "./selection";
import type { DraftPick } from "@/lib/types";

export const loginLimiter = createRateLimiter(5, 15 * 60 * 1000);

/** Null when GITHUB_CONTENTS_TOKEN is not set. */
export function getStorage(): DraftStorage | null {
  const cfg = getConfig();
  return cfg.storageConfigured ? createStorage(cfg) : null;
}

export const loginDelay = (): Promise<void> => new Promise((resolve) => setTimeout(resolve, 1000));

export const getDraft = (): CurrentDraft | null => currentDraft(getBracketsFile());

export function buildPicks(draft: CurrentDraft | null): DraftPick[] {
  return draft ? picksFor(getDraftSelections(), draft.draftYear) : [];
}

export const stateFrom = buildDraftState;

export function clientKey(request: Request): string {
  const fwd = request.headers.get("x-forwarded-for");
  return fwd?.split(",")[0].trim() || request.headers.get("x-real-ip") || "unknown";
}

export const json = (body: unknown, status = 200, headers?: Record<string, string>): Response =>
  Response.json(body, { status, headers: { "Cache-Control": "no-store", ...headers } });
