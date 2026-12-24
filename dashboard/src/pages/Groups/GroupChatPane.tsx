import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import cx from "classnames";
import { Bot, CheckCheck, Send, Users } from "lucide-react";
import { groupsApi, type GroupMessage, type GroupRecord } from "../../api/modules/groups";
import { groupColor, groupInitials } from "./GroupList";
import styles from "./index.module.less";

const POLL_MS = 6000;

function timeLabel(ts: number): string {
  const d = new Date(ts * 1000);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

export interface GroupChatPaneProps {
  group: GroupRecord;
  agentName?: string;
  onRefreshList?: () => void;
}

/** One room: message wall, composer, and the right-hand room card. */
export default function GroupChatPane({
  group,
  agentName,
  onRefreshList,
}: GroupChatPaneProps) {
  const { t } = useTranslation();
  const [messages, setMessages] = useState<GroupMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [draft, setDraft] = useState("");
  const [addressExpert, setAddressExpert] = useState(false);
  const [sending, setSending] = useState(false);
  const listRef = useRef<HTMLDivElement | null>(null);
  const stickToBottom = useRef(true);

  const load = useCallback(
    async (showSpinner = false) => {
      if (showSpinner) setLoading(true);
      try {
        const page = await groupsApi.messages(group.group_id, 80);
        setMessages(page.items);
      } catch {
        /* a room that lost its thread stays empty rather than alarming */
      } finally {
        if (showSpinner) setLoading(false);
      }
    },
    [group.group_id],
  );

  useEffect(() => {
    void load(true);
    void groupsApi.markRead(group.group_id).catch(() => undefined);
  }, [group.group_id, load]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      void load(false);
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [load]);

  useEffect(() => {
    if (!stickToBottom.current) return;
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages]);

  const handleScroll = () => {
    const el = listRef.current;
    if (!el) return;
    stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60;
  };

  const send = async () => {
    const text = draft.trim();
    if (!text || sending) return;
    setSending(true);
    stickToBottom.current = true;
    try {
      const created = await groupsApi.send(group.group_id, text, addressExpert);
      setMessages((prev) => [...prev, created]);
      setDraft("");
      onRefreshList?.();
    } finally {
      setSending(false);
    }
  };

  const expertLabel = agentName || t("chat.groupExpertFallback", "群内专家");

  return (
    <div className={styles.chat}>
      <div className={styles.chatHead}>
        <span
          className={styles.itemAvatar}
          style={{ background: groupColor(group.group_id, group.color) }}
        >
          {groupInitials(group.name)}
        </span>
        <div className={styles.chatHeadMain}>
          <div className={styles.chatTitle}>
            {group.name}
            <span className={styles.expertTag}>
              <Bot size={11} strokeWidth={2} />
              {expertLabel}
            </span>
          </div>
          <div className={styles.chatSub}>
            {t("chat.groupMemberCount", "{{count}} 人", {
              count: group.member_count,
            })}
            {group.description ? ` · ${group.description}` : ""}
          </div>
        </div>
      </div>

      <div className={styles.messages} ref={listRef} onScroll={handleScroll}>
        {loading ? (
          <div className={styles.chatEmpty}>{t("common.loading", "加载中…")}</div>
        ) : messages.length === 0 ? (
          <div className={styles.chatEmpty}>
            {t("chat.groupEmptyWall", "还没有消息，说点什么开始吧。")}
          </div>
        ) : (
          messages.map((msg) => {
            const mine = msg.is_me && msg.role === "user";
            const isExpert = msg.role === "assistant";
            const name = msg.sender_name || (isExpert ? expertLabel : "—");
            const initials = Array.from(name.trim()).slice(-2).join("");
            const color = isExpert
              ? "var(--fn-accent)"
              : groupColor(`${group.group_id}:${msg.sender_user_id ?? name}`, null);
            return (
              <div
                key={`${msg.seq}-${msg.message_id ?? ""}`}
                className={cx(styles.msgRow, mine && styles.msgRowMine)}
              >
                <span className={styles.msgAvatar} style={{ background: color }}>
                  {initials}
                </span>
                <div className={styles.msgBody}>
                  <div className={styles.msgMeta}>
                    <span className={styles.msgName}>{name}</span>
                    {isExpert && (
                      <span className={styles.expertTag}>
                        <Bot size={10} strokeWidth={2} />
                        {t("chat.groupExpertBadge", "专家")}
                      </span>
                    )}
                    <span>{timeLabel(msg.created_at)}</span>
                  </div>
                  <div
                    className={cx(
                      styles.bubble,
                      mine && styles.bubbleMine,
                      isExpert && styles.bubbleExpert,
                    )}
                  >
                    {msg.text}
                  </div>
                  {msg.addressed_expert && (
                    <div className={styles.msgFoot}>
                      <CheckCheck size={12} strokeWidth={2} />
                      {t("chat.groupMarkedExpert", "已标记给 {{name}}", {
                        name: expertLabel,
                      })}
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      <div className={styles.composer}>
        <div className={styles.composerBox}>
          <div className={styles.composerRow}>
            <textarea
              className={styles.composerInput}
              rows={1}
              value={draft}
              placeholder={t("chat.groupInputPlaceholder", "发消息给这个房间…")}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void send();
                }
              }}
            />
            <button
              type="button"
              className={styles.send}
              disabled={!draft.trim() || sending}
              onClick={() => void send()}
            >
              <Send size={13} strokeWidth={2} style={{ marginRight: 4 }} />
              {t("chat.send", "发送")}
            </button>
          </div>
          <div className={styles.composerTools}>
            <span className={styles.composerHint}>
              Enter {t("chat.groupSendHint", "发送，Shift+Enter 换行")}
            </span>
            <button
              type="button"
              className={cx(styles.expertToggle, addressExpert && styles.expertToggleOn)}
              onClick={() => setAddressExpert((v) => !v)}
            >
              <Bot size={12} strokeWidth={2} />
              {t("chat.groupAddressExpert", "同时给专家")}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/** Right-hand room card: people, the expert on call, shared context. */
export function GroupInfoPanel({
  group,
  agentName,
}: {
  group: GroupRecord;
  agentName?: string;
}) {
  const { t } = useTranslation();
  return (
    <aside className={styles.panel}>
      <div className={styles.panelSection}>
        <div className={styles.panelTitle}>
          <span>{t("chat.groupMembers", "成员")}</span>
          <span className={styles.personRole}>{group.member_count}</span>
        </div>
        {group.members.map((m) => (
          <div className={styles.person} key={m.user_id}>
            <span
              className={styles.personAvatar}
              style={{ background: groupColor(`${group.group_id}:${m.user_id}`, null) }}
            >
              {Array.from(m.name.trim()).slice(-2).join("")}
            </span>
            <span className={styles.personName}>{m.name}</span>
            <span className={styles.personRole}>
              {m.is_owner
                ? t("chat.groupOwner", "群主")
                : t("chat.groupMember", "成员")}
            </span>
          </div>
        ))}
      </div>

      <div className={styles.panelSection}>
        <div className={styles.panelTitle}>{t("chat.groupExpertOnCall", "在群专家")}</div>
        <div className={styles.panelCard}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span
              className={styles.personAvatar}
              style={{ background: "var(--fn-accent)" }}
            >
              {Array.from((agentName || "专家").trim()).slice(-2).join("")}
            </span>
            <div style={{ minWidth: 0 }}>
              <div style={{ color: "var(--fn-text-primary)", fontSize: 12.5 }}>
                {agentName || t("chat.groupExpertFallback", "群内专家")}
              </div>
              <div className={styles.personRole}>
                {t("chat.groupExpertScope", "只在这个房间里")}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className={styles.panelSection}>
        <div className={styles.panelTitle}>{t("chat.groupSharedContext", "共享上下文")}</div>
        <div className={styles.panelCard}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 6 }}>
            <Users size={12} strokeWidth={2} />
            {t("chat.groupContextHint", "消息对这个房间的所有人可见")}
          </div>
          <div className={styles.personRole}>
            {t(
              "chat.groupContextNote",
              "群里的对话可以作为上下文交给专家，不需要再复制一遍。",
            )}
          </div>
        </div>
      </div>
    </aside>
  );
}