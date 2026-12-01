import type { Season } from "./types";

/** ESPN stat ids that appear in this league's scoring settings. */
export const STAT_LABELS: Record<string, string> = {
  "3": "Passing yards (per yard)",
  "4": "Passing TD",
  "15": "Passing 40+ yd TD bonus",
  "16": "Passing 50+ yd TD bonus",
  "17": "Passing 300-399 yd bonus",
  "18": "Passing 400+ yd bonus",
  "19": "Passing 2-pt conversion",
  "20": "Interception thrown",
  "23": "Rushing yards (per yard)",
  "24": "Rushing yards (per yard)",
  "25": "Rushing TD",
  "26": "Rushing 2-pt conversion",
  "35": "Rushing 40+ yd TD bonus",
  "36": "Rushing 50+ yd TD bonus",
  "37": "Rushing 100-199 yd bonus",
  "38": "Rushing 200+ yd bonus",
  "42": "Receiving yards (per yard)",
  "43": "Receiving TD",
  "44": "Receiving 2-pt conversion",
  "45": "Receiving 40+ yd TD bonus",
  "46": "Receiving 50+ yd TD bonus",
  "53": "Points per reception",
  "56": "Receiving 100-199 yd bonus",
  "57": "Receiving 200+ yd bonus",
  "58": "Receiving yards (per yard)",
  "72": "Fumble lost",
  "79": "Fumble recovered for TD",
  "82": "Kick return fumble",
  "86": "Extra point made",
  "88": "Extra point missed",
};

export const statLabel = (id: string): string => STAT_LABELS[id] ?? `Stat #${id}`;

export interface ScoringSpan {
  from: number;
  to: number;
  points: number;
}
export interface ScoringChange {
  statId: string;
  label: string;
  spans: ScoringSpan[];
}

const PRIORITY = ["53", "4"];

/** Stats whose point value differs between seasons, as runs of consecutive equal seasons. */
export function scoringChanges(seasons: Season[]): ScoringChange[] {
  const sorted = [...seasons].sort((a, b) => a.year - b.year);
  const ids = new Set<string>();
  for (const s of sorted) for (const id of Object.keys(s.scoring ?? {})) ids.add(id);
  const changes: ScoringChange[] = [];
  for (const id of ids) {
    const spans: ScoringSpan[] = [];
    for (const s of sorted) {
      const points = s.scoring?.[id] ?? 0;
      const last = spans[spans.length - 1];
      if (last && last.points === points) last.to = s.year;
      else spans.push({ from: s.year, to: s.year, points });
    }
    if (spans.length > 1) changes.push({ statId: id, label: statLabel(id), spans });
  }
  const rank = (id: string) => {
    const i = PRIORITY.indexOf(id);
    return i === -1 ? PRIORITY.length : i;
  };
  return changes.sort((a, b) => rank(a.statId) - rank(b.statId) || Number(a.statId) - Number(b.statId));
}

export function formatSpan(span: ScoringSpan): string {
  const years = span.from === span.to ? String(span.from) : `${span.from}-${span.to}`;
  return `${years}: ${span.points}`;
}
