"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { AwardsList, type AwardsRows } from "./AwardsList";
import { Card, EmptyState } from "./Card";
import { yearOptions } from "./SeasonSelect";

export interface AwardsWeekView {
  week: number;
  is_playoff: boolean;
  awards: AwardsRows;
}
export interface AwardsSeasonView {
  year: number;
  weeks: AwardsWeekView[];
}

const SELECT = "min-h-11 rounded-md border border-slate-600 bg-slate-900 px-3 py-1.5 text-slate-100";

/** Season and week pickers (?season=&week=) over the six weekly awards. Render inside <Suspense>. */
export function AwardsView({ seasons }: { seasons: AwardsSeasonView[] }) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const withWeeks = seasons.filter((s) => s.weeks.length > 0);
  if (withWeeks.length === 0) return <EmptyState>No weekly awards yet.</EmptyState>;
  const years = withWeeks.map((s) => String(s.year));
  const latest = String(Math.max(...withWeeks.map((s) => s.year)));
  const rawYear = params.get("season");
  const year = rawYear && years.includes(rawYear) ? rawYear : latest;
  const season = withWeeks.find((s) => String(s.year) === year) ?? withWeeks[0];
  const lastWeek = season.weeks[season.weeks.length - 1].week;
  const rawWeek = params.get("week");
  const week = season.weeks.find((w) => String(w.week) === rawWeek) ?? season.weeks[season.weeks.length - 1];
  const go = (y: string, w?: number) =>
    router.replace(`${pathname}?season=${y}${w ? `&week=${w}` : ""}`, { scroll: false });
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div className="flex items-center gap-2">
          <label htmlFor="awards-season" className="text-sm font-medium text-slate-300">
            Season
          </label>
          <select id="awards-season" value={year} onChange={(e) => go(e.target.value)} className={SELECT}>
            {yearOptions(withWeeks.map((s) => s.year)).map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="awards-week" className="text-sm font-medium text-slate-300">
            Week
          </label>
          <select
            id="awards-week"
            value={String(week.week)}
            onChange={(e) => go(year, Number(e.target.value))}
            className={SELECT}
          >
            {season.weeks.map((w) => (
              <option key={w.week} value={w.week}>
                {w.week === lastWeek && w.week === week.week ? `Week ${w.week} (latest)` : `Week ${w.week}`}
                {w.is_playoff ? " · playoffs" : ""}
              </option>
            ))}
          </select>
        </div>
      </div>
      <Card title={`${season.year} week ${week.week}${week.is_playoff ? " (playoffs)" : ""} awards`}>
        <AwardsList awards={week.awards} />
      </Card>
      <Card title={`${season.year} award archive`}>
        <p className="mb-3 text-sm text-slate-300">Every week of the season. Pick a week to open its awards.</p>
        <ul className="flex flex-wrap gap-2">
          {season.weeks.map((w) => (
            <li key={w.week}>
              <button
                type="button"
                onClick={() => go(year, w.week)}
                aria-pressed={w.week === week.week}
                className={`min-h-11 min-w-11 rounded-md border px-3 text-sm font-medium tabular-nums ${
                  w.week === week.week
                    ? "border-amber-400 bg-amber-400 text-slate-950"
                    : "border-slate-700 text-slate-200 hover:bg-slate-800"
                }`}
              >
                {w.week}
                {w.is_playoff ? <span className="sr-only"> playoffs</span> : null}
              </button>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
