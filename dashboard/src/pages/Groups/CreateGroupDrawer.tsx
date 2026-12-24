import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { Avatar, Drawer, Input, Select } from "antd";
import { message } from "@/utils/antdMessage";
import { useAgent } from "../../context/AgentContext";
import { groupsApi, type GroupCandidate } from "../../api/modules/groups";
import { apiErrorMessage } from "../../utils/apiError";
import { isOwnedExpert } from "../../utils/sharedExpert";

export interface GroupCreateDrawerProps {
  open: boolean;
  onClose: () => void;
  onCreated?: (groupId: string) => void;
}

/**
 * Create a room: name it, pick the expert on call, invite people.
 * Same drawer shape as 创建专家 / 创建团队 so the scope row stays one action.
 */
export default function GroupCreateDrawer({
  open,
  onClose,
  onCreated,
}: GroupCreateDrawerProps) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { agents } = useAgent();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [agentId, setAgentId] = useState<string | null>(null);
  const [memberIds, setMemberIds] = useState<number[]>([]);
  const [people, setPeople] = useState<GroupCandidate[]>([]);
  const [saving, setSaving] = useState(false);

  const experts = useMemo(
    () =>
      agents.filter(
        (item) => item.kind !== "team" && !item.bridge && isOwnedExpert(item),
      ),
    [agents],
  );

  useEffect(() => {
    if (!open) return;
    setName("");
    setDescription("");
    setMemberIds([]);
    setAgentId((prev) => prev ?? experts[0]?.agent_id ?? null);
    let cancelled = false;
    void groupsApi
      .candidates()
      .then((rows) => {
        if (!cancelled) setPeople(rows);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
    // Re-seed only when the drawer opens; experts refresh is not a reset trigger.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const submit = async () => {
    const trimmed = name.trim();
    if (!trimmed) {
      message.warning(t("chat.groupNameRequired", "先给这个群起个名字"));
      return;
    }
    if (!agentId) {
      message.warning(t("chat.groupExpertRequired", "选一个在群专家"));
      return;
    }
    setSaving(true);
    try {
      const created = await groupsApi.create({
        name: trimmed,
        description: description.trim() || null,
        agent_id: agentId,
        member_ids: memberIds,
      });
      onCreated?.(created.group_id);
      onClose();
      navigate(`/chat/group/${created.group_id}`);
    } catch (err) {
      message.error(apiErrorMessage(err, t("chat.groupCreateFailed", "创建群聊失败"), t));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Drawer
      open={open}
      onClose={onClose}
      width={420}
      title={t("chat.navCreateGroup", "创建群聊")}
      footer={
        <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
          <button
            type="button"
            onClick={onClose}
            style={{
              height: 32,
              padding: "0 14px",
              borderRadius: 8,
              border: "1px solid var(--fn-border)",
              background: "transparent",
              color: "var(--fn-text-secondary)",
              cursor: "pointer",
              fontSize: 13,
            }}
          >
            {t("common.cancel", "取消")}
          </button>
          <button
            type="button"
            onClick={() => void submit()}
            disabled={saving}
            style={{
              height: 32,
              padding: "0 16px",
              borderRadius: 8,
              border: "none",
              background: "var(--fn-accent)",
              color: "#fff",
              cursor: saving ? "not-allowed" : "pointer",
              opacity: saving ? 0.6 : 1,
              fontSize: 13,
            }}
          >
            {saving ? t("common.saving", "创建中…") : t("chat.navCreateGroup", "创建群聊")}
          </button>
        </div>
      }
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
        <label style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <span style={{ fontSize: 12.5, color: "var(--fn-text-secondary)" }}>
            {t("chat.groupName", "群名称")}
          </span>
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("chat.groupNamePlaceholder", "比如 项目-Alpha")}
            maxLength={64}
          />
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <span style={{ fontSize: 12.5, color: "var(--fn-text-secondary)" }}>
            {t("chat.groupDesc", "这个群在做什么")}
          </span>
          <Input.TextArea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={2}
            maxLength={200}
            placeholder={t("chat.groupDescPlaceholder", "一句话说明，出现在列表里")}
          />
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <span style={{ fontSize: 12.5, color: "var(--fn-text-secondary)" }}>
            {t("chat.groupExpertOnCall", "在群专家")}
          </span>
          <Select
            value={agentId ?? undefined}
            onChange={(v) => setAgentId(v)}
            placeholder={t("chat.groupPickExpert", "选一个专家")}
            options={experts.map((e) => ({
              value: e.agent_id,
              label: e.name,
            }))}
            notFoundContent={
              <span style={{ fontSize: 12 }}>
                {t("chat.groupNoExpert", "还没有专家，先去创建一个")}
              </span>
            }
          />
        </label>

        <label style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <span style={{ fontSize: 12.5, color: "var(--fn-text-secondary)" }}>
            {t("chat.groupInvite", "拉谁进来")}
          </span>
          <Select
            mode="multiple"
            value={memberIds}
            onChange={(v) => setMemberIds(v as number[])}
            placeholder={t("chat.groupInvitePlaceholder", "选择成员")}
            optionFilterProp="label"
            options={people
              .filter((p) => !p.is_me)
              .map((p) => ({
                value: p.user_id,
                label: p.name,
              }))}
            optionRender={(option) => {
              const person = people.find((p) => p.user_id === option.value);
              return (
                <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <Avatar size={20} style={{ fontSize: 11 }}>
                    {Array.from(person?.name ?? "").slice(-2).join("")}
                  </Avatar>
                  <span>{person?.name}</span>
                </span>
              );
            }}
          />
        </label>

        <p style={{ margin: 0, fontSize: 12, lineHeight: 1.65, color: "var(--fn-text-tertiary)" }}>
          {t(
            "chat.groupCreateHint",
            "群里是人和专家的同一个房间：人之间正常聊，需要的时候再把话交给专家。",
          )}
        </p>
      </div>
    </Drawer>
  );
}