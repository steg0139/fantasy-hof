import { ManagerProfileView } from "@/components/ManagerProfile";
import {
  displayName,
  getDraftAwardsFile,
  getHeadToHeadFile,
  getLineupEfficiencyFile,
  getLuckFile,
  getManagersFile,
  getMinSeasonsAllTime,
  getOwnersMap,
  getPowerRankingsFile,
  getSeasons,
  getWaiverActivityFile,
  getWaiverGemsFile,
} from "@/lib/data";
import { buildManagerProfile, profileIds } from "@/lib/managerProfile";
import { visiblePowerRankings } from "@/lib/selectors";

export const dynamicParams = false;

export function generateStaticParams() {
  return profileIds(getManagersFile()).map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return { title: `${displayName(slug)} | Fantasy Football Hall of Fame` };
}

export default async function ManagerPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const seasons = getSeasons();
  const currentYear = getManagersFile().meta.current_year;
  const profile = buildManagerProfile(
    {
      owners: getOwnersMap(),
      seasons,
      managers: getManagersFile(),
      draftAwards: getDraftAwardsFile(),
      waiverGems: getWaiverGemsFile(),
      waiverActivity: getWaiverActivityFile(),
      luck: getLuckFile(),
      lineup: getLineupEfficiencyFile(),
      headToHead: getHeadToHeadFile(),
      power: visiblePowerRankings(getPowerRankingsFile(), currentYear),
      minSeasons: getMinSeasonsAllTime(),
    },
    slug,
  );
  return <ManagerProfileView profile={profile} />;
}
