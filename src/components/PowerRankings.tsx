import { ManagerLink } from "./ManagerLink";
import Link from "next/link";
import type { ReactNode } from "react";
import { displayName } from "@/lib/data";
import { formatPct, formatRecord, formatScore, formatUpdated, ordinal } from "@/lib/format";
import { formatOdds } from "@/lib/selectors";
import type {
  PlayoffPowerRankings,
  PowerHistoryEntry,
  PowerRankingRow,
  PowerRankingsFile,
  PredictedGame,
  PredictionsFile,
  PredictionTeam,
} from "@/lib/types";
import { Badge, ShiftBadge } from "./Badge";
import { Card, EmptyState } from "./Card";

function Change({ row }: { row: PowerRankingRow }) {
  if (row.change == null) {
    return (
      <Badge tone="flat">
        <span aria-hidden="true">–</span>
        <span className="sr-only">no earlier ranking</span>
      </Badge>
    );
  }
  return <ShiftBadge change={row.change} />;
}

/** A horizontally scrolling table region that keyboard users can focus and scroll. */
function ScrollTable({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className="-mx-4 overflow-x-auto px-4 focus:outline-2 focus:outline-amber-400 sm:mx-0 sm:px-0">
      {children}
    </div>
  );
}

const pct = (n: number) => `${Math.round(n * 100)}%`;

export function AsOf({ iso, season, week }: { iso: string; season: number; week: number }) {
  return (
    <p className="text-sm text-slate-300">
      {season} · after week {week} · updated <time dateTime={iso}>{formatUpdated(iso)}</time>
    </p>
  );
}

