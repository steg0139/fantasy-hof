import type { ReactNode } from "react";
import { allTimeNoteText } from "./AllTimeNote";
import { Card } from "./Card";
import { formatMoney } from "@/lib/format";
import { PAYOUT_LABELS } from "@/lib/views";
import { PAYOUT_CATEGORIES, type BracketFormat, type LegacySeason, type RulesFile } from "@/lib/types";

export interface PotRow {
  year: number;
  teams: number;
  buyIn: number;
  pot: number;
  prizes: { label: string; amount: number }[];
}

/** One row per season from legacy_overrides.json: explicit rules win, otherwise the recorded payouts are summed by category. */
export function potRows(seasons: Record<string, LegacySeason>): PotRow[] {
  return Object.entries(seasons)
    .map(([year, s]) => {
      const amounts: Partial<Record<(typeof PAYOUT_CATEGORIES)[number], number>> = {};
      if (s.rules) {
        for (const c of PAYOUT_CATEGORIES) if (s.rules[c] !== undefined) amounts[c] = s.rules[c];
      } else {
        for (const p of s.payouts ?? []) amounts[p.category] = (amounts[p.category] ?? 0) + p.amount;
      }
      return {
        year: Number(year),
        teams: s.teams,
        buyIn: s.buy_in,
        pot: s.pot,
        prizes: PAYOUT_CATEGORIES.filter((c) => amounts[c] !== undefined).map((c) => ({
          label: PAYOUT_LABELS[c],
          amount: amounts[c] as number,
        })),
      };
    })
    .sort((a, b) => a.year - b.year);
}

/** Consecutive seasons with the same bracket format, for example "2016 to 2022". */
export function formatSpans(formats: Record<string, BracketFormat>): { format: BracketFormat; from: number; to: number }[] {
  const spans: { format: BracketFormat; from: number; to: number }[] = [];
  for (const [y, format] of Object.entries(formats).sort(([a], [b]) => Number(a) - Number(b))) {
    if (format === "none") continue;
    const year = Number(y);
    const last = spans[spans.length - 1];
    if (last && last.format === format && last.to === year - 1) last.to = year;
    else spans.push({ format, from: year, to: year });
  }
  return spans;
}

const span = (from: number, to: number) => (from === to ? `${from}` : `${from} to ${to}`);

function Rule({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <h3 className="font-semibold text-slate-100">{title}</h3>
      <div className="space-y-2 text-slate-300">{children}</div>
    </div>
  );
}

