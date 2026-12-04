/** The rule line shown on every page or card that ranks managers over several seasons. */
export const allTimeNoteText = (minSeasons: number) =>
  `Managers with fewer than ${minSeasons} seasons are not included.`;

export function AllTimeNote({ minSeasons, className = "" }: { minSeasons: number; className?: string }) {
  return <p className={`text-sm text-slate-300 ${className}`}>{allTimeNoteText(minSeasons)}</p>;
}
