import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import cx from "classnames";
import { Dropdown, Input, Modal, Popconfirm, Select } from "antd";
import {
  AtSign,
  Bell,
  BellOff,
  Bot,
  CheckCheck,
  FileText,
  FolderOpen,
  MoreHorizontal,
  Paperclip,
  Pencil,
  Plus,
  Reply,
  Search,
  Send,
  Undo2,
  Users,
  X,
} from "lucide-react";
import Markdown from "../../components/Markdown/LazyMarkdown";
import {
  groupsApi,
  type GroupCandidate,
  type GroupMessage,
  type GroupRecord,
} from "../../api/modules/groups";
import { uploadFile } from "../../api/modules/upload";
import MediaPreview from "../Agent/Workspace/components/MediaPreview";
import { getMediaKind } from "../Agent/Workspace/utils/mediaKind";
import type {
  GroupAttachment,
  GroupRoomFile,
} from "../../api/modules/groups";
import { apiErrorMessage } from "../../utils/apiError";
import { isOwnedExpert } from "../../utils/sharedExpert";
import { useAgent } from "../../context/AgentContext";
import { message } from "@/utils/antdMessage";
import { groupColor, groupInitials } from "./GroupList";
import styles from "./index.module.less";

const POLL_MS = 6000;
const NOTIFY_KEY = "ldw_group_notify";

