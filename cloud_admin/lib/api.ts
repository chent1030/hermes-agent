"use client";

export const CLOUD_API_URL =
  process.env.NEXT_PUBLIC_CLOUD_API_URL?.replace(/\/$/, "") ??
  "http://127.0.0.1:8787";

export interface AuthPayload {
  access_token: string;
  refresh_token: string;
  user: { id: string; email: string; display_name: string };
  organization: { id: string; name: string; slug: string };
  membership: { role: string };
}

export interface ModelEntitlement {
  provider: string;
  model: string;
  enabled: boolean;
  metadata: Record<string, unknown>;
}

export interface MarketplacePackage {
  id: string;
  package_type: string;
  name: string;
  publisher: string;
  versions?: Array<{ id: string; version: string; checksum: string }>;
}

export interface SyncPayload {
  organization: { id: string; slug: string; name: string };
  models: ModelEntitlement[];
  api_keys: Array<{
    provider: string;
    label: string;
    ciphertext: string;
    nonce: string;
    key_version: string;
    algorithm: string;
  }>;
  skills: Array<{ name: string; version: string; checksum: string; signature: string }>;
  agents: Array<{ name: string; version: string; checksum: string; signature: string }>;
  config: { version: number; payload: Record<string, unknown> };
}

export async function cloudFetch<T>(
  path: string,
  init: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${CLOUD_API_URL}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });
  if (!response.ok) {
    const text = await response.text().catch(() => response.statusText);
    throw new Error(`${response.status}: ${text}`);
  }
  return response.json() as Promise<T>;
}

export const cloudApi = {
  register: (payload: {
    email: string;
    password: string;
    display_name: string;
    organization_name: string;
    organization_slug: string;
  }) =>
    cloudFetch<AuthPayload>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (payload: { email: string; password: string }) =>
    cloudFetch<AuthPayload>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  members: (token: string) =>
    cloudFetch<{ members: Array<{ id: string; email: string; display_name: string; role: string }> }>(
      "/tenants/current/members",
      {},
      token,
    ),
  inviteMember: (
    token: string,
    payload: { email: string; display_name: string; role: "owner" | "member" },
  ) =>
    cloudFetch<{ access_token: string }>("/tenants/current/members", {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),
  models: (token: string) =>
    cloudFetch<{ models: ModelEntitlement[] }>("/entitlements/models", {}, token),
  createModel: (
    token: string,
    payload: { provider: string; model: string; enabled: boolean; metadata?: Record<string, unknown> },
  ) =>
    cloudFetch<ModelEntitlement>("/entitlements/models", {
      method: "POST",
      body: JSON.stringify({ ...payload, metadata: payload.metadata ?? {} }),
    }, token),
  createApiKey: (
    token: string,
    payload: { provider: string; label: string; plaintext: string },
  ) =>
    cloudFetch<Record<string, unknown>>("/entitlements/api-keys", {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),
  packages: (token: string) =>
    cloudFetch<{ packages: MarketplacePackage[] }>("/marketplace/packages", {}, token),
  createPackage: (
    token: string,
    payload: { package_type: "skill" | "agent"; name: string; publisher: string },
  ) =>
    cloudFetch<{ id: string }>("/marketplace/packages", {
      method: "POST",
      body: JSON.stringify(payload),
    }, token),
  sync: (token: string) =>
    cloudFetch<SyncPayload>("/sync", {
      method: "POST",
      body: JSON.stringify({ source: "cloud_admin" }),
    }, token),
};
