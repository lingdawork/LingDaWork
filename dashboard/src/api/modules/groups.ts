import { request } from "../request";

export interface GroupMember {
  user_id: number;
  name: string;
  username?: string | null;
  role: "owner" | "member" | string;
  is_owner: boolean;
  is_me: boolean;
  /** Highest message sequence this member has read. */
  last_read_seq?: number;
  /** Messages this member has not opened yet. */
  unread?: number;
  joined_at: number;
}

export interface GroupRecord {
  group_id: string;
  name: string;
  description?: string | null;
  owner_id: number;
  agent_id: string | null;
  thread_id: string | null;
  color?: string | null;
  icon_name?: string | null;
  icon_url?: string | null;
  created_at: number;
  updated_at: number;
  member_count: number;
  members: GroupMember[];
  last_seq: number;
  unread_count: number;
  /** Unread lines in this room that address me by name. */
  mention_unread: number;
  is_owner: boolean;
}

export interface GroupMessage {
  seq: number;
  message_id: string | null;
  role: "user" | "assistant";
  text: string;
  sender_user_id: number | null;
  sender_name: string;
  is_me: boolean;
  addressed_expert: boolean;
  /** People this message addresses as @名字. */
  mentioned_user_ids?: number[];
  /** True when this line addresses the viewer by name. */
  mentions_me?: boolean;
  /** Files sent with this line (images render inline, others as links). */
  attachments?: GroupAttachment[];
  /** The line this one answers, if the sender quoted one. */
  reply_to?: GroupQuote | null;
  /** The line addresses everyone in the room. */
  mention_all?: boolean;
  /** Sender took the line back; text and files are withheld. */
  revoked?: boolean;
  /** Sender rewrote it after sending; `text` is already the new wording. */
  edited?: boolean;
  /** Present on the message just sent: whether the expert turn started. */
  expert_state?: "idle" | "dispatched" | "queued" | "no_model" | "no_agent" | "failed" | string;
  created_at: number;
}

export interface GroupQuote {
  seq: number;
  sender_name: string;
  text: string;
  attachments: number;
}

export interface GroupAttachment {
  filename: string;
  media_type: string;
  url: string;
  path: string;
}

export interface GroupRoomFile extends GroupAttachment {
  seq: number;
  sender_name: string;
  created_at: number;
}

export interface GroupCandidate {
  user_id: number;
  name: string;
  username?: string | null;
  role?: string | null;
  is_me: boolean;
}

export interface GroupCreateBody {
  name: string;
  description?: string | null;
  agent_id: string;
  member_ids?: number[];
  color?: string | null;
  icon_name?: string | null;
  icon_url?: string | null;
}

export const groupsApi = {
  list: () => request<GroupRecord[]>("/groups"),
  get: (groupId: string) => request<GroupRecord>(`/groups/${groupId}`),
  create: (body: GroupCreateBody) =>
    request<GroupRecord>("/groups", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  update: (
    groupId: string,
    body: Partial<
      Pick<GroupCreateBody, "name" | "description" | "color" | "icon_name" | "icon_url"> & {
        agent_id: string;
      }
    >,
  ) =>
    request<GroupRecord>(`/groups/${groupId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  remove: (groupId: string) =>
    request<void>(`/groups/${groupId}`, { method: "DELETE" }),
  addMembers: (groupId: string, userIds: number[]) =>
    request<GroupRecord>(`/groups/${groupId}/members`, {
      method: "POST",
      body: JSON.stringify({ user_ids: userIds }),
    }),
  removeMember: (groupId: string, userId: number) =>
    request<GroupRecord>(`/groups/${groupId}/members/${userId}`, {
      method: "DELETE",
    }),
  messages: (groupId: string, limit = 50, beforeSeq?: number) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (beforeSeq != null) params.set("before_seq", String(beforeSeq));
    return request<{ items: GroupMessage[]; has_more: boolean; last_seq: number }>(
      `/groups/${groupId}/messages?${params.toString()}`,
    );
  },
  search: (groupId: string, q: string, limit = 30) => {
    const params = new URLSearchParams({ q, limit: String(limit) });
    return request<{ items: GroupMessage[]; query: string }>(
      `/groups/${groupId}/search?${params.toString()}`,
    );
  },
  send: (
    groupId: string,
    text: string,
    addressExpert = false,
    attachments: GroupAttachment[] = [],
    replyToSeq: number | null = null,
  ) =>
    request<GroupMessage>(`/groups/${groupId}/messages`, {
      method: "POST",
      body: JSON.stringify({
        text,
        address_expert: addressExpert,
        attachments,
        reply_to_seq: replyToSeq,
      }),
    }),
  editMessage: (groupId: string, seq: number, text: string) =>
    request<GroupMessage>(`/groups/${groupId}/messages/${seq}`, {
      method: "PATCH",
      body: JSON.stringify({ text }),
    }),
  revokeMessage: (groupId: string, seq: number) =>
    request<GroupMessage>(`/groups/${groupId}/messages/${seq}/revoke`, {
      method: "POST",
    }),
  files: (groupId: string, limit = 60) =>
    request<{ items: GroupRoomFile[] }>(`/groups/${groupId}/files?limit=${limit}`),
  markRead: (groupId: string) =>
    request<{ ok: boolean }>(`/groups/${groupId}/read`, { method: "POST" }),
  candidates: () => request<GroupCandidate[]>("/groups/people/candidates"),
};