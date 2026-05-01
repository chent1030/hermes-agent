import Link from "next/link";

import { AuthPanel } from "@/components/AuthPanel";

export default function LoginPage() {
  return (
    <>
      <section className="hero">
        <div className="tag">Cloud Control Plane</div>
        <h1>登录独立云管理平台</h1>
        <p>这里管理租户、模型授权、API Key 密文记录和桌面同步，不承载本地对话数据。</p>
      </section>
      <AuthPanel mode="login" />
      <p className="muted">还没有租户？ <Link href="/register">创建一个</Link></p>
    </>
  );
}
