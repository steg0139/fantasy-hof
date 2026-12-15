import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { activeNav, Nav, NAV_ITEMS, NAV_SECTIONS } from "./Nav";

let path = "/";
vi.mock("next/navigation", () => ({ usePathname: () => path }));

const render = (p: string) => {
  path = p;
  return renderToStaticMarkup(<Nav />);
};

describe("Nav", () => {
  it("puts every route in exactly one section", () => {
    const hrefs = NAV_ITEMS.map((t) => t.href);
    expect(new Set(hrefs).size).toBe(hrefs.length);
    expect(NAV_SECTIONS.map((s) => s.label)).toEqual([
      "Home",
      "This Season",
      "History",
      "Draft & Waivers",
      "League",
    ]);
  });

  it("uses the longest prefix to pick the active tab", () => {
    const sections = [
      { id: "a", label: "A", tabs: [{ href: "/lineup-efficiency", label: "Now" }] },
      { id: "b", label: "B", tabs: [{ href: "/lineup-efficiency/all-time", label: "All" }] },
    ];
    expect(activeNav("/lineup-efficiency/all-time", sections)?.section.id).toBe("b");
    expect(activeNav("/lineup-efficiency", sections)?.section.id).toBe("a");
    expect(activeNav("/nope", sections)).toBeNull();
  });

  it("marks the active section and sub-tab with aria-current and labels landmarks", () => {
    const out = render("/records");
    expect(out).toContain('aria-label="Sections"');
    expect(out).toContain('aria-label="History pages"');
    expect(out.match(/aria-current="page"/g)?.length).toBe(2);
    expect(out).toMatch(/aria-current="page"[^>]*>History</);
    expect(out).toMatch(/aria-current="page"[^>]*>Records</);
  });

  it("keeps the section active on nested paths", () => {
    const out = render("/all-time/x");
    expect(out).toMatch(/aria-current="page"[^>]*>History</);
    expect(out.match(/aria-current="page"/g)?.length).toBe(2);
  });
  it("lists Draft Slots after Draft Day under Draft & Waivers", () => {
    const draft = NAV_SECTIONS.find((s) => s.id === "draft");
    expect(draft?.tabs.map((t) => t.href)).toEqual(["/draft-day", "/draft-slots", "/draft-waivers"]);
    expect(render("/draft-slots")).toMatch(/aria-current="page"[^>]*>Draft Slots</);
  });
  it("selects League for a manager profile", () => {
    const out = render("/managers/josh-s");
    expect(out).toMatch(/aria-current="page"[^>]*>League</);
    expect(NAV_SECTIONS.find((s) => s.id === "league")?.tabs.map((t) => t.href)).toContain("/managers");
  });

  it("omits the sub-tab row for the single-page Home section", () => {
    const out = render("/");
    expect(out).not.toContain("Home pages");
    expect(out).toMatch(/aria-current="page"[^>]*>Home</);
  });
});
