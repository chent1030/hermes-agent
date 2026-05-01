"use client";

import type { FormEvent } from "react";

import { RequireAuth } from "@/components/RequireAuth";
import { cloudApi } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { useAsyncResource } from "@/lib/use-async-resource";

interface Member {
  id: string;
  email: string;
  display_name: string;
  role: string;
}

const EMPTY_MEMBERS: Member[] = [];
const loadMembers = async (token: string) => {
  const payload = await cloudApi.members(token);
  return payload.members;
};

export default function MembersPage() {
  const auth = useAuthStore((state) => state.auth);
  const { data: members, error, reload } = useAsyncResource(
    auth?.access_token,
    loadMembers,
    EMPTY_MEMBERS,
    "加载失败",
  );

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!auth) return;
    const form = new FormData(event.currentTarget);
    await cloudApi.inviteMember(auth.access_token, {
      email: String(form.get("email")),
      display_name: String(form.get("display_name")),
      role: String(form.get("role")) as "owner" | "member",
    });
    event.currentTarget.reset();
    await reload();
  }

  return (
    <RequireAuth>
      <section className="hero">
        <div className="tag">Tenant Members</div>
        <h1>成员管理</h1>
        <p>邀请 owner 或 member。member 不能继续邀请成员或改写模型授权。</p>
      </section>
      <div className="grid">
        <form className="card form" onSubmit={invite}>
          <h2>邀请成员</h2>
          <input className="input" name="email" type="email" placeholder="member@company.com" required />
          <input className="input" name="display_name" placeholder="显示名称" required />
          <select className="select" name="role" defaultValue="member">
            <option value="member">member</option>
            <option value="owner">owner</option>
          </select>
          <button className="button" type="submit">发送邀请</button>
        </form>
        <section className="card">
          <h2>成员列表</h2>
          {error ? <p className="error">{error}</p> : null}
          <table className="table">
            <thead><tr><th>Email</th><th>Name</th><th>Role</th></tr></thead>
            <tbody>
              {members.map((member) => (
                <tr key={member.id}>
                  <td>{member.email}</td>
                  <td>{member.display_name}</td>
                  <td>{member.role}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </RequireAuth>
  );
}
