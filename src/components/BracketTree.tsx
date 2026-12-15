import { ManagerLink } from "./ManagerLink";
import { EmptyState } from "./Card";
import { formatScore, ordinal } from "@/lib/format";
import type { BracketMatchup, BracketSide, BracketTree as Tree } from "@/lib/types";

export interface TeamLabel {
  name: string;
  manager: string;
  mid?: string;
}

const isThirdPlace = (m: BracketMatchup) => m.id.endsWith("3RD");

function Side({
  side,
  winnerId,
  labels,
  bye,
}: {
  side: BracketSide | null;
  winnerId: number | null;
  labels: Record<number, TeamLabel>;
  bye: boolean;
}) {
  if (!side) {
    return <div className="px-2 py-1.5 text-sm text-slate-400">TBD</div>;
  }
  const won = winnerId !== null && winnerId === side.team_id;
  const label = labels[side.team_id];
  return (
    <div
      className={`flex items-center justify-between gap-2 px-2 py-1.5 text-sm ${
        won ? "bg-amber-400/10 font-semibold text-amber-200" : "text-slate-200"
      }`}
    >
      <span className="flex min-w-0 items-center gap-2">
        <span className="w-5 shrink-0 text-xs text-slate-400">#{side.seed}</span>
        <span className="min-w-0">
          <span className="block truncate">{label ? <ManagerLink id={label.mid} name={label.manager} /> : `Team ${side.team_id}`}</span>
          {label?.name ? (
            <span className="block truncate text-xs font-normal text-slate-400">{label.name}</span>
          ) : null}
        </span>
      </span>
      <span className="flex shrink-0 items-center gap-1 tabular-nums">
        {bye ? <span className="rounded border border-slate-600 px-1 text-xs text-slate-300">BYE</span> : null}
        {won ? (
          <>
            <span aria-hidden="true">✓</span>
            <span className="sr-only">winner</span>
          </>
        ) : null}
        {formatScore(side.score)}
      </span>
    </div>
  );
}

function Matchup({
  m,
  labels,
  byes,
  stubIn,
  stubOut,
}: {
  m: BracketMatchup;
  labels: Record<number, TeamLabel>;
  byes: Set<number>;
  stubIn: boolean;
  stubOut: boolean;
}) {
  const out = stubOut
    ? "after:absolute after:-right-3 after:top-1/2 after:w-3 after:border-t after:border-slate-500"
    : "";
  const inn = stubIn
    ? "before:absolute before:-left-3 before:top-1/2 before:w-3 before:border-t before:border-slate-500"
    : "";
  if (m.bye) {
    const who = m.top ? (labels[m.top.team_id]?.manager ?? `Team ${m.top.team_id}`) : "Team";
    return (
      <div
        role="group"
        aria-label={`Seed ${m.top?.seed}, ${who}, bye to the next round`}
        className={`relative divide-y divide-dashed divide-slate-700 rounded-md border border-dashed border-slate-600 bg-slate-900/60 ${out} ${inn}`}
      >
        <Side side={m.top} winnerId={null} labels={labels} bye={false} />
        <div className="flex min-h-12 items-center px-2 text-xs uppercase tracking-wide text-slate-400">
          Bye · advances to round 2
        </div>
      </div>
    );
  }
  return (
    <div className={`relative divide-y divide-slate-700 rounded-md border border-slate-700 bg-slate-900 ${out} ${inn}`}>
      <Side side={m.top} winnerId={m.winner_team_id} labels={labels} bye={!!m.top && byes.has(m.top.team_id)} />
      <Side side={m.bottom} winnerId={m.winner_team_id} labels={labels} bye={!!m.bottom && byes.has(m.bottom.team_id)} />
      {m.no_espn_game ? <p className="px-2 py-1 text-xs italic text-amber-300/80">No matching ESPN game</p> : null}
      {m.stakes ? <Stakes stakes={m.stakes} /> : null}
    </div>
  );
}
/** What the game is played for (2026 on). A next-game destination gets a colon: "Winner: Semifinal". */
function Stakes({ stakes }: { stakes: NonNullable<BracketMatchup["stakes"]> }) {
  const part = (who: string, what: string) => (!/^(\$|pick )/.test(what) ? `${who}: ${what}` : `${who} ${what}`);
  return (
    <p className="flex flex-wrap gap-x-1 px-2 py-1 text-xs text-amber-200/90">
      <span>{part("Winner", stakes.winner)}</span>
      <span aria-hidden="true">·</span>
      <span>{part("Loser", stakes.loser)}</span>
    </p>
  );
}
/** Games outside the tree (3rd and 5th place), each labeled with the overall places it decides. */
function PlacementGames({ games, labels }: { games: BracketMatchup[]; labels: Record<number, TeamLabel> }) {
  const none = new Set<number>();
  return (
    <section aria-label="Placement games" className="mt-4 grid gap-4 sm:grid-cols-2">
      {games.map((m) => (
        <div key={m.id} className="max-w-72">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-300">{m.label}</h3>
          {m.overall_places?.length === 2 ? (
            <p className="mb-2 text-xs text-slate-400">
              Decides {ordinal(m.overall_places[0])} and {ordinal(m.overall_places[1])} overall
            </p>
          ) : null}
          <Matchup m={m} labels={labels} byes={none} stubIn={false} stubOut={false} />
        </div>
      ))}
    </section>
  );
}

