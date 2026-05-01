"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { cloudApi, type AuthPayload } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";

interface AuthPanelProps {
  mode: "login" | "register";
}

export function AuthPanel({ mode }: AuthPanelProps) {
  const router = useRouter();
  const setAuth = useAuthStore((state) => state.setAuth);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    const form = new FormData(event.currentTarget);
    try {
      let auth: AuthPayload;
      if (mode === "register") {
        auth = await cloudApi.register({
          email: String(form.get("email")),
          password: String(form.get("password")),
          display_name: String(form.get("display_name")),
          organization_name: String(form.get("organization_name")),
          organization_slug: String(form.get("organization_slug")),
        });
      } else {
        auth = await cloudApi.login({
          email: String(form.get("email")),
          password: String(form.get("password")),
        });
      }
      setAuth(auth);
      router.push("/dashboard");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "认证失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form className="form card" onSubmit={submit}>
      <h2>{mode === "register" ? "创建云租户" : "登录云后台"}</h2>
      <input className="input" name="email" placeholder="owner@company.com" type="email" required />
      <input className="input" name="password" placeholder="Password" type="password" required minLength={8} />
      {mode === "register" ? (
        <>
          <input className="input" name="display_name" placeholder="显示名称" required />
          <input className="input" name="organization_name" placeholder="组织名称" required />
          <input className="input" name="organization_slug" placeholder="组织 slug，例如 rsy" required />
        </>
      ) : null}
      {error ? <div className="error">{error}</div> : null}
      <button className="button" type="submit" disabled={loading}>
        {loading ? "连接中..." : mode === "register" ? "创建并进入控制台" : "进入控制台"}
      </button>
    </form>
  );
}
