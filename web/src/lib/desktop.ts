export interface DesktopBackendInfo {
  baseUrl: string;
  port: number;
  token: string;
}

declare global {
  interface Window {
    __HERMES_DESKTOP__?: {
      getBackendInfo(): Promise<DesktopBackendInfo>;
    };
  }
}

let desktopBackendInfoPromise: Promise<DesktopBackendInfo | null> | null = null;

export function isDesktopRuntime(): boolean {
  return typeof window !== "undefined" && !!window.__HERMES_DESKTOP__;
}

export async function getDesktopBackendInfo(): Promise<DesktopBackendInfo | null> {
  if (!isDesktopRuntime()) return null;
  if (!desktopBackendInfoPromise) {
    desktopBackendInfoPromise = window.__HERMES_DESKTOP__!
      .getBackendInfo()
      .catch(() => null);
  }
  return desktopBackendInfoPromise;
}