function RankRows({ rows, formWeeks, label, perGame }: {
  rows: (PowerRankingRow & { points_per_game?: number })[]; formWeeks: number; label: string; perGame?: boolean;
}) {
  return (
    <ol className="mt-3 divide-y divide-slate-800" aria-label={label}>
      {rows.map((r) => (
        <li key={r.team_id} className="py-3 first:pt-0 last:pb-0">
          <div className="flex items-start gap-3">
            <span className="w-8 shrink-0 text-2xl font-bold tabular-nums text-amber-300" aria-hidden="true">
              {r.rank}
            </span>
            <div className="min-w-0 flex-1">
              <h3 className="font-semibold text-slate-50">
                <span className="sr-only">Rank {r.rank}: </span>
                <ManagerLink id={r.manager} />
              </h3>
              <p className="break-words text-sm text-slate-300">{r.team_name}</p>
            </div>
            <div className="shrink-0 text-right">
              <p className="text-lg font-bold tabular-nums text-slate-100">
                {formatScore(r.score)}
                <span className="sr-only"> points out of 100</span>
              </p>
              <Change row={r} />
            </div>
          </div>
          <p className="mt-1 text-sm text-slate-200 sm:ml-11">{r.reason}</p>
          <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-slate-300 sm:ml-11 sm:grid-cols-4">
            <div className="flex justify-between gap-2 sm:block">
              <dt>{perGame ? "Points per game" : "Points for"}</dt>
              <dd className="tabular-nums text-slate-100">
                {formatScore(perGame && r.points_per_game != null ? r.points_per_game : r.points_for)}
              </dd>
            </div>
            <div className="flex justify-between gap-2 sm:block">
              <dt>All-play</dt>
              <dd className="tabular-nums text-slate-100">
                {formatRecord(r.all_play.wins, r.all_play.losses, r.all_play.ties)} ({formatPct(r.all_play.pct)})
              </dd>
            </div>
            <div className="flex justify-between gap-2 sm:block">
              <dt>Last {formWeeks} avg</dt>
              <dd className="tabular-nums text-slate-100">{formatScore(r.recent_form.average)}</dd>
            </div>
            <div className="flex justify-between gap-2 sm:block">
              <dt>Record</dt>
              <dd className="tabular-nums text-slate-100">
                {formatRecord(r.record.wins, r.record.losses, r.record.ties)} ({formatPct(r.win_pct)})
              </dd>
            </div>
          </dl>
        </li>
      ))}
    </ol>
  );
}
/** The regular-season ranking. Once the regular season is over it is frozen and labelled as the final one. */
export function RankingsList({ file, updatedAt }: { file: PowerRankingsFile; updatedAt: string }) {
  const title = file.regular_season_final
    ? `Final regular-season power rankings (week ${file.week})`
    : `Power rankings after week ${file.week}`;
  return (
    <Card title={title}>
      <AsOf iso={updatedAt} season={file.season!} week={file.week!} />
      {file.regular_season_final ? (
        <p className="mt-1 text-sm text-slate-300">
          Frozen at the end of the regular season. Playoff games do not change this ranking.
        </p>
      ) : null}
      <RankRows rows={file.rankings} formWeeks={file.formula.form_weeks} label="Power rankings" />
    </Card>
  );
}
// ---------------------------------------------------------------- playoff power rankings
const roundName = (round: number | null) => (round ? `playoff round ${round}` : "the playoffs");
/** Playoff power rankings for the teams still playing, with the eliminated teams and their finish. */
export function PlayoffRankingsList({ file, season, updatedAt }: {
  file: PlayoffPowerRankings; season: number; updatedAt: string;
}) {
  return (
    <Card title={file.complete ? `Playoffs over (week ${file.week})` : `Playoff power rankings after week ${file.week}`}>
      <AsOf iso={updatedAt} season={season} week={file.week!} />
      {file.complete ? (
        <p className="mt-1 text-sm text-slate-300">Every playoff game is final. Teams are listed by finish.</p>
      ) : (
        <>
          <p className="mt-1 text-sm text-slate-300">
            After {roundName(file.round)}. Only the {file.rankings.length} teams still playing are ranked
            {file.next_week ? `; the next update follows week ${file.next_week}` : ""}.
          </p>
          <RankRows rows={file.rankings} formWeeks={file.formula.form_weeks} label="Playoff power rankings" perGame />
        </>
      )}
      {file.eliminated.length > 0 ? (
        <section aria-labelledby="eliminated-heading" className="mt-4">
          <h3 id="eliminated-heading" className="mb-2 font-semibold text-slate-100">
            {file.complete ? "Final places" : "Eliminated"}
          </h3>
          <ScrollTable label={file.complete ? "Final places" : "Eliminated teams"}>
            <table className="w-full text-sm">
              <caption className="sr-only">{file.complete ? "Final places" : "Eliminated teams and their finish"}</caption>
              <thead className="text-left text-slate-300">
                <tr>
                  <th scope="col" className="py-1 pr-2">Finish</th>
                  <th scope="col" className="py-1 pr-2">Manager</th>
                  <th scope="col" className="px-2 py-1 text-right">Week</th>
                  <th scope="col" className="py-1 pl-2 text-right">Record</th>
                </tr>
              </thead>
              <tbody>
                {file.eliminated.map((e) => (
                  <tr key={e.team_id} className="border-t border-slate-800">
                    <td className="py-1.5 pr-2 tabular-nums">{ordinal(e.finish)}</td>
                    <th scope="row" className="py-1.5 pr-2 text-left font-medium text-slate-100">
                      <ManagerLink id={e.manager} />
                    </th>
                    <td className="px-2 py-1.5 text-right tabular-nums">{e.eliminated_week}</td>
                    <td className="py-1.5 pl-2 text-right tabular-nums">
                      {formatRecord(e.record.wins, e.record.losses, e.record.ties)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollTable>
          <p className="mt-2 text-xs text-slate-400">
            Finish is the overall place: 1st-6th from the Winners Bracket, 7th-12th from the Losers Bracket.
          </p>
        </section>
      ) : null}
    </Card>
  );
}
/** Playoff rank by week, next to the regular-season history. "out" marks a week after the team was eliminated. */
export function PlayoffRankMovement({ file, history }: { file: PlayoffPowerRankings; history: PowerHistoryEntry[] }) {
  const weeks = history.filter((h) => file.week == null || h.week <= file.week);
  if (weeks.length === 0) return null;
  const rankAt = new Map(weeks.map((h) => [h.week, new Map(h.teams.map((t) => [t.team_id, t.rank]))]));
  const out = new Map(file.eliminated.map((e) => [e.team_id, e.eliminated_week]));
  const order = [...file.rankings.map((r) => ({ team_id: r.team_id, manager: r.manager })),
    ...file.eliminated.map((e) => ({ team_id: e.team_id, manager: e.manager }))];
  return (
    <Card title="Playoff rank movement">
      <p className="mb-3 text-sm text-slate-300">
        Rank among the teams still playing after each playoff week. A dash means the team was not ranked that week.
      </p>
      <ScrollTable label="Playoff power rank by week">
        <table className="w-full text-sm">
          <caption className="sr-only">Playoff power rank by week</caption>
          <thead className="text-left text-slate-300">
            <tr>
              <th scope="col" className="sticky left-0 bg-slate-900 py-1 pr-3">Manager</th>
              {weeks.map((h) => (
                <th key={h.week} scope="col" className="px-2 py-1 text-right tabular-nums">Wk {h.week}</th>
              ))}
              {file.eliminated.length > 0 ? <th scope="col" className="px-2 py-1 text-right">Out</th> : null}
            </tr>
          </thead>
          <tbody>
            {order.map((r) => (
              <tr key={r.team_id} className="border-t border-slate-800">
                <th scope="row" className="sticky left-0 bg-slate-900 py-1.5 pr-3 text-left font-medium text-slate-100">
                  <ManagerLink id={r.manager} />
                </th>
                {weeks.map((h) => (
                  <td key={h.week} className="px-2 py-1.5 text-right tabular-nums">
                    {rankAt.get(h.week)?.get(r.team_id) ?? "–"}
                  </td>
                ))}
                {file.eliminated.length > 0 ? (
                  <td className="px-2 py-1.5 text-right tabular-nums">{out.has(r.team_id) ? `wk ${out.get(r.team_id)}` : ""}</td>
                ) : null}
              </tr>
            ))}
          </tbody>
        </table>
      </ScrollTable>
    </Card>
  );
}
export function PlayoffFormulaCard({ file }: { file: PlayoffPowerRankings }) {
  const w = file.formula.weights;
  return (
    <Card title="How the playoff score works">
      <ul className="list-disc space-y-1 pl-5 text-sm text-slate-200">
        <li>
          {pct(w.points_for)} points per game, regular season and playoff games together. Per game, so a first-round bye
          (seeds 1, 2, 7 and 8) does not count against a team.
        </li>
        <li>
          {pct(w.all_play)} all-play record: every week each team is compared with every other team that played that week
          (all 12 in the regular season, only the teams with a bracket game in a playoff week).
        </li>
        <li>{pct(w.recent_form)} recent form: average of the team&apos;s last {file.formula.form_weeks} played weeks (a bye is skipped).</li>
        <li>{pct(w.win_pct)} win percentage, playoff games included.</li>
      </ul>
      <p className="mt-2 text-sm text-slate-300">
        The weights match the regular-season ranking, so the two are comparable. Each part is scaled across the teams
        still playing (min-max) before weighting, so the score runs from 0 to 100 within the field. Only games that count
        in the league&apos;s brackets are used: byes are not games, and ESPN&apos;s second week of a 5th/6th place pair is
        ignored. A team leaves the ranking once it has no bracket game left and is listed with its finish. The arrow
        compares with the previous playoff week, or with the final regular-season ranking for the first playoff week,
        among the teams still playing.
      </p>
    </Card>
  );
}
/** Shown at the end of the regular season until the first playoff week is complete. */
export function PlayoffRankingsPending({ file }: { file: PlayoffPowerRankings }) {
  return (
    <Card title="Playoff power rankings">
      <p className="text-sm text-slate-300">
        Playoff power rankings appear after the first playoff week{file.next_week ? ` (week ${file.next_week})` : ""} is
        complete and update after each playoff week for the teams still playing.
      </p>
    </Card>
  );
}
export function RankMovement({ file, history }: { file: PowerRankingsFile; history: PowerHistoryEntry[] }) {
  const weeks = history.filter((h) => h.week <= file.week!);
  const rankAt = new Map(weeks.map((h) => [h.week, new Map(h.teams.map((t) => [t.team_id, t.rank]))]));
  return (
    <Card title={file.regular_season_final ? "Regular-season rank movement" : "Rank movement"}>
      {weeks.length < 2 ? (
        <p className="mb-3 text-sm text-slate-300">
          Rankings history starts with week {weeks[0]?.week ?? file.week}. Movement shows up after the next completed
          week.
        </p>
      ) : null}
      <ScrollTable label="Power rank by week">
        <table className="w-full text-sm">
          <caption className="sr-only">Power rank by week</caption>
          <thead className="text-left text-slate-300">
            <tr>
              <th scope="col" className="sticky left-0 bg-slate-900 py-1 pr-3">Manager</th>
              {weeks.map((h) => (
                <th key={h.week} scope="col" className="px-2 py-1 text-right tabular-nums">
                  Wk {h.week}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {file.rankings.map((r) => (
              <tr key={r.team_id} className="border-t border-slate-800">
                <th scope="row" className="sticky left-0 bg-slate-900 py-1.5 pr-3 text-left font-medium text-slate-100">
                  <ManagerLink id={r.manager} />
                </th>
                {weeks.map((h) => (
                  <td key={h.week} className="px-2 py-1.5 text-right tabular-nums">
                    {rankAt.get(h.week)?.get(r.team_id) ?? "–"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </ScrollTable>
    </Card>
  );
}

export function FormulaCard({ file }: { file: PowerRankingsFile }) {
  const w = file.formula.weights;
  return (
    <Card title="How the score works">
      <ul className="list-disc space-y-1 pl-5 text-sm text-slate-200">
        <li>{pct(w.points_for)} season points for (regular season).</li>
        <li>{pct(w.all_play)} all-play record: each team&apos;s record if it had played every other team every week.</li>
        <li>{pct(w.recent_form)} recent form: average points over the last {file.formula.form_weeks} completed weeks.</li>
        <li>{pct(w.win_pct)} actual win percentage.</li>
      </ul>
      <p className="mt-2 text-sm text-slate-300">
        Each part is scaled across the 12 teams for that week (min-max: the best team gets 1, the worst 0, the rest in
        proportion) before weighting, so the score runs from 0 to 100. Rankings use completed weeks only and update
        after each one. The arrow compares with the previous stored week.
      </p>
    </Card>
  );
}

/** Trophy Room top 3: the playoff ranking during the playoffs, otherwise the regular-season one. */
export function PowerRankingsSnippet({ file, updatedAt }: { file: PowerRankingsFile; updatedAt: string }) {
  const playoff = file.playoffs?.started && file.playoffs.rankings.length > 0 ? file.playoffs : null;
  const rows = playoff ? playoff.rankings : file.rankings;
  const title = playoff ? "Playoff power rankings" : file.regular_season_final ? "Final regular-season power rankings" : "Power rankings";
  return (
    <Card title={title}>
      <AsOf iso={updatedAt} season={file.season!} week={playoff ? playoff.week! : file.week!} />
      {playoff ? <p className="mt-1 text-sm text-slate-300">Teams still in the playoffs.</p> : null}
      <ol className="mt-3 space-y-2" aria-label={playoff ? "Top 3 playoff power rankings" : "Top 3 power rankings"}>
        {rows.slice(0, 3).map((r) => (
          <li key={r.team_id} className="flex items-start gap-3 rounded-lg bg-slate-950/50 p-3">
            <span className="w-6 shrink-0 text-xl font-bold tabular-nums text-amber-300" aria-hidden="true">{r.rank}</span>
            <span className="min-w-0 flex-1">
              <span className="font-semibold text-slate-50">
                <span className="sr-only">Rank {r.rank}: </span>
                <ManagerLink id={r.manager} />
              </span>
              <span className="block text-sm text-slate-300">{r.reason}</span>
            </span>
            <span className="shrink-0 tabular-nums text-slate-100">{formatScore(r.score)}</span>
          </li>
        ))}
      </ol>
      <Link
        href="/power-rankings"
        className="mt-3 inline-flex min-h-11 items-center font-medium text-amber-300 underline underline-offset-4 hover:text-amber-200"
      >
        {playoff ? "Full playoff and regular-season power rankings" : "Full power rankings and playoff odds"}
      </Link>
    </Card>
  );
}
// ---------------------------------------------------------------- predictions

const GAME_LABEL: Record<string, string> = {
  "W-R1": "Winners round 1",
  "W-R2": "Winners semifinal",
  "W-PLACE-5": "Winners 5th place game",
  "W-FINAL": "Championship",
  "W-PLACE-3": "Winners 3rd place game",
  "L-R1": "Losers round 1",
  "L-R2": "Losers semifinal",
  "L-PLACE-5": "Losers 5th place game (11th/12th)",
  "L-FINAL": "Losers final",
  "L-PLACE-3": "Losers 3rd place game (9th/10th)",
};
const gameLabel = (id: string) => GAME_LABEL[id] ?? GAME_LABEL[id.split("-").slice(0, 2).join("-")] ?? id;

function OddsTable({ file }: { file: PredictionsFile }) {
  const byId = new Map(file.teams.map((t) => [t.team_id, t]));
  const rows = file.most_likely!.seeds.map((id) => byId.get(id)!).filter(Boolean);
  return (
    <Card title="Playoff and title odds">
      <p className="mb-3 text-sm text-slate-300">
        Ordered by projected seed. Projected record is the average of {file.simulations.toLocaleString("en-US")} simulated
        seasons, rounded.
      </p>
      <ScrollTable label="Playoff and title odds">
        <table className="w-full text-sm">
          <caption className="sr-only">Playoff and title odds by team</caption>
          <thead className="text-left text-slate-300">
            <tr>
              <th scope="col" className="py-1 pr-2">#</th>
              <th scope="col" className="sticky left-0 bg-slate-900 py-1 pr-2">Manager</th>
              <th scope="col" className="px-2 py-1 text-right">Proj.</th>
              <th scope="col" className="px-2 py-1 text-right">Winners Bracket</th>
              <th scope="col" className="px-2 py-1 text-right">Bye</th>
              <th scope="col" className="px-2 py-1 text-right">Title</th>
              <th scope="col" className="py-1 pl-2 text-right">Losers champ</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((t, i) => (
              <tr key={t.team_id} className={`border-t ${i === 6 ? "border-amber-400/60" : "border-slate-800"}`}>
                <td className="py-1.5 pr-2 tabular-nums text-slate-300">{i + 1}</td>
                <th scope="row" className="sticky left-0 bg-slate-900 py-1.5 pr-2 text-left font-medium text-slate-100">
                  <ManagerLink id={t.manager} />
                </th>
                <td className="px-2 py-1.5 whitespace-nowrap text-right tabular-nums">
                  {formatRecord(t.projected_record.wins, t.projected_record.losses)}
                </td>
                <td className="px-2 py-1.5 text-right tabular-nums">{formatOdds(t.winners_bracket_odds)}</td>
                <td className="px-2 py-1.5 text-right tabular-nums">{formatOdds(t.bye_odds)}</td>
                <td className="px-2 py-1.5 text-right font-semibold tabular-nums text-amber-300">{formatOdds(t.champion_odds)}</td>
                <td className="py-1.5 pl-2 text-right tabular-nums">{formatOdds(t.losers_champion_odds)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </ScrollTable>
      <p className="mt-2 text-xs text-slate-400">The line marks the Winners Bracket cutoff (top 6).</p>
    </Card>
  );
}

function GridTable({ title, label, note, teams, values, order }: {
  title: string; label: string; note: string; teams: PredictionTeam[]; values: (t: PredictionTeam) => number[];
  order: number[];
}) {
  const byId = new Map(teams.map((t) => [t.team_id, t]));
  const rows = order.map((id) => byId.get(id)!).filter(Boolean);
  const cols = Array.from({ length: values(rows[0]).length }, (_, i) => i + 1);
  return (
    <Card title={title}>
      <p className="mb-3 text-sm text-slate-300">{note}</p>
      <ScrollTable label={title}>
        <table className="w-full text-xs">
          <caption className="sr-only">{label}</caption>
          <thead className="text-slate-300">
            <tr>
              <th scope="col" className="sticky left-0 bg-slate-900 py-1 pr-2 text-left">Manager</th>
              {cols.map((c) => (
                <th key={c} scope="col" className="px-1.5 py-1 text-right tabular-nums">{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.team_id} className="border-t border-slate-800">
                <th scope="row" className="sticky left-0 whitespace-nowrap bg-slate-900 py-1.5 pr-2 text-left font-medium text-slate-100">
                  <ManagerLink id={t.manager} />
                </th>
                {values(t).map((p, i) => (
                  <td key={i} className={`px-1.5 py-1.5 text-right tabular-nums ${p >= 0.5 ? "font-semibold text-amber-300" : p > 0 ? "text-slate-200" : "text-slate-500"}`}>
                    {formatOdds(p)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </ScrollTable>
    </Card>
  );
}

function GameRow({ g, seedOf, nameOf }: { g: PredictedGame; seedOf: Map<number, number>; nameOf: (id: number) => string }) {
  const winProb = g.winner === g.top ? g.top_win_prob : 1 - g.top_win_prob;
  return (
    <li className="rounded-lg bg-slate-950/50 p-3">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
        {gameLabel(g.id)} · week {g.week}
      </p>
      <p className="mt-1 text-slate-100">
        <span className="tabular-nums text-slate-400">({seedOf.get(g.top)})</span> {nameOf(g.top)}{" "}
        <span className="text-slate-400">vs</span>{" "}
        <span className="tabular-nums text-slate-400">({seedOf.get(g.bottom)})</span> {nameOf(g.bottom)}
      </p>
      <p className="text-sm text-amber-300">
        {g.known ? `Final: ${nameOf(g.winner)} won` : `${nameOf(g.winner)} favored, ${formatOdds(winProb)} to win`}
      </p>
    </li>
  );
}

function LikelyBracket({ file }: { file: PredictionsFile }) {
  const ml = file.most_likely!;
  const byId = new Map(file.teams.map((t) => [t.team_id, t]));
  const nameOf = (id: number) => displayName(byId.get(id)?.manager);
  const seedOf = new Map(ml.seeds.map((id, i) => [id, i + 1]));
  const part = (prefix: string) => ml.games.filter((g) => g.id.startsWith(prefix));
  return (
    <Card title="Most likely bracket">
      <p className="mb-3 text-sm text-slate-300">
        Seeds by average simulated finish; each game goes to the team with the better chance to win it.
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        {([["W-", "Winners Bracket", 0], ["L-", "Losers Bracket", 6]] as const).map(([prefix, title, off]) => (
          <section key={prefix} aria-label={title}>
            <h3 className="mb-2 font-semibold text-slate-100">{title}</h3>
            <p className="mb-2 text-sm text-slate-300">
              Byes: ({off + 1}) {nameOf(ml.seeds[off])}, ({off + 2}) {nameOf(ml.seeds[off + 1])}
            </p>
            <ul className="space-y-2">
              {part(prefix).map((g) => (
                <GameRow key={g.id} g={g} seedOf={seedOf} nameOf={nameOf} />
              ))}
            </ul>
            <p className="mt-2 text-sm text-slate-200">
              Finish: {(prefix === "W-" ? ml.winners_places : ml.losers_places).map((id, i) => `${ordinal(i + 1)} ${nameOf(id)}`).join(", ")}
            </p>
          </section>
        ))}
      </div>
      <p className="mt-3 text-sm text-slate-200">
        Draft order from this bracket: {ml.draft_order.map((id, i) => `${i + 1}. ${nameOf(id)}`).join(", ")}
      </p>
    </Card>
  );
}

function ModelNotes({ file }: { file: PredictionsFile }) {
  const m = file.model!;
  return (
    <Card title="About the predictions">
      <ul className="list-disc space-y-1 pl-5 text-sm text-slate-200">
        <li>
          {file.simulations.toLocaleString("en-US")} simulations of the {file.remaining_games} remaining regular-season
          games and both playoff brackets, with the league&apos;s rules (byes for seeds 1, 2, 7 and 8, reseeding,
          placement games, the 2026 draft pick rule). Seeds use best record, then points for.
        </li>
        <li>
          Each team&apos;s weekly score is drawn from a normal distribution with its own average and spread. Recent weeks
          count more: a score from {m.half_life_weeks} weeks ago counts half as much as this week&apos;s.
        </li>
        <li>
          {m.espn_projection.used
            ? `ESPN's projected points are blended in (${Math.round(m.espn_projection.weight * 100)}%) for week ${m.espn_projection.weeks.join(", ")}, the only week ESPN projects.`
            : "ESPN projections were not available, so none are used."}
        </li>
        <li>Games that are final use the real result. Games in progress are simulated from scratch.</li>
        <li>The model knows nothing about injuries, byes, trades or player news, so treat the odds as rough.</li>
      </ul>
    </Card>
  );
}

function FinalResults({ file }: { file: PredictionsFile }) {
  return (
    <Card title={`${file.season} final results`}>
      <p className="mb-3 text-sm text-slate-300">The season is over, so these are the real results instead of odds.</p>
      <ScrollTable label="Final results">
        <table className="w-full text-sm">
          <caption className="sr-only">Final results</caption>
          <thead className="text-left text-slate-300">
            <tr>
              <th scope="col" className="py-1 pr-2">Finish</th>
              <th scope="col" className="py-1 pr-2">Manager</th>
              <th scope="col" className="px-2 py-1 text-right">Record</th>
              <th scope="col" className="py-1 pl-2 text-right">Next draft</th>
            </tr>
          </thead>
          <tbody>
            {file.final.map((r) => (
              <tr key={r.team_id} className="border-t border-slate-800">
                <td className="py-1.5 pr-2 tabular-nums">{ordinal(r.final_rank)}</td>
                <th scope="row" className="py-1.5 pr-2 text-left font-medium text-slate-100"><ManagerLink id={r.manager} /></th>
                <td className="px-2 py-1.5 text-right tabular-nums">{formatRecord(r.wins, r.losses, r.ties)}</td>
                <td className="py-1.5 pl-2 text-right tabular-nums">{r.draft_choice ?? "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </ScrollTable>
    </Card>
  );
}

export function PredictionsSection({ file, updatedAt }: { file: PredictionsFile | null; updatedAt: string }) {
  if (!file) return <EmptyState>No predictions yet for this season.</EmptyState>;
  if (file.status === "final") return <FinalResults file={file} />;
  const order = file.most_likely!.seeds;
  const playoffs = file.remaining_games === 0;
  return (
    <>
      <h2 className="text-xl font-bold text-amber-400">{playoffs ? "Playoff predictions" : "Predictions"}</h2>
      <p className="text-sm text-slate-300">
        Updated <time dateTime={updatedAt}>{formatUpdated(updatedAt)}</time>, after week {file.week}.
        {playoffs
          ? " A simulation of the brackets from regular-season scores: finished playoff games use the real result. These are odds, separate from the playoff power rankings above."
          : ""}
      </p>
      <OddsTable file={file} />
      <GridTable
        title={playoffs ? "Final regular-season seeds" : "Projected final standings"}
        label="Chance of each final regular-season seed, 1 to 12"
        note={playoffs
          ? "The regular season is over, so every seed is settled (columns 1 to 12). Seeds 1-6 are in the Winners Bracket."
          : "Chance of finishing the regular season at each seed (columns 1 to 12). Seeds 1-6 make the Winners Bracket."}
        teams={file.teams}
        values={(t) => t.seed_odds}
        order={order}
      />
      <LikelyBracket file={file} />
      <GridTable
        title="Next season draft pick odds"
        label="Chance of each draft choice in next season's draft, 1 to 12"
        note="Chance of each choice in next season's draft (column 1 is the first pick). Losers Bracket 1st-6th pick 1-6; the Winners Bracket picks 7-12, with the 5th place game winner at 7."
        teams={file.teams}
        values={(t) => t.draft_odds}
        order={file.most_likely!.draft_order}
      />
      <ModelNotes file={file} />
    </>
  );
}
