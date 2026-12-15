"use client";
import { useEffect, useState } from "react";
import { Badge } from "./Badge";
import { Card, EmptyState } from "./Card";
import { SLOT_COUNT, type DraftState } from "@/lib/draftSlots/selection";

export type Names = Record<string, string>;

/** What /api/draft-slots returns, plus the fields the page needs. */
export interface LiveDraftState extends DraftState {
  source?: "github" | "build";
  updatedAt?: string | null;
}

const POLL_MS = 5000;
const nameOf = (names: Names, id: string | null) => (id ? (names[id] ?? id) : "Not decided yet");
export const SLOTS = Array.from({ length: SLOT_COUNT }, (_, i) => i + 1);

export function formatClock(d: Date): string {
  return d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", second: "2-digit" });
}

/** Order list (manager plus slot, On the clock or Waiting). Optional action slot per row. */
export function OrderList({ state, names }: { state: DraftState; names: Names }) {
  return (
    <ol className="grid gap-2 sm:grid-cols-2">
      {state.order.map((o) => {
        const pick = state.picks.find((p) => p.choice === o.choice);
        const clock = state.onTheClock === o.choice;
        return (
          <li
            key={o.choice}
            aria-current={clock ? "step" : undefined}
            className={`flex min-h-11 items-center justify-between gap-3 rounded-lg border px-3 py-2 ${
              clock ? "border-amber-400 bg-amber-400/10" : "border-slate-800 bg-slate-950"
            }`}
          >
            <span className="flex min-w-0 items-baseline gap-2">
              <span className="w-6 shrink-0 text-right font-bold tabular-nums text-amber-300">{o.choice}</span>
              <span className="truncate font-semibold text-slate-100">{nameOf(names, o.manager)}</span>
            </span>
            {pick ? (
              <Badge tone="up">Slot {pick.slot} ✓</Badge>
            ) : clock ? (
              <Badge tone="gold">On the clock</Badge>
            ) : (
              <Badge tone="flat">Waiting</Badge>
            )}
          </li>
        );
      })}
    </ol>
  );
}

/** The 1-12 grid. With `onSelect` the open slots are large buttons; without it they are plain cells. */
export function SlotGrid({
  state,
  names,
  onSelect,
  selected = null,
  disabled = false,
}: {
  state: DraftState;
  names: Names;
  onSelect?: (slot: number) => void;
  selected?: number | null;
  disabled?: boolean;
}) {
  return (
    <ul className="grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-6">
      {SLOTS.map((slot) => {
        const pick = state.picks.find((p) => p.slot === slot);
        if (pick) {
          return (
            <li
              key={slot}
              className="flex min-h-16 flex-col items-center justify-center rounded-lg border border-slate-800 bg-slate-900 px-1 py-2 text-center text-slate-400"
            >
              <span className="text-xl font-bold tabular-nums line-through">{slot}</span>
              <span className="w-full truncate text-xs">{nameOf(names, pick.manager)}</span>
            </li>
          );
        }
        const base = "flex min-h-16 flex-col items-center justify-center rounded-lg border px-1 py-2 text-center";
        return (
          <li key={slot}>
            {onSelect ? (
              <button
                type="button"
                disabled={disabled || state.onTheClock === null}
                aria-pressed={selected === slot}
                onClick={() => onSelect(slot)}
                className={`${base} w-full text-2xl font-bold tabular-nums disabled:opacity-50 ${
                  selected === slot
                    ? "border-amber-400 bg-amber-400 text-slate-950"
                    : "border-emerald-400/60 bg-emerald-400/10 text-emerald-300 hover:bg-emerald-400/20"
                }`}
              >
                {slot}
              </button>
            ) : (
              <div className={`${base} border-emerald-400/60 bg-emerald-400/10 text-emerald-300`}>
                <span className="text-xl font-bold tabular-nums">{slot}</span>
                <span className="text-xs">Open</span>
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export function DraftSlotsView({ initial, names }: { initial: DraftState; names: Names }) {
  const [state, setState] = useState<LiveDraftState>(initial);
  const [checked, setChecked] = useState<Date | null>(null);
  const [stale, setStale] = useState(false);

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = async () => {
      try {
        const res = await fetch("/api/draft-slots", { cache: "no-store" });
        if (!res.ok) throw new Error(String(res.status));
        const body = (await res.json()) as LiveDraftState;
        if (stopped) return;
        setState(body);
        setStale(false);
        setChecked(new Date());
      } catch {
        if (!stopped) setStale(true);
      }
    };
    const schedule = () => {
      timer = setTimeout(async () => {
        if (!document.hidden) await load();
        if (!stopped) schedule();
      }, POLL_MS);
    };
    const onVisible = () => {
      if (!document.hidden) void load();
    };
    void load();
    schedule();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      stopped = true;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  const view = state.order.length === 0 ? null : state;
  return (
    <div className="space-y-6">
      {view === null ? (
        <EmptyState>
          The draft order is not set yet. It is final once the playoffs finish, and slot picks open after that.
        </EmptyState>
      ) : (
        <>
          <Card title={`${view.draftYear} draft slots`} accent={view.onTheClock !== null}>
            <p className="text-slate-200" aria-live="polite">
              {view.complete
                ? "All 12 slots are chosen."
                : `On the clock: ${nameOf(names, view.order.find((o) => o.choice === view.onTheClock)?.manager ?? null)} (choice ${view.onTheClock})`}
            </p>
            <p className="mt-1 text-sm text-slate-400">
              {checked ? `Last updated ${formatClock(checked)}` : "Last updated: checking…"}
              {stale ? " · Could not refresh, showing the last data" : ""}
            </p>
          </Card>
          <Card title="Pick order">
            <OrderList state={view} names={names} />
          </Card>
          <Card title="Draft slots">
            <p className="mb-3 text-sm text-slate-300">Green slots are available. Crossed-out slots are taken.</p>
            <SlotGrid state={view} names={names} />
          </Card>
        </>
      )}
    </div>
  );
}
