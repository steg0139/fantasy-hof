import type { ReactNode } from "react";

export function Card({
  title,
  children,
  className = "",
  accent = false,
  level = 2,
}: {
  title?: ReactNode;
  children: ReactNode;
  className?: string;
  accent?: boolean;
  /** Heading level of the title: 3 when the card sits under a section heading. */
  level?: 2 | 3;
}) {
  const Heading = level === 3 ? "h3" : "h2";
  return (
    <section
      className={`rounded-xl border p-4 sm:p-5 ${
        accent ? "border-amber-400/60 bg-amber-400/5" : "border-slate-800 bg-slate-900"
      } ${className}`}
    >
      {title ? <Heading className="mb-3 text-lg font-semibold text-slate-100">{title}</Heading> : null}
      {children}
    </section>
  );
}

export function PageHeading({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <header className="mb-6">
      <h1 className="text-2xl font-bold tracking-tight text-amber-400 sm:text-3xl">{title}</h1>
      {subtitle ? <p className="mt-1 text-slate-300">{subtitle}</p> : null}
    </header>
  );
}

export function EmptyState({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-lg border border-dashed border-slate-700 p-4 text-slate-300" role="status">
      {children}
    </p>
  );
}
