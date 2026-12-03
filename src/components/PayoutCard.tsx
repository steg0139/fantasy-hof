import { ManagerLink } from "./ManagerLink";
import { Badge } from "./Badge";
import { Card } from "./Card";
import { formatMoney } from "@/lib/format";

export interface PayoutLine {
  manager: string;
  mid?: string;
  category: string;
  amount: number;
  computed: boolean;
  needs_review: boolean;
}

export function PayoutCard({
  year,
  pot,
  payouts,
  inProgress,
}: {
  year: number;
  pot: number;
  payouts: PayoutLine[];
  inProgress: boolean;
}) {
  const total = payouts.reduce((s, p) => s + p.amount, 0);
  const flagged = payouts.some((p) => p.needs_review);
  const mismatch = payouts.length > 0 && total !== pot;
  return (
    <Card title={`${year} payouts`}>
      {payouts.length === 0 ? (
        <p className="text-slate-300">
          {inProgress ? "Season in progress. No payouts yet." : "No payouts recorded for this season."}
        </p>
      ) : (
        <ul className="divide-y divide-slate-800">
          {payouts.map((p) => (
            <li key={`${p.manager}-${p.category}`} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span>
                <span className="font-semibold text-slate-100"><ManagerLink id={p.mid} name={p.manager} /></span>
                <span className="ml-2 text-slate-300">{p.category}</span>
              </span>
              <span className="flex items-center gap-2">
                {p.computed ? <Badge tone="info">computed</Badge> : null}
                {p.needs_review ? <Badge tone="warn">⚠ needs review</Badge> : null}
                <span className="font-semibold tabular-nums text-amber-300">{formatMoney(p.amount)}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-3 flex flex-wrap items-center gap-2 text-sm text-slate-300">
        Pot {formatMoney(pot)}
        {payouts.length > 0 ? <span>· Paid out {formatMoney(total)}</span> : null}
        {mismatch || flagged ? <Badge tone="warn">⚠ Payouts do not match the pot, review needed</Badge> : null}
      </p>
    </Card>
  );
}
