import Link from "next/link";
import { getManagersFile, displayName } from "@/lib/data";

const LINKED = new Set(getManagersFile().managers.map((m) => m.id));

/** A manager's name linking to their profile. Falls back to plain text when the id has no profile page. */
export function ManagerLink({
  id,
  name,
  className = "",
}: {
  id: string | null | undefined;
  /** Text to show; defaults to the manager's display name. */
  name?: string;
  className?: string;
}) {
  const text = name ?? displayName(id);
  if (!id || !LINKED.has(id)) return <>{text}</>;
  return (
    <Link
      href={`/managers/${id}`}
      className={`rounded underline decoration-slate-600 underline-offset-2 hover:text-amber-300 hover:decoration-amber-300 ${className}`}
    >
      {text}
    </Link>
  );
}
