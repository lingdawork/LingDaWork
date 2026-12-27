import type { NavItem, NavSection } from "../../layouts/sidebarNav";

/**
 * Bottom-bar tabs, in thumb order.
 *
 * Kept to the four destinations a phone actually needs; everything else stays
 * reachable through the sidebar drawer, which keeps the full desktop map.
 * `workbench` is permission-gated in `buildNavSections`, so it silently drops
 * out for users without it instead of rendering a dead tab.
 */
export const MOBILE_TAB_KEYS = [
  "chat",
  "experts",
  "workbench",
  "personalization",
] as const;

export type MobileTabKey = (typeof MOBILE_TAB_KEYS)[number];

/**
 * Minimum touch target. 44px is the Apple HIG minimum; Material asks 48px of
 * height, which the bar's own min-height covers.
 */
export const MOBILE_TAB_MIN_TARGET_PX = 44;

/**
 * Pick the tab items out of the already permission-filtered nav sections, so
 * the bar never offers a destination the user cannot open.
 */
export function pickMobileTabs(sections: NavSection[]): NavItem[] {
  const byKey = new Map<string, NavItem>();
  for (const section of sections) {
    for (const item of section.items) byKey.set(item.key, item);
  }
  const tabs: NavItem[] = [];
  for (const key of MOBILE_TAB_KEYS) {
    const item = byKey.get(key);
    if (item) tabs.push(item);
  }
  return tabs;
}

/**
 * A bar needs at least two destinations to be worth a permanent 48px of
 * screen; below that the drawer is the better answer.
 */
export function shouldRenderMobileTabBar(opts: {
  isMobile: boolean;
  shellEnabled: boolean;
  tabCount: number;
}): boolean {
  if (!opts.isMobile || !opts.shellEnabled) return false;
  return opts.tabCount >= 2;
}
