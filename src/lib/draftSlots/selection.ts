// Pure draft slot selection rules. Used by the API routes and, in the browser, by practice mode.
import type { BracketsFile, DraftOrderNext, DraftPick } from "@/lib/types";

export const SLOT_COUNT = 12;

export interface CurrentDraft {
  draftYear: number;
  order: DraftOrderNext[];
}

/**
 * The draft being set up: the latest bracket season, plus one, once that season has a full
 * 12-entry draft order. Null while the latest season's order is not computed yet.
 */
export function currentDraft(brackets: BracketsFile): CurrentDraft | null {
  const years = Object.keys(brackets.brackets).map(Number).filter(Number.isFinite);
  if (years.length === 0) return null;
  const latest = Math.max(...years);
  const order = brackets.brackets[String(latest)]?.draft_order_next;
  if (!order || order.length !== SLOT_COUNT) return null;
  return { draftYear: latest + 1, order };
}

export const isComplete = (picks: DraftPick[]): boolean => picks.length >= SLOT_COUNT;

/** The choice number that must pick next, or null when the draft is complete. */
export const nextChoice = (picks: DraftPick[]): number | null =>
  isComplete(picks) ? null : picks.length + 1;

export function openSlots(picks: DraftPick[]): number[] {
  const taken = new Set(picks.map((p) => p.slot));
  const open: number[] = [];
  for (let s = 1; s <= SLOT_COUNT; s++) if (!taken.has(s)) open.push(s);
  return open;
}

export type Rejection = { ok: false; status: 400 | 409; error: string };
export type PickResult = { ok: true; picks: DraftPick[]; pick: DraftPick } | Rejection;
export type UndoResult = { ok: true; picks: DraftPick[]; removed: DraftPick } | Rejection;

const reject = (status: 400 | 409, error: string): Rejection => ({ ok: false, status, error });

export function applyPick(
  order: DraftOrderNext[],
  picks: DraftPick[],
  input: { choice: unknown; slot: unknown },
  pickedAt: string,
): PickResult {
  const { choice, slot } = input;
  if (!Number.isInteger(choice) || !Number.isInteger(slot)) {
    return reject(400, "choice and slot must be whole numbers");
  }
  if ((slot as number) < 1 || (slot as number) > SLOT_COUNT) {
    return reject(400, `slot must be between 1 and ${SLOT_COUNT}`);
  }
  if (isComplete(picks)) return reject(409, "The draft is already complete");
  const expected = nextChoice(picks) as number;
  if (choice !== expected) return reject(409, `Choice ${expected} is on the clock`);
  const entry = order.find((o) => o.choice === expected);
  if (!entry || !entry.manager) return reject(409, "The draft order is not final for this choice");
  if (picks.some((p) => p.slot === slot)) return reject(409, `Slot ${slot} is already taken`);
  const pick: DraftPick = {
    choice: expected,
    manager: entry.manager,
    slot: slot as number,
    picked_at: pickedAt,
  };
  return { ok: true, picks: [...picks, pick], pick };
}

/** Removes the most recent pick; `choice` must name it so a stale client cannot undo the wrong one. */
export function undoLast(picks: DraftPick[], choice: unknown): UndoResult {
  if (!Number.isInteger(choice)) return reject(400, "choice must be a whole number");
  if (picks.length === 0) return reject(409, "There is no pick to undo");
  const last = picks[picks.length - 1];
  if (last.choice !== choice) return reject(409, `Only the last pick (choice ${last.choice}) can be undone`);
  return { ok: true, picks: picks.slice(0, -1), removed: last };
}

export interface DraftState {
  draftYear: number | null;
  order: DraftOrderNext[];
  picks: DraftPick[];
  onTheClock: number | null;
  complete: boolean;
}

export function buildDraftState(draft: CurrentDraft | null, picks: DraftPick[]): DraftState {
  if (!draft) return { draftYear: null, order: [], picks: [], onTheClock: null, complete: false };
  return {
    draftYear: draft.draftYear,
    order: draft.order,
    picks,
    onTheClock: nextChoice(picks),
    complete: isComplete(picks),
  };
}
