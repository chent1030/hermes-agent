import Link from "next/link";

import { AuthPanel } from "@/components/AuthPanel";

export default function RegisterPage() {
  return (
    <>
      <section className="hero">
        <div className="tag">Tenant Bootstrap</div>
        <h1>创建你的 Hermes 云租户</h1>
        <p>注册会创建 owner、organization 和初始 JWT，用于后续桌面端同步授权。</p>
      </section>
      <AuthPanel mode="register" />
      <p className="muted">已有账号？ <Link href="/login">返回登录</Link></p>
    </>
  );
}
