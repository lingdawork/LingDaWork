import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { groupsApi, type GroupRecord } from "../../api/modules/groups";
import { useAgent } from "../../context/AgentContext";
import GroupList from "./GroupList";
import GroupChatPane, { GroupInfoPanel } from "./GroupChatPane";
import CreateGroupDrawer from "./CreateGroupDrawer";
import ChatNavScopeTabs, {
  ChatNavCreateButton,
} from "../Chat/components/ChatNavScopeTabs";
import SessionRefreshButton from "../Chat/components/SessionRefreshButton";
import type { ChatNavScope } from "../Chat/utils/chatNavScope";
import chatStyles from "../Chat/index.module.less";
import styles from "./index.module.less";

/**
 * 沟通 scope page. Mirrors the two-column chat shell: rooms on the left,
 * the room wall on the right, room card on the far right.
 */
const LIST_POLL_MS = 15000;

export default function GroupsPage() {
  const { groupId } = useParams<{ groupId: string }>();
  const navigate = useNavigate();
  const { t } = useTranslation();
  const { agents } = useAgent();
  const [groups, setGroups] = useState<GroupRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);

  const refresh = useCallback(async (showSpinner = false) => {
    if (showSpinner) setLoading(true);
    try {
      const rows = await groupsApi.list();
      setGroups(rows);
    } catch {
      /* an empty list is the honest state when the request fails */
    } finally {
      if (showSpinner) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh(true);
  }, [refresh]);

  // Unread badges are only honest if the list keeps checking the server.
  useEffect(() => {
    const timer = window.setInterval(() => {
      void refresh(false);
    }, LIST_POLL_MS);
    return () => window.clearInterval(timer);
  }, [refresh]);

  // Entering the scope without a room opens the first room, like experts do.
  useEffect(() => {
    if (!groupId && groups.length > 0) {
      navigate(`/chat/group/${groups[0].group_id}`, { replace: true });
    }
  }, [groupId, groups, navigate]);

  const active = useMemo(
    () => groups.find((g) => g.group_id === groupId) ?? null,
    [groups, groupId],
  );

  // The other three scopes are agent lists owned by the chat shell, so leaving
  // 沟通 hands the tabs back instead of growing a second list here.
  const onScopeChange = useCallback(
    (scope: ChatNavScope) => {
      if (scope === "groups") return;
      navigate("/chat", { state: { chatNavScope: scope } });
    },
    [navigate],
  );

  const agentName = useMemo(() => {
    if (!active?.agent_id) return undefined;
    return agents.find((a) => a.agent_id === active.agent_id)?.name;
  }, [active?.agent_id, agents]);

  return (
    <div className={styles.shell}>
      <div className={styles.navCol}>
        <div className={chatStyles.sessionList}>
          <div className={chatStyles.sessionScopeRow}>
            <ChatNavScopeTabs value="groups" onChange={onScopeChange} />
          </div>
          <div className={chatStyles.sessionCreateRow}>
            <ChatNavCreateButton
              scope="groups"
              onCreate={() => setCreating(true)}
            />
            <SessionRefreshButton
              busy={loading}
              onClick={() => void refresh(true)}
            />
          </div>
          <GroupList
            fill
            groups={groups}
            loading={loading}
            activeGroupId={groupId ?? null}
            onSelect={(g) => navigate(`/chat/group/${g.group_id}`)}
            onCreate={() => setCreating(true)}
          />
        </div>
      </div>

      {active ? (
        <>
          <GroupChatPane
            group={active}
            agentName={agentName}
            onRefreshList={() => void refresh(false)}
          />
          <GroupInfoPanel
            group={active}
            agentName={agentName}
            onChanged={() => void refresh(false)}
          />
        </>
      ) : (
        <div className={styles.chatEmpty} style={{ flex: 1 }}>
          {loading
            ? t("common.loading", "加载中…")
            : t("chat.groupPickOne", "从左边选一个群聊")}
        </div>
      )}

      <CreateGroupDrawer
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={() => void refresh(true)}
      />
    </div>
  );
}