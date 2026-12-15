"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

export type NavTab = { href: string; label: string };
export type NavSection = { id: string; label: string; tabs: NavTab[] };

// Later features add their pages here once the route exists.
export const NAV_SECTIONS: NavSection[] = [
  { id: "home", label: "Home", tabs: [{ href: "/", label: "Trophy Room" }] },
  {
    id: "season",
    label: "This Season",
    tabs: [
      { href: "/power-rankings", label: "Power Rankings" },
      { href: "/standings", label: "Standings" },
      { href: "/brackets", label: "Brackets" },
      { href: "/awards", label: "Weekly Awards" },
      { href: "/lineup-efficiency", label: "Lineup Efficiency" },
    ],
  },
  {
    id: "history",
    label: "History",
    tabs: [
      { href: "/records", label: "Records" },
      { href: "/all-time", label: "All-Time" },
      { href: "/median", label: "Median Lab" },
      { href: "/luck", label: "Luck Index" },
      { href: "/lineup-efficiency/all-time", label: "Lineup (All-Time)" },
    ],
  },
  {
    id: "draft",
    label: "Draft & Waivers",
    tabs: [
      { href: "/draft-day", label: "Draft Day" },
      { href: "/draft-slots", label: "Draft Slots" },
      { href: "/draft-waivers", label: "Hall of Fame" },
    ],
  },
  { id: "league", label: "League", tabs: [
      { href: "/managers", label: "Managers" },
      { href: "/constitution", label: "Constitution" },
    ],
  },
];

export const NAV_ITEMS: NavTab[] = NAV_SECTIONS.flatMap((s) => s.tabs);

function matches(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

/** Longest-prefix match across every sub-tab; returns the section and tab. */
export function activeNav(
  pathname: string,
  sections: NavSection[] = NAV_SECTIONS,
): { section: NavSection; tab: NavTab } | null {
  let best: { section: NavSection; tab: NavTab } | null = null;
  for (const section of sections) {
    for (const tab of section.tabs) {
      if (matches(pathname, tab.href) && (!best || tab.href.length > best.tab.href.length)) {
        best = { section, tab };
      }
    }
  }
  return best;
}

export function Nav() {
  const pathname = usePathname();
  const active = activeNav(pathname);
  const activeRef = useRef<HTMLAnchorElement>(null);
  const sections = NAV_SECTIONS.filter((s) => s.tabs.length > 0);
  const current = active?.section ?? null;

  useEffect(() => {
    activeRef.current?.scrollIntoView?.({ block: "nearest", inline: "center" });
  }, [pathname]);

  return (
    <>
      <nav
        aria-label="Sections"
        className="fixed inset-x-0 bottom-0 z-40 border-t border-slate-800 bg-slate-900 pb-[env(safe-area-inset-bottom)] sm:static sm:border-0 sm:bg-transparent sm:pb-0"
      >
        <ul className="flex sm:gap-1">
          {sections.map((section) => {
            const on = current?.id === section.id;
            return (
              <li key={section.id} className="min-w-0 flex-1 sm:flex-none">
                <Link
                  href={section.tabs[0].href}
                  aria-current={on ? "page" : undefined}
                  className={`flex min-h-11 items-center justify-center px-1 text-center text-xs font-medium leading-tight sm:rounded-md sm:px-3 sm:text-sm ${
                    on
                      ? "text-amber-400 sm:bg-amber-400 sm:text-slate-950"
                      : "text-slate-300 hover:bg-slate-800 hover:text-slate-100"
                  }`}
                >
                  {section.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      {current && current.tabs.length > 1 ? (
        <nav
          aria-label={`${current.label} pages`}
          className="-mx-4 overflow-x-auto px-4 sm:order-last sm:mx-0 sm:w-full sm:px-0"
        >
          <ul className="flex gap-1 whitespace-nowrap">
            {current.tabs.map((tab) => {
              const on = active?.tab.href === tab.href;
              return (
                <li key={tab.href}>
                  <Link
                    ref={on ? activeRef : undefined}
                    href={tab.href}
                    aria-current={on ? "page" : undefined}
                    className={`flex min-h-11 items-center rounded-full px-4 text-sm font-medium ${
                      on
                        ? "bg-amber-400 text-slate-950"
                        : "text-slate-300 hover:bg-slate-800 hover:text-slate-100"
                    }`}
                  >
                    {tab.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      ) : null}
    </>
  );
}
