# Hermes Cloud Admin

独立部署的 Hermes 云管理平台前端，不属于 Electron 桌面端，也不复用本地 dashboard 路由。

## Local Development

```bash
npm --prefix cloud_admin install
NEXT_PUBLIC_CLOUD_API_URL=http://127.0.0.1:8787 npm --prefix cloud_admin run dev
```

默认云 API 地址是 `http://127.0.0.1:8787`。
