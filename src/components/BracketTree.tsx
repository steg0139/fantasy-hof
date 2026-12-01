import { EmptyState } from "./Card";
import { formatScore, ordinal } from "@/lib/format";
import type { BracketMatchup, BracketSide, BracketTree as Tree } from "@/lib/types";

export interface TeamLabel {
  name: string;
  manager: string;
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
          <span className="block truncate">{label?.manager ?? `Team ${side.team_id}`}</span>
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
  return (
    <div className={`relative divide-y divide-slate-700 rounded-md border border-slate-700 bg-slate-900 ${out} ${inn}`}>
      <Side side={m.top} winnerId={m.winner_team_id} labels={labels} bye={!!m.top && byes.has(m.top.team_id)} />
      <Side side={m.bottom} winnerId={m.winner_team_id} labels={labels} bye={!!m.bottom && byes.has(m.bottom.team_id)} />
    </div>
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

      {tree.placements.length > 0 ? (
        <ol className="mt-4 grid gap-1 text-sm sm:grid-cols-2">
          {[...tree.placements]
            .sort((a, b) => a.place - b.place)
            .map((p) => (
              <li key={p.place} className="flex gap-2">
                <span className="w-10 text-slate-400">{ordinal(p.place)}</span>
                <span className="font-medium text-slate-100">{labels[p.team_id]?.manager ?? p.manager}</span>
              </li>
            ))}
        </ol>
      ) : null}
    </div>
  );
}
