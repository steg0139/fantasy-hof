import Link from "next/link";
import { formatMoney, formatPct, formatRecord, formatScore, ordinal } from "@/lib/format";
import type { ManagerProfile as Profile, ProfileOpponent, ProfileSeason } from "@/lib/managerProfile";
import { AllTimeNote } from "./AllTimeNote";
import { Badge } from "./Badge";
import { Card, EmptyState } from "./Card";
import { ManagerLink } from "./ManagerLink";
import { SortableTable, type Column, type Row } from "./SortableTable";

const signed = (n: number) => (n > 0 ? `+${n.toFixed(2)}` : n.toFixed(2));

function Stat({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
      <dt className="text-xs text-slate-400">{label}</dt>
      <dd className="text-lg font-bold tabular-nums text-slate-100">{value}</dd>
      {note ? <dd className="text-xs text-slate-300">{note}</dd> : null}
    </div>
  );
}

const SEASON_COLUMNS: Column[] = [
  { key: "year", label: "Year", format: "int" },
  { key: "team_name", label: "Team" },
  { key: "record", label: "W-L", sortKey: "win_pct" },
  { key: "finish", label: "Finish", sortKey: "rank" },
  { key: "earnings", label: "Payout", format: "money" },
  { key: "fee", label: "Fee", format: "money" },
  { key: "net", label: "Net", format: "profit" },
];

const H2H_COLUMNS: Column[] = [
  { key: "name", label: "Opponent", managerKey: "id" },
  { key: "record", label: "Record", sortKey: "win_pct" },
  { key: "games", label: "Games", format: "int" },
  { key: "win_pct", label: "Win %", format: "pct" },
  { key: "pf", label: "PF", format: "score" },
  { key: "pa", label: "PA", format: "score" },
];

function finishLabel(s: ProfileSeason): string {
  if (s.in_progress) return "In progress";
  const parts: string[] = [];
  parts.push(s.final_rank ? ordinal(s.final_rank) : "–");
  if (s.champion) parts.push("Champion");
  if (s.losers_champion) parts.push("Losers Bracket champion");
  return parts.join(", ");
}

/** Finishes by year as a small line chart. The seasons table below carries the same numbers. */
function FinishTrend({ seasons }: { seasons: ProfileSeason[] }) {
  const pts = seasons.filter((s) => !s.in_progress && s.final_rank !== null);
  if (pts.length < 2) return null;
  const W = 320;
  const H = 120;
  const maxRank = Math.max(...pts.map((s) => s.final_rank as number), 4);
  const x = (i: number) => 24 + (i * (W - 40)) / (pts.length - 1);
  const y = (r: number) => 12 + ((r - 1) * (H - 32)) / (maxRank - 1);
  const label = `Finish by year: ${pts.map((s) => `${s.year} ${ordinal(s.final_rank as number)}`).join(", ")}.`;
  return (
    <figure className="mb-4">
      <svg role="img" aria-label={label} viewBox={`0 0 ${W} ${H}`} className="h-auto w-full max-w-md">
        <polyline
          fill="none"
          stroke="#fbbf24"
          strokeWidth="2"
          points={pts.map((s, i) => `${x(i)},${y(s.final_rank as number)}`).join(" ")}
        />
        {pts.map((s, i) => (
          <g key={s.year}>
            <circle cx={x(i)} cy={y(s.final_rank as number)} r="3.5" fill={s.champion ? "#fbbf24" : "#e2e8f0"} />
            <text x={x(i)} y={H - 4} textAnchor="middle" fontSize="9" fill="#94a3b8">
              {String(s.year).slice(2)}
            </text>
          </g>
        ))}
      </svg>
      <figcaption className="text-xs text-slate-400">Higher on the chart is a better finish. Years are shown as two digits.</figcaption>
    </figure>
  );
}

function OpponentCard({ title, o, min, current }: { title: string; o: ProfileOpponent | null; min: number; current: boolean }) {
  return (
    <Card title={current ? `${title} (among current members)` : title}>
      {o ? (
        <>
          <p className="text-xl font-bold text-slate-100">
            <ManagerLink id={o.opponent} name={o.name} />
          </p>
          <p className="text-sm tabular-nums text-slate-300">
            {formatRecord(o.wins, o.losses, o.ties)} in {o.games} games ({formatPct(o.win_pct)})
          </p>
        </>
      ) : (
        <EmptyState>{current ? `No current member met at least ${min} times yet.` : `No opponent met at least ${min} times yet.`}</EmptyState>
      )}
    </Card>
  );
}

