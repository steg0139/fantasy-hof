"use client";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Card, EmptyState } from "./Card";
import { OrderList, SlotGrid, type Names } from "./DraftSlotsView";
import {
  applyPick,
  buildDraftState,
  SLOT_COUNT,
  undoLast,
  type DraftState,
} from "@/lib/draftSlots/selection";
import type { DraftOrderNext, DraftPick } from "@/lib/types";

export interface SessionStatus {
  configured: boolean;
  authed: boolean;
}

const button =
  "inline-flex min-h-11 items-center justify-center rounded-lg px-4 text-sm font-semibold disabled:opacity-50";
const primary = `${button} bg-amber-400 text-slate-950 hover:bg-amber-300`;
const secondary = `${button} border border-slate-600 text-slate-200 hover:bg-slate-800`;

const PRACTICE_ORDER: DraftOrderNext[] = Array.from({ length: SLOT_COUNT }, (_, i) => ({
  choice: i + 1,
  manager: `practice-${i + 1}`,
  source: "practice",
  confirmed: false,
}));
const PRACTICE_NAMES: Names = Object.fromEntries(
  PRACTICE_ORDER.map((o) => [o.manager as string, `Practice manager ${o.choice}`]),
);
const practiceState = (picks: DraftPick[]): DraftState =>
  buildDraftState({ draftYear: 0, order: PRACTICE_ORDER }, picks);

export function NotConfigured() {
  return (
    <EmptyState>
      Commissioner login is not configured on this site. Set COMMISSIONER_PASSWORD and SESSION_SECRET in the
      hosting environment variables, then redeploy. Practice mode still works.
    </EmptyState>
  );
}

export function LoginForm({
  onLogin,
  error,
  busy,
}: {
  onLogin: (password: string) => void;
  error: string | null;
  busy: boolean;
}) {
  const [password, setPassword] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    onLogin(password);
  };
  return (
    <Card title="Commissioner login">
      <form onSubmit={submit} className="space-y-3">
        <label className="block text-sm text-slate-300" htmlFor="commissioner-password">
          Password
        </label>
        <input
          id="commissioner-password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="block min-h-11 w-full rounded-lg border border-slate-600 bg-slate-950 px-3 text-slate-100"
        />
        {error ? (
          <p role="alert" className="text-sm text-rose-300">
            {error}
          </p>
        ) : null}
        <button type="submit" disabled={busy || password === ""} className={primary}>
          Sign in
        </button>
      </form>
    </Card>
  );
}

