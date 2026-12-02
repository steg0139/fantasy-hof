"use client";

import { usePathname, useRouter } from "next/navigation";
import { useSeasonParam } from "./useSeasonParam";

export interface SeasonOption {
  value: string;
  label: string;
}

/** Season picker that stores its value in ?season=. Render inside <Suspense>. */
export function SeasonSelect({
  options,
  fallback,
  label = "Season",
}: {
  options: SeasonOption[];
  fallback: string;
  label?: string;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const value = useSeasonParam(
    options.map((o) => o.value),
    fallback,
  );
  return (
    <div className="flex items-center gap-2">
      <label htmlFor="season-select" className="text-sm font-medium text-slate-300">
        {label}
      </label>
      <select
        id="season-select"
        value={value}
        onChange={(e) => router.replace(`${pathname}?season=${e.target.value}`, { scroll: false })}
        className="min-h-11 rounded-md border border-slate-600 bg-slate-900 px-3 py-1.5 text-slate-100"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export const yearOptions = (years: number[]): SeasonOption[] =>
  [...years].sort((a, b) => b - a).map((y) => ({ value: String(y), label: String(y) }));
