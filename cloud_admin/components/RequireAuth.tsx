"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { useAuthStore } from "@/lib/auth-store";

export function RequireAuth({ children }: { children: ReactNode }) {
  const auth = useAuthStore((state) => state.auth);

  if (!auth) {
    return (
      <div className="card">
        <h2>需要登录</h2>
        <p className="muted">云管理平台独立部署运行，需要先登录或创建租户。</p>
        <Link className="button" href="/login">去登录</Link>
      </div>
    );
  }

  return <>{children}</>;
}
