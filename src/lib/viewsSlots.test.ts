import { describe, expect, it, vi } from "vitest";
import * as data from "@/lib/data";
import { bracketSeasonViews } from "@/lib/views";

vi.mock("@/lib/data", async (importOriginal) => {
  const orig = await importOriginal<typeof import("@/lib/data")>();
  return { ...orig, getDraftSelections: vi.fn(orig.getDraftSelections) };
});

describe("bracketSeasonViews draft slots", () => {
  it("attaches a chosen slot to the matching choice of the draft that follows the season", () => {
    const base = bracketSeasonViews().find((v) => v.draft_order?.length === 12)!;
    vi.mocked(data.getDraftSelections).mockReturnValue({
      seasons: {
        [String(base.year + 1)]: {
          picks: [{ choice: 2, manager: "x", slot: 7, picked_at: "2027-01-01T00:00:00Z" }],
        },
      },
    });
    const view = bracketSeasonViews().find((v) => v.year === base.year)!;
    expect(view.draft_order!.find((d) => d.choice === 2)?.slot).toBe(7);
    expect(view.draft_order!.find((d) => d.choice === 1)?.slot).toBeNull();
  });
});
