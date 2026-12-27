import { describe, expect, it } from "vitest";

import type { NavItem, NavSection } from "../../layouts/sidebarNav";
import { pickMobileTabs, shouldRenderMobileTabBar } from "./tabs";

function item(key: string): NavItem {
  return {
    key,
    path: `/${key}`,
    icon: null,
    labelKey: `nav.${key}`,
  };
}

function sections(keys: string[]): NavSection[] {
  // Mirror the real shape: one ungrouped top block plus a grouped settings block.
  return [{ items: keys.slice(0, 2).map(item) }, { items: keys.slice(2).map(item) }];
}

describe("pickMobileTabs", () => {
  it("keeps thumb order regardless of section order", () => {
    const tabs = pickMobileTabs(
      sections(["personalization", "workbench", "experts", "chat"]),
    );
    expect(tabs.map((tab) => tab.key)).toEqual([
      "chat",
      "experts",
      "workbench",
      "personalization",
    ]);
  });

  it("drops permission-gated destinations instead of rendering dead tabs", () => {
    const tabs = pickMobileTabs(sections(["chat", "experts"]));
    expect(tabs.map((tab) => tab.key)).toEqual(["chat", "experts"]);
  });

  it("ignores nav items that are not mobile destinations", () => {
    const tabs = pickMobileTabs(
      sections(["chat", "experts", "workbench", "personalization", "admin-users"]),
    );
    expect(tabs.map((tab) => tab.key)).not.toContain("admin-users");
    expect(tabs).toHaveLength(4);
  });
});

describe("shouldRenderMobileTabBar", () => {
  it("renders only on mobile with the shell flag on", () => {
    expect(
      shouldRenderMobileTabBar({ isMobile: true, shellEnabled: true, tabCount: 4 }),
    ).toBe(true);
    expect(
      shouldRenderMobileTabBar({
        isMobile: false,
        shellEnabled: true,
        tabCount: 4,
      }),
    ).toBe(false);
    expect(
      shouldRenderMobileTabBar({ isMobile: true, shellEnabled: false, tabCount: 4 }),
    ).toBe(false);
  });

  it("needs at least two destinations to justify the height", () => {
    expect(
      shouldRenderMobileTabBar({ isMobile: true, shellEnabled: true, tabCount: 1 }),
    ).toBe(false);
    expect(
      shouldRenderMobileTabBar({ isMobile: true, shellEnabled: true, tabCount: 2 }),
    ).toBe(true);
  });
});
