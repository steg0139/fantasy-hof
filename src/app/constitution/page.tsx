import { PageHeading } from "@/components/Card";
import { Constitution, potRows } from "@/components/Constitution";
import { ScoringEras } from "@/components/ScoringEras";
import { getBracketsFile, getLegacyOverrides, getRecordsFile, getRulesFile, getSeasons } from "@/lib/data";
import type { BracketFormat } from "@/lib/types";

export const metadata = { title: "Constitution | Fantasy Football Hall of Fame" };

export default function ConstitutionPage() {
  const rules = getRulesFile();
  const formats: Record<string, BracketFormat> = Object.fromEntries(
    Object.entries(getBracketsFile().brackets).map(([y, b]) => [y, b.format]),
  );
  return (
    <div className="space-y-6">
      <PageHeading
        title="League Constitution"
        subtitle="The league's rules and how this site computes its numbers. Generated from the data, so it always matches the pages."
      />
      <Constitution
        rules={rules}
        pots={potRows(getLegacyOverrides().seasons)}
        formats={formats}
        currentYear={rules.meta.current_year}
      />
      <ScoringEras seasons={getSeasons()} levels={getRecordsFile().records.season_levels} />
    </div>
  );
}