export function BracketTree({
  tree,
  labels,
  title,
}: {
  tree: Tree | null;
  labels: Record<number, TeamLabel>;
  title: string;
}) {
  if (!tree || tree.rounds.length === 0) {
    return <EmptyState>No bracket data</EmptyState>;
  }
  const rounds = [...tree.rounds].sort((a, b) => a.round - b.round);
  const firstRoundTeams = new Set<number>();
  for (const m of rounds[0].matchups) {
    if (m.top) firstRoundTeams.add(m.top.team_id);
    if (m.bottom) firstRoundTeams.add(m.bottom.team_id);
  }
  // Teams seeded into the bracket but absent from round 1 had a bye; shown from round 2.
  const byeTeams = new Set(
    rounds.length > 1 ? tree.seeds.map((s) => s.team_id).filter((id) => !firstRoundTeams.has(id)) : [],
  );
  const thirdPlace = rounds.flatMap((r) => r.matchups.filter(isThirdPlace));
  const none = new Set<number>();

  return (
    <div>
      <div
        role="region"
        aria-label={`${title} bracket`}
        tabIndex={0}
        className="flex snap-x snap-mandatory gap-6 overflow-x-auto pb-3"
      >
        {rounds.map((round, ri) => {
          const main = round.matchups.filter((m) => !isThirdPlace(m));
          const isLast = ri === rounds.length - 1;
          const nextCount = isLast ? 0 : rounds[ri + 1].matchups.filter((m) => !isThirdPlace(m)).length;
          const paired = !isLast && main.length === nextCount * 2;
          const groups = paired
            ? Array.from({ length: main.length / 2 }, (_, i) => main.slice(i * 2, i * 2 + 2))
            : main.map((m) => [m]);
          return (
            <div key={round.round} className="flex w-60 shrink-0 snap-start flex-col sm:w-64">
              <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-slate-300">{round.name}</h3>
              <div className="flex flex-1 flex-col justify-around gap-4">
                {groups.map((group) => (
                  <div
                    key={group[0].id}
                    className={`flex flex-col gap-4 ${
                      paired
                        ? "relative after:absolute after:-right-3 after:bottom-1/4 after:top-1/4 after:border-r after:border-slate-500"
                        : ""
                    }`}
                  >
                    {group.map((m) => (
                      <Matchup
                        key={m.id}
                        m={m}
                        labels={labels}
                        byes={ri === 1 ? byeTeams : none}
                        stubIn={ri > 0}
                        stubOut={!isLast}
                      />
                    ))}
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {thirdPlace.length > 0 ? (
        <div className="mt-3 max-w-64">
          <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-slate-300">Third place game</h3>
          {thirdPlace.map((m) => (
            <Matchup key={m.id} m={m} labels={labels} byes={none} stubIn={false} stubOut={false} />
          ))}
        </div>
      ) : null}

      {tree.placement_games?.length ? <PlacementGames games={tree.placement_games} labels={labels} /> : null}
      {tree.notes?.length ? (
        <ul className="mt-3 space-y-1 text-xs text-slate-400">
          {tree.notes.map((n) => (
            <li key={n} className="first-letter:uppercase">
              {n}
            </li>
          ))}
        </ul>
      ) : null}
      {tree.placements.length > 0 ? (
        <ol className="mt-4 grid gap-1 text-sm sm:grid-cols-2">
          {[...tree.placements]
            .sort((a, b) => a.place - b.place)
            .map((p) => (
              <li key={p.place} className="flex gap-2">
                <span className="w-10 shrink-0 text-slate-400">{ordinal(p.place)}</span>
                <span className="font-medium text-slate-100"><ManagerLink id={labels[p.team_id]?.mid ?? p.manager} name={labels[p.team_id]?.manager ?? p.manager} /></span>
                {p.overall_place && p.overall_place !== p.place ? (
                  <span className="text-slate-400">({ordinal(p.overall_place)} overall)</span>
                ) : null}
              </li>
            ))}
        </ol>
      ) : null}
    </div>
  );
}