export function Constitution({
  rules,
  pots,
  formats,
  currentYear,
}: {
  rules: RulesFile;
  pots: PotRow[];
  formats: Record<string, BracketFormat>;
  currentYear: number;
}) {
  const d = rules.draft_awards;
  const p = rules.predictions;
  const pr = rules.power_rankings;
  const ppr = rules.playoff_power_rankings;
  const spans = formatSpans(formats);
  const weightText = (ws: Record<string, number>) => Object.entries(ws)
    .map(([k, w]) => `${k.replace(/_/g, " ")} ${Math.round(w * 100)}%`)
    .join(", ");
  const weights = weightText(pr.weights);
  const special = d.special_positions.join(" and ");
  return (
    <div className="space-y-6">
      <nav aria-label="Constitution sections">
        <ul className="flex flex-wrap gap-2 text-sm">
          {[
            ["money", "Money"],
            ["playoffs", "Playoffs and tiebreakers"],
            ["draft-order", "Draft order"],
            ["scoring", "Scoring and records"],
            ["site-rules", "How the site works"],
          ].map(([id, label]) => (
            <li key={id}>
              <a
                href={`#${id}`}
                className="inline-flex min-h-11 items-center rounded-full border border-slate-700 px-4 text-slate-300 hover:bg-slate-800 hover:text-slate-100"
              >
                {label}
              </a>
            </li>
          ))}
        </ul>
      </nav>

      <section id="money" aria-labelledby="money-h" className="scroll-mt-4">
        <Card title={<span id="money-h">Money</span>}>
          <div className="space-y-4">
            <Rule title="Buy-ins, pots and payouts">
              <p>
                Every season sets a buy-in per team. The pot is the buy-in times the number of teams and is paid out by
                the prize list for that season. Seasons before 2020 were played without money.
              </p>
            </Rule>
            <Rule title="Net profit">
              <p>
                Net profit is prizes won minus entry fees paid. Fees count from {rules.records.fee_start_year} on, the
                first season with a buy-in, so earlier seasons add no cost.
              </p>
            </Rule>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">Buy-in, pot and prizes by season</caption>
                <thead>
                  <tr className="border-b border-slate-700 text-slate-300">
                    <th scope="col" className="py-2 pr-3">Season</th>
                    <th scope="col" className="py-2 pr-3">Teams</th>
                    <th scope="col" className="py-2 pr-3">Buy-in</th>
                    <th scope="col" className="py-2 pr-3">Pot</th>
                    <th scope="col" className="py-2">Prizes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {pots.map((r) => (
                    <tr key={r.year} className="align-top">
                      <th scope="row" className="py-2 pr-3 font-semibold text-slate-100">{r.year}</th>
                      <td className="py-2 pr-3 tabular-nums">{r.teams}</td>
                      <td className="py-2 pr-3 tabular-nums">{formatMoney(r.buyIn)}</td>
                      <td className="py-2 pr-3 tabular-nums">{formatMoney(r.pot)}</td>
                      <td className="py-2">
                        {r.prizes.length === 0 ? (
                          <span className="text-slate-300">No prizes</span>
                        ) : (
                          <ul>
                            {r.prizes.map((z) => (
                              <li key={z.label} className="tabular-nums">
                                {z.label}: {formatMoney(z.amount)}
                              </li>
                            ))}
                          </ul>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      </section>

      <section id="playoffs" aria-labelledby="playoffs-h" className="scroll-mt-4">
        <Card title={<span id="playoffs-h">Playoffs and tiebreakers</span>}>
          <div className="space-y-4">
            <Rule title="Bracket formats">
              <ul className="list-disc pl-5">
                {spans.map((s) => (
                  <li key={`${s.format}-${s.from}`}>
                    {span(s.from, s.to)}:{" "}
                    {s.format === "dual6"
                      ? "a 6-team Winners Bracket and a 6-team Losers Bracket. Seeds 1 and 2 (Winners) and 7 and 8 (Losers) get a first-round bye."
                      : "a single 8-team playoff bracket."}
                  </li>
                ))}
              </ul>
            </Rule>
            <Rule title="Placement games">
              <p>
                The two teams that lose in round 1 of either bracket play each other for 5th and 6th place. ESPN
                schedules that pairing for two weeks and only the first game counts. The following week is for
                nothing.
              </p>
            </Rule>
            <Rule title="Regular-season tiebreaker">
              <p>Teams rank by record first (a tie counts as half a win), then by points for, then by team id.</p>
            </Rule>
            <Rule title="Highest week">
              <p>
                The highest single week prize counts every week of the season, regular season and playoffs. In the
                record book a two-week playoff matchup counts each week on its own.
              </p>
            </Rule>
          </div>
        </Card>
      </section>

      <section id="draft-order" aria-labelledby="draft-order-h" className="scroll-mt-4">
        <Card title={<span id="draft-order-h">Draft order</span>}>
          <div className="space-y-4">
            <Rule title="Order by season">
              <ul className="list-disc pl-5">
                <li>Before {rules.draft_order.bracket_first_year}: the draft order was random. Bracket-based draft order started with the {rules.draft_order.bracket_first_year} season (the {rules.draft_order.bracket_first_year + 1} draft).</li>
                <li>
                  From {rules.draft_order.bracket_first_year}: set by the playoff results. Choices 1 to 6 go to the
                  Losers Bracket finishers from 1st to 6th. Choices 7 to 12 go to the Winners Bracket finishers from
                  6th up to the champion, so the champion picks last.
                </li>
                <li>
                  From {rules.draft_order.non_money_pick_first_year}: a playoff game that is not played for money gives
                  its winner the better pick. The Winners 5th and 6th place game pays nothing, so its winner takes
                  choice 7 and its loser choice 8.
                </li>
              </ul>
            </Rule>
            <Rule title="Confirmed and computed">
              <p>
                The Draft Day page marks each choice of the next draft as confirmed (the league has agreed to it) or
                computed (worked out from the bracket by the site). Confirmed choices replace computed ones.
              </p>
            </Rule>
          </div>
        </Card>
      </section>

      <section id="scoring" aria-labelledby="scoring-h" className="scroll-mt-4">
        <Card title={<span id="scoring-h">Scoring and records</span>}>
          <div className="space-y-4">
            <Rule title="Scoring eras">
              <p>
                League scoring has changed over the years. The scoring eras table below lists each stat that changed,
                so raw scores from different seasons are not directly comparable.
              </p>
            </Rule>
            <Rule title="Percent records">
              <p>
                Records can be shown as a percent: a score or margin divided by that season&apos;s average weekly team
                score. This lets seasons with different scoring compare fairly.
              </p>
            </Rule>
            <Rule title="Median scoring">
              <p>
                Median Lab gives every team an extra win or loss each week: the top half of scores gets a win, the
                bottom half a loss. Teams tied across the cutoff share it as half a win and half a loss. It is a what-if
                view and does not change the real standings.
              </p>
            </Rule>
            <Rule title="Record book">
              <p>
                Each record list shows the top {rules.records.top_n}. Single-game records include playoff weeks.
                Season points records use regular-season points of finished seasons.
              </p>
            </Rule>
          </div>
        </Card>
      </section>

      <section id="site-rules" aria-labelledby="site-rules-h" className="scroll-mt-4">
        <Card title={<span id="site-rules-h">How the site works</span>}>
          <div className="space-y-4">
            <Rule title="Draft steals and busts">
              <p>
                Position finish is a player&apos;s rank by season points among players at the same position.
                A steal is a pick from round {d.steal_round} or later (an auction price of {formatMoney(d.steal_price)}{" "}
                or less) who finished in the top {d.steal_finish} at the position. A bust is a pick from rounds 1 to{" "}
                {d.bust_round} (an auction price of {formatMoney(d.bust_price)} or more) who finished below the
                position finish expected from the pick number. Each season lists its top {d.top_n}.
              </p>
              <p>
                {special} follow stricter rules. A steal must be among the last {d.special_late_rank} drafted at the
                position and finish in the top {d.special_steal_top}. A bust must be among the first{" "}
                {d.special_early_rank} drafted and finish in the bottom {d.special_bust_bottom}.
              </p>
            </Rule>
            <Rule title="Waiver gems">
              <p>
                A waiver gem is a player who was added by waiver claim or free agent and was not drafted. His value is
                the points he scored while in a starting slot of the team that added him. Bench and injured reserve
                points do not count. {special} qualify only as the number 1 player at the position, and only once the
                season is final.
              </p>
            </Rule>
            <Rule title="Waiver moves">
              <p>
                A waiver move is a successful add, by waiver claim or as a free agent. Failed, cancelled and pending
                claims, drops, trades and lineup changes do not count. A season is marked not available when ESPN&apos;s
                transaction data looks incomplete.
              </p>
            </Rule>
            <Rule title="Luck index">
              <p>
                Each week a team&apos;s expected wins are its record against every other team that week (all-play).
                Luck is actual wins minus the season sum of expected wins. Positive means luckier than the scores
                deserved.
              </p>
            </Rule>
            <Rule title="Lineup efficiency">
              <p>
                For each team and week the site finds the best lineup the roster allowed under that season&apos;s slot
                rules, including flex and combination slots, and compares it with the lineup started. Players
                with an unknown position are left out of the best lineup, so the best lineup is a lower bound for those
                weeks. Seasons without bench data are marked not available.
              </p>
              <p>
                Playoff weeks are counted separately and never mixed into the regular-season numbers. Only games that
                count in the league&apos;s brackets are used: a team on a bye has no playoff week, and of ESPN&apos;s
                two-week 5th/6th place pair only the first week counts.
              </p>
            </Rule>
            <Rule title="Who counts in all-time stats">
              <p>
                A manager counts in all-time and rivalry stats after {rules.all_time.min_seasons} seasons with a team,
                counting the season in progress. Merged accounts count as one manager.{" "}
                {allTimeNoteText(rules.all_time.min_seasons)} That covers the All-Time page and its head-to-head
                comparison, nemesis and favorite victim, all-time luck, lineup efficiency, waiver moves and median
                tables, draft tendencies and the managers ranking. Single-season results, trophies, weekly awards, the
                record book and draft boards still include everyone, and every manager keeps a profile page.
              </p>
            </Rule>
            <Rule title="Head-to-head">
              <p>
                Every decided game counts, regular season and playoffs. A manager&apos;s nemesis is the opponent with the
                worst record against them and the favorite victim the one with the best, among opponents met at least{" "}
                {rules.head_to_head.min_games} times who also have {rules.all_time.min_seasons} or more seasons. A manager with
                a team this season only gets a nemesis or favorite victim from opponents who also have a team this season
                (even a .500 record can be the nemesis), so these change as members come and go. A former manager picks
                from every qualifying opponent. A manager with no such opponent has no nemesis or favorite victim. The
                head-to-head table on each profile still lists every opponent.
              </p>
            </Rule>
            <Rule title="Power rankings">
              <p>
                The power ranking blends {weights}. Each part is scaled from 0 to 100 across the league ({pr.normalization}).
                Recent form is the last {pr.form_weeks} weeks. Rankings are kept for the current season only and each
                week is saved once and never rewritten. The regular-season ranking stops at the last regular-season week
                and stays frozen.
              </p>
              <p>
                Playoff power rankings update after each completed playoff week and rank only the teams still playing.
                They blend {weightText(ppr.weights)} with the playoffs included: points are {ppr.points} (so a bye does
                not count against a team), all-play compares each team with the teams that played that week, and recent
                form is the last {ppr.form_weeks} weeks the team played. Each part is scaled across the teams still
                playing ({ppr.normalization}). Eliminated teams are listed with their finish. The playoff history is
                saved the same way, once per week and never rewritten.
              </p>
            </Rule>
            <Rule title="Predictions">
              <p>
                Playoff and title odds come from {p.n_sims.toLocaleString("en-US")} simulated seasons. A team&apos;s
                weekly score is drawn from a normal curve built from its own scores, weighted toward recent weeks
                (a score from {p.half_life_weeks} weeks ago counts half as much). When ESPN sends a projection for the
                next week it is blended in at {Math.round(p.projection_weight * 100)}%. The top {p.n_playoff} of{" "}
                {p.n_teams} teams make the playoffs. The history of these odds starts with the {currentYear} season and
                is never back-filled.
              </p>
            </Rule>
          </div>
        </Card>
      </section>
    </div>
  );
}