/** Order, on-the-clock banner, big slot buttons, confirm step and undo. Used by live and practice mode. */
export function PickPanel({
  state,
  names,
  onPick,
  onUndo,
  busy = false,
  error = null,
}: {
  state: DraftState;
  names: Names;
  onPick: (choice: number, slot: number) => void | Promise<void>;
  onUndo: (choice: number) => void | Promise<void>;
  busy?: boolean;
  error?: string | null;
}) {
  const [slot, setSlot] = useState<number | null>(null);
  const [confirmUndo, setConfirmUndo] = useState(false);
  const clock = state.order.find((o) => o.choice === state.onTheClock) ?? null;
  const last = state.picks[state.picks.length - 1] ?? null;
  const open = slot !== null && !state.picks.some((p) => p.slot === slot) ? slot : null;
  const who = clock ? (clock.manager ? (names[clock.manager] ?? clock.manager) : null) : null;

  if (state.order.length === 0) {
    return <EmptyState>The draft order is not final yet, so no slots can be picked.</EmptyState>;
  }
  return (
    <div className="space-y-6">
      <Card accent>
        {state.complete ? (
          <p className="text-lg font-semibold text-emerald-300">All 12 slots are chosen.</p>
        ) : (
          <p className="text-lg font-semibold text-amber-300" aria-live="polite">
            On the clock: {who ?? "order not final"} (choice {state.onTheClock})
          </p>
        )}
        {error ? (
          <p role="alert" className="mt-2 text-sm text-rose-300">
            {error}
          </p>
        ) : null}
      </Card>
      {!state.complete ? (
        <Card title="Choose a slot">
          <SlotGrid state={state} names={names} selected={open} onSelect={setSlot} disabled={busy || !who} />
          {open !== null && clock ? (
            <div className="mt-4 space-y-3 rounded-lg border border-amber-400/60 p-3">
              <p className="text-slate-100">
                Give <strong>{who}</strong> (choice {clock.choice}) slot <strong>{open}</strong>?
              </p>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busy}
                  className={primary}
                  onClick={async () => {
                    await onPick(clock.choice, open);
                    setSlot(null);
                  }}
                >
                  Confirm slot {open}
                </button>
                <button type="button" disabled={busy} className={secondary} onClick={() => setSlot(null)}>
                  Cancel
                </button>
              </div>
            </div>
          ) : null}
        </Card>
      ) : null}
      <Card title="Pick order">
        <OrderList state={state} names={names} />
      </Card>
      {last ? (
        <Card title="Made a mistake?">
          {confirmUndo ? (
            <div className="space-y-3">
              <p className="text-slate-100">
                Remove {names[last.manager] ?? last.manager}&apos;s pick (choice {last.choice}, slot {last.slot})?
              </p>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busy}
                  className={primary}
                  onClick={async () => {
                    await onUndo(last.choice);
                    setConfirmUndo(false);
                  }}
                >
                  Yes, undo
                </button>
                <button type="button" disabled={busy} className={secondary} onClick={() => setConfirmUndo(false)}>
                  Keep it
                </button>
              </div>
            </div>
          ) : (
            <button type="button" disabled={busy} className={secondary} onClick={() => setConfirmUndo(true)}>
              Undo last pick (choice {last.choice}, slot {last.slot})
            </button>
          )}
        </Card>
      ) : null}
    </div>
  );
}

/** Runs the same rules as the server entirely in the browser. Nothing is sent or saved. */
export function PracticeMode() {
  const [picks, setPicks] = useState<DraftPick[]>([]);
  const [error, setError] = useState<string | null>(null);
  const state = practiceState(picks);
  return (
    <div className="space-y-4">
      <Card title="Practice mode">
        <p className="text-sm text-slate-300">
          A made-up 12-manager draft that runs only in this browser. Nothing is saved or sent, and the real draft is
          not touched. Reloading the page starts over.
        </p>
        <button
          type="button"
          className={`${secondary} mt-3`}
          onClick={() => {
            setPicks([]);
            setError(null);
          }}
        >
          Restart practice
        </button>
      </Card>
      <PickPanel
        state={state}
        names={PRACTICE_NAMES}
        error={error}
        onPick={(choice, slot) => {
          const r = applyPick(PRACTICE_ORDER, picks, { choice, slot }, new Date().toISOString());
          if (r.ok) {
            setPicks(r.picks);
            setError(null);
          } else setError(r.error);
        }}
        onUndo={(choice) => {
          const r = undoLast(picks, choice);
          if (r.ok) {
            setPicks(r.picks);
            setError(null);
          } else setError(r.error);
        }}
      />
    </div>
  );
}

