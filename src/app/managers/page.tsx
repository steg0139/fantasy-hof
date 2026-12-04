import { AllTimeNote } from "@/components/AllTimeNote";
import { Card, PageHeading } from "@/components/Card";
import { SortableTable, type Column, type Row } from "@/components/SortableTable";
import { getManagersFile, getMinSeasonsAllTime } from "@/lib/data";
import { formatRecord } from "@/lib/format";

export const metadata = { title: "Managers | Fantasy Football Hall of Fame" };

const COLUMNS: Column[] = [
  { key: "name", label: "Manager", managerKey: "id" },
  { key: "active", label: "Status" },
  { key: "seasons", label: "Seasons", format: "int" },
  { key: "record", label: "W-L", sortKey: "wins" },
  { key: "win_pct", label: "Win %", format: "pct" },
  { key: "rings", label: "Titles", format: "int" },
  { key: "net", label: "Net Profit", format: "profit" },
];

export default function ManagersPage() {
  const file = getManagersFile();
  const current = file.meta.current_year;
  const minSeasons = getMinSeasonsAllTime();
  const toRow = (m: (typeof file.managers)[number]): Row => ({
    id: m.id,
    name: m.display_name,
    active: m.seasons_played.includes(current) ? "Active" : "Former",
    seasons: m.seasons_played.length,
    record: formatRecord(m.career.wins, m.career.losses, m.career.ties),
    wins: m.career.wins,
    win_pct: m.career.win_pct,
    rings: m.career.rings,
    net: m.career.net_profit,
  });
  const rows: Row[] = file.managers.filter((m) => m.all_time_eligible).map(toRow);
  const former: Row[] = file.managers.filter((m) => !m.all_time_eligible).map(toRow);
  return (
    <div className="space-y-6">
      <PageHeading
        title="Managers"
        subtitle="Every manager in league history, ranked by titles among those with enough seasons. Open a name for seasons, payouts, draft and waiver highlights, luck, lineups and head-to-head."
      />
      <Card>
        <AllTimeNote minSeasons={minSeasons} className="mb-3" />
        <SortableTable
          caption="Managers ranked by titles"
          columns={COLUMNS}
          rows={rows}
          rowKey="id"
          defaultSort={{ key: "rings", dir: "desc" }}
        />
      </Card>
      {former.length > 0 ? (
        <Card title="Former members">
          <p className="mb-3 text-sm text-slate-300">
            {`Managers with fewer than ${minSeasons} seasons are not included in the ranking above. They keep their own
            profile, single-season results and career totals.`}
          </p>
          <SortableTable
            caption="Former members"
            columns={COLUMNS}
            rows={former}
            rowKey="id"
            defaultSort={{ key: "name", dir: "asc" }}
          />
        </Card>
      ) : null}
    </div>
  );
}