/** A manager's full profile. Every section handles missing data with an empty state. */
export function ManagerProfileView({ profile }: { profile: Profile }) {
  const p = profile;
  const c = p.career;
  const seasonRows: Row[] = p.seasons.map((s) => ({
    year: s.year,
    team_name: s.team_name,
    record: s.record,
    win_pct: s.win_pct,
    finish: finishLabel(s),
    rank: s.final_rank,
    earnings: s.earnings,
    fee: s.fee,
    net: s.earnings - (s.year >= 2020 ? s.fee : 0),
  }));
  const h2hRows: Row[] = p.h2h.map((o) => ({
    id: o.opponent,
    name: o.name,
    record: formatRecord(o.wins, o.losses, o.ties),
    win_pct: o.win_pct,
    games: o.games,
    pf: o.pf,
    pa: o.pa,
  }));
  const missing = p.all_time_eligible ? "Not available" : "Not included";
  const seasonLine = (s: ProfileSeason | null) =>
    s ? `${s.year}: ${s.record}, ${formatScore(s.pf)} PF` : "No finished seasons";
  return (
    <div className="space-y-6">
      <header>
        <p className="text-sm">
          <Link href="/managers" className="text-amber-300 underline underline-offset-2">
            All managers
          </Link>
        </p>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-amber-400 sm:text-3xl">{p.name}</h1>
        <p className="mt-1 flex flex-wrap items-center gap-2 text-slate-300">
          {p.seasons.length > 0
            ? `${p.seasons.length} season${p.seasons.length === 1 ? "" : "s"}, ${p.seasons[0].year} to ${p.seasons[p.seasons.length - 1].year}`
            : "No seasons yet"}
          {p.titles.length > 0 ? <Badge tone="gold">🏆 Champion {p.titles.join(", ")}</Badge> : null}
          {p.losers_titles.length > 0 ? <Badge tone="down">Losers Bracket champion {p.losers_titles.join(", ")}</Badge> : null}
          {p.power ? <Badge tone="info">Power ranking #{p.power.rank}</Badge> : null}
        </p>
      </header>

      <Card title="Career">
        {c ? (
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat label="Record" value={formatRecord(c.wins, c.losses, c.ties)} note={`${formatPct(c.win_pct)} wins`} />
            <Stat label="Titles" value={String(c.rings)} note={`${c.losers_bracket_titles} Losers Bracket`} />
            <Stat label="Playoff berths" value={String(c.playoff_berths)} />
            <Stat
              label="Net profit"
              value={c.net_profit > 0 ? `+${formatMoney(c.net_profit)}` : formatMoney(c.net_profit)}
              note={`${formatMoney(c.gross_earnings)} won, ${formatMoney(c.entry_fees_paid)} in fees since 2020`}
            />
          </dl>
        ) : (
          <EmptyState>No career totals yet.</EmptyState>
        )}
      </Card>

      <Card title="Seasons, finishes and payouts">
        {p.seasons.length > 0 ? (
          <>
            <FinishTrend seasons={p.seasons} />
            <SortableTable
              caption={`${p.name} seasons, finishes and payouts`}
              columns={SEASON_COLUMNS}
              rows={seasonRows}
              rowKey="year"
              defaultSort={{ key: "year", dir: "desc" }}
            />
            <dl className="mt-4 grid gap-3 sm:grid-cols-2">
              <Stat label="Best season" value={seasonLine(p.best_season)} />
              <Stat label="Worst season" value={seasonLine(p.worst_season)} />
            </dl>
          </>
        ) : (
          <EmptyState>No seasons yet.</EmptyState>
        )}
      </Card>

      <Card title="Draft and waivers">
        <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <Stat
            label="Best draft steal"
            value={p.best_steal ? p.best_steal.player : "None yet"}
            note={p.best_steal ? `${p.best_steal.year}, round ${p.best_steal.round ?? "?"}, ${p.best_steal.position}` : undefined}
          />
          <Stat
            label="Worst draft bust"
            value={p.worst_bust ? p.worst_bust.player : "None yet"}
            note={p.worst_bust ? `${p.worst_bust.year}, round ${p.worst_bust.round ?? "?"}, ${p.worst_bust.position}` : undefined}
          />
          <Stat
            label="Best waiver gem"
            value={p.best_gem ? p.best_gem.player : "None yet"}
            note={
              p.best_gem
                ? `${p.best_gem.year}, week ${p.best_gem.acquired_week}, ${formatScore(p.best_gem.points_for_team)} pts`
                : undefined
            }
          />
          <Stat
            label="Waiver moves"
            value={p.waiver ? String(p.waiver.total) : missing}
            note={p.waiver ? `${p.waiver.claims} claims, ${p.waiver.free_agent_adds} free agent adds, led the league ${p.waiver.seasons_led} times` : undefined}
          />
        </dl>
        <p className="mt-3 text-sm">
          <Link href="/draft-waivers" className="text-amber-300 underline underline-offset-2">
            Draft and waiver Hall of Fame
          </Link>
        </p>
      </Card>

      <Card title="Luck and lineups">
        <dl className="grid gap-3 sm:grid-cols-2">
          <Stat
            label="Luck index"
            value={p.luck ? signed(p.luck.luck) : missing}
            note={p.luck ? `${p.luck.actual_wins} wins, ${p.luck.expected_wins.toFixed(2)} expected over ${p.luck.seasons} seasons` : undefined}
          />
          <Stat
            label="Lineup efficiency (regular season)"
            value={p.lineup ? `${p.lineup.efficiency.toFixed(1)}%` : missing}
            note={p.lineup ? `${formatScore(p.lineup.bench_left)} points left on the bench over ${p.lineup.weeks} weeks` : undefined}
          />
          <Stat
            label="Playoff lineup efficiency"
            value={p.lineup_playoffs ? `${p.lineup_playoffs.efficiency.toFixed(1)}%` : missing}
            note={p.lineup_playoffs
              ? `${formatScore(p.lineup_playoffs.bench_left)} points left on the bench over ${p.lineup_playoffs.weeks} playoff weeks`
              : undefined}
          />
        </dl>
      </Card>

      <section aria-labelledby="h2h-heading" className="space-y-4">
        <h2 id="h2h-heading" className="text-lg font-semibold text-slate-100">
          Head-to-head
        </h2>
        {p.all_time_eligible ? (
          <>
            <div className="grid gap-4 sm:grid-cols-2">
              <OpponentCard title="Nemesis" o={p.nemesis} min={p.min_games} current={p.rival_pool === "current_members"} />
              <OpponentCard title="Favorite victim" o={p.favorite_victim} min={p.min_games} current={p.rival_pool === "current_members"} />
            </div>
            <p className="text-sm text-slate-300">
              Nemesis is the opponent with the worst record against this manager, favorite victim the best. Only opponents met
              at least {p.min_games} times, who themselves have {p.min_seasons} or more seasons, count.
              {p.rival_pool === "current_members"
                ? " Because this manager has a team this season, only opponents who also have a team this season are considered."
                : ""}{" "}
              Playoff games are included. The table below lists every opponent.
            </p>
          </>
        ) : null}
        <AllTimeNote minSeasons={p.min_seasons} />
        <Card>
          <SortableTable
            caption={`${p.name} all-time head-to-head`}
            columns={H2H_COLUMNS}
            rows={h2hRows}
            rowKey="id"
            defaultSort={{ key: "games", dir: "desc" }}
          />
        </Card>
      </section>

      {p.power ? (
        <Card title="Current power ranking">
          <p className="text-slate-100">
            <span className="text-2xl font-bold tabular-nums text-amber-300">#{p.power.rank}</span>{" "}
            <span className="text-slate-300">{p.power.reason}</span>
          </p>
          <p className="mt-2 text-sm">
            <Link href="/power-rankings" className="text-amber-300 underline underline-offset-2">
              Power rankings
            </Link>
          </p>
        </Card>
      ) : null}
    </div>
  );
}
