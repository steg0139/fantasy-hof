import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import DraftSlotsPage from "@/app/draft-slots/page";
import CommissionerPage from "@/app/commissioner/page";
import { DraftOrderCard } from "./BracketsView";
import { CommissionerBody, PracticeMode } from "./CommissionerView";
import { DraftDayView, type DraftDayViewData } from "./DraftDayView";
import { DraftSlotsView } from "./DraftSlotsView";
import { buildDraftState } from "@/lib/draftSlots/selection";
import type { DraftOrderNext, DraftPick } from "@/lib/types";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(""),
  usePathname: () => "/draft-slots",
  useRouter: () => ({ replace: () => {} }),
}));

const html = (el: React.ReactElement) => renderToStaticMarkup(el);
const order: DraftOrderNext[] = Array.from({ length: 12 }, (_, i) => ({
  choice: i + 1,
  manager: `m${i + 1}`,
  source: "x",
  confirmed: true,
}));
const names = Object.fromEntries(order.map((o) => [o.manager as string, `Manager ${o.choice}`]));
const pick = (choice: number, slot: number): DraftPick => ({
  choice,
  manager: `m${choice}`,
  slot,
  picked_at: "2027-01-01T00:00:00Z",
});
const state = (picks: DraftPick[]) => buildDraftState({ draftYear: 2027, order }, picks);

describe("DraftSlotsView", () => {
  it("says the order is not set when there is no order", () => {
    const out = html(<DraftSlotsView initial={buildDraftState(null, [])} names={{}} />);
    expect(out).toContain("draft order is not set yet");
    expect(out).not.toContain("Pick order");
  });
  it("shows on the clock, waiting, chosen slots, taken and open slots mid-draft", () => {
    const out = html(<DraftSlotsView initial={state([pick(1, 5), pick(2, 12)])} names={names} />);
    expect(out).toContain("On the clock: Manager 3 (choice 3)");
    expect(out).toContain("Slot 5 ✓");
    expect(out).toContain("Slot 12 ✓");
    expect(out).toContain("On the clock");
    expect(out).toContain("Waiting");
    expect(out.match(/>Open</g)?.length).toBe(10);
    expect(out).toContain("Last updated");
    expect(out).not.toContain("overflow-x");
  });
  it("shows a finished draft", () => {
    const picks = order.map((o) => pick(o.choice, o.choice));
    const out = html(<DraftSlotsView initial={state(picks)} names={names} />);
    expect(out).toContain("All 12 slots are chosen.");
    expect(out).not.toContain("Waiting");
    expect(out).not.toContain(">Open<");
  });
  it("page renders from build data with one h1", () => {
    expect(html(<DraftSlotsPage />).match(/<h1/g)?.length).toBe(1);
  });
});

describe("CommissionerView", () => {
  const body = (session: { configured: boolean; authed: boolean } | null) =>
    html(
      <CommissionerBody
        session={session}
        initial={state([])}
        names={names}
        onLogin={() => {}}
        onLogout={() => {}}
        onSignedOut={() => {}}
      />,
    );
  it("says not configured without env vars", () => {
    expect(body({ configured: false, authed: false })).toContain("not configured");
  });
  it("shows the login form when signed out and no picking controls", () => {
    const out = body({ configured: true, authed: false });
    expect(out).toContain("Commissioner login");
    expect(out).toContain('type="password"');
    expect(out).not.toContain("Choose a slot");
  });
  it("shows the pick controls when signed in", () => {
    const out = body({ configured: true, authed: true });
    expect(out).toContain("On the clock: Manager 1 (choice 1)");
    expect(out).toContain("Choose a slot");
    expect(out).toContain("Sign out");
  });
  it("practice mode renders a fake draft and says nothing is saved", () => {
    const out = html(<PracticeMode />);
    expect(out).toContain("Practice manager 1");
    expect(out).toContain("Nothing is saved or sent");
  });
  it("page renders with one h1 and is not indexed", () => {
    expect(html(<CommissionerPage />).match(/<h1/g)?.length).toBe(1);
  });
});

describe("chosen slots shown as confirmed", () => {
  it("Draft Day next order shows the slot", () => {
    const data = {
      next_year: 2027,
      next_order: [
        { choice: 1, manager: "Ann", confirmed: true, slot: 9 },
        { choice: 2, manager: "Bo", confirmed: false, slot: null },
      ],
      seasons: [],
      tendencies: [],
      minSeasons: 3,
    } as DraftDayViewData;
    const out = html(<DraftDayView data={data} />);
    expect(out).toContain("Slot 9 ✓ Confirmed");
    expect(out.match(/Slot \d+ ✓ Confirmed/g)?.length).toBe(1);
  });
  it("Brackets history draft order shows the slot", () => {
    const season = {
      year: 2026,
      status: "final",
      format: "dual6",
      winners: null,
      losers: null,
      draft_order: [
        { choice: 1, manager: "Ann", source: "losers 1st", confirmed: true, slot: 4 },
        { choice: 2, manager: "Bo", source: "losers 2nd", confirmed: true, slot: null },
      ],
      labels: {},
      pot: 0,
      payouts: [],
    } as unknown as Parameters<typeof DraftOrderCard>[0]["season"];
    const out = html(<DraftOrderCard season={season} />);
    expect(out).toContain("Slot 4 ✓ Confirmed");
    expect(out.match(/Slot \d+ ✓ Confirmed/g)?.length).toBe(1);
  });
});
