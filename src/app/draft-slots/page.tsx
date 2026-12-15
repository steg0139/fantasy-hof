import { PageHeading } from "@/components/Card";
import { DraftSlotsView } from "@/components/DraftSlotsView";
import { draftSlotsInitial } from "@/lib/draftSlots/initial";

export const metadata = { title: "Draft Slots | Fantasy Football Hall of Fame" };

export default function DraftSlotsPage() {
  const { state, names } = draftSlotsInitial();
  return (
    <>
      <PageHeading
        title="Draft Slots"
        subtitle="Who picks next and which draft positions are still open. This page updates by itself."
      />
      <DraftSlotsView initial={state} names={names} />
    </>
  );
}
