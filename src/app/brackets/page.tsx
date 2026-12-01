import Link from "next/link";
import { Suspense } from "react";
import { BracketsView } from "@/components/BracketsView";
import { PageHeading } from "@/components/Card";
import { bracketSeasonViews } from "@/lib/views";

export const metadata = { title: "Brackets | Fantasy Football Hall of Fame" };

export default function BracketsPage() {
  return (
    <>
      <PageHeading title="Brackets and Draft Order" subtitle="Each season's playoff bracket in its actual format." />
      <p className="mb-4 text-slate-300">
        Looking for the regular season table?{" "}
        <Link href="/standings" className="text-amber-300 underline hover:text-amber-200">
          See Standings
        </Link>
        .
      </p>
      <Suspense fallback={<p className="text-slate-300">Loading seasons…</p>}>
        <BracketsView seasons={bracketSeasonViews()} />
      </Suspense>
    </>
  );
}
