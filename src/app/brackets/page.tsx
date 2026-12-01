import { Suspense } from "react";
import { BracketsView } from "@/components/BracketsView";
import { PageHeading } from "@/components/Card";
import { bracketSeasonViews } from "@/lib/views";

export const metadata = { title: "Brackets | Fantasy Football Hall of Fame" };

export default function BracketsPage() {
  return (
    <>
      <PageHeading title="Brackets and Draft Order" subtitle="Each season's playoff bracket in its actual format." />
      <Suspense fallback={<p className="text-slate-300">Loading seasons…</p>}>
        <BracketsView seasons={bracketSeasonViews()} />
      </Suspense>
    </>
  );
}
