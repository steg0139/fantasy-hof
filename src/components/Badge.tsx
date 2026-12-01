import type { ReactNode } from "react";
import { formatShift } from "@/lib/format";

type Tone = "gold" | "up" | "down" | "flat" | "warn" | "info";

const TONES: Record<Tone, string> = {
  gold: "border-amber-400/60 bg-amber-400/10 text-amber-300",
  up: "border-emerald-400/60 bg-emerald-400/10 text-emerald-300",
  down: "border-rose-400/60 bg-rose-400/10 text-rose-300",
  flat: "border-slate-600 bg-slate-800 text-slate-300",
  warn: "border-amber-400/60 bg-amber-400/10 text-amber-300",
  info: "border-sky-400/60 bg-sky-400/10 text-sky-300",
};

export function Badge({ tone = "flat", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-semibold ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}

/** Rank change. Positive means the team moved up. Arrow and sign carry the meaning, color is extra. */
export function ShiftBadge({ change }: { change: number }) {
  if (change > 0) {
    return (
      <Badge tone="up">
        <span aria-hidden="true">▲</span>
        <span>{formatShift(change)}</span>
        <span className="sr-only">moved up</span>
      </Badge>
    );
  }
  if (change < 0) {
    return (
      <Badge tone="down">
        <span aria-hidden="true">▼</span>
        <span>{formatShift(change)}</span>
        <span className="sr-only">moved down</span>
      </Badge>
    );
  }
  return (
    <Badge tone="flat">
      <span aria-hidden="true">●</span>
      <span>0</span>
      <span className="sr-only">no change</span>
    </Badge>
  );
}

export function PlayoffShiftBadge({ shift }: { shift: "gained" | "lost" | "none" }) {
  if (shift === "gained") return <Badge tone="up">▲ Gains playoff spot</Badge>;
  if (shift === "lost") return <Badge tone="down">▼ Loses playoff spot</Badge>;
  return <Badge tone="flat">● No change</Badge>;
}

export function MockBadge() {
  return (
    <span
      className="rounded-full border border-amber-400/70 bg-amber-400/10 px-2.5 py-0.5 text-xs font-bold uppercase tracking-wide text-amber-300"
      title="The site is showing generated sample data, not real ESPN data."
    >
      Mock data
    </span>
  );
}
