import { useEffect, useState } from "react";

/**
 * Mobile shell flag.
 *
 * The bottom tab bar changes the phone layout substantially, so it ships
 * behind a switch first: build-time default (off unless
 * `VITE_MOBILE_SHELL=1`) plus a device-local override for trying it on a real
 * handset without rebuilding. Desktop never reads this.
 */
const STORAGE_KEY = "lingdawork:mobile-shell";
const MOBILE_SHELL_EVENT = "lingdawork:mobile-shell-change";

function readEnvDefault(): boolean {
  const raw = (import.meta.env.VITE_MOBILE_SHELL ?? "").toString().trim();
  return raw === "1" || raw.toLowerCase() === "true";
}

/** Effective value right now (env default, overridden by the local switch). */
export function isMobileShellEnabled(): boolean {
  if (typeof localStorage === "undefined") return readEnvDefault();
  try {
    const override = localStorage.getItem(STORAGE_KEY);
    if (override === "1") return true;
    if (override === "0") return false;
  } catch {
    /* storage blocked — fall through to the build default */
  }
  return readEnvDefault();
}

/** Persist a device-local override; `null` clears it back to the build default. */
export function setMobileShellEnabled(value: boolean | null): void {
  if (typeof localStorage === "undefined") return;
  try {
    if (value === null) localStorage.removeItem(STORAGE_KEY);
    else localStorage.setItem(STORAGE_KEY, value ? "1" : "0");
  } catch {
    /* ignore */
  }
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(MOBILE_SHELL_EVENT));
  }
}

/** Subscribe to the flag so a debug toggle repaints the shell immediately. */
export function useMobileShell(): boolean {
  const [enabled, setEnabled] = useState(isMobileShellEnabled);
  useEffect(() => {
    const sync = () => setEnabled(isMobileShellEnabled());
    window.addEventListener(MOBILE_SHELL_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(MOBILE_SHELL_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);
  return enabled;
}
