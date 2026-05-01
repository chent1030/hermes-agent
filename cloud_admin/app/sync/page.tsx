"use client";

import { RequireAuth } from "@/components/RequireAuth";
import { cloudApi, type SyncPayload } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { useAsyncResource } from "@/lib/use-async-resource";

const EMPTY_SYNC: SyncPayload | null = null;
const loadSync = (token: string) => cloudApi.sync(token);

export default function SyncPage() {
  const auth = useAuthStore((state) => state.auth);
  const { data: payload, error, setError, reload } = useAsyncResource(
    auth?.access_token,
    loadSync,
    EMPTY_SYNC,
    "同步失败",
  );

  return (
    <RequireAuth>
      <section className="hero">
        <div className="tag">Desktop Sync Preview</div>
        <h1>桌面同步预览</h1>
        <p>这里展示桌面端向云平台 `/sync` 请求会得到的租户级 payload，不包含任何本地对话数据。</p>
      </section>
      <section className="card">
        <button
          className="button secondary"
          onClick={() => reload().catch((exc) => setError(exc instanceof Error ? exc.message : "同步失败"))}
        >
          重新拉取 /sync
        </button>
        {error ? <p className="error">{error}</p> : null}
        <pre style={{ overflow: "auto", marginTop: 18 }}>
          {JSON.stringify(payload, null, 2)}
        </pre>
      </section>
    </RequireAuth>
  );
}