/** The desktop shell raises OS notifications directly, with no prompt to answer. */
function inDesktopShell(): boolean {
  return (
    typeof navigator !== "undefined" && navigator.userAgent.includes("Electron")
  );
}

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
  const navigate = useNavigate();
  const { agents } = useAgent();
  // Same pool the create drawer offers: experts this account owns, not teams
  // and not bridge stubs.
  const swapChoices = useMemo(
    () =>
      agents
        .filter((item) => item.kind !== "team" && !item.bridge && isOwnedExpert(item))
        .map((item) => ({ value: item.agent_id, label: item.name })),
    [agents],
  );
  const [messages, setMessages] = useState<GroupMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [draft, setDraft] = useState("");
  const [addressExpert, setAddressExpert] = useState(false);
  const [sending, setSending] = useState(false);
  const [expertThinking, setExpertThinking] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [searchHits, setSearchHits] = useState<GroupMessage[]>([]);
  const [searching, setSearching] = useState(false);
  const [jumpSeq, setJumpSeq] = useState(0);
  const [replyTarget, setReplyTarget] = useState<GroupMessage | null>(null);
  const [editing, setEditing] = useState<GroupMessage | null>(null);
  const [filesOpen, setFilesOpen] = useState(false);
  const [roomFiles, setRoomFiles] = useState<GroupRoomFile[]>([]);
  const [editingText, setEditingText] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);
  const [notifyOn, setNotifyOn] = useState(
    () => window.localStorage.getItem(NOTIFY_KEY) === "1",
  );
  const seenSeq = useRef(0);
  // Polling reads it inside a long-lived callback, so it must not be a closure
  // value that goes stale after the first render.
  const notifyRef = useRef(notifyOn);
  useEffect(() => {
    notifyRef.current = notifyOn;
  }, [notifyOn]);
  const [pendingFiles, setPendingFiles] = useState<GroupAttachment[]>([]);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const pendingSeq = useRef(0);
  const listRef = useRef<HTMLDivElement | null>(null);
  const stickToBottom = useRef(true);

  const load = useCallback(
    async (showSpinner = false) => {
      if (showSpinner) setLoading(true);
      try {
        const page = await groupsApi.messages(group.group_id, 80);
        const latest = page.items.length
          ? page.items[page.items.length - 1].seq
          : 0;
        if (seenSeq.current > 0) {
          notifyIncoming(
            page.items.filter(
              (m) => m.seq > seenSeq.current && m.role === "user" && !m.is_me,
            ),
          );
        }
        seenSeq.current = Math.max(seenSeq.current, latest);
        setMessages(page.items);
        if (pendingSeq.current) {
          const answered = page.items.some(
            (m) => m.role === "assistant" && m.seq > pendingSeq.current,
          );
          if (answered) {
            pendingSeq.current = 0;
            setExpertThinking(false);
          }
        }
      } catch {
        /* a room that lost its thread stays empty rather than alarming */
      } finally {
        if (showSpinner) setLoading(false);
      }
    },
    [group.group_id],
  );

  useEffect(() => {
    seenSeq.current = 0;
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

  const runSearch = async () => {
    const needle = searchQ.trim();
    if (!needle) {
      setSearchHits([]);
      return;
    }
    setSearching(true);
    try {
      const res = await groupsApi.search(group.group_id, needle, 30);
      setSearchHits(res.items);
    } catch {
      setSearchHits([]);
    } finally {
      setSearching(false);
    }
  };

  // Opening a hit loads the window that ends at it, so an old line is reachable
  // without paging the whole wall back first.
  const jumpTo = async (seq: number) => {
    setSearchOpen(false);
    setJumpSeq(seq);
    if (!messages.some((m) => m.seq === seq)) {
      try {
        const page = await groupsApi.messages(group.group_id, 40, seq + 1);
        setMessages(page.items);
      } catch {
        /* the wall keeps what it had */
      }
    }
    window.setTimeout(() => setJumpSeq(0), 3000);
  };

  useEffect(() => {
    if (!jumpSeq) return;
    const el = document.getElementById(`ldw-group-seq-${jumpSeq}`);
    if (el) el.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [jumpSeq, messages]);

  const openFiles = async () => {
    setFilesOpen(true);
    try {
      const res = await groupsApi.files(group.group_id);
      setRoomFiles(res.items);
    } catch {
      setRoomFiles([]);
    }
  };

  const openEdit = (msg: GroupMessage) => {
    setEditing(msg);
    setEditingText(msg.text);
  };

  const saveEdit = async () => {
    if (!editing) return;
    const text = editingText.trim();
    if (!text || savingEdit) return;
    setSavingEdit(true);
    try {
      const updated = await groupsApi.editMessage(group.group_id, editing.seq, text);
      setMessages((prev) =>
        prev.map((m) => (m.seq === updated.seq ? { ...m, ...updated } : m)),
      );
      setEditing(null);
    } catch (err) {
      message.warning(
        apiErrorMessage(err, t("chat.groupEditFailed", "这条没能改，可能过了可编辑时间。"), t),
      );
    } finally {
      setSavingEdit(false);
    }
  };

  const revokeLine = (msg: GroupMessage) => {
    Modal.confirm({
      title: t("chat.groupRevokeConfirm", "撤回这条消息？"),
      content: t("chat.groupRevokeHint", "群里所有人都会看到「已撤回」，原文不再显示。"),
      okText: t("chat.groupRevokeOk", "撤回"),
      cancelText: t("common.cancel", "取消"),
      onOk: async () => {
        try {
          const updated = await groupsApi.revokeMessage(group.group_id, msg.seq);
          setMessages((prev) =>
            prev.map((m) => (m.seq === updated.seq ? { ...m, ...updated } : m)),
          );
        } catch (err) {
          message.warning(
            apiErrorMessage(err, t("chat.groupRevokeFailed", "这条没能撤回。"), t),
          );
        }
      },
    });
  };

  const notifyIncoming = (rows: GroupMessage[]) => {
    if (!notifyRef.current) return;
    if (typeof Notification === "undefined") return;
    if (!inDesktopShell() && Notification.permission !== "granted") return;
    // Already looking at the newest line: a popup would only repeat the screen.
    if (!document.hidden && stickToBottom.current) return;
    const last = rows[rows.length - 1];
    const who = last.sender_name || t("chat.groupSomeone", "有人");
    const body =
      rows.length > 1
        ? t("chat.groupNotifyMany", "{{name}} 等 {{count}} 条新消息", {
            name: who,
            count: rows.length,
          })
        : t("chat.groupNotifyOne", "{{name}}：{{text}}", {
            name: who,
            text: (last.text || t("chat.groupNotifyFile", "发来附件")).slice(0, 60),
          });
    const note = new Notification(group.name, { body, tag: group.group_id });
    note.onclick = () => {
      window.focus();
      note.close();
    };
  };

  const toggleNotify = async () => {
    if (typeof Notification === "undefined") return;
    if (inDesktopShell() || Notification.permission === "granted") {
      const next = !notifyOn;
      setNotifyOn(next);
      window.localStorage.setItem(NOTIFY_KEY, next ? "1" : "0");
      return;
    }
    const permission = await Notification.requestPermission();
    const next = permission === "granted";
    setNotifyOn(next);
    window.localStorage.setItem(NOTIFY_KEY, next ? "1" : "0");
  };

  const attachFiles = async (picked: FileList | null) => {
    if (!picked || picked.length === 0) return;
    if (!group.agent_id) {
      message.warning(
        t("chat.groupNoExpertForFiles", "这个房间还没绑在群专家，先绑一个再发文件。"),
      );
      return;
    }
    setUploading(true);
    try {
      for (const file of Array.from(picked).slice(0, 5)) {
        const res = await uploadFile(group.agent_id, file);
        setPendingFiles((prev) => [
          ...prev,
          {
            filename: res.filename,
            media_type: res.media_type,
            url: res.access_url || res.url,
            path: res.path,
          },
        ]);
      }
    } catch (err) {
      message.warning(
        apiErrorMessage(err, t("chat.groupUploadFailed", "文件没传上去，再试一次。"), t),
      );
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const send = async () => {
    const text = draft.trim();
    if (sending) return;
    if (!text && pendingFiles.length === 0) return;
    setSending(true);
    stickToBottom.current = true;
    try {
      const created = await groupsApi.send(
        group.group_id,
        text,
        addressExpert,
        pendingFiles,
        replyTarget?.seq ?? null,
      );
      setMessages((prev) => [...prev, created]);
      setDraft("");
      setPendingFiles([]);
      setReplyTarget(null);
      onRefreshList?.();
      // The expert answers asynchronously on this same wall; only report the
      // cases the reader cannot see for themselves.
      if (created.expert_state === "no_model") {
        message.warning(
          t(
            "chat.groupExpertNoModel",
            "专家还没接上模型：先到「管理 → 模型配置」启用一个，这条标记会留在墙上。",
          ),
        );
      } else if (created.expert_state === "failed") {
        message.warning(t("chat.groupExpertFailed", "专家这次没接上，稍后再试。"));
      } else if (created.expert_state === "queued") {
        // One turn runs at a time per room: this message waits for the previous
        // answer to land and then starts on its own, nothing else to do here.
        message.info(
          t(
            "chat.groupExpertQueued",
            "专家正在回答上一条，这条排在后面，会自动接着回。",
          ),
        );
        window.setTimeout(() => void load(false), 4000);
      } else if (created.expert_state === "dispatched") {
        // The reply lands on this wall a moment later. Show that the expert is
        // reading, and check a few times instead of waiting for the slow poll.
        pendingSeq.current = created.seq;
        setExpertThinking(true);
        window.setTimeout(() => void load(false), 1500);
        window.setTimeout(() => void load(false), 4000);
        window.setTimeout(() => {
          if (pendingSeq.current === created.seq) {
            pendingSeq.current = 0;
            setExpertThinking(false);
          }
        }, 90000);
      }
    } finally {
      setSending(false);
    }
  };

  const expertLabel = agentName || t("chat.groupExpertFallback", "群内专家");

  // Room settings live on the room itself: rename, swap the expert, dissolve.
  const [renameOpen, setRenameOpen] = useState(false);
  const [renameValue, setRenameValue] = useState("");
  const [expertOpen, setExpertOpen] = useState(false);
  const [expertValue, setExpertValue] = useState<string | null>(null);
  const [dissolveOpen, setDissolveOpen] = useState(false);
  const [savingHead, setSavingHead] = useState(false);

  const openExpert = () => {
    setExpertValue(group.agent_id ?? null);
    setExpertOpen(true);
  };

  const submitExpert = async () => {
    if (!expertValue || expertValue === group.agent_id) {
      setExpertOpen(false);
      return;
    }
    setSavingHead(true);
    try {
      await groupsApi.update(group.group_id, { agent_id: expertValue });
      message.success(t("chat.groupExpertSwapped", "在群专家已更换"));
      setExpertOpen(false);
      onRefreshList?.();
    } catch (err) {
      message.error(apiErrorMessage(err, t("chat.groupSaveFailed", "保存失败，稍后再试"), t));
    } finally {
      setSavingHead(false);
    }
  };

  const openRename = () => {
    setRenameValue(group.name);
    setRenameOpen(true);
  };

  const submitRename = async () => {
    const next = renameValue.trim();
    if (!next) {
      message.warning(t("chat.groupNameRequired", "先给这个群起个名字"));
      return;
    }
    setSavingHead(true);
    try {
      await groupsApi.update(group.group_id, { name: next });
      message.success(t("chat.groupRenamed", "群名已更新"));
      setRenameOpen(false);
      onRefreshList?.();
    } catch (err) {
      message.error(apiErrorMessage(err, t("chat.groupSaveFailed", "保存失败，稍后再试"), t));
    } finally {
      setSavingHead(false);
    }
  };

  const submitDissolve = async () => {
    setSavingHead(true);
    try {
      await groupsApi.remove(group.group_id);
      message.success(t("chat.groupDissolved", "群聊已解散"));
      setDissolveOpen(false);
      navigate("/chat", { state: { chatNavScope: "groups" } });
    } catch (err) {
      message.error(apiErrorMessage(err, t("chat.groupSaveFailed", "保存失败，稍后再试"), t));
    } finally {
      setSavingHead(false);
    }
  };

  const otherMembers = group.members.filter((m) => !m.is_me);
  const readByCount = (seq: number) =>
    otherMembers.filter((m) => (m.last_read_seq ?? 0) >= seq).length;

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
        <button
          type="button"
          className={cx(styles.headAction, searchOpen && styles.headActionOn)}
          aria-label={t("chat.groupSearch", "搜索本群")}
          onClick={() => setSearchOpen((v) => !v)}
        >
          <Search size={15} strokeWidth={2} />
        </button>
        <button
          type="button"
          className={styles.headAction}
          aria-label={t("chat.groupFiles", "群文件")}
          onClick={() => void openFiles()}
        >
          <FolderOpen size={15} strokeWidth={2} />
        </button>
        <button
          type="button"
          className={cx(styles.headAction, notifyOn && styles.headActionOn)}
          aria-label={
            notifyOn
              ? t("chat.groupNotifyOn", "关闭新消息提醒")
              : t("chat.groupNotifyOff", "开启新消息提醒")
          }
          onClick={() => void toggleNotify()}
        >
          {notifyOn ? <Bell size={15} strokeWidth={2} /> : <BellOff size={15} strokeWidth={2} />}
        </button>
        {group.is_owner && (
          <Dropdown
            trigger={["click"]}
            placement="bottomRight"
            menu={{
              items: [
                { key: "rename", label: t("chat.groupRename", "修改群名") },
                {
                  key: "expert",
                  label: t("chat.groupSwapExpert", "更换在群专家"),
                },
                {
                  key: "dissolve",
                  label: t("chat.groupDissolve", "解散群聊"),
                  danger: true,
                },
              ],
              onClick: ({ key }) => {
                if (key === "rename") openRename();
                if (key === "expert") openExpert();
                if (key === "dissolve") setDissolveOpen(true);
              },
            }}
          >
            <button
              type="button"
              className={styles.headAction}
              aria-label={t("chat.groupSettings", "群设置")}
            >
              <MoreHorizontal size={15} strokeWidth={2} />
            </button>
          </Dropdown>
        )}
      </div>

      {searchOpen && (
        <div className={styles.searchBar}>
          <Input
            size="small"
            allowClear
            autoFocus
            value={searchQ}
            placeholder={t("chat.groupSearchPlaceholder", "搜索本群消息，回车确认")}
            onChange={(e) => setSearchQ(e.target.value)}
            onPressEnter={() => void runSearch()}
          />
          <button
            type="button"
            className={styles.searchGo}
            onClick={() => void runSearch()}
          >
            {searching ? t("common.loading", "加载中…") : t("chat.groupSearchGo", "搜索")}
          </button>
          {searchHits.length > 0 && (
            <div className={styles.searchHits}>
              {searchHits.map((hit) => (
                <button
                  key={`${hit.seq}-${hit.message_id ?? ""}`}
                  type="button"
                  className={styles.searchHit}
                  onClick={() => void jumpTo(hit.seq)}
                >
                  <span className={styles.searchHitMeta}>
                    {hit.role === "assistant" ? expertLabel : hit.sender_name}
                    {" · "}
                    {timeLabel(hit.created_at)}
                  </span>
                  <span className={styles.searchHitText}>{hit.text}</span>
                </button>
              ))}
            </div>
          )}
          {!searching && searchQ.trim() !== "" && searchHits.length === 0 && (
            <div className={styles.searchEmpty}>
              {t("chat.groupSearchNoHit", "没有匹配的消息")}
            </div>
          )}
        </div>
      )}

      <div className={styles.messages} ref={listRef} onScroll={handleScroll}>
        {loading ? (
          <div className={styles.chatEmpty}>{t("common.loading", "加载中…")}</div>
        ) : messages.length === 0 && !expertThinking ? (
          <div className={styles.chatEmpty}>
            {t("chat.groupEmptyWall", "还没有消息，说点什么开始吧。")}
          </div>
        ) : (
          messages
            // A turn can leave an empty expert row behind; an empty bubble
            // says nothing, so it stays off the wall.
            .filter(
              (msg) =>
                !!msg.text?.trim() ||
                !!msg.attachments?.length ||
                msg.role === "user",
            )
            .map((msg) => {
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
                id={`ldw-group-seq-${msg.seq}`}
                className={cx(
                  styles.msgRow,
                  mine && styles.msgRowMine,
                  isExpert && styles.msgRowExpert,
                  jumpSeq === msg.seq && styles.msgRowJump,
                )}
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
                    {msg.mention_all && !msg.revoked && (
                      <span className={styles.everyoneTag}>
                        <AtSign size={10} strokeWidth={2} />
                        {t("chat.groupEveryone", "所有人")}
                      </span>
                    )}
                    <span>{timeLabel(msg.created_at)}</span>
                  </div>
                  <div
                    className={cx(
                      styles.bubble,
                      mine && styles.bubbleMine,
                      isExpert && styles.bubbleExpert,
                      msg.mentions_me && styles.bubbleMentionsMe,
                    )}
                  >
                    {msg.revoked ? (
                      <span className={styles.revokedLine}>
                        {t("chat.groupRevoked", "这条消息已撤回")}
                      </span>
                    ) : null}
                    {/* The expert answers in Markdown, the same way its replies
                        render in a normal conversation; people type plain text. */}
                    {!msg.revoked && msg.reply_to && (
                      <button
                        type="button"
                        className={styles.quote}
                        onClick={() => void jumpTo(msg.reply_to!.seq)}
                      >
                        <span className={styles.quoteWho}>
                          {msg.reply_to.sender_name}
                        </span>
                        <span className={styles.quoteText}>
                          {msg.reply_to.text ||
                            t("chat.groupQuoteFile", "{{count}} 个附件", {
                              count: msg.reply_to.attachments,
                            })}
                        </span>
                      </button>
                    )}
                    {!msg.revoked && msg.text
                      ? isExpert
                        ? <Markdown content={msg.text} />
                        : msg.text
                      : null}
                    {!msg.revoked && msg.edited && (
                      <span className={styles.editedTag}>
                        {t("chat.groupEdited", "已编辑")}
                      </span>
                    )}
                    {!msg.revoked && !!msg.attachments?.length && (
                      <div className={styles.msgFiles}>
                        {msg.attachments.map((file) => {
                          const kind = getMediaKind(file.path || file.filename);
                          // Workspace media is tenant-guarded, so it has to come
                          // through an authorised blob fetch rather than an <img>.
                          return kind ? (
                            <MediaPreview
                              key={file.url}
                              agentId={group.agent_id ?? undefined}
                              path={file.path || file.filename}
                              kind={kind}
                              fromWorkspace={false}
                            />
                          ) : (
                            <a
                              key={file.url}
                              className={styles.msgFile}
                              href={file.url}
                              target="_blank"
                              rel="noreferrer"
                            >
                              <FileText size={12} strokeWidth={2} />
                              {file.filename}
                            </a>
                          );
                        })}
                      </div>
                    )}
                  </div>
                  {!msg.revoked && (
                    <div className={styles.msgActions}>
                      <button
                        type="button"
                        className={styles.msgAction}
                        aria-label={t("chat.groupReply", "回复")}
                        onClick={() => setReplyTarget(msg)}
                      >
                        <Reply size={13} strokeWidth={2} />
                      </button>
                      {mine && (
                        <button
                          type="button"
                          className={styles.msgAction}
                          aria-label={t("chat.groupEdit", "编辑")}
                          onClick={() => openEdit(msg)}
                        >
                          <Pencil size={13} strokeWidth={2} />
                        </button>
                      )}
                      {mine && (
                        <button
                          type="button"
                          className={styles.msgAction}
                          aria-label={t("chat.groupRevoke", "撤回")}
                          onClick={() => revokeLine(msg)}
                        >
                          <Undo2 size={13} strokeWidth={2} />
                        </button>
                      )}
                    </div>
                  )}
                  {mine && otherMembers.length > 1 && (
                    <div className={styles.msgFoot}>
                      <CheckCheck size={12} strokeWidth={2} />
                      {readByCount(msg.seq) > 0
                        ? t("chat.groupReadBy", "{{count}} 人已读", {
                            count: readByCount(msg.seq),
                          })
                        : t("chat.groupUnreadBy", "还没人看")}
                    </div>
                  )}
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
        {expertThinking && (
          <div className={styles.msgRow}>
            <span className={styles.msgAvatar} style={{ background: "var(--fn-accent)" }}>
              {Array.from(expertLabel.trim()).slice(-2).join("")}
            </span>
            <div className={styles.msgBody}>
              <div className={styles.msgMeta}>
                <span className={styles.msgName}>{expertLabel}</span>
                <span className={styles.expertTag}>
                  <Bot size={10} strokeWidth={2} />
                  {t("chat.groupExpertBadge", "专家")}
                </span>
              </div>
              <div className={cx(styles.bubble, styles.bubbleExpert)}>
                {t("chat.groupExpertThinking", "正在看这条消息…")}
              </div>
            </div>
          </div>
        )}
      </div>

      <div className={styles.composer}>
        <div className={styles.composerBox}>
          {replyTarget && (
            <div className={styles.composerQuote}>
              <span className={styles.quoteWho}>{replyTarget.sender_name}</span>
              <span className={styles.quoteText}>
                {(replyTarget.text ||
                  t("chat.groupQuoteFile", "{{count}} 个附件", {
                    count: replyTarget.attachments?.length ?? 0,
                  })
                ).slice(0, 60)}
              </span>
              <button
                type="button"
                className={styles.pendingRemove}
                onClick={() => setReplyTarget(null)}
              >
                ×
              </button>
            </div>
          )}
          {pendingFiles.length > 0 && (
            <div className={styles.pendingFiles}>
              {pendingFiles.map((file) => (
                <span key={file.url} className={styles.pendingFile}>
                  <Paperclip size={11} strokeWidth={2} />
                  <span className={styles.pendingName}>{file.filename}</span>
                  <button
                    type="button"
                    className={styles.pendingRemove}
                    onClick={() =>
                      setPendingFiles((prev) =>
                        prev.filter((item) => item.url !== file.url),
                      )
                    }
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          )}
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
              disabled={(!draft.trim() && pendingFiles.length === 0) || sending}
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
            <input
              ref={fileInputRef}
              type="file"
              multiple
              hidden
              onChange={(e) => void attachFiles(e.target.files)}
            />
            <button
              type="button"
              className={styles.expertToggle}
              disabled={uploading}
              onClick={() => fileInputRef.current?.click()}
            >
              <Paperclip size={12} strokeWidth={2} />
              {uploading
                ? t("chat.groupUploading", "上传中…")
                : t("chat.groupAttach", "附件")}
            </button>
            <button
              type="button"
              className={styles.expertToggle}
              onClick={() =>
                setDraft((prev) =>
                  prev.includes("@所有人")
                    ? prev
                    : `${prev}${prev && !prev.endsWith(" ") ? " " : ""}@所有人 `,
                )
              }
            >
              <AtSign size={12} strokeWidth={2} />
              {t("chat.groupAtEveryone", "@所有人")}
            </button>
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

      <Modal
        open={renameOpen}
        title={t("chat.groupRename", "修改群名")}
        okText={t("common.save", "保存")}
        cancelText={t("common.cancel", "取消")}
        confirmLoading={savingHead}
        onOk={() => void submitRename()}
        onCancel={() => setRenameOpen(false)}
      >
        <Input
          value={renameValue}
          onChange={(e) => setRenameValue(e.target.value)}
          onPressEnter={() => void submitRename()}
          placeholder={t("chat.groupNamePlaceholder", "比如 项目-Alpha")}
          maxLength={40}
        />
      </Modal>

      <Modal
        open={expertOpen}
        title={t("chat.groupSwapExpert", "更换在群专家")}
        okText={t("common.save", "保存")}
        cancelText={t("common.cancel", "取消")}
        confirmLoading={savingHead}
        onOk={() => void submitExpert()}
        onCancel={() => setExpertOpen(false)}
      >
        <Select
          style={{ width: "100%" }}
          value={expertValue ?? undefined}
          onChange={(v) => setExpertValue(v)}
          options={swapChoices}
          placeholder={t("chat.groupPickExpert", "选一个专家")}
          notFoundContent={t("chat.groupNoExpert", "还没有专家，先去创建一个")}
        />
        <p style={{ color: "var(--fn-text-secondary)", fontSize: 13, margin: "12px 0 0" }}>
          {t(
            "chat.groupSwapExpertHint",
            "换人后，后面 @ 专家就交给新的人回答；群里的历史消息和附件都留在原处。",
          )}
        </p>
      </Modal>

      <Modal
        open={dissolveOpen}
        title={t("chat.groupDissolve", "解散群聊")}
        okText={t("chat.groupDissolveOk", "解散")}
        okButtonProps={{ danger: true }}
        cancelText={t("common.cancel", "取消")}
        confirmLoading={savingHead}
        onOk={() => void submitDissolve()}
        onCancel={() => setDissolveOpen(false)}
      >
        <p style={{ color: "var(--fn-text-secondary)", fontSize: 13, margin: 0 }}>
          {t(
            "chat.groupDissolveHint",
            "群里的消息会一起消失，成员将无法再进入这个房间。",
          )}
        </p>
      </Modal>

      <Modal
        title={t("chat.groupFilesTitle", "群文件")}
        open={filesOpen}
        footer={null}
        width={520}
        onCancel={() => setFilesOpen(false)}
      >
        {roomFiles.length === 0 ? (
          <div className={styles.fileEmpty}>
            {t("chat.groupFilesEmpty", "这个房间还没有人发过文件。")}
          </div>
        ) : (
          <div className={styles.fileList}>
            {roomFiles.map((file) => (
              <button
                key={file.url}
                type="button"
                className={styles.fileRow}
                onClick={() => {
                  setFilesOpen(false);
                  void jumpTo(file.seq);
                }}
              >
                <FileText size={14} strokeWidth={2} />
                <span className={styles.fileName}>{file.filename}</span>
                <span className={styles.fileMeta}>
                  {file.sender_name} · {timeLabel(file.created_at)}
                </span>
              </button>
            ))}
          </div>
        )}
      </Modal>

      <Modal
        title={t("chat.groupEditTitle", "编辑这条消息")}
        open={!!editing}
        onCancel={() => setEditing(null)}
        onOk={() => void saveEdit()}
        okText={t("common.save", "保存")}
        cancelText={t("common.cancel", "取消")}
        confirmLoading={savingEdit}
      >
        <Input.TextArea
          value={editingText}
          rows={4}
          maxLength={8000}
          onChange={(e) => setEditingText(e.target.value)}
        />
      </Modal>
    </div>
  );
}

/** Right-hand room card: people, the expert on call, shared context. */
export function GroupInfoPanel({
  group,
  agentName,
  onChanged,
}: {
  group: GroupRecord;
  agentName?: string;
  onChanged?: () => void;
}) {
  const { t } = useTranslation();
  const [inviteOpen, setInviteOpen] = useState(false);
  const [inviteIds, setInviteIds] = useState<number[]>([]);
  const [people, setPeople] = useState<GroupCandidate[]>([]);
  const [savingPeople, setSavingPeople] = useState(false);
  const [removingId, setRemovingId] = useState<number | null>(null);

  // People candidates are fetched only while the invite picker is open.
  useEffect(() => {
    if (!inviteOpen) return;
    let cancelled = false;
    setInviteIds([]);
    void groupsApi
      .candidates()
      .then((rows) => {
        if (!cancelled) setPeople(rows);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [inviteOpen]);

  const memberIds = new Set(group.members.map((m) => m.user_id));
  const options = people
    .filter((p) => !memberIds.has(p.user_id))
    .map((p) => ({ value: p.user_id, label: p.name }));

  const submitInvite = async () => {
    if (inviteIds.length === 0) {
      setInviteOpen(false);
      return;
    }
    setSavingPeople(true);
    try {
      await groupsApi.addMembers(group.group_id, inviteIds);
      message.success(t("chat.groupInvited", "已加入这个房间"));
      setInviteOpen(false);
      onChanged?.();
    } catch (err) {
      message.error(apiErrorMessage(err, t("chat.groupMemberUpdateFailed", "成员调整失败，稍后再试"), t));
    } finally {
      setSavingPeople(false);
    }
  };

  const removeMember = async (userId: number) => {
    setRemovingId(userId);
    try {
      await groupsApi.removeMember(group.group_id, userId);
      onChanged?.();
    } catch (err) {
      message.error(apiErrorMessage(err, t("chat.groupMemberUpdateFailed", "成员调整失败，稍后再试"), t));
    } finally {
      setRemovingId(null);
    }
  };

  return (
    <aside className={styles.panel}>
      <div className={styles.panelSection}>
        <div className={styles.panelTitle}>
          <span>{t("chat.groupMembers", "成员")}</span>
          {group.is_owner ? (
            <button
              type="button"
              className={styles.panelAdd}
              onClick={() => setInviteOpen(true)}
            >
              <Plus size={11} strokeWidth={2} />
              {t("chat.groupInvite", "邀请")}
            </button>
          ) : (
            <span className={styles.personRole}>{group.member_count}</span>
          )}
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
            {typeof m.unread === "number" && m.unread > 0 && !m.is_me && (
              <span className={styles.personUnread}>
                {t("chat.groupMemberUnread", "{{count}} 条未读", {
                  count: m.unread,
                })}
              </span>
            )}
            {group.is_owner && !m.is_owner && (
              <Popconfirm
                title={t("chat.groupRemoveConfirm", "把这个成员移出房间？")}
                okText={t("chat.groupRemoveOk", "移出")}
                cancelText={t("common.cancel", "取消")}
                onConfirm={() => void removeMember(m.user_id)}
              >
                <button
                  type="button"
                  className={styles.personRemove}
                  disabled={removingId === m.user_id}
                  aria-label={t("chat.groupRemoveMember", "移出群聊")}
                >
                  <X size={11} strokeWidth={2} />
                </button>
              </Popconfirm>
            )}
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
    <Modal
        open={inviteOpen}
        title={t("chat.groupInvite", "邀请")}
        okText={t("chat.groupInviteOk", "加入房间")}
        cancelText={t("common.cancel", "取消")}
        confirmLoading={savingPeople}
        onOk={() => void submitInvite()}
        onCancel={() => setInviteOpen(false)}
      >
        <Select
          mode="multiple"
          style={{ width: "100%" }}
          placeholder={t("chat.groupInvitePlaceholder", "选择成员")}
          value={inviteIds}
          onChange={(next) => setInviteIds(next as number[])}
          options={options}
          optionFilterProp="label"
        />
      </Modal>
    </aside>
  );
}