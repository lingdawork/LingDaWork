import { isRemoteShadowAgent } from "../../../utils/remoteExpert";
import { isTeamAgent } from "../../../utils/teamAgent";

/** Classic chat-nav filter under the search box. */
export type ChatNavScope = "experts" | "teams" | "groups" | "cloud";

/**
 * 沟通 sits between 团队 and 云端: a team is agents working together,
 * a group is people talking with one expert standing by.
 */
export const CHAT_NAV_SCOPES: readonly ChatNavScope[] = [
  "experts",
  "teams",
  "groups",
  "cloud",
];

type NavAgent = {
  kind?: string | null;
  bridge?: boolean | null;
  agent_id?: string | null;
};

/** Open the team tab when the current chat is a team; otherwise experts. */
export function initialChatNavScope(
  agent: { kind?: string | null } | null | undefined,
): ChatNavScope {
  return agent && isTeamAgent(agent) ? "teams" : "experts";
}

/**
 * Experts include cloud experts. Teams include cloud teams.
 * Cloud is every remote shadow, expert or team. Groups are rooms rather than
 * agents, so no agent row ever matches them.
 */
export function matchesChatNavScope(
  agent: NavAgent,
  scope: ChatNavScope,
): boolean {
  if (scope === "groups") return false;
  if (scope === "cloud") return isRemoteShadowAgent(agent);
  if (scope === "teams") return isTeamAgent(agent);
  return !isTeamAgent(agent);
}
