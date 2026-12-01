"use client";

import { useSearchParams } from "next/navigation";

/** Reads ?season= and falls back to `fallback` when absent or not in `valid`. Must render inside Suspense. */
export function useSeasonParam(valid: string[], fallback: string): string {
  const raw = useSearchParams().get("season");
  return raw && valid.includes(raw) ? raw : fallback;
}
