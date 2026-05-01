"use client";

import type { FormEvent } from "react";

import { RequireAuth } from "@/components/RequireAuth";
import { cloudApi, type MarketplacePackage } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { useAsyncResource } from "@/lib/use-async-resource";

const EMPTY_PACKAGES: MarketplacePackage[] = [];
const loadPackages = async (token: string) => {
  const payload = await cloudApi.packages(token);
  return payload.packages;
};

export default function MarketplacePage() {
  const auth = useAuthStore((state) => state.auth);
  const { data: packages, error, reload } = useAsyncResource(
    auth?.access_token,
    loadPackages,
    EMPTY_PACKAGES,
    "加载失败",
  );

  async function createPackage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!auth) return;
    const form = new FormData(event.currentTarget);
    await cloudApi.createPackage(auth.access_token, {
      package_type: String(form.get("package_type")) as "skill" | "agent",
      name: String(form.get("name")),
      publisher: String(form.get("publisher")),
    });
    event.currentTarget.reset();
    await reload();
  }

  return (
    <RequireAuth>
      <section className="hero">
        <div className="tag">Marketplace Registry</div>
        <h1>Skills / Agent 市场</h1>
        <p>第一阶段管理元数据和版本清单；包上传、审核和签名工作流后续扩展。</p>
      </section>
      <div className="grid">
        <form className="card form" onSubmit={createPackage}>
          <h2>创建市场条目</h2>
          <select className="select" name="package_type" defaultValue="skill">
            <option value="skill">skill</option>
            <option value="agent">agent</option>
          </select>
          <input className="input" name="name" placeholder="repair-reader" required />
          <input className="input" name="publisher" placeholder="rsy" required />
          <button className="button" type="submit">创建条目</button>
        </form>
        <section className="card">
          <h2>已发布条目</h2>
          {error ? <p className="error">{error}</p> : null}
          <table className="table">
            <thead><tr><th>Name</th><th>Type</th><th>Publisher</th><th>Versions</th></tr></thead>
            <tbody>
              {packages.map((item) => (
                <tr key={item.id}>
                  <td>{item.name}</td>
                  <td>{item.package_type}</td>
                  <td>{item.publisher}</td>
                  <td>{item.versions?.length ?? 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </RequireAuth>
  );
}
