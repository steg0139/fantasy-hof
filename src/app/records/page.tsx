import { ManagerLink } from "@/components/ManagerLink";
import { PageHeading } from "@/components/Card";
import { RecordBook, type RecordItem } from "@/components/RecordBook";
import { ScoringEras } from "@/components/ScoringEras";
import { displayName, getRecordsFile, getSeasons } from "@/lib/data";
import { formatScore } from "@/lib/format";
import type { PctRecordGame, PctRecordSeasonPf, PctRecordWeek, RecordGame, RecordWeek } from "@/lib/types";

export const metadata = { title: "Record Book | Fantasy Football Hall of Fame" };

const playoffTag = (p: boolean) => (p ? " (playoffs)" : "");
const pctText = (p: number) => `${p.toFixed(1)}%`;

const weekDetail = (w: RecordWeek) =>
  `${w.year} Week ${w.week} vs ${displayName(w.opponent)}${playoffTag(w.is_playoff)}`;
const weekKey = (w: RecordWeek) => `${w.year}-${w.week}-${w.manager}`;
const gameKey = (g: RecordGame) => `${g.year}-${g.week}-${g.winner}`;
const gameWho = (g: RecordGame) => (
  <>
    <ManagerLink id={g.winner} /> over <ManagerLink id={g.loser} />
  </>
);
const gameDetail = (g: RecordGame) =>
  `${formatScore(g.winner_score)} to ${formatScore(g.loser_score)}, ${g.year} Week ${g.week}${playoffTag(g.is_playoff)}`;

const rawWeek = (w: RecordWeek): RecordItem => ({
  key: weekKey(w),
  value: formatScore(w.score),
  who: <ManagerLink id={w.manager} />,
  detail: weekDetail(w),
});
const rawGame = (g: RecordGame): RecordItem => ({
  key: gameKey(g),
  value: formatScore(g.margin),
  who: gameWho(g),
  detail: gameDetail(g),
});
const rawPf = (s: { pf: number; manager: string; year: number }): RecordItem => ({
  key: `${s.year}-${s.manager}`,
  value: formatScore(s.pf),
  who: <ManagerLink id={s.manager} />,
  detail: String(s.year),
});
const pctWeek = (w: PctRecordWeek): RecordItem => ({
  key: weekKey(w),
  value: pctText(w.pct),
  who: <ManagerLink id={w.manager} />,
  detail: `${weekDetail(w)}, ${formatScore(w.score)} vs ${formatScore(w.season_avg)} season avg`,
});
const pctGame = (g: PctRecordGame): RecordItem => ({
  key: gameKey(g),
  value: pctText(g.pct),
  who: gameWho(g),
  detail: `${gameDetail(g)}, margin ${formatScore(g.margin)} vs ${formatScore(g.season_avg)} season avg`,
});
const pctPf = (s: PctRecordSeasonPf): RecordItem => ({
  key: `${s.year}-${s.manager}`,
  value: pctText(s.pct),
  who: <ManagerLink id={s.manager} />,
  detail: `${s.year}, ${formatScore(s.pf)} PF, ${formatScore(s.season_avg)} season avg weekly team score`,
});

export default function RecordsPage() {
  const rec = getRecordsFile().records;
  const p = rec.percent;
  return (
    <div className="space-y-6">
      <PageHeading
        title="Record Book"
        subtitle="Percent view is a score or margin as a percent of that season's average weekly team score, so different scoring eras compare fairly."
      />
      <RecordBook
        percent={{
          highest_week: p.highest_week.map(pctWeek),
          lowest_week: p.lowest_week.map(pctWeek),
          biggest_blowout: p.biggest_blowout.map(pctGame),
          highest_season_pf: p.highest_season_pf.map(pctPf),
        }}
        raw={{
          highest_week: rec.highest_week.map(rawWeek),
          lowest_week: rec.lowest_week.map(rawWeek),
          biggest_blowout: rec.biggest_blowout.map(rawGame),
          highest_season_pf: rec.highest_season_pf.map(rawPf),
        }}
        closest={rec.closest_game.map(rawGame)}
      />
      <ScoringEras seasons={getSeasons()} levels={rec.season_levels} />
    </div>
  );
}
