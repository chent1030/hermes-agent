"use client";

import { useState, type FormEvent } from "react";

import { RequireAuth } from "@/components/RequireAuth";
import { cloudApi, type ModelEntitlement } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { useAsyncResource } from "@/lib/use-async-resource";

const EMPTY_MODELS: ModelEntitlement[] = [];
const loadModels = async (token: string) => {
  const payload = await cloudApi.models(token);
  return payload.models;
};

export default function ModelsPage() {
  const auth = useAuthStore((state) => state.auth);
  const [message, setMessage] = useState<string | null>(null);
  const { data: models, error, reload } = useAsyncResource(
    auth?.access_token,
    loadModels,
    EMPTY_MODELS,
    "加载失败",
  );

  async function createModel(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!auth) return;
    const form = new FormData(event.currentTarget);
    await cloudApi.createModel(auth.access_token, {
      provider: String(form.get("provider")),
      model: String(form.get("model")),
      enabled: true,
    });
    event.currentTarget.reset();
    await reload();
  }

  async function createKey(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!auth) return;
    const form = new FormData(event.currentTarget);
    await cloudApi.createApiKey(auth.access_token, {
      provider: String(form.get("provider")),
      label: String(form.get("label")),
      plaintext: String(form.get("plaintext")),
    });
    event.currentTarget.reset();
    setMessage("API Key 已加密保存；后台不会在响应中返回明文。");
  }

  return (
    <RequireAuth>
      <section className="hero">
        <div className="tag">Model Entitlements</div>
        <h1>模型与 API Key 管理</h1>
        <p>为租户分配 provider/model，并保存云端密文 API Key，桌面端同步时只拿到密文 envelope。</p>
      </section>
      <div className="grid">
        <form className="card form" onSubmit={createModel}>
          <h2>新增模型授权</h2>
          <input className="input" name="provider" placeholder="openai" required />
          <input className="input" name="model" placeholder="gpt-5.2" required />
          <button className="button" type="submit">授权模型</button>
        </form>
        <form className="card form" onSubmit={createKey}>
          <h2>保存 API Key 密文</h2>
          <input className="input" name="provider" placeholder="openai" required />
          <input className="input" name="label" placeholder="team-prod" required />
          <input className="input" name="plaintext" type="password" placeholder="sk-..." required />
          <button className="button" type="submit">加密保存</button>
          {message ? <p className="muted">{message}</p> : null}
        </form>
      </div>
      <section className="card" style={{ marginTop: 18 }}>
        <h2>当前授权</h2>
        {error ? <p className="error">{error}</p> : null}
        <table className="table">
          <thead><tr><th>Provider</th><th>Model</th><th>Enabled</th></tr></thead>
          <tbody>
            {models.map((item) => (
              <tr key={`${item.provider}:${item.model}`}>
                <td>{item.provider}</td>
                <td>{item.model}</td>
                <td>{String(item.enabled)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </RequireAuth>
  );
}
