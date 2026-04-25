# Hermes Agent 桌面壳 + 云管理平台设计文档

**日期**：2026-04-25  
**状态**：已批准  
**分支**：feature/desktop-saas-shell

---

## 概述

将现有 Hermes Agent 改造为：

1. **桌面客户端**（Electron GUI Shell）：为现有 CLI 套上现代图形界面，支持 macOS 和 Windows，提供完全离线自包含安装包。
2. **云管理平台**（轻量 SaaS）：仅负责多租户管理、模型授权、公共 Agent/Skills 发布市场，**核心 Agent 功能不搬迁到云端**。

**核心原则**：不改变 Hermes Agent 自托管特性，只增加管理层；对话数据永远留在本地。

---

## 整体架构

```
用户操作（GUI）
  │
  ▼
Electron 渲染进程（Next.js 静态页面）
  │  localhost WebSocket / REST
  ▼
本地 FastAPI 服务（127.0.0.1:37700）
  │  直接调用（薄包装层）
  ▼
Hermes 核心层（run_agent.py / hermes_state.py / tools/ / skills/）
  │  读写
  ▼
本地存储（~/.rsy/）
  │  仅配置/授权同步，无对话数据
  ▼（按需，离线可跳过）
云管理平台（FastAPI + PostgreSQL）
```

### 三种运行模式

| 模式 | 描述 |
|------|------|
| **完全离线** | 使用本地缓存配置，不连接云平台，全功能可用 |
| **在线托管** | 连接云平台，自动同步模型授权、Skills 更新 |
| **自托管云** | 企业自行部署云管理平台，Electron 连接内网地址 |

---

## 子项目一：FastAPI 包装层

### 目标

将现有 Hermes 核心逻辑通过本地 FastAPI 服务暴露，供 Electron 渲染进程调用。核心代码零修改，仅做薄封装。

### 路径变更

- 将 `hermes_constants.py` 中 `HERMES_HOME` 指向路径从 `~/.hermes/` 改为 `~/.rsy/`。
- 所有本地数据（会话、内存、Skills、配置）均存储于 `~/.rsy/`。

### 暴露接口

| 接口 | 类型 | 说明 |
|------|------|------|
| `/chat` | WebSocket | 流式对话，实时推送 token |
| `/session` | REST | 新建、列表、切换会话 |
| `/tools` | REST | 获取/开关工具 |
| `/skills` | REST | 列出/安装/删除 Skills |
| `/config` | REST | 读取/写入配置（模型、Personality 等）|
| `/sync` | REST | 触发与云平台同步（可选）|
| `/status` | REST | 健康检查 |

---

## 子项目二：Electron 桌面 Shell

### 技术栈

| 层次 | 技术 |
|------|------|
| 壳框架 | Electron 35+ |
| 前端 UI | Next.js（静态导出）+ Tailwind + shadcn/ui |
| 本地后端 | FastAPI（包装层，见子项目一）|
| 进程通信 | IPC（Electron ↔ FastAPI via localhost）|
| 打包 | electron-builder + PyInstaller |
| 平台 | macOS arm64 / x64、Windows x64 |

### 进程架构

```
Electron 主进程
  ├── 启动内嵌 Python FastAPI 子进程（localhost:37700）
  ├── 管理生命周期（app 退出时 kill Python 进程）
  └── 渲染进程（Next.js 静态页面）
        ├── 聊天界面（复用 Hermes 会话能力，流式渲染）
        ├── 设置页（模型切换、工具开关、Personality）
        ├── Agent 市场（从云平台同步，支持离线浏览已下载）
        └── 账户/租户（显示授权状态，支持离线降级）
```

### 离线安装包方案

| 平台 | 格式 | 内嵌内容 |
|------|------|---------|
| macOS arm64 | `.dmg` | Python 3.11 运行时 + 全量 pip wheels |
| macOS x64 | `.dmg` | 同上 |
| Windows x64 | `.exe` (NSIS) 或 `.msi` | Python 3.11 嵌入版 + 依赖 wheels |

- 使用 `pip download` 提前下载所有 `.whl`，打包进安装程序，**安装时无需联网**。
- 可选组件（`voice`、`mcp` 等）以安装向导可选组件形式呈现。
- macOS / Windows 分别通过 GitHub Actions 构建，产物上传为 Release Artifacts。

---

## 子项目三：云管理平台后端

### 技术栈

| 层次 | 技术 |
|------|------|
| 后端框架 | FastAPI + SQLAlchemy 2.0 |
| 数据库 | PostgreSQL |
| 认证 | JWT（RS256）+ OAuth2 |
| 部署 | Docker Compose（支持自托管或云厂商）|

### 功能模块

```
云管理平台
  ├── 租户管理
  │     ├── 创建/删除租户（组织）
  │     ├── 成员管理（邀请、角色：owner / member）
  │     └── 使用配额（请求数、模型调用量上限）
  ├── 模型授权管理
  │     ├── 按租户分配可用 provider 和模型列表
  │     ├── 管理 API Key（AES-256 加密存储，桌面端拉取后本地使用）
  │     └── 额度控制与超限告警
  ├── 公共 Agent / Skills 市场
  │     ├── 管理员或指定用户发布公共 Agent/Skill（含版本管理）
  │     ├── 桌面端订阅后自动同步到 ~/.rsy/skills/
  │     └── 发布审核流程（可选）
  └── 审计与统计
        ├── 每个租户的模型调用记录（仅元数据，无对话内容）
        └── 基本用量报表
```

