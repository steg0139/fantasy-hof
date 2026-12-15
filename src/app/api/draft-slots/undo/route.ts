import { isAuthed } from "@/lib/draftSlots/auth";
import { getConfig } from "@/lib/draftSlots/config";
import { buildDraftState, currentDraft, undoLast, type Rejection } from "@/lib/draftSlots/selection";
import { StorageConflictError, picksFor, withPicks } from "@/lib/draftSlots/storage";
import { getStorage, json } from "@/lib/draftSlots/server";
import { getBracketsFile } from "@/lib/data";

export const dynamic = "force-dynamic";

export async function POST(request: Request): Promise<Response> {
  if (!isAuthed(request, getConfig().secret)) return json({ error: "Not signed in" }, 401);
  const body = await request.json().catch(() => null);
  if (!body || typeof body !== "object") return json({ error: "Invalid JSON body" }, 400);
  const { draftYear, choice } = body as Record<string, unknown>;
  const draft = currentDraft(getBracketsFile());
  if (!draft) return json({ error: "The draft order is not final yet" }, 409);
  if (draftYear !== draft.draftYear) return json({ error: `The current draft is ${draft.draftYear}` }, 409);
  let storage;
  try {
    storage = getStorage();
  } catch {
    storage = null;
  }
  if (!storage) return json({ error: "Storage is not configured" }, 503);

  try {
    const outcome = await storage.mutate<Rejection | { picks: ReturnType<typeof picksFor> }>((current) => {
      const res = undoLast(picksFor(current, draft.draftYear), choice);
      if (!res.ok) return { reject: res };
      return {
        file: withPicks(current, draft.draftYear, res.picks),
        message: `data: undo draft slot pick ${res.removed.choice} (${res.removed.manager})`,
        result: { picks: res.picks },
      };
    });
    if (!outcome.written) {
      const r = outcome.result as Rejection;
      return json({ error: r.error }, r.status);
    }
    const picks = (outcome.result as { picks: ReturnType<typeof picksFor> }).picks;
    return json({ ok: true, ...buildDraftState(draft, picks) });
  } catch (e) {
    if (e instanceof StorageConflictError) return json({ error: e.message }, 503);
    return json({ error: "Could not undo the pick" }, 502);
  }
}
