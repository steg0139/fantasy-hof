// Build-time draft slot state and manager names for the display and commissioner pages.
import { displayName } from "@/lib/data";
import { buildPicks, getDraft, stateFrom } from "./server";

export function draftSlotsInitial() {
  const draft = getDraft();
  const state = stateFrom(draft, buildPicks(draft));
  const names: Record<string, string> = Object.fromEntries(
    state.order.flatMap((o) => (o.manager ? [[o.manager, displayName(o.manager)]] : [])),
  );
  return { state, names };
}