---

## 子项目四：云管理平台前端

### 技术栈

| 层次 | 技术 |
|------|------|
| 前端框架 | Next.js 14（App Router）|
| UI 组件库 | Tailwind + shadcn/ui |
| 状态管理 | Zustand |
| HTTP 客户端 | TanStack Query |

### 页面结构

- 登录/注册
- 租户总览 Dashboard
- 成员管理
- 模型与 API Key 管理
- Skills/Agent 市场管理（发布、审核、版本）
- 审计日志与用量报表
- 系统设置（自托管配置）

---

## 桌面端 ↔ 云平台同步流程

```
桌面启动
  → 携带 JWT 向云平台 /sync 接口请求
  → 云平台返回：
      - 可用模型列表
      - API Keys（AES-256 加密，设备密钥解密）
      - 已订阅 Skills 版本清单
  → 本地 FastAPI 写入 ~/.rsy/config/
  → 检查 Skills 版本差异 → 增量下载更新到 ~/.rsy/skills/
  → 离线 / 请求失败 → 沿用本地缓存，正常运行
```

---

## 安全设计

| 方面 | 措施 |
|------|------|
| **对话数据** | 永远存储在 `~/.rsy/`，绝不上传云端 |
| **API Key** | 云端 AES-256 加密存储，桌面端持设备密钥本地解密使用 |
| **Skills 同步** | 仅传输代码文件，有签名校验（防篡改）|
| **JWT** | RS256，云端签发，桌面端本地验签（离线也能验证授权状态）|
| **租户隔离** | 数据库层 Row-Level Security，跨租户数据不可访问 |

### 设备密钥机制

- **生成**：首次启动时在本地使用 `secrets.token_bytes(32)` 生成设备密钥，存储于系统钥匙串（macOS Keychain / Windows DPAPI），不写入 `~/.rsy/`。
- **用途**：使用设备密钥对云端下发的 API Key（AES-256-GCM 加密）进行解密，解密后的明文仅保存在内存中，不落盘。
- **轮换**：重装应用时重新生成，旧加密数据失效，用户需重新从云端同步授权。

### Skills 签名校验

- 云管理平台使用 RSA-4096 私钥对发布的 Skills 包（zip）进行签名，公钥内置于桌面客户端安装包中。
- 下载后校验签名（`cryptography` 库），不通过则拒绝安装。
- 自托管模式可替换公钥。

### 本地 FastAPI 认证

- Electron 主进程启动时生成随机单次令牌（`localhost_token`），通过 Electron IPC 传递给渲染进程。
- 所有对本地 FastAPI 的请求须携带该令牌（`Authorization: Bearer <localhost_token>`），防止同机其他进程调用。

### JWT 刷新流程

- Access Token 有效期 1 小时，Refresh Token 有效期 30 天。
- 桌面端在 Access Token 过期前 5 分钟自动静默刷新。
- Refresh Token 过期或离线时，本地 JWT 验签仍可授权离线功能，但云端同步暂停直到重新登录。

### Windows 数据目录

- Windows 平台 `~/.rsy/` 映射为 `%USERPROFILE%\.rsy\`（等价于 `C:\Users\<username>\.rsy\`）。
- 代码中统一使用 `pathlib.Path.home() / ".rsy"`，跨平台自动处理。

### 端口冲突处理

- 本地 FastAPI 优先使用 37700 端口；若被占用，自动顺序尝试 37701–37710。
- 最终选定端口通过 Electron IPC 传递给渲染进程，不硬编码。

### 自托管云端点配置

- 设置页提供「云平台地址」输入框，支持填写自托管部署的 URL（如 `https://rsy.company.com`）。
- 配置持久化于 `~/.rsy/config/cloud.json`，优先级高于默认官方地址。
- 自托管模式跳过官方证书固定，使用系统 CA 验证。

### ~/.hermes/ 迁移

- 首次启动时检测 `~/.hermes/` 是否存在；若存在，弹出迁移向导，提示用户选择「自动迁移」或「全新开始」。
- 自动迁移：复制 sessions/、memory/、skills/、config/ 至 `~/.rsy/`，原目录保留备份（重命名为 `~/.hermes.bak/`）。

---

## 建议开发顺序

| 顺序 | 子项目 | 核心交付物 |
|------|--------|-----------|
| 1️⃣ | FastAPI 包装层 | 本地 API 服务 + `~/.rsy` 路径迁移 |
| 2️⃣ | Electron 桌面 Shell | macOS/Windows 安装包 + GUI 界面 |
| 3️⃣ | 云管理平台后端 | 租户/模型/市场 API + Docker 部署 |
| 4️⃣ | 云管理平台前端 | Next.js 管理界面 + 同步逻辑 |

每个子项目独立可测试、独立可交付，子项目一和三可并行启动。

---

*文档由 Claude Code 生成，基于与 chentao 的设计对话。*
