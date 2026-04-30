# Local API Contract

面向 Electron / 桌面前端的 Hermes 本地 API 对接文档。

当前实现位置：`local_api/app.py`

## 基础信息

- Base URL：`http://127.0.0.1:<port>`
- 默认端口优先级：`37700`，若占用则顺序尝试 `37701`–`37710`
- 聊天传输：`WebSocket`
- 认证方式：Bearer Token
- CLI 启动方式：`python -m local_api --token <localhost_token> [--port <port>]`

请求头：

```http
Authorization: Bearer <localhost_token>
Content-Type: application/json
```

WebSocket 场景补充：

- Electron renderer 直连 `/chat` 时，允许使用 query token：
  `ws://127.0.0.1:<port>/chat?token=<localhost_token>`
- 这是因为浏览器环境下原生 `WebSocket` 不能像 `fetch` 一样自定义 `Authorization` 头

未认证时：

```json
{
  "detail": "Unauthorized"
}
```

---

## `GET /status`

返回桌面壳可直接消费的本地运行态快照。

示例响应：

```json
{
  "status": "ok",
  "service": "hermes-local-api",
  "version": "0.11.0",
  "release_date": "2026.4.23",
  "hermes_home": "/Users/name/.rsy",
  "config_path": "/Users/name/.rsy/config.yaml",
  "env_path": "/Users/name/.rsy/.env",
  "bound_host": "127.0.0.1",
  "bound_port": 37700,
  "session_count": 12,
  "skills_count": 8,
  "enabled_skills": 7,
  "disabled_skills": 1,
  "transport": {
    "chat": "websocket"
  },
  "auth": {
    "type": "bearer"
  }
}
```

---

## `GET /config`

读取当前 `config.yaml` 的原始映射。

示例响应：

```json
{
  "model": "gpt-test",
  "personality": "desktop"
}
```

## `PUT /config`

写入 `config.yaml`。支持两种 payload：

1. 直接传配置映射
2. 包一层 `config`

示例请求 1：

```json
{
  "model": "gpt-test",
  "features": {
    "desktop": true
  }
}
```

示例请求 2：

```json
{
  "config": {
    "model": "gpt-test"
  }
}
```

示例响应：

```json
{
  "ok": true,
  "saved": true,
  "config": {
    "model": "gpt-test"
  }
}
```

错误示例：

```json
{
  "detail": "Config payload must be a JSON object"
}
```

---

## `GET /config/defaults`

返回桌面 renderer 需要的默认配置映射，形状与 dashboard `GET /api/config/defaults` 保持一致。

## `GET /config/schema`

返回桌面 renderer 需要的字段 schema，形状与 dashboard `GET /api/config/schema` 保持一致。

示例响应：

```json
{
  "fields": {
    "model": {
      "type": "string",
      "description": "Default model (e.g. anthropic/claude-sonnet-4.6)",
      "category": "general"
    }
  },
  "category_order": ["general", "agent", "terminal"]
}
```

## `GET /config/raw`

读取原始 `config.yaml` 文本。

示例响应：

```json
{
  "yaml": "model: gpt-test\n"
}
```

## `PUT /config/raw`

写入原始 `config.yaml` 文本。

示例请求：

```json
{
  "yaml_text": "model: gpt-4.1\n"
}
```

示例响应：

```json
{
  "ok": true
}
```

---

## `GET /session`

查询会话列表。

查询参数：

- `limit`，默认 `20`
- `offset`，默认 `0`

示例响应：

