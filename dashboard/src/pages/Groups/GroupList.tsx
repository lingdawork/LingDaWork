import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import cx from "classnames";
import { Search } from "lucide-react";
import type { GroupRecord } from "../../api/modules/groups";
import styles from "./index.module.less";

const PALETTE = [
  "#4C6FFF",
  "#0FA47A",
  "#E0803A",
  "#A05CE0",
  "#D9527A",
  "#3B9BB8",
];

/** Stable room colour so a room keeps its tile across reloads. */
export function groupColor(seed: string, fallback?: string | null): string {
  if (fallback) return fallback;
  let hash = 0;
  for (let i = 0; i < seed.length; i += 1) {
    hash = (hash * 31 + seed.charCodeAt(i)) % 9973;
  }
  return PALETTE[hash % PALETTE.length];
}

export function groupInitials(name: string): string {
  const trimmed = name.trim();
  if (!trimmed) return "#";
  // Chinese room names read better as the last two characters of the head word.
  const chars = Array.from(trimmed.replace(/^[^\p{L}\p{N}]+/u, ""));
  return chars.slice(0, 2).join("").toUpperCase();
}

function formatTime(ts: number): string {
  const now = Date.now() / 1000;
  const diff = now - ts;
  if (diff < 60) return "刚刚";
  if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`;
  if (diff < 86400 * 7) return `${Math.floor(diff / 86400)} 天前`;
  const d = new Date(ts * 1000);
  return `${d.getMonth() + 1}/${d.getDate()}`;
}

export interface GroupListProps {
  groups: GroupRecord[];
  loading?: boolean;
  activeGroupId?: string | null;
  onSelect: (group: GroupRecord) => void;
  onCreate: () => void;
  /** Hide the list header (the chat page reuses this column as-is). */
  compact?: boolean;
  /** Stretch to the enclosing column instead of fixing its own width. */
  fill?: boolean;
}

/** Second column for the 沟通 scope: rooms, newest activity first. */
export default function GroupList({
  groups,
  loading = false,
  activeGroupId,
  onSelect,
  onCreate,
  compact = false,
  fill = false,
}: GroupListProps) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return groups;
    return groups.filter((g) => {
      const hay = `${g.name} ${g.description ?? ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [groups, query]);

  return (
    <div className={cx(styles.list, fill && styles.listFill)}>
      {!compact && (
        <div className={styles.listHead}>
          <span className={styles.listTitle}>
            {t("chat.navScopeGroups", "沟通")}
            {groups.length > 0 ? ` · ${groups.length}` : ""}
          </span>
        </div>
      )}
      <div className={styles.listSearch}>
        <label
          style={{
            display: "flex",
            alignItems: "center",
            gap: 6,
            height: 30,
            padding: "0 9px",
            borderRadius: 8,
            border: "1px solid var(--fn-border)",
            background: "var(--fn-bg-container)",
          }}
        >
          <Search size={13} strokeWidth={2} color="var(--fn-text-tertiary)" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("chat.searchSessions", "搜索会话")}
            style={{
              flex: 1,
              minWidth: 0,
              border: "none",
              outline: "none",
              background: "transparent",
              fontSize: 12.5,
              color: "var(--fn-text-primary)",
            }}
          />
        </label>
      </div>

      <div className={styles.listBody}>
        {visible.length === 0 ? (
          <div className={styles.empty}>
            {loading ? (
              <div className={styles.emptyText}>{t("common.loading", "加载中…")}</div>
            ) : query ? (
              <div className={styles.emptyText}>
                {t("chat.noSearchResults", "没有匹配的会话")}
              </div>
            ) : (
              <>
                <p className={styles.emptyTitle}>
                  {t("chat.navScopeEmptyGroups", "还没有群聊")}
                </p>
                <p className={styles.emptyText}>
                  {t(
                    "chat.navScopeEmptyGroupsHint",
                    "把人拉进一个房间，需要的时候再把专家叫进来。",
                  )}
                </p>
                <button type="button" className={styles.emptyLink} onClick={onCreate}>
                  {t("chat.navScopeCreateGroup", "创建第一个群聊")}
                </button>
              </>
            )}
          </div>
        ) : (
          visible.map((group) => {
            const active = group.group_id === activeGroupId;
            return (
              <button
                key={group.group_id}
                type="button"
                className={cx(styles.item, active && styles.itemActive)}
                onClick={() => onSelect(group)}
              >
                <span
                  className={styles.itemAvatar}
                  style={{ background: groupColor(group.group_id, group.color) }}
                >
                  {groupInitials(group.name)}
                </span>
                <span className={styles.itemMain}>
                  <span className={styles.itemTop}>
                    <span className={styles.itemName}>{group.name}</span>
                    <span className={styles.itemTime}>
                      {formatTime(group.updated_at)}
                    </span>
                  </span>
                  <span className={styles.itemSnippet}>
                    {group.description ||
                      t("chat.groupMemberCount", "{{count}} 人", {
                        count: group.member_count,
                      })}
                  </span>
                </span>
                {group.mention_unread > 0 ? (
                  <span className={styles.itemMention} title={t("chat.groupMentioned", "有人 @ 你")}>
                    @
                  </span>
                ) : null}
                {group.unread_count > 0 && (
                  <span className={styles.itemBadge}>
                    {group.unread_count > 99 ? "99+" : group.unread_count}
                  </span>
                )}
              </button>
            );
          })
        )}
      </div>
    </div>
  );
}