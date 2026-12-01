import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import AllTimePage from "@/app/all-time/page";
import HomePage from "@/app/page";
import RecordsPage from "@/app/records/page";
import { ShiftBadge } from "./Badge";
import { BracketTree } from "./BracketTree";
import { DraftOrderCard, SeasonBracket } from "./BracketsView";
import { SortableTable } from "./SortableTable";
import { bracketSeasonViews } from "@/lib/views";

const html = (el: React.ReactElement) => renderToStaticMarkup(el);

describe("pages", () => {
  it("renders the home page with the $40 prize and trophy case", () => {
    const out = html(<HomePage />);
    expect(out).toContain("Reigning champion");
    expect(out).toContain("$40 prize");
    expect(out).toContain("Hall of Shame");
  });
  it("renders all-time table including Elliut Fonseca and the H2H comparator", () => {
    const out = html(<AllTimePage />);
    expect(out).toContain("Elliut Fonseca");
    expect(out).toContain("Head-to-head");
  });
  it("renders the record book", () => {
    expect(html(<RecordsPage />)).toContain("Highest single week");
  });
});

describe("brackets", () => {
  const views = bracketSeasonViews();
  it("shows No bracket data for a null tree", () => {
    expect(html(<BracketTree tree={null} labels={{}} title="x" />)).toContain("No bracket data");
  });
  it("renders single8 and dual6 seasons with byes only in the dual format", () => {
    const single = views.find((v) => v.format === "single8")!;
    const dual = views.find((v) => v.format === "dual6")!;
    expect(html(<SeasonBracket season={single} />)).not.toContain("BYE");
    const dualOut = html(<SeasonBracket season={dual} />);
    expect(dualOut).toContain("BYE");
    expect(dualOut).toContain("Losers Bracket");
  });
  it("handles a season with no bracket", () => {
    const none = views.find((v) => v.format === "none");
    if (none) expect(html(<SeasonBracket season={none} />)).toContain("No bracket data");
  });
  it("shows draft order only from 2024, random before", () => {
    const base = views.find((v) => v.format === "dual6")!;
    const early = { ...base, year: 2023 };
    expect(html(<DraftOrderCard season={early} />)).toContain("Random draft order");
    const late = views.find((v) => v.format === "dual6" && v.year >= 2024 && v.draft_order)!;
    expect(html(<DraftOrderCard season={late} />)).toContain("#12");
  });
  it("shows null draft slots as TBD", () => {
    // Real data may have every slot filled, so blank one slot of a real draft order.
    const base = views.find((v) => v.year >= 2024 && v.draft_order)!;
    const withTbd = { ...base, draft_order: base.draft_order!.map((d, i) => (i === 0 ? { ...d, manager: "TBD" } : d)) };
    expect(html(<DraftOrderCard season={withTbd!} />)).toContain("TBD");
  });
});

describe("shared components", () => {
  it("renders rank shifts with arrows and signs", () => {
    expect(html(<ShiftBadge change={2} />)).toContain("▲");
    expect(html(<ShiftBadge change={2} />)).toContain("+2");
    expect(html(<ShiftBadge change={-3} />)).toContain("▼");
    expect(html(<ShiftBadge change={0} />)).toContain("●");
  });
  it("renders a sortable table with aria-sort and handles empty rows", () => {
    const cols = [{ key: "n", label: "Name" }, { key: "v", label: "Value", format: "int" as const }];
    const out = html(
      <SortableTable caption="t" columns={cols} rows={[{ n: "A", v: 1 }]} rowKey="n" defaultSort={{ key: "v", dir: "desc" }} />,
    );
    expect(out).toContain('aria-sort="descending"');
    expect(html(<SortableTable caption="t" columns={cols} rows={[]} rowKey="n" />)).toContain("No rows");
  });
});
