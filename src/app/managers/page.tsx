import { Card, PageHeading } from "@/components/Card";
import { SortableTable, type Column, type Row } from "@/components/SortableTable";
import { getManagersFile } from "@/lib/data";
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
  const rows: Row[] = file.managers.map((m) => ({
    id: m.id,
    name: m.display_name,
    active: m.seasons_played.includes(current) ? "Active" : "Former",
    seasons: m.seasons_played.length,
    record: formatRecord(m.career.wins, m.career.losses, m.career.ties),
    wins: m.career.wins,
    win_pct: m.career.win_pct,
    rings: m.career.rings,
    net: m.career.net_profit,
  }));
  return (
    <div className="space-y-6">
      <PageHeading
        title="Managers"
        subtitle="Every manager in league history. Open a name for seasons, payouts, draft and waiver highlights, luck, lineups and head-to-head."
      />
      <Card>
        <SortableTable
          caption="All managers"
          columns={COLUMNS}
          rows={rows}
          rowKey="id"
          defaultSort={{ key: "rings", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
