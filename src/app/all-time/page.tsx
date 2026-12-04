import { AllTimeNote } from "@/components/AllTimeNote";
import { Card, PageHeading } from "@/components/Card";
import { H2HComparator } from "@/components/H2HComparator";
import { SortableTable, type Column, type Row } from "@/components/SortableTable";
import { getAllTimeEligibleIds, getMinSeasonsAllTime, getOwnersMap, getSeasons } from "@/lib/data";
import { formatRecord } from "@/lib/format";
import { careerTable, headToHead, pairKey, type H2HSummary } from "@/lib/selectors";

export const metadata = { title: "All-Time | Fantasy Football Hall of Fame" };

const COLUMNS: Column[] = [
  { key: "name", label: "Manager", managerKey: "id" },
  { key: "gross", label: "Gross Earnings", format: "money" },
  { key: "net", label: "Net Profit", format: "profit" },
  { key: "record", label: "W-L", sortKey: "wins" },
  { key: "win_pct", label: "Win %", format: "pct" },
  { key: "rings", label: "Rings", format: "int" },
  { key: "berths", label: "Playoff Berths", format: "int" },
  { key: "pf", label: "PF", format: "score" },
  { key: "pa", label: "PA", format: "score" },
];

export default function AllTimePage() {
  const seasons = getSeasons();
  const eligible = getAllTimeEligibleIds();
  const minSeasons = getMinSeasonsAllTime();
  const table = careerTable(seasons, getOwnersMap()).filter((r) => eligible.has(r.manager));
  const rows: Row[] = table.map((r) => ({
    id: r.manager,
    name: r.display_name,
    gross: r.gross_earnings,
    net: r.net_profit,
    record: formatRecord(r.wins, r.losses, r.ties),
    wins: r.wins,
    win_pct: r.win_pct,
    rings: r.rings,
    berths: r.playoff_berths,
    pf: r.pf,
    pa: r.pa,
  }));

  const managers = table
    .map((r) => ({ id: r.manager, name: r.display_name }))
    .sort((a, b) => a.name.localeCompare(b.name));
  const pairs: Record<string, H2HSummary> = {};
  for (let i = 0; i < managers.length; i++) {
    for (let j = i + 1; j < managers.length; j++) {
      const [a, b] = pairKey(managers[i].id, managers[j].id).split("|");
      pairs[`${a}|${b}`] = headToHead(seasons, a, b);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeading
        title="All-Time"
        subtitle="Career totals. Net profit is gross earnings minus entry fees paid since 2020."
      />
      <Card>
        <AllTimeNote minSeasons={minSeasons} className="mb-3" />
        <SortableTable
          caption="All-time manager standings"
          columns={COLUMNS}
          rows={rows}
          rowKey="id"
          defaultSort={{ key: "net", dir: "desc" }}
        />
      </Card>
      {managers.length >= 2 ? <H2HComparator managers={managers} pairs={pairs} /> : null}
    </div>
  );
}
