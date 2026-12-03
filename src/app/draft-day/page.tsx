import { Suspense } from "react";
import { PageHeading } from "@/components/Card";
import { DraftDayView } from "@/components/DraftDayView";
import { draftDayView } from "@/lib/views";

export const metadata = { title: "Draft Day | Fantasy Football Hall of Fame" };

export default function DraftDayPage() {
  return (
    <>
      <PageHeading
        title="Draft Day"
        subtitle="The next draft order, every draft board on record, and how each manager tends to draft."
      />
      <Suspense fallback={<p className="text-slate-300">Loading draft day…</p>}>
        <DraftDayView data={draftDayView()} />
      </Suspense>
    </>
  );
}
