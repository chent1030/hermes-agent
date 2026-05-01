"use client";

import { RequireAuth } from "@/components/RequireAuth";
import { StatCard } from "@/components/StatCard";
import { cloudApi, type SyncPayload } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { useAsyncResource } from "@/lib/use-async-resource";

const EMPTY_SYNC: SyncPayload | null = null;
const loadSync = (token: string) => cloudApi.sync(token);

export default function DashboardPage() {
  const auth = useAuthStore((state) => state.auth);
  const { data: sync } = useAsyncResource(auth?.access_token, loadSync, EMPTY_SYNC, "加载失败");

  return (
    <RequireAuth>
      <section className="hero">
        <div className="tag">Tenant Overview</div>
        <h1>{auth?.organization.name ?? "云租户"} 控制台</h1>
        <p>统一管理桌面端可见的模型、API Key 密文包、订阅技能和远程配置版本。</p>
      </section>
      <div className="grid">
        <StatCard label="Models" value={sync?.models.length ?? "—"} note="已授权模型数量" />
        <StatCard label="Encrypted Keys" value={sync?.api_keys.length ?? "—"} note="同步给桌面端的密文记录" />
        <StatCard label="Skills" value={sync?.skills.length ?? "—"} note="已订阅 Skill 版本" />
        <StatCard label="Role" value={auth?.membership.role ?? "—"} note="当前成员权限" />
      </div>
    </RequireAuth>
  );
}
