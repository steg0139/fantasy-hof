"use client";
import { ManagerLink } from "./ManagerLink";

import { Badge } from "./Badge";
import { Card, EmptyState } from "./Card";
import { SeasonSelect } from "./SeasonSelect";
import { useSeasonParam } from "./useSeasonParam";

export interface PickItem {
  key: string;
  year: number;
  player: string;
  position: string;
  manager: string;
  mid?: string;
  detail: string;
  stat: string;
  /** Higher is better; used to rank the all-time view. */
  rank_value: number;
  lore: string | null;
}

export interface DraftWaiverSeason {
  year: number;
  draft_type: "snake" | "auction" | null;
  steals: PickItem[];
  busts: PickItem[];
  waivers: PickItem[];
}

const ALL = "all";

function PickList({ title, items, empty }: { title: string; items: PickItem[]; empty: string }) {
  return (
    <Card title={title}>
      {items.length === 0 ? (
        <EmptyState>{empty}</EmptyState>
      ) : (
        <ol className="divide-y divide-slate-800">
          {items.map((p) => (
            <li key={p.key} className="py-2">
              <div className="flex items-baseline justify-between gap-3">
                <span className="font-semibold text-slate-100">
                  {p.player} <span className="text-sm font-normal text-slate-300">{p.position}</span>
                </span>
                <span className="font-semibold tabular-nums text-amber-300">{p.stat}</span>
              </div>
              <p className="text-sm text-slate-300">
                <ManagerLink id={p.mid} name={p.manager} /> · {p.year} · {p.detail}
              </p>
              {p.lore ? <p className="mt-1 text-sm italic text-slate-300">“{p.lore}”</p> : null}
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}

export function DraftWaiversView({ seasons }: { seasons: DraftWaiverSeason[] }) {
  const years = seasons.map((s) => String(s.year));
  const selected = useSeasonParam([ALL, ...years], ALL);
  const options = [
    { value: ALL, label: "All-time" },
    ...[...years].reverse().map((y) => ({ value: y, label: y })),
  ];
  const chosen = selected === ALL ? seasons : seasons.filter((s) => String(s.year) === selected);
  const top = (key: "steals" | "busts" | "waivers") => {
    const all = chosen.flatMap((s) => s[key]);
    return selected === ALL ? all.sort((x, y) => y.rank_value - x.rank_value).slice(0, 10) : all;
  };
  const one = chosen.length === 1 ? chosen[0] : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <SeasonSelect options={options} fallback={ALL} label="Show" />
        {one?.draft_type ? <Badge tone="info">{one.draft_type === "auction" ? "Auction draft" : "Snake draft"}</Badge> : null}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <PickList
          title="Draft steals"
          items={top("steals")}
          empty="Draft data not available for this selection."
        />
        <PickList
          title="Draft busts"
          items={top("busts")}
          empty="Draft data not available for this selection."
        />
      </div>
      <PickList
        title="Best waiver pickups"
        items={top("waivers")}
        empty="Waiver data not available for this selection."
      />
    </div>
  );
}
