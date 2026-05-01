import Link from "next/link";
import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";

export const metadata: Metadata = {
  title: "Hermes Cloud Admin",
  description: "独立部署的 Hermes 云管理平台",
};

const nav = [
  ["/dashboard", "总览"],
  ["/members", "成员"],
  ["/models", "模型授权"],
  ["/marketplace", "市场"],
  ["/sync", "同步预览"],
];

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>
        <div className="shell">
          <aside className="sidebar">
            <div className="tag">独立部署</div>
            <div className="brand">Hermes Cloud Admin</div>
            <p className="muted">多租户、模型授权、Skills 市场和桌面同步的云端控制台。</p>
            <nav className="nav">
              {nav.map(([href, label]) => (
                <Link key={href} href={href}>{label}</Link>
              ))}
              <Link href="/login">登录</Link>
              <Link href="/register">注册租户</Link>
            </nav>
          </aside>
          <main className="main">{children}</main>
        </div>
      </body>
    </html>
  );
}