function LiveMode({ initial, names, onSignedOut }: { initial: DraftState; names: Names; onSignedOut: () => void }) {
  const [state, setState] = useState<DraftState>(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const res = await fetch("/api/draft-slots", { cache: "no-store" });
      if (res.ok) setState((await res.json()) as DraftState);
    } catch {
      // Keep what is on screen.
    }
  }, []);
  useEffect(() => {
    let live = true;
    fetch("/api/draft-slots", { cache: "no-store" })
      .then((r) => (r.ok ? (r.json() as Promise<DraftState>) : null))
      .then((s) => live && s && setState(s))
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);

  const send = async (path: string, body: Record<string, number>) => {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`/api/draft-slots/${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draftYear: state.draftYear, ...body }),
      });
      const data = (await res.json().catch(() => ({}))) as Partial<DraftState> & { error?: string };
      if (res.status === 401) {
        onSignedOut();
      } else if (!res.ok) {
        setError(data.error ?? `Request failed (${res.status})`);
        await refresh();
      } else {
        setState(data as DraftState);
      }
    } catch {
      setError("Could not reach the server. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <PickPanel
      state={state}
      names={names}
      busy={busy}
      error={error}
      onPick={(choice, slot) => send("pick", { choice, slot })}
      onUndo={(choice) => send("undo", { choice })}
    />
  );
}

/** Everything below the heading, driven by an explicit session so each state can be rendered in tests. */
export function CommissionerBody({
  session,
  initial,
  names,
  onLogin,
  onLogout,
  onSignedOut,
  loginError = null,
  busy = false,
}: {
  session: SessionStatus | null;
  initial: DraftState;
  names: Names;
  onLogin: (password: string) => void;
  onLogout: () => void;
  onSignedOut: () => void;
  loginError?: string | null;
  busy?: boolean;
}) {
  const [mode, setMode] = useState<"live" | "practice">("live");
  const tab = (id: "live" | "practice", text: string) => (
    <button
      type="button"
      aria-pressed={mode === id}
      onClick={() => setMode(id)}
      className={`${button} flex-1 ${mode === id ? "bg-amber-400 text-slate-950" : "border border-slate-600 text-slate-200"}`}
    >
      {text}
    </button>
  );
  return (
    <div className="space-y-6">
      <div className="flex gap-2">
        {tab("live", "Live draft")}
        {tab("practice", "Practice mode")}
      </div>
      {mode === "practice" ? (
        <PracticeMode />
      ) : session === null ? (
        <p className="text-slate-300">Checking sign-in…</p>
      ) : !session.configured ? (
        <NotConfigured />
      ) : !session.authed ? (
        <LoginForm onLogin={onLogin} error={loginError} busy={busy} />
      ) : (
        <>
          <div>
            <button type="button" className={secondary} onClick={onLogout}>
              Sign out
            </button>
          </div>
          <LiveMode initial={initial} names={names} onSignedOut={onSignedOut} />
        </>
      )}
    </div>
  );
}

export function CommissionerView({ initial, names }: { initial: DraftState; names: Names }) {
  const [session, setSession] = useState<SessionStatus | null>(null);
  const [loginError, setLoginError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    fetch("/api/draft-slots/session", { cache: "no-store" })
      .then((r) => r.json() as Promise<SessionStatus>)
      .then((s) => live && setSession(s))
      .catch(() => live && setSession({ configured: false, authed: false }));
    return () => {
      live = false;
    };
  }, []);

  const login = async (password: string) => {
    setBusy(true);
    setLoginError(null);
    try {
      const res = await fetch("/api/draft-slots/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password }),
      });
      if (res.ok) setSession({ configured: true, authed: true });
      else if (res.status === 429) setLoginError("Too many wrong passwords. Wait a few minutes and try again.");
      else if (res.status === 503) setSession({ configured: false, authed: false });
      else setLoginError("Wrong password.");
    } catch {
      setLoginError("Could not reach the server.");
    } finally {
      setBusy(false);
    }
  };
  const logout = async () => {
    await fetch("/api/draft-slots/session", { method: "DELETE" }).catch(() => undefined);
    setSession((s) => (s ? { ...s, authed: false } : s));
  };

  return (
    <CommissionerBody
      session={session}
      initial={initial}
      names={names}
      onLogin={login}
      onLogout={logout}
      onSignedOut={() => {
        setSession((s) => (s ? { ...s, authed: false } : s));
        setLoginError("Your session expired. Sign in again.");
      }}
      loginError={loginError}
      busy={busy}
    />
  );
}
