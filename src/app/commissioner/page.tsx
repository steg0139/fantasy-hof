import { PageHeading } from "@/components/Card";
import { CommissionerView } from "@/components/CommissionerView";
import { draftSlotsInitial } from "@/lib/draftSlots/initial";

export const metadata = {
  title: "Commissioner | Fantasy Football Hall of Fame",
  robots: { index: false, follow: false },
};

export default function CommissionerPage() {
  const { state, names } = draftSlotsInitial();
  return (
    <>
      <PageHeading title="Commissioner" subtitle="Enter each manager's draft slot as they choose it." />
      <CommissionerView initial={state} names={names} />
    </>
  );
}