```json
{
  "sessions": [
    {
      "id": "s1",
      "title": "hello"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

## `POST /session`

创建会话。

示例请求：

```json
{
  "source": "desktop",
  "model": "gpt-test"
}
```

示例响应：

```json
{
  "session_id": "sess-123",
  "source": "desktop"
}
```

---

## `GET /tools`

返回指定平台的 toolset 视图。

查询参数：

- `platform`，默认 `cli`

示例响应：

```json
{
  "platform": "cli",
  "enabled_toolsets": [
    "web"
  ],
  "tools": [
    "web_search"
  ],
  "toolsets": [
    {
      "name": "web",
      "label": "Web",
      "description": "search the web",
      "enabled": true,
      "available": true,
      "tools": [
        "web_search"
      ],
      "requirements": []
    }
  ]
}
```

## `POST /tools`

保存平台启用的 toolsets。

示例请求：

```json
{
  "platform": "cli",
  "enabled_toolsets": [
    "web",
    "memory"
  ]
}
```

## `GET /tools/toolsets`

返回 `toolsets` 数组，形状与 dashboard `GET /api/tools/toolsets` 保持一致，供桌面 `Skills` 页面直接消费。

示例响应：

```json
[
  {
    "name": "web",
    "label": "Web",
    "description": "search the web",
    "enabled": true,
    "available": true,
    "tools": ["web_search"],
    "requirements": []
  }
]
```

---

## `GET /skills`

返回已安装 skills 以及启用状态。

示例响应：

```json
{
  "skills": [
    {
      "name": "writing-plans",
      "category": "productivity",
      "description": "write implementation plans",
      "enabled": true
    }
  ],
  "count": 1
}
```

## `PUT /skills/toggle`

启用或禁用 skill。

示例请求：

```json
{
  "name": "writing-plans",
  "enabled": false
}
```

示例响应：

```json
{
  "ok": true,
  "name": "writing-plans",
  "enabled": false
}
```

## `POST /skills/install`

安装 skill。

示例请求：

```json
{
  "identifier": "official/productivity/writing-plans",
  "category": "productivity"
}
```

示例响应：

```json
{
  "ok": true,
  "identifier": "official/productivity/writing-plans",
  "installed": "writing-plans",
  "install_path": "productivity/writing-plans"
}
```

## `DELETE /skills/{name}`

卸载 hub-installed skill。

示例响应：

```json
{
  "ok": true,
  "name": "writing-plans",
  "deleted": true,
  "message": "Uninstalled 'writing-plans' from productivity/writing-plans"
}
```

---

## `POST /sync`

触发本地云同步请求。当前已经支持：

- 从 `~/.rsy/config/cloud.json` 读取云配置
- 将请求里的 `cloud_url` / `jwt` / `tenant_id` 持久化到 `cloud.json`
- 调用远端 `POST <cloud_url>/sync`
- 将最近一次同步状态持久化到 `~/.rsy/config/cloud-sync-status.json`
- 将远端返回的 `models` / `skills` / `config` 分别缓存到本地 JSON 文件

### 未配置时

请求：

```json
{
  "trigger": "manual"
}
```

响应：

```json
{
  "ok": true,
  "status": "not_configured",
  "mode": "offline",
  "synced": false,
  "trigger": "manual",
  "message": "Cloud sync is not configured yet in the local desktop API."
}
```

### 已配置时

请求：

```json
{
  "trigger": "manual",
  "cloud_url": "https://rsy.example.com",
  "jwt": "jwt-token",
  "tenant_id": "tenant-1"
}
```

响应：

```json
{
  "ok": true,
  "status": "synced",
  "mode": "remote",
  "synced": true,
  "trigger": "manual",
  "cloud_url": "https://rsy.example.com",
  "sync_endpoint": "https://rsy.example.com/sync",
  "tenant_id": "tenant-1",
  "auth_type": "jwt",
  "cloud_config_path": "/Users/name/.rsy/config/cloud.json",
  "updated_at": "2026-04-28T00:00:00+00:00",
  "remote": {
    "models": ["gpt-1"],
    "skills": ["writing-plans"],
    "config": {
      "default_model": "gpt-1"
    }
  },
  "cache_paths": {
    "models": "/Users/name/.rsy/config/cloud-models.json",
    "skills": "/Users/name/.rsy/config/cloud-skills.json",
    "config": "/Users/name/.rsy/config/cloud-remote-config.json"
  },
  "message": "Cloud sync completed."
}
```

### 缺少 JWT 时

响应：

```json
{
  "ok": true,
  "status": "auth_missing",
  "mode": "offline",
  "synced": false,
  "trigger": "manual",
  "cloud_url": "https://rsy.example.com",
  "tenant_id": "tenant-1",
  "cloud_config_path": "/Users/name/.rsy/config/cloud.json",
  "message": "Cloud sync target is configured, but no JWT is available yet."
}
```

### 远端调用失败时

响应：

```json
{
  "ok": false,
  "status": "sync_failed",
  "mode": "remote",
  "synced": false,
  "trigger": "manual",
  "cloud_url": "https://rsy.example.com",
  "sync_endpoint": "https://rsy.example.com/sync",
  "tenant_id": "",
  "auth_type": "jwt",
  "cloud_config_path": "/Users/name/.rsy/config/cloud.json",
  "updated_at": "2026-04-28T00:00:00+00:00",
  "error": "network down",
  "message": "Cloud sync request failed."
}
```

## `GET /sync/status`

返回最近一次同步状态；如果还没有状态文件，则根据 `cloud.json` 推导当前 readiness。

### 最近一次状态已持久化

```json
{
  "ok": true,
  "status": "synced",
  "updated_at": "2026-04-28T00:00:00+00:00"
}
```

### 已配置但尚未执行同步

```json
{
  "ok": true,
  "status": "ready",
  "mode": "remote",
  "synced": false,
  "cloud_url": "https://persisted.example.com",
  "sync_endpoint": "https://persisted.example.com/sync",
  "tenant_id": "tenant-persisted",
  "auth_type": "jwt",
  "cloud_config_path": "/Users/name/.rsy/config/cloud.json",
  "message": "Cloud sync is configured and ready."
}
```

## `GET /sync/models`

读取同步后的模型缓存，并返回一个适合桌面端直接消费的“有效模型选择”视图。

示例响应：

```json
{
  "ok": true,
  "models": ["gpt-5.4", "gpt-5.5"],
  "remote_config": {
    "default_model": "gpt-5.5",
    "provider": "openai",
    "model_context_length": 256000
  },
  "effective_model": {
    "model": "gpt-5.5",
    "provider": "openai",
    "base_url": "",
    "model_context_length": 256000
  },
  "cache_paths": {
    "models": "/Users/name/.rsy/config/cloud-models.json",
    "config": "/Users/name/.rsy/config/cloud-remote-config.json"
  },
  "cache_state": {
    "models": {
      "updated_at": "2026-04-28T00:00:00+00:00",
      "source": "https://rsy.example.com/sync"
    },
    "config": {
      "updated_at": "2026-04-28T00:00:00+00:00",
      "source": "https://rsy.example.com/sync"
    }
  }
}
```

## `GET /sync/config`

读取持久化的云同步配置。

示例响应：

```json
{
  "cloud_url": "https://rsy.example.com",
  "tenant_id": "tenant-1",
  "cloud_config_path": "/Users/name/.rsy/config/cloud.json"
}
```

## `PUT /sync/config`

写入云同步配置。

示例请求：

```json
{
  "cloud_url": "https://rsy.example.com",
  "tenant_id": "tenant-1"
}
```

示例响应：

```json
{
  "ok": true,
  "saved": true,
  "config": {
    "cloud_url": "https://rsy.example.com",
    "tenant_id": "tenant-1"
  },
  "cloud_config_path": "/Users/name/.rsy/config/cloud.json"
}
```

## `POST /sync/apply-skills`

把 `cloud-skills.json` 中的同步技能清单转换成一份本地应用计划。

- 默认 `dry_run=true`，只返回计划，不落地修改
- `dry_run=false` 时：
  - 对本地缺失 skill 走现有 `/skills/install` 逻辑
  - 对本地已存在但启用状态不一致的 skill 走现有 `/skills/toggle` 逻辑

### Dry run 示例

请求体可为空，默认等价于：

```json
{
  "dry_run": true
}
```

示例响应：

```json
{
  "ok": true,
  "dry_run": true,
  "planned": [
    {
      "name": "writing-plans",
      "identifier": "writing-plans",
      "action": "install",
      "enabled": true
    },
    {
      "name": "frontend-design",
      "identifier": "skills-sh/anthropics/skills/frontend-design",
      "action": "enable",
      "enabled": true
    }
  ],
  "applied": [],
  "failed": [],
  "source": "https://rsy.example.com/sync",
  "updated_at": "2026-04-28T00:00:00+00:00",
  "cache_path": "/Users/name/.rsy/config/cloud-skills.json"
}
```

### 实际应用示例

请求：

```json
{
  "dry_run": false
}
```

示例响应：

```json
{
  "ok": true,
  "dry_run": false,
  "planned": [
    {
      "name": "writing-plans",
      "identifier": "official/productivity/writing-plans",
      "action": "install",
      "enabled": true
    }
  ],
  "applied": [
    {
      "name": "writing-plans",
      "identifier": "official/productivity/writing-plans",
      "action": "install",
      "enabled": true
    }
  ],
  "failed": [],
  "source": "",
  "updated_at": "",
  "cache_path": "/Users/name/.rsy/config/cloud-skills.json"
}
```

## `POST /sync/apply-config`

把 `cloud-remote-config.json` 中缓存的远端配置显式合并到本地 Hermes raw config。

- 当前实现优先处理模型相关字段：
  - `default_model`
  - `provider`
  - `base_url`
  - `api_mode`
  - `model_context_length`
- 其余字段按顶层 key 合并进本地 config

示例响应：

```json
{
  "ok": true,
  "applied": true,
  "applied_keys": ["model", "personality"],
  "remote_config": {
    "default_model": "gpt-5.5",
    "provider": "openai",
    "base_url": "https://api.openai.com/v1",
    "api_mode": "responses",
    "model_context_length": 256000,
    "personality": "cloud"
  },
  "config": {
    "model": {
      "default": "gpt-5.5",
      "provider": "openai",
      "base_url": "https://api.openai.com/v1",
      "api_mode": "responses",
      "context_length": 256000
    },
    "personality": "cloud"
  },
  "cache_path": "/Users/name/.rsy/config/cloud-remote-config.json"
}
```

---

## `WS /chat`

建立 WebSocket 对话流。

连接时同样需要 Bearer Token。

客户端发送：

```json
{
  "message": "hello"
}
```

服务端事件：

### token 增量

```json
{
  "type": "delta",
  "content": "hello"
}
```

### reasoning 增量

```json
{
  "type": "reasoning",
  "content": "thinking..."
}
```

### 工具开始

```json
{
  "type": "tool.started",
  "tool_call_id": "call_1",
  "name": "web_search",
  "arguments": {
    "q": "hermes"
  }
}
```

### 工具完成

```json
{
  "type": "tool.completed",
  "tool_call_id": "call_1",
  "name": "web_search",
  "arguments": {
    "q": "hermes"
  },
  "result": "{\"ok\": true}"
}
```

### 最终响应

```json
{
  "type": "final",
  "content": "hello"
}
```

### 错误

```json
{
  "type": "error",
  "content": "..."
}
```

未认证时，服务端会关闭连接，WebSocket close code 为 `4401`。

---

## 当前实现边界

- `/chat` 保持 `WebSocket`，不切换 SSE
- `/tools` 当前是 toolset 级别开关，不是单 tool 级别
- `/skills` 删除仅适用于 hub-installed skills
- `/sync/models` 当前通过本地缓存桥接“可用模型列表 + 有效模型选择”
- `/sync/apply-skills` 当前是应用骨架：支持 dry-run、安装缺失 skill、切换启用状态，但还没有做更细粒度的版本比对/升级策略
- `/sync/apply-config` 当前是显式应用动作，不会在 `/sync` 完成后自动写回本地 config
