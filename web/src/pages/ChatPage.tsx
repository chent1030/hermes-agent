/**
 * ChatPage — embeds `hermes --tui` inside the dashboard.
 *
 *   <div host> (dashboard chrome)                                         .
 *     └─ <div wrapper> (rounded, dark bg, padded — the "terminal window"  .
 *         look that gives the page a distinct visual identity)            .
 *         └─ @xterm/xterm Terminal (WebGL renderer, Unicode 11 widths)    .
 *              │ onData      keystrokes → WebSocket → PTY master          .
 *              │ onResize    terminal resize → `\x1b[RESIZE:cols;rows]`   .
 *              │ write(data) PTY output bytes → VT100 parser              .
 *              ▼                                                          .
 *     WebSocket /api/pty?token=<session>                                  .
 *          ▼                                                              .
 *     FastAPI pty_ws  (hermes_cli/web_server.py)                          .
 *          ▼                                                              .
 *     POSIX PTY → `node ui-tui/dist/entry.js` → tui_gateway + AIAgent     .
 */

import { FitAddon } from "@xterm/addon-fit";
import { Unicode11Addon } from "@xterm/addon-unicode11";
import { WebLinksAddon } from "@xterm/addon-web-links";
import { WebglAddon } from "@xterm/addon-webgl";
import { Terminal } from "@xterm/xterm";
import "@xterm/xterm/css/xterm.css";
import { Typography } from "@nous-research/ui";
import { cn } from "@/lib/utils";
import { ArrowUp, Bot, Copy, Loader2, PanelRight, Sparkles, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useSearchParams } from "react-router-dom";

import { ChatSidebar } from "@/components/ChatSidebar";
import { Markdown } from "@/components/Markdown";
import { ToolCall, type ToolEntry } from "@/components/ToolCall";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { usePageHeader } from "@/contexts/usePageHeader";
import { useI18n } from "@/i18n";
import { api, type SessionMessage } from "@/lib/api";
import { getDesktopBackendInfo, isDesktopRuntime } from "@/lib/desktop";

function buildWsUrl(
  token: string,
  resume: string | null,
  channel: string,
): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const qs = new URLSearchParams({ token, channel });
  if (resume) qs.set("resume", resume);
  return `${proto}//${window.location.host}/api/pty?${qs.toString()}`;
}

// Channel id ties this chat tab's PTY child (publisher) to its sidebar
// (subscriber).  Generated once per mount so a tab refresh starts a fresh
// channel — the previous PTY child terminates with the old WS, and its
// channel auto-evicts when no subscribers remain.
function generateChannelId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `chat-${Math.random().toString(36).slice(2)}-${Date.now().toString(36)}`;
}

// Colors for the terminal body.  Matches the dashboard's dark teal canvas
// with cream foreground — we intentionally don't pick monokai or a loud
// theme, because the TUI's skin engine already paints the content; the
// terminal chrome just needs to sit quietly inside the dashboard.
const TERMINAL_THEME = {
  background: "#0d2626",
  foreground: "#f0e6d2",
  cursor: "#f0e6d2",
  cursorAccent: "#0d2626",
  selectionBackground: "#f0e6d244",
};

type DesktopTranscriptEntry =
  | {
      kind: "message";
      id: string;
      role: "user" | "assistant" | "reasoning" | "error" | "system" | "tool";
      content: string;
      streaming?: boolean;
    }
  | ToolEntry;

function desktopLocalWsUrl(baseUrl: string, token: string): string {
  const url = new URL(baseUrl);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = "/chat";
  url.search = new URLSearchParams({ token }).toString();
  return url.toString();
}

function formatToolContext(args?: Record<string, unknown>): string {
  if (!args || Object.keys(args).length === 0) return "";
  try {
    return JSON.stringify(args);
  } catch {
    return "";
  }
}

function summarizeToolResult(result?: string): string {
  if (!result) return "";
  try {
    return JSON.stringify(JSON.parse(result), null, 2);
  } catch {
    return result;
  }
}

