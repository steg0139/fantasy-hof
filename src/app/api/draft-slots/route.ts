import { getConfig } from "@/lib/draftSlots/config";
import { picksFor } from "@/lib/draftSlots/storage";
import { buildPicks, getDraft, getStorage, json, stateFrom } from "@/lib/draftSlots/server";
import type { DraftPick } from "@/lib/types";

export const dynamic = "force-dynamic";

const latest = (picks: DraftPick[]): string | null => picks[picks.length - 1]?.picked_at ?? null;

export async function GET(): Promise<Response> {
  const draft = getDraft();
  const configured = getConfig().storageConfigured;
  let picks = buildPicks(draft);
  let source: "github" | "build" = "build";
  if (draft && configured) {
    try {
      const storage = getStorage();
      if (storage) {
        picks = picksFor((await storage.read()).file, draft.draftYear);
        source = "github";
      }
    } catch {
      // Fall back to the data baked into this build.
    }
  }
  const state = stateFrom(draft, picks);
  return json({ configured, ...state, source, updatedAt: latest(picks) }, 200, {
    "Cache-Control": "public, s-maxage=3, stale-while-revalidate=5",
  });
}
