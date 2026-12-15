import { describe, expect, it } from "vitest";
import { getBracketsFile } from "@/lib/data";
import type { BracketsFile, DraftOrderNext, DraftPick } from "@/lib/types";
import {
  applyPick,
  buildDraftState,
  currentDraft,
  isComplete,
  nextChoice,
  openSlots,
  undoLast,
} from "./selection";

const order: DraftOrderNext[] = Array.from({ length: 12 }, (_, i) => ({
  choice: i + 1,
  manager: `m${i + 1}`,
  source: "x",
  confirmed: false,
}));
const AT = "2027-08-01T00:00:00.000Z";

function fill(n: number): DraftPick[] {
  let picks: DraftPick[] = [];
  for (let i = 1; i <= n; i++) {
    const r = applyPick(order, picks, { choice: i, slot: 13 - i }, AT);
    if (!r.ok) throw new Error(r.error);
    picks = r.picks;
  }
  return picks;
}

describe("applyPick", () => {
  it("records the manager from the order, not the client", () => {
    const r = applyPick(order, [], { choice: 1, slot: 5 }, AT);
    expect(r).toMatchObject({ ok: true, pick: { choice: 1, manager: "m1", slot: 5, picked_at: AT } });
  });
  it("rejects out-of-order choices", () => {
    expect(applyPick(order, [], { choice: 2, slot: 5 }, AT)).toMatchObject({ ok: false, status: 409 });
    expect(applyPick(order, fill(1), { choice: 1, slot: 3 }, AT)).toMatchObject({ ok: false, status: 409 });
  });
  it("rejects a taken slot", () => {
    expect(applyPick(order, fill(1), { choice: 2, slot: 12 }, AT)).toMatchObject({ ok: false, status: 409 });
  });
  it("rejects slots outside 1-12 and non-integers", () => {
    for (const slot of [0, 13, -1, 1.5, "3", null]) {
      expect(applyPick(order, [], { choice: 1, slot }, AT)).toMatchObject({ ok: false, status: 400 });
    }
  });
  it("rejects a pick after the draft is complete", () => {
    expect(applyPick(order, fill(12), { choice: 13, slot: 1 }, AT)).toMatchObject({ ok: false, status: 409 });
  });
  it("blocks a choice whose manager is not known", () => {
    const o = order.map((e) => (e.choice === 1 ? { ...e, manager: null } : e));
    expect(applyPick(o, [], { choice: 1, slot: 1 }, AT)).toMatchObject({ ok: false, status: 409 });
  });
});

describe("undoLast", () => {
  it("removes only the last pick", () => {
    const picks = fill(3);
    expect(undoLast(picks, 2)).toMatchObject({ ok: false, status: 409 });
    const r = undoLast(picks, 3);
    expect(r.ok && r.picks.map((p) => p.choice)).toEqual([1, 2]);
  });
  it("rejects a second undo of the same choice and undo with no picks", () => {
    const r = undoLast(fill(1), 1);
    expect(r.ok).toBe(true);
    const picks = r.ok ? r.picks : [];
    expect(undoLast(picks, 1)).toMatchObject({ ok: false, status: 409 });
  });
  it("rejects a non-integer choice", () => {
    expect(undoLast(fill(1), "1")).toMatchObject({ ok: false, status: 400 });
  });
  it("allows undo after the draft is complete", () => {
    expect(undoLast(fill(12), 12).ok).toBe(true);
  });
});

describe("state helpers", () => {
  it("tracks the clock, open slots and completion", () => {
    expect(nextChoice([])).toBe(1);
    expect(nextChoice(fill(12))).toBeNull();
    expect(isComplete(fill(12))).toBe(true);
    expect(openSlots(fill(2))).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
    expect(buildDraftState({ draftYear: 2027, order }, fill(12))).toMatchObject({
      onTheClock: null,
      complete: true,
    });
    expect(buildDraftState(null, [])).toMatchObject({ draftYear: null, order: [] });
  });
});

describe("currentDraft", () => {
  const mk = (o: DraftOrderNext[] | null): BracketsFile =>
    ({ meta: {}, brackets: { "2025": { draft_order_next: order }, "2026": { draft_order_next: o } } }) as unknown as BracketsFile;
  it("is null until the latest season has a 12-entry order", () => {
    expect(currentDraft(mk(null))).toBeNull();
    expect(currentDraft(mk(order.slice(0, 11)))).toBeNull();
  });
  it("is the season after the latest bracket season", () => {
    expect(currentDraft(mk(order))?.draftYear).toBe(2027);
  });
});

describe("requested draft order (real data)", () => {
  const EXPECTED = [
    "losers_1st", "losers_2nd", "losers_3rd", "losers_4th", "losers_5th", "losers_6th",
    "winners_5th_6th_game_winner", "winners_5th_6th_game_loser",
    "winners_4th", "winners_3rd", "winners_runner_up", "winners_champion",
  ];
  it("seasons >= 2026 with an order follow the commissioner's choice order", () => {
    for (const [year, b] of Object.entries(getBracketsFile().brackets)) {
      if (Number(year) < 2026 || !b.draft_order_next) continue;
      expect(b.draft_order_next.map((o) => o.source)).toEqual(EXPECTED);
    }
  });
});