function generateDesktopSessionId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `desktop-${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

function buildHistoryEntries(messages: SessionMessage[]): DesktopTranscriptEntry[] {
  const entries: DesktopTranscriptEntry[] = [];

  for (const message of messages) {
    if (message.tool_calls?.length) {
      for (const toolCall of message.tool_calls) {
        entries.push({
          kind: "tool",
          id: `history-tool-${toolCall.id}`,
          tool_id: toolCall.id,
          name: toolCall.function.name,
          context: toolCall.function.arguments,
          status: "done",
          startedAt: message.timestamp ? message.timestamp * 1000 : Date.now(),
        });
      }
    }

    const content =
      message.content ??
      (message.role === "tool" && message.tool_name
        ? `${message.tool_name}\n${message.tool_call_id ? `call: ${message.tool_call_id}\n` : ""}`
        : "");
    if (!content) continue;

    const role =
      message.role === "user" ||
      message.role === "assistant" ||
      message.role === "system" ||
      message.role === "tool"
        ? message.role
        : "assistant";
    entries.push({
      kind: "message",
      id: `${role}-${message.timestamp ?? Date.now()}-${entries.length}`,
      role,
      content,
    });
  }

  return entries;
}

function DesktopLocalChatPage() {
  const { setEnd } = usePageHeader();
  const transcriptRef = useRef<HTMLDivElement | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const [searchParams] = useSearchParams();
  const resumeSessionId = searchParams.get("resume");
  const [backendBaseUrl, setBackendBaseUrl] = useState<string>("");
  const [backendPort, setBackendPort] = useState<number>(0);
  const [backendToken, setBackendToken] = useState<string>("");
  const [sessionId, setSessionId] = useState<string>(() => resumeSessionId || generateDesktopSessionId());
  const [input, setInput] = useState("");
  const [running, setRunning] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [banner, setBanner] = useState<string | null>(null);
  const [entries, setEntries] = useState<DesktopTranscriptEntry[]>([]);
  const [turnCount, setTurnCount] = useState(0);

  useEffect(() => {
    setEnd(null);
    return () => setEnd(null);
  }, [setEnd]);

  useEffect(() => {
    let cancelled = false;
    getDesktopBackendInfo()
      .then((info) => {
        if (cancelled || !info) return;
        setBackendBaseUrl(info.baseUrl);
        setBackendPort(info.port);
        setBackendToken(info.token);
      })
      .catch((error) => {
        if (cancelled) return;
        setBanner(`桌面后端信息读取失败：${String(error)}`);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    transcriptRef.current?.scrollTo({
      top: transcriptRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [entries, running]);

  useEffect(() => {
    return () => {
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, []);

  useEffect(() => {
    wsRef.current?.close();
    wsRef.current = null;
    setBanner(null);
    setEntries([]);
    setTurnCount(0);
    setSessionId(resumeSessionId || generateDesktopSessionId());
  }, [resumeSessionId]);

  useEffect(() => {
    if (!resumeSessionId || !backendBaseUrl || !backendToken) return;

    let cancelled = false;
    setHistoryLoading(true);
    api
      .getSessionMessages(resumeSessionId)
      .then((response) => {
        if (cancelled) return;
        setSessionId(response.session_id || resumeSessionId);
        setEntries(buildHistoryEntries(response.messages));
        setTurnCount(response.messages.filter((message) => message.role === "user").length);
      })
      .catch((error) => {
        if (cancelled) return;
        setBanner(`桌面会话恢复失败：${String(error)}`);
      })
      .finally(() => {
        if (!cancelled) {
          setHistoryLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [backendBaseUrl, backendToken, resumeSessionId]);

  const sendMessage = useCallback(() => {
    const message = input.trim();
    if (!message || !backendBaseUrl || !backendToken || running || historyLoading) return;

    const assistantId =
      typeof crypto !== "undefined" && "randomUUID" in crypto
        ? crypto.randomUUID()
        : `assistant-${Date.now()}`;
    const reasoningId =
      typeof crypto !== "undefined" && "randomUUID" in crypto
        ? crypto.randomUUID()
        : `reasoning-${Date.now()}`;

    setBanner(null);
    setRunning(true);
    setTurnCount((count) => count + 1);
    setEntries((prev) => [
      ...prev,
      {
        kind: "message",
        id:
          typeof crypto !== "undefined" && "randomUUID" in crypto
            ? crypto.randomUUID()
            : `user-${Date.now()}`,
        role: "user",
        content: message,
      },
    ]);
    setInput("");

    const ws = new WebSocket(desktopLocalWsUrl(backendBaseUrl, backendToken));
    wsRef.current = ws;

    ws.onopen = () => {
      ws.send(JSON.stringify({ message, session_id: sessionId }));
    };

    ws.onmessage = (event) => {
      const payload = JSON.parse(String(event.data)) as Record<string, unknown>;
      const eventType = String(payload.type || "");

      if (eventType === "reasoning") {
        const content = String(payload.content || "");
        setEntries((prev) => {
          const index = prev.findIndex((entry) => entry.kind === "message" && entry.id === reasoningId);
          if (index === -1) {
            return [
              ...prev,
              {
                kind: "message",
                id: reasoningId,
                role: "reasoning",
                content,
                streaming: true,
              },
            ];
          }
          const next = [...prev];
          const current = next[index];
          if (current.kind === "message") {
            next[index] = {
              ...current,
              content: current.content + content,
              streaming: true,
            };
          }
          return next;
        });
        return;
      }

      if (eventType === "delta") {
        const content = String(payload.content || "");
        setEntries((prev) => {
          const index = prev.findIndex((entry) => entry.kind === "message" && entry.id === assistantId);
          if (index === -1) {
            return [
              ...prev,
              {
                kind: "message",
                id: assistantId,
                role: "assistant",
                content,
                streaming: true,
              },
            ];
          }
          const next = [...prev];
          const current = next[index];
          if (current.kind === "message") {
            next[index] = {
              ...current,
              content: current.content + content,
              streaming: true,
            };
          }
          return next;
        });
        return;
      }

      if (eventType === "tool.started") {
        const toolCallId = String(payload.tool_call_id || "");
        const name = String(payload.name || "");
        const args =
          payload.arguments && typeof payload.arguments === "object"
            ? (payload.arguments as Record<string, unknown>)
            : {};
        setEntries((prev) => [
          ...prev,
          {
            kind: "tool",
            id: `tool-${toolCallId}`,
            tool_id: toolCallId,
            name,
            context: formatToolContext(args),
            status: "running",
            startedAt: Date.now(),
          },
        ]);
        return;
      }

      if (eventType === "tool.completed") {
        const toolCallId = String(payload.tool_call_id || "");
        const result = typeof payload.result === "string" ? payload.result : "";
        setEntries((prev) =>
          prev.map((entry) =>
            entry.kind === "tool" && entry.tool_id === toolCallId
              ? {
                  ...entry,
                  status: "done",
                  summary: summarizeToolResult(result),
                  completedAt: Date.now(),
                }
              : entry,
          ),
        );
        return;
      }

      if (eventType.startsWith("tool.")) {
        const name = String(payload.name || "");
        const preview = typeof payload.preview === "string" ? payload.preview : "";
        setEntries((prev) =>
          prev.map((entry) =>
            entry.kind === "tool" && entry.status === "running" && entry.name === name
              ? {
                  ...entry,
                  preview: preview || entry.preview,
                }
              : entry,
          ),
        );
        return;
      }

      if (eventType === "final") {
        const content = String(payload.content || "");
        setEntries((prev) => {
          const withoutStreaming = prev.map((entry) =>
            entry.kind === "message" && (entry.id === assistantId || entry.id === reasoningId)
              ? { ...entry, streaming: false }
              : entry,
          );
          const index = withoutStreaming.findIndex(
            (entry) => entry.kind === "message" && entry.id === assistantId,
          );
          if (index === -1) {
            return [
              ...withoutStreaming,
              {
                kind: "message",
                id: assistantId,
                role: "assistant",
                content,
              },
            ];
          }
          const next = [...withoutStreaming];
          const current = next[index];
          if (current.kind === "message") {
            next[index] = { ...current, content, streaming: false };
          }
          return next;
        });
        setRunning(false);
        ws.close();
        return;
      }

      if (eventType === "error") {
        const content = String(payload.content || "Unknown desktop chat error");
        setBanner(content);
        setEntries((prev) => [
          ...prev,
          {
            kind: "message",
            id: `error-${Date.now()}`,
            role: "error",
            content,
          },
        ]);
        setRunning(false);
        ws.close();
      }
    };

    ws.onclose = () => {
      setRunning(false);
      wsRef.current = null;
      setEntries((prev) =>
        prev.map((entry) =>
          entry.kind === "message" && entry.streaming
            ? { ...entry, streaming: false }
            : entry.kind === "tool" && entry.status === "running"
              ? { ...entry, status: "error", error: "Tool run interrupted", completedAt: Date.now() }
              : entry,
        ),
      );
    };

    ws.onerror = () => {
      setBanner("桌面聊天连接失败，请确认本地后端已启动。");
    };
  }, [backendBaseUrl, backendToken, historyLoading, input, running, sessionId]);

  const canSend =
    !!input.trim() &&
    !!backendBaseUrl &&
    !!backendToken &&
    !running &&
    !historyLoading;

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3 normal-case">
      {banner && (
        <div className="rounded-md border border-destructive/40 bg-destructive/8 px-3 py-2 text-xs text-destructive">
          {banner}
        </div>
      )}

      <div className="grid min-h-0 flex-1 gap-3 xl:grid-cols-[minmax(0,1fr)_320px]">
        <section className="flex min-h-0 flex-col overflow-hidden rounded-xl border border-border/70 bg-background/60">
          <div className="flex items-center justify-between gap-3 border-b border-border/70 px-4 py-3">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-primary" />
                <h2 className="font-mondwest text-sm tracking-[0.08em] uppercase">
                  Desktop Chat
                </h2>
              </div>
              <p className="mt-1 text-xs text-muted-foreground">
                {resumeSessionId
                  ? "已切换到桌面会话恢复模式，继续在本地会话上追问。"
                  : "直接通过本地 `local_api` 流式对话，不再依赖 dashboard PTY。"}
              </p>
            </div>

            <div className="flex items-center gap-2">
              <Badge variant="outline" className="font-mono text-[0.65rem]">
                {backendPort ? `127.0.0.1:${backendPort}` : "booting"}
              </Badge>
              {running && <Loader2 className="h-4 w-4 animate-spin text-primary" />}
            </div>
          </div>

          <div
            ref={transcriptRef}
            className="flex-1 space-y-3 overflow-y-auto bg-[radial-gradient(circle_at_top_left,rgba(255,255,255,0.05),transparent_32%),linear-gradient(180deg,rgba(255,255,255,0.02),transparent_28%)] px-4 py-4"
          >
            {entries.length === 0 && (
              <div className="rounded-xl border border-dashed border-border/70 bg-muted/15 p-6 text-sm text-muted-foreground">
                <div className="mb-2 flex items-center gap-2 text-foreground">
                  <Bot className="h-4 w-4 text-primary" />
                  <span className="font-mondwest uppercase tracking-[0.08em]">Ready</span>
                </div>
                <p>
                  {historyLoading
                    ? "正在加载已保存的桌面对话记录..."
                    : "现在已经是桌面直连模式。你发出的消息会直接走本机后端，再由本地 Hermes Agent 调用你配置好的模型。"}
                </p>
              </div>
            )}

            {entries.map((entry) =>
              entry.kind === "tool" ? (
                <ToolCall key={entry.id} tool={entry} />
              ) : (
                <div
                  key={entry.id}
                  className={cn(
                    "max-w-[92%] rounded-2xl border px-4 py-3 shadow-sm",
                    entry.role === "user" &&
                      "ml-auto border-primary/30 bg-primary/[0.07]",
                    entry.role === "assistant" &&
                      "mr-auto border-border bg-card/80",
                    entry.role === "reasoning" &&
                      "mr-auto border-amber-400/25 bg-amber-400/[0.06]",
                    entry.role === "system" &&
                      "mr-auto border-sky-400/25 bg-sky-400/[0.06]",
                    entry.role === "tool" &&
                      "mr-auto border-warning/25 bg-warning/[0.06]",
                    entry.role === "error" &&
                      "mr-auto border-destructive/40 bg-destructive/[0.08]",
                  )}
                >
                  <div className="mb-2 flex items-center gap-2 text-[0.65rem] uppercase tracking-[0.14em] text-muted-foreground">
                    <span>
                      {entry.role === "user"
                        ? "You"
                        : entry.role === "assistant"
                          ? "Hermes"
                          : entry.role === "reasoning"
                            ? "Reasoning"
                            : entry.role === "system"
                              ? "System"
                              : entry.role === "tool"
                                ? "Tool"
                            : "Error"}
                    </span>
                  </div>
                  <Markdown content={entry.content} streaming={!!entry.streaming} />
                </div>
              ),
            )}
          </div>

          <div className="border-t border-border/70 bg-background/80 p-3">
            <div className="rounded-2xl border border-border/70 bg-background px-3 py-3 shadow-sm">
              <textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    sendMessage();
                  }
                }}
                placeholder="给 Hermes 发送一条消息。按 Enter 发送，Shift+Enter 换行。"
                className="min-h-28 w-full resize-none border-0 bg-transparent text-sm leading-6 outline-none placeholder:text-muted-foreground"
              />

              <div className="mt-3 flex items-center justify-between gap-3">
                <div className="text-xs text-muted-foreground">
                  {historyLoading
                    ? "正在恢复会话历史..."
                    : running
                    ? "正在通过本地后端流式响应..."
                    : "桌面模式下会自动附带 localhost token 与本地端口。"}
                </div>

                <Button
                  type="button"
                  onClick={sendMessage}
                  disabled={!canSend}
                  className="rounded-full px-4"
                >
                  {running ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <ArrowUp className="h-4 w-4" />
                  )}
                  Send
                </Button>
              </div>
            </div>
          </div>
        </section>

        <aside className="flex min-h-0 flex-col gap-3">
          <div className="rounded-xl border border-border/70 bg-card/70 p-4">
            <div className="mb-3 flex items-center gap-2">
              <Bot className="h-4 w-4 text-primary" />
              <h3 className="font-mondwest text-xs uppercase tracking-[0.12em]">
                Runtime
              </h3>
            </div>
            <div className="space-y-3 text-sm">
              <div>
                <div className="text-[0.65rem] uppercase tracking-[0.12em] text-muted-foreground">
                  Backend
                </div>
                <div className="mt-1 font-mono text-xs text-foreground/90">
                  {backendBaseUrl || "loading..."}
                </div>
              </div>
              <div>
                <div className="text-[0.65rem] uppercase tracking-[0.12em] text-muted-foreground">
                  Session
                </div>
                <div className="mt-1 text-foreground/90">
                  {turnCount} turn{turnCount === 1 ? "" : "s"} in this window
                </div>
              </div>
              <div>
                <div className="text-[0.65rem] uppercase tracking-[0.12em] text-muted-foreground">
                  Session ID
                </div>
                <div className="mt-1 break-all font-mono text-[0.7rem] text-foreground/90">
                  {sessionId}
                </div>
              </div>
              <div>
                <div className="text-[0.65rem] uppercase tracking-[0.12em] text-muted-foreground">
                  Mode
                </div>
                <div className="mt-1 text-foreground/90">
                  Electron renderer → localhost API → Hermes core
                </div>
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-border/70 bg-muted/15 p-4 text-sm text-muted-foreground">
            <div className="mb-2 font-mondwest text-xs uppercase tracking-[0.12em] text-foreground">
              Notes
            </div>
            <p>
              这里不再嵌入 terminal PTY，而是直接消费 `local_api` 的
              `reasoning`、`delta`、`tool.started`、`tool.completed` 事件流。
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}

/**
 * CSS width for xterm font tiers.
 *
 * Prefer the terminal host's `clientWidth` — Chrome DevTools device mode often
 * keeps `window.innerWidth` at the full desktop value while the *drawn* layout
 * is phone-sized, which made us pick desktop font sizes (~14px) and look huge.
 */
function terminalTierWidthPx(host: HTMLElement | null): number {
  if (typeof window === "undefined") return 1280;
  const fromHost = host?.clientWidth ?? 0;
  if (fromHost > 2) return Math.round(fromHost);
  const doc = document.documentElement?.clientWidth ?? 0;
  const vv = window.visualViewport;
  const inner = window.innerWidth;
  const vvw = vv?.width ?? inner;
  const layout = Math.min(inner, vvw, doc > 0 ? doc : inner);
  return Math.max(1, Math.round(layout));
}

function terminalFontSizeForWidth(layoutWidthPx: number): number {
  if (layoutWidthPx < 300) return 7;
  if (layoutWidthPx < 360) return 8;
  if (layoutWidthPx < 420) return 9;
  if (layoutWidthPx < 520) return 10;
  if (layoutWidthPx < 720) return 11;
  if (layoutWidthPx < 1024) return 12;
  return 14;
}

function terminalLineHeightForWidth(layoutWidthPx: number): number {
  return layoutWidthPx < 1024 ? 1.02 : 1.15;
}

function DashboardChatPage() {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const termRef = useRef<Terminal | null>(null);
  const fitRef = useRef<FitAddon | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const [searchParams] = useSearchParams();
  // Lazy-init: the missing-token check happens at construction so the effect
  // body doesn't have to setState (React 19's set-state-in-effect rule).
  const [banner, setBanner] = useState<string | null>(() =>
    typeof window !== "undefined" && !window.__HERMES_SESSION_TOKEN__
      ? "Session token unavailable. Open this page through `hermes dashboard`, not directly."
      : null,
  );
  const [copyState, setCopyState] = useState<"idle" | "copied">("idle");
  const copyResetRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [mobilePanelOpen, setMobilePanelOpen] = useState(false);
  const { setEnd } = usePageHeader();
  const { t } = useI18n();
  const closeMobilePanel = useCallback(() => setMobilePanelOpen(false), []);
  const modelToolsLabel = useMemo(
    () => `${t.app.modelToolsSheetTitle} ${t.app.modelToolsSheetSubtitle}`,
    [t.app.modelToolsSheetSubtitle, t.app.modelToolsSheetTitle],
  );
  const [portalRoot] = useState<HTMLElement | null>(() =>
    typeof document !== "undefined" ? document.body : null,
  );
  const [narrow, setNarrow] = useState(() =>
    typeof window !== "undefined"
      ? window.matchMedia("(max-width: 1023px)").matches
      : false,
  );

  const resumeRef = useRef<string | null>(searchParams.get("resume"));
  const channel = useMemo(() => generateChannelId(), []);

  useEffect(() => {
    const mql = window.matchMedia("(max-width: 1023px)");
    const sync = () => setNarrow(mql.matches);
    sync();
    mql.addEventListener("change", sync);
    return () => mql.removeEventListener("change", sync);
  }, []);

  useEffect(() => {
    if (!mobilePanelOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeMobilePanel();
    };
    document.addEventListener("keydown", onKey);
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = prevOverflow;
    };
  }, [mobilePanelOpen, closeMobilePanel]);

  useEffect(() => {
    const mql = window.matchMedia("(min-width: 1024px)");
    const onChange = (e: MediaQueryListEvent) => {
      if (e.matches) setMobilePanelOpen(false);
    };
    mql.addEventListener("change", onChange);
    return () => mql.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    if (!narrow) {
      setEnd(null);
      return;
    }
    setEnd(
      <button
        type="button"
        onClick={() => setMobilePanelOpen(true)}
        className={cn(
          "inline-flex items-center gap-1.5 rounded border border-current/20",
          "px-2 py-1 text-[0.65rem] font-medium tracking-wide normal-case",
          "text-midground/80 hover:text-midground hover:bg-midground/5",
          "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-midground",
          "shrink-0 cursor-pointer",
        )}
        aria-expanded={mobilePanelOpen}
        aria-controls="chat-side-panel"
      >
        <PanelRight className="h-3 w-3 shrink-0" />
        {modelToolsLabel}
      </button>,
    );
    return () => setEnd(null);
  }, [narrow, mobilePanelOpen, modelToolsLabel, setEnd]);

  const handleCopyLast = () => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    // Send the slash as a burst, wait long enough for Ink's tokenizer to
    // emit a keypress event for each character (not coalesce them into a
    // paste), then send Return as its own event.  The timing here is
    // empirical — 100ms is safely past Node's default stdin coalescing
    // window and well inside UI responsiveness.
    ws.send("/copy");
    setTimeout(() => {
      const s = wsRef.current;
      if (s && s.readyState === WebSocket.OPEN) s.send("\r");
    }, 100);
    setCopyState("copied");
    if (copyResetRef.current) clearTimeout(copyResetRef.current);
    copyResetRef.current = setTimeout(() => setCopyState("idle"), 1500);
    termRef.current?.focus();
  };

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    const token = window.__HERMES_SESSION_TOKEN__;
    // Banner already initialised above; just bail before wiring xterm/WS.
    if (!token) {
      return;
    }

    const tierW0 = terminalTierWidthPx(host);
    const term = new Terminal({
      allowProposedApi: true,
      cursorBlink: true,
      fontFamily:
        "'JetBrains Mono', 'Cascadia Mono', 'Fira Code', 'MesloLGS NF', 'Source Code Pro', Menlo, Consolas, 'DejaVu Sans Mono', monospace",
      fontSize: terminalFontSizeForWidth(tierW0),
      lineHeight: terminalLineHeightForWidth(tierW0),
      letterSpacing: 0,
      fontWeight: "400",
      fontWeightBold: "700",
      macOptionIsMeta: true,
      scrollback: 0,
      theme: TERMINAL_THEME,
    });
    termRef.current = term;

    // --- Clipboard integration ---------------------------------------
    //
    // Three independent paths all route to the system clipboard:
    //
    //   1. **Selection → Ctrl+C (or Cmd+C on macOS).**  Ink's own handler
    //      in useInputHandlers.ts turns Ctrl+C into a copy when the
    //      terminal has a selection, then emits an OSC 52 escape.  Our
    //      OSC 52 handler below decodes that escape and writes to the
    //      browser clipboard — so the flow works just like it does in
    //      `hermes --tui`.
    //
    //   2. **Ctrl/Cmd+Shift+C.**  Belt-and-suspenders shortcut that
    //      operates directly on xterm's selection, useful if the TUI
    //      ever stops listening (e.g. overlays / pickers) or if the user
    //      has selected with the mouse outside of Ink's selection model.
    //
    //   3. **Ctrl/Cmd+Shift+V.**  Reads the system clipboard and feeds
    //      it to the terminal as keyboard input.  xterm's paste() wraps
    //      it with bracketed-paste if the host has that mode enabled.
    //
    // OSC 52 reads (terminal asking to read the clipboard) are not
    // supported — that would let any content the TUI renders exfiltrate
    // the user's clipboard.
    term.parser.registerOscHandler(52, (data) => {
      // Format: "<targets>;<base64 | '?'>"
      const semi = data.indexOf(";");
      if (semi < 0) return false;
      const payload = data.slice(semi + 1);
      if (payload === "?" || payload === "") return false; // read/clear — ignore
      try {
        // atob returns a binary string (one byte per char); we need UTF-8
        // decode so multi-byte codepoints (≥, →, emoji, CJK) round-trip
        // correctly.  Without this step, the three UTF-8 bytes of `≥`
        // would land in the clipboard as the three separate Latin-1
        // characters `â‰¥`.
        const binary = atob(payload);
        const bytes = Uint8Array.from(binary, (c) => c.charCodeAt(0));
        const text = new TextDecoder("utf-8").decode(bytes);
        navigator.clipboard.writeText(text).catch(() => {});
      } catch {
        // Malformed base64 — silently drop.
      }
      return true;
    });

    const isMac =
      typeof navigator !== "undefined" && /Mac/i.test(navigator.platform);

    term.attachCustomKeyEventHandler((ev) => {
      if (ev.type !== "keydown") return true;

      const copyModifier = isMac ? ev.metaKey : ev.ctrlKey && ev.shiftKey;
      const pasteModifier = isMac ? ev.metaKey : ev.ctrlKey && ev.shiftKey;

      if (copyModifier && ev.key.toLowerCase() === "c") {
        const sel = term.getSelection();
        if (sel) {
          navigator.clipboard.writeText(sel).catch(() => {});
          ev.preventDefault();
          return false;
        }
      }

      if (pasteModifier && ev.key.toLowerCase() === "v") {
        navigator.clipboard
          .readText()
          .then((text) => {
            if (text) term.paste(text);
          })
          .catch(() => {});
        ev.preventDefault();
        return false;
      }

      return true;
    });

    const fit = new FitAddon();
    fitRef.current = fit;
    term.loadAddon(fit);

    const unicode11 = new Unicode11Addon();
    term.loadAddon(unicode11);
    term.unicode.activeVersion = "11";

    term.loadAddon(new WebLinksAddon());

    term.open(host);

    // WebGL draws from a texture atlas sized with device pixels. On phones and
    // in DevTools device mode that often produces *visually* much larger cells
    // than `fontSize` suggests — users see "huge" text even at 7–9px settings.
    // The canvas/DOM renderer tracks `fontSize` faithfully; use it for narrow
    // hosts.  Wide layouts still get WebGL for crisp box-drawing.
    const useWebgl = terminalTierWidthPx(host) >= 768;
    if (useWebgl) {
      try {
        const webgl = new WebglAddon();
        webgl.onContextLoss(() => webgl.dispose());
        term.loadAddon(webgl);
      } catch (err) {
        console.warn(
          "[hermes-chat] WebGL renderer unavailable; falling back to default",
          err,
        );
      }
    }

    // Initial fit + resize observer.  fit.fit() reads the container's
    // current bounding box and resizes the terminal grid to match.
    //
    // The subtle bit: the dashboard has CSS transitions on the container
    // (backdrop fade-in, rounded corners settling as fonts load).  If we
    // call fit() at mount time, the bounding box we measure is often 1-2
    // cell widths off from the final size.  ResizeObserver *does* fire
    // when the container settles, but if the pixel delta happens to be
    // smaller than one cell's width, fit() computes the same integer
    // (cols, rows) as before and doesn't emit onResize — so the PTY
    // never learns the final size.  Users see truncated long lines until
    // they resize the browser window.
    //
    // We force one extra fit + explicit RESIZE send after two animation
    // frames.  rAF→rAF guarantees one layout commit between the two
    // callbacks, giving CSS transitions and font metrics time to finalize
    // before we take the authoritative measurement.
    let hostSyncRaf = 0;
    const scheduleHostSync = () => {
      if (hostSyncRaf) return;
      hostSyncRaf = requestAnimationFrame(() => {
        hostSyncRaf = 0;
        syncTerminalMetrics();
      });
    };

    let metricsDebounce: ReturnType<typeof setTimeout> | null = null;
    const syncTerminalMetrics = () => {
      const w = terminalTierWidthPx(host);
      const nextSize = terminalFontSizeForWidth(w);
      const nextLh = terminalLineHeightForWidth(w);
      const fontChanged =
        term.options.fontSize !== nextSize ||
        term.options.lineHeight !== nextLh;
      if (fontChanged) {
        term.options.fontSize = nextSize;
        term.options.lineHeight = nextLh;
      }
      try {
        fit.fit();
      } catch {
        return;
      }
      if (fontChanged && term.rows > 0) {
        try {
          term.refresh(0, term.rows - 1);
        } catch {
          /* ignore */
        }
      }
      if (
        fontChanged &&
        wsRef.current &&
        wsRef.current.readyState === WebSocket.OPEN
      ) {
        wsRef.current.send(`\x1b[RESIZE:${term.cols};${term.rows}]`);
      }
    };

    const scheduleSyncTerminalMetrics = () => {
      if (metricsDebounce) clearTimeout(metricsDebounce);
      metricsDebounce = setTimeout(() => {
        metricsDebounce = null;
        syncTerminalMetrics();
      }, 60);
    };

    const ro = new ResizeObserver(() => scheduleHostSync());
    ro.observe(host);

    window.addEventListener("resize", scheduleSyncTerminalMetrics);
    window.visualViewport?.addEventListener("resize", scheduleSyncTerminalMetrics);
    window.visualViewport?.addEventListener("scroll", scheduleSyncTerminalMetrics);
    scheduleHostSync();
    requestAnimationFrame(() => scheduleHostSync());

    // Double-rAF authoritative fit.  On the second frame the layout has
    // committed at least once since mount; fit.fit() then reads the
    // stable container size.  We always send a RESIZE escape afterwards
    // (even if fit's cols/rows didn't change, so the PTY has the same
    // dims registered as our JS state — prevents a drift where Ink
    // thinks the terminal is one col bigger than what's on screen).
    let settleRaf1 = 0;
    let settleRaf2 = 0;
    settleRaf1 = requestAnimationFrame(() => {
      settleRaf1 = 0;
      settleRaf2 = requestAnimationFrame(() => {
        settleRaf2 = 0;
        syncTerminalMetrics();
      });
    });

    // WebSocket
    const url = buildWsUrl(token, resumeRef.current, channel);
    const ws = new WebSocket(url);
    ws.binaryType = "arraybuffer";
    wsRef.current = ws;
    // Suppress banner/terminal side-effects when cleanup() calls `ws.close()`
    // (React StrictMode remount, route change) so we never write to a
    // disposed xterm or setState on an unmounted tree.
    let unmounting = false;

    ws.onopen = () => {
      setBanner(null);
      // Send the initial RESIZE immediately so Ink has *a* size to lay
      // out against on its first paint.  The double-rAF block above will
      // follow up with the authoritative measurement — at worst Ink
      // reflows once after the PTY boots, which is imperceptible.
      ws.send(`\x1b[RESIZE:${term.cols};${term.rows}]`);
    };

    ws.onmessage = (ev) => {
      if (typeof ev.data === "string") {
        term.write(ev.data);
      } else {
        term.write(new Uint8Array(ev.data as ArrayBuffer));
      }
    };

    ws.onclose = (ev) => {
      wsRef.current = null;
      if (unmounting) {
        return;
      }
      if (ev.code === 4401) {
        setBanner("Auth failed. Reload the page to refresh the session token.");
        return;
      }
      if (ev.code === 4403) {
        setBanner("Chat is only reachable from localhost.");
        return;
      }
      if (ev.code === 1011) {
        // Server already wrote an ANSI error frame.
        return;
      }
      term.write("\r\n\x1b[90m[session ended]\x1b[0m\r\n");
    };

    // Keystrokes + mouse events → PTY, with cell-level dedup for motion.
    //
    // Ink enables `\x1b[?1003h` (any-motion tracking), which asks the
    // terminal to report every mouse-move as an SGR mouse event even with
    // no button held.  xterm.js happily emits one report per pixel of
    // mouse motion; without deduping, a casual mouse-over floods Ink with
    // hundreds of redraw-triggering reports and the UI goes laggy
    // (scrolling stutters, clicks land on stale positions by the time
    // Ink finishes processing the motion backlog).
    //
    // We keep track of the last cell we reported a motion for.  Press,
    // release, and wheel events always pass through; motion events only
    // pass through if the cell changed.  Parsing is cheap — SGR reports
    // are short literal strings.
    // eslint-disable-next-line no-control-regex -- intentional ESC byte in xterm SGR mouse report parser
    const SGR_MOUSE_RE = /^\x1b\[<(\d+);(\d+);(\d+)([Mm])$/;
    let lastMotionCell = { col: -1, row: -1 };
    let lastMotionCb = -1;
    const onDataDisposable = term.onData((data) => {
      if (ws.readyState !== WebSocket.OPEN) return;

      const m = SGR_MOUSE_RE.exec(data);
      if (m) {
        const cb = parseInt(m[1], 10);
        const col = parseInt(m[2], 10);
        const row = parseInt(m[3], 10);
        const released = m[4] === "m";
        // Motion events have bit 0x20 (32) set in the button code.
        // Wheel events have bit 0x40 (64); always forward wheel.
        const isMotion = (cb & 0x20) !== 0 && (cb & 0x40) === 0;
        const isWheel = (cb & 0x40) !== 0;
        if (isMotion && !isWheel && !released) {
          if (
            col === lastMotionCell.col &&
            row === lastMotionCell.row &&
            cb === lastMotionCb
          ) {
            return; // same cell + same button state; skip redundant report
          }
          lastMotionCell = { col, row };
          lastMotionCb = cb;
        } else {
          // Non-motion event (press, release, wheel) — reset dedup state
          // so the next motion after this always reports.
          lastMotionCell = { col: -1, row: -1 };
          lastMotionCb = -1;
        }
      }

      ws.send(data);
    });

    const onResizeDisposable = term.onResize(({ cols, rows }) => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(`\x1b[RESIZE:${cols};${rows}]`);
      }
    });

    term.focus();

    return () => {
      unmounting = true;
      onDataDisposable.dispose();
      onResizeDisposable.dispose();
      if (metricsDebounce) clearTimeout(metricsDebounce);
      window.removeEventListener("resize", scheduleSyncTerminalMetrics);
      window.visualViewport?.removeEventListener(
        "resize",
        scheduleSyncTerminalMetrics,
      );
      window.visualViewport?.removeEventListener(
        "scroll",
        scheduleSyncTerminalMetrics,
      );
      ro.disconnect();
      if (hostSyncRaf) cancelAnimationFrame(hostSyncRaf);
      if (settleRaf1) cancelAnimationFrame(settleRaf1);
      if (settleRaf2) cancelAnimationFrame(settleRaf2);
      ws.close();
      wsRef.current = null;
      term.dispose();
      termRef.current = null;
      fitRef.current = null;
      if (copyResetRef.current) {
        clearTimeout(copyResetRef.current);
        copyResetRef.current = null;
      }
    };
  }, [channel]);

  // Layout:
  //   outer flex column — sits inside the dashboard's content area
  //   row split — terminal pane (flex-1) + sidebar (fixed width, lg+)
  //   terminal wrapper — rounded, dark, padded — the "terminal window"
  //   floating copy button — bottom-right corner, transparent with a
  //     subtle border; stays out of the way until hovered.  Sends
  //     `/copy\n` to Ink, which emits OSC 52 → our clipboard handler.
  //   sidebar — ChatSidebar opens its own JSON-RPC sidecar; renders
  //     model badge, tool-call list, model picker. Best-effort: if the
  //     sidecar fails to connect the terminal pane keeps working.
  //
  // `normal-case` opts out of the dashboard's global `uppercase` rule on
  // the root `<div>` in App.tsx — terminal output must preserve case.
  //
  // Mobile model/tools sheet is portaled to `document.body` so it stacks
  // above the app sidebar (`z-50`) and mobile chrome (`z-40`).  The main
  // dashboard column uses `relative z-2`, which traps `position:fixed`
  // descendants below those layers (see Toast.tsx).
  const mobileModelToolsPortal =
    narrow &&
    portalRoot &&
    createPortal(
      <>
        {mobilePanelOpen && (
          <button
            type="button"
            aria-label={t.app.closeModelTools}
            onClick={closeMobilePanel}
            className={cn(
              "fixed inset-0 z-[55]",
              "bg-black/60 backdrop-blur-sm cursor-pointer",
            )}
          />
        )}

        <div
          id="chat-side-panel"
          role="complementary"
          aria-label={modelToolsLabel}
          className={cn(
            "font-mondwest fixed top-0 right-0 z-[60] flex h-dvh max-h-dvh w-64 min-w-0 flex-col antialiased",
            "border-l border-current/20 text-midground",
            "bg-background-base/95 backdrop-blur-sm",
            "transition-transform duration-200 ease-out",
            "[background:var(--component-sidebar-background)]",
            "[clip-path:var(--component-sidebar-clip-path)]",
            "[border-image:var(--component-sidebar-border-image)]",
            mobilePanelOpen
              ? "translate-x-0"
              : "pointer-events-none translate-x-full",
          )}
        >
          <div
            className={cn(
              "flex h-14 shrink-0 items-center justify-between gap-2 border-b border-current/20 px-5",
            )}
          >
            <Typography
              className="font-bold text-[1.125rem] leading-[0.95] tracking-[0.0525rem] text-midground"
              style={{ mixBlendMode: "plus-lighter" }}
            >
              {t.app.modelToolsSheetTitle}
              <br />
              {t.app.modelToolsSheetSubtitle}
            </Typography>

            <button
              type="button"
              onClick={closeMobilePanel}
              aria-label={t.app.closeModelTools}
              className={cn(
                "inline-flex h-7 w-7 items-center justify-center",
                "text-midground/70 hover:text-midground transition-colors cursor-pointer",
                "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-midground",
              )}
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div
            className={cn(
              "min-h-0 flex-1 overflow-y-auto overflow-x-hidden",
              "border-t border-current/10",
            )}
          >
            <ChatSidebar channel={channel} />
          </div>
        </div>
      </>,
      portalRoot,
    );

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-2 normal-case">
      {mobileModelToolsPortal}

      {banner && (
        <div className="border border-warning/50 bg-warning/10 text-warning px-3 py-2 text-xs tracking-wide">
          {banner}
        </div>
      )}

      <div className="flex min-h-0 flex-1 flex-col gap-2 lg:flex-row lg:gap-3">
        <div
          className={cn(
            "relative flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden rounded-lg",
            "p-2 sm:p-3",
          )}
          style={{
            backgroundColor: TERMINAL_THEME.background,
            boxShadow: "0 8px 32px rgba(0, 0, 0, 0.4)",
          }}
        >
          <div
            ref={hostRef}
            className="hermes-chat-xterm-host min-h-0 min-w-0 flex-1"
          />

          <button
            type="button"
            onClick={handleCopyLast}
            title="Copy last assistant response as raw markdown"
            aria-label="Copy last assistant response"
            className={cn(
              "absolute z-10 flex items-center gap-1.5",
              "rounded border border-current/30",
              "bg-black/20 backdrop-blur-sm",
              "opacity-60 hover:opacity-100 hover:border-current/60",
              "transition-opacity duration-150",
              "focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-current",
              "cursor-pointer",
              "bottom-2 right-2 px-2 py-1 text-[0.65rem] sm:bottom-3 sm:right-3 sm:px-2.5 sm:py-1.5 sm:text-xs",
              "lg:bottom-4 lg:right-4",
            )}
            style={{ color: TERMINAL_THEME.foreground }}
          >
            <Copy className="h-3 w-3 shrink-0" />
            <span className="hidden min-[400px]:inline tracking-wide">
              {copyState === "copied" ? "copied" : "copy last response"}
            </span>
          </button>
        </div>

        {!narrow && (
          <div
            id="chat-side-panel"
            role="complementary"
            aria-label={modelToolsLabel}
            className="flex min-h-0 shrink-0 flex-col lg:h-full lg:w-80"
          >
            <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden">
              <ChatSidebar channel={channel} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default function ChatPage() {
  if (isDesktopRuntime()) {
    return <DesktopLocalChatPage />;
  }
  return <DashboardChatPage />;
}

declare global {
  interface Window {
    __HERMES_SESSION_TOKEN__?: string;
  }
}
