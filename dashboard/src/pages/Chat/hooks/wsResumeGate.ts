/**
 * Gates for weak stream resume. Keep scroll / history-UX independent: only
 * keep isStreaming when a real turn is expected, limit reconnect thrash.
 */

/** Max auto re-subscribe attempts after an unexpected WS drop. */
export const MAX_STREAM_RESUME_ATTEMPTS = 8;

/**
 * Minimum gap between two foreground re-attaches. iOS emits several
 * `visibilitychange` events per unlock (screen wake, app switcher, keyboard),
 * so the burst is coalesced instead of opening a socket per event.
 */
export const REATTACH_ON_VISIBLE_MIN_INTERVAL_MS = 1_000;

/**
 * Seal a sticky local stream when the socket is gone long enough that resume
 * is unlikely. Open sockets are exempt (long tool/thinking runs emit no tokens).
 */
export const STREAM_STALE_WITHOUT_SOCKET_MS = 20_000;

/**
 * Whether an unexpected WS close should keep the local stream open and
 * re-subscribe, instead of sealing the turn as finished.
 */
export function shouldResumeStreamAfterClose(opts: {
  intentionalClose: boolean;
  isStreaming: boolean;
  threadId: string | null | undefined;
  /** 0-based attempt counter for this resume streak */
  attempt?: number;
  maxAttempts?: number;
  /**
   * When set, only reconnect for the chat tab the user is looking at.
   * Background threads keep isStreaming but skip thrash reconnect.
   */
  sessionFocused?: boolean;
}): boolean {
  const tid = (opts.threadId || "").trim();
  const max = opts.maxAttempts ?? MAX_STREAM_RESUME_ATTEMPTS;
  const attempt = opts.attempt ?? 0;
  if (attempt >= max) return false;
  if (opts.sessionFocused === false) return false;
  return (
    !opts.intentionalClose &&
    opts.isStreaming &&
    tid.length > 0 &&
    tid !== "__empty__"
  );
}

/**
 * When to open a subscribe probe.
 *
 * - already streaming: rebind after SPA remount / drop
 * - otherwise: only when the server said a turn is running (`turn_active` from
 *   the history response). Message shape cannot tell a mid-turn checkpoint from
 *   a finished one, so never guess — that leaves live turns unattached.
 */
export function shouldProbeActiveTurn(opts: {
  isStreaming: boolean;
  /** Server truth from `GET …/history` → `turn_active`. */
  turnActive?: boolean;
}): boolean {
  return opts.isStreaming || Boolean(opts.turnActive);
}

/**
 * Overscroll refresh replaces the list with history. A live turn is not in
 * that page until the reply finishes, so refresh briefly drops tokens already
 * on screen.
 *
 * Block only while the socket is still up and something is clearly still
 * generating (stream flag, live speakers after the composer unlocks, or a
 * bubble still marked streaming). A dropped socket keeps the recovery path:
 * sticky isStreaming alone must not freeze refresh.
 */
export function shouldBlockHistoryRefresh(opts: {
  isStreaming: boolean;
  hasLiveSocket: boolean;
  /** Speakers still generating after the host composer unlocks. */
  liveSpeakerCount?: number;
  /** An assistant/tool bubble is still `status: "streaming"`. */
  hasStreamingMessage?: boolean;
}): boolean {
  if (!opts.hasLiveSocket) return false;
  return (
    opts.isStreaming ||
    (opts.liveSpeakerCount ?? 0) > 0 ||
    Boolean(opts.hasStreamingMessage)
  );
}

/**
 * Force-seal when local stream looks alive but no socket remains past the
 * reconnect grace window.
 */
export function shouldForceSealStream(opts: {
  isStreaming: boolean;
  hasLiveSocket: boolean;
  lastActivityAt: number | null;
  now: number;
  staleWithoutSocketMs?: number;
  /** Unfocused background threads pause auto-seal (reattach on focus). */
  sessionFocused?: boolean;
}): boolean {
  if (!opts.isStreaming) return false;
  if (opts.hasLiveSocket) return false;
  if (opts.sessionFocused === false) return false;
  const grace = opts.staleWithoutSocketMs ?? STREAM_STALE_WITHOUT_SOCKET_MS;
  if (opts.lastActivityAt == null) return true;
  return opts.now - opts.lastActivityAt >= grace;
}

/**
 * Whether the tab coming back to the foreground should re-attach the focused
 * session's live turn.
 *
 * On a phone, locking the screen or switching apps fires
 * `visibilitychange → hidden`, the socket drops, and every focus gate reports
 * "not focused" — which is correct while hidden (no reconnect thrash). The
 * drop is remembered in `pendingResumeBySession` so it can rebind when the
 * user returns, but nothing was triggering that rebind unless the user
 * happened to switch conversations. This gate supplies the missing trigger:
 * visible + sticky stream + no live socket ⇒ rebind once.
 *
 * Deliberately *not* a change to {@link shouldResumeStreamAfterClose}: hidden
 * tabs must still not reconnect. Only the visible transition re-attaches.
 */
export function shouldReattachOnVisible(opts: {
  /** `document.visibilityState` at event time. */
  visibilityState: string;
  sessionId: string | null | undefined;
  /** Sticky stream flag for that session. */
  isStreaming: boolean;
  hasLiveSocket: boolean;
  /** Timestamp of the previous foreground re-attach, for burst coalescing. */
  lastReattachAt?: number | null;
  now: number;
  minIntervalMs?: number;
}): boolean {
  if (opts.visibilityState !== "visible") return false;
  const sid = (opts.sessionId || "").trim();
  if (!sid || sid === "__empty__") return false;
  if (!opts.isStreaming) return false;
  if (opts.hasLiveSocket) return false;
  const min = opts.minIntervalMs ?? REATTACH_ON_VISIBLE_MIN_INTERVAL_MS;
  if (opts.lastReattachAt != null && opts.now - opts.lastReattachAt < min) {
    return false;
  }
  return true;
}

/** Toast once after a non-zero resume attach rebinds a live turn. */
export function shouldEmitStreamResumeNotice(opts: {
  resumeAttempt: number;
  turnActive: boolean;
}): boolean {
  return opts.resumeAttempt > 0 && opts.turnActive;
}
