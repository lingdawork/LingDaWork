import { useMemo } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { useCurrentUser } from "../../hooks/useCurrentUser";
import { buildNavSections } from "../../layouts/sidebarNav";
import { resolveSelectedKey } from "../../routes";
import { pickMobileTabs } from "./tabs";
import styles from "./index.module.less";

/**
 * Bottom navigation for the mobile shell.
 *
 * Renders nothing on desktop, when the shell flag is off, or when the user has
 * fewer than two reachable destinations. The bar deliberately stays visible
 * inside a conversation: mobile chat has no back affordance of its own, so the
 * `chat` tab is currently the only reliable way out of a thread.
 */
export default function MobileTabBar() {
  const { t } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();
  const user = useCurrentUser();

  const sections = useMemo(() => buildNavSections(user), [user]);
  const tabs = useMemo(() => pickMobileTabs(sections), [sections]);
  const activeKey = resolveSelectedKey(location.pathname);

  if (tabs.length < 2) {
    return null;
  }

  return (
    <nav className={styles.bar} aria-label={t("nav.primaryLabel", "主导航")}>
      {tabs.map((tab) => {
        const active = tab.key === activeKey;
        return (
          <button
            key={tab.key}
            type="button"
            className={active ? `${styles.item} ${styles.active}` : styles.item}
            aria-current={active ? "page" : undefined}
            onClick={() => {
              if (!active) navigate(tab.path);
            }}
          >
            <span className={styles.icon} aria-hidden="true">
              {tab.icon}
            </span>
            <span className={styles.label}>{t(tab.labelKey)}</span>
          </button>
        );
      })}
    </nav>
  );
}
