# 多账号行业智能体平台 PRD

## 1. 文档信息

- 产品名称：多账号行业智能体平台
- 文档版本：v0.1
- 创建日期：2026-05-14
- 基座项目：Hermes Agent
- 目标形态：前后端分离的多租户智能体管理与使用平台

## 2. 背景

当前 Hermes Agent 已具备智能体会话、工具调用、技能、插件、记忆、API Server、Gateway、Profile 隔离等能力，适合作为底层智能体运行时。但它更偏向单用户/开发者工具形态，缺少面向企业或团队的账号体系、行业选择、角色权限、智能体分配、运营管理和审计能力。

本项目计划在 Hermes Agent 外部构建一层业务平台，将 Hermes 作为 Agent Runtime 使用，通过独立后端承接多账号、多行业、多角色、多智能体配置与权限管理，通过前端提供普通用户工作台和管理员控制台。

## 3. 产品目标

### 3.1 核心目标

1. 支持多账号使用，每个账号可绑定行业、角色和可用智能体。
2. 支持管理员配置行业模板、角色权限、智能体能力和用户授权。
3. 支持前后端分离，前端负责交互体验，后端负责认证、鉴权、租户隔离、智能体调度。
4. 复用 Hermes Agent 的 API Server、工具集、技能、记忆和 Profile 隔离能力。
5. 在不大改 Hermes 核心的前提下，先完成可上线的 SaaS 化外壳。

### 3.2 非目标

1. 第一阶段不重写 Hermes Agent 的核心对话循环。
2. 第一阶段不把完整多租户权限逻辑塞入 Hermes 核心。
3. 第一阶段不开放所有高危工具给普通用户。
4. 第一阶段不做复杂计费系统，只预留用量统计字段。

## 4. 用户角色

### 4.1 平台超级管理员

负责系统级配置，包括租户管理、行业模板管理、模型配置、全局工具权限、安全策略和系统监控。

### 4.2 租户管理员

负责本企业/团队下的用户、角色、智能体、知识库和行业配置。

### 4.3 业务用户

使用被授权的智能体完成行业任务，例如咨询、客服、销售、法务、教育、医疗辅助、运营、代码开发等。

### 4.4 运维/审计人员

查看运行状态、调用日志、异常记录、用户行为和工具调用审计。

## 5. 核心场景

### 5.1 用户登录后选择行业

用户首次进入系统时选择或确认所属行业。行业决定默认提示词、可用智能体、知识库范围、工具权限和推荐模型。

示例行业：

- 法律
- 医疗健康
- 教育培训
- 电商运营
- 企业客服
- 软件开发
- 金融投研
- 房地产
- 政务办公

### 5.2 管理员配置角色可用智能体

管理员创建角色，例如“客服主管”“销售人员”“法务审核员”“开发工程师”，并为每个角色配置可使用的智能体。

示例：

| 角色 | 可用智能体 |
| --- | --- |
| 客服专员 | 售前问答助手、售后工单助手 |
| 客服主管 | 售前问答助手、售后工单助手、质检分析助手 |
| 法务人员 | 合同审查助手、法规检索助手 |
| 开发工程师 | 代码助手、代码审查助手、测试生成助手 |

### 5.3 用户使用智能体对话

用户在工作台选择已授权智能体，发起对话。后端根据用户、租户、角色、智能体配置生成 Hermes 请求，并维护会话。

### 5.4 管理员配置智能体

管理员可配置智能体名称、说明、行业、系统提示词、模型、工具集、技能、知识库、记忆策略、运行隔离方式和安全策略。

### 5.5 审计工具调用

管理员可查看某次对话中智能体调用了哪些工具、读写了哪些文件、访问了哪些外部服务、消耗了多少 token、是否触发审批。

## 6. 功能范围

### 6.1 用户端

#### 登录与账号

- 用户登录
- 用户退出
- 查看个人信息
- 查看所属租户、行业、角色
- 首次行业确认

#### 智能体工作台

- 查看可用智能体列表
- 根据行业/角色筛选智能体
- 创建新会话
- 继续历史会话
- 发送文本消息
- 接收流式回复
- 查看工具调用进度
- 停止当前运行
- 对回复进行点赞/点踩

#### 会话管理

- 会话列表
- 会话搜索
- 会话重命名
- 会话归档
- 会话删除
- 按智能体筛选会话

### 6.2 管理端

#### 租户管理

- 创建租户
- 编辑租户信息
- 启用/停用租户
- 配置租户默认行业
- 配置租户用量限制

#### 用户管理

- 创建用户
- 编辑用户
- 重置密码
- 启用/停用用户
- 分配角色
- 分配行业
- 查看用户会话与用量

#### 行业模板管理

- 创建行业模板
- 编辑行业提示词
- 配置行业默认工具集
- 配置行业默认技能
- 配置行业默认知识库
- 配置行业推荐智能体

#### 角色权限管理

- 创建角色
- 编辑角色
- 配置可用智能体
- 配置可用工具类别
- 配置是否允许文件上传
- 配置是否允许代码/终端类工具
- 配置是否需要人工审批

#### 智能体管理

- 创建智能体
- 编辑智能体基础信息
- 配置系统提示词
- 配置模型和 provider
- 配置工具集白名单/黑名单
- 配置技能
- 配置记忆策略
- 配置知识库
- 配置运行隔离策略
- 发布/下线智能体

#### 审计与监控

- 查看会话日志
- 查看工具调用日志
- 查看错误日志
- 查看 token 用量
- 查看用户活跃度
- 查看运行中的任务
- 停止异常任务

## 7. 权限模型

权限采用 RBAC + 资源授权模型。

```text
- User 属于 Tenant
- User 拥有一个或多个 Role
- Role 绑定多个 Agent
- Agent 绑定 Industry、ToolPolicy、SkillPolicy、ModelPolicy
- Tenant 可限制行业、模型、工具和总用量
```

权限校验顺序：

1. 校验用户是否登录。
2. 校验租户是否启用。
3. 校验用户是否启用。
4. 校验用户角色是否允许访问目标智能体。
5. 校验目标智能体是否发布。
6. 校验工具、模型、知识库、会话是否在权限范围内。
7. 生成 Hermes 请求。

## 8. 推荐技术架构

```text
Web Frontend
  - 用户工作台
  - 管理控制台

Business Backend
  - Auth
  - Tenant/User/Role
  - Agent Config
  - Industry Template
  - Permission Check
  - Session Routing
  - Audit Log

Hermes Runtime Layer
  - Hermes API Server
  - Hermes Profiles / HERMES_HOME
  - Skills
  - Toolsets
  - Memory
  - Logs

Storage
  - PostgreSQL: 业务数据
  - Redis: 会话锁、任务状态、限流
  - Object Storage: 上传文件、知识库源文件
  - Vector DB: 知识库向量检索
```

## 9. Hermes 集成方案

### 9.1 第一阶段推荐方案

外部后端调用 Hermes API Server。

对话请求使用：

- `POST /v1/chat/completions`：兼容普通聊天 UI。
- `POST /v1/runs`：适合自研前端显示结构化运行状态、工具事件和审批。

会话隔离使用：

- `X-Hermes-Session-Id`：单条对话线程。
- `X-Hermes-Session-Key`：稳定的用户/智能体/会话维度记忆作用域。

推荐格式：

```text
tenant:{tenant_id}:user:{user_id}:agent:{agent_id}:conversation:{conversation_id}
```

### 9.2 Runtime 隔离策略

#### 轻量模式

多个账号共享一个 Hermes API Server，通过 `X-Hermes-Session-Key` 区分。

适合：

- 内测
- 低风险工具
- 小规模团队

#### 标准模式

每个租户或行业模板对应独立 `HERMES_HOME` 和 Hermes API Server 进程。

适合：

- 企业客户
- 需要隔离记忆、配置、日志、插件的场景

#### 强隔离模式

每个租户或高危智能体运行在独立容器中。

适合：

- 开放终端/文件/浏览器/代码执行能力
- 有合规审计要求
- 多客户 SaaS

## 10. 数据模型草案

### 10.1 tenants

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid | 租户 ID |
| name | string | 租户名称 |
| default_industry_id | uuid | 默认行业 |
| status | string | active/inactive |
| quota_config | json | 配额配置 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

### 10.2 users

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid | 用户 ID |
| tenant_id | uuid | 租户 ID |
| username | string | 登录名 |
| display_name | string | 显示名 |
| email | string | 邮箱 |
| industry_id | uuid | 所属行业 |
| status | string | active/inactive |
| created_at | datetime | 创建时间 |

### 10.3 roles

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid | 角色 ID |
| tenant_id | uuid | 租户 ID |
| name | string | 角色名称 |
| description | string | 描述 |
| permissions | json | 权限配置 |

### 10.4 agents

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid | 智能体 ID |
| tenant_id | uuid | 租户 ID，可为空表示平台模板 |
| industry_id | uuid | 行业 ID |
| name | string | 智能体名称 |
| description | string | 智能体说明 |
| system_prompt | text | 系统提示词 |
| model_config | json | 模型配置 |
| enabled_toolsets | json | 启用工具集 |
| disabled_toolsets | json | 禁用工具集 |
| skills | json | 技能配置 |
| memory_config | json | 记忆配置 |
| runtime_policy | json | 运行隔离策略 |
| status | string | draft/published/offline |

### 10.5 conversations

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid | 会话 ID |
| tenant_id | uuid | 租户 ID |
| user_id | uuid | 用户 ID |
| agent_id | uuid | 智能体 ID |
| hermes_session_id | string | Hermes 会话 ID |
| hermes_session_key | string | Hermes 会话 Key |
| title | string | 会话标题 |
| status | string | active/archived/deleted |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

### 10.6 audit_logs

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid | 日志 ID |
| tenant_id | uuid | 租户 ID |
| user_id | uuid | 用户 ID |
| agent_id | uuid | 智能体 ID |
| conversation_id | uuid | 会话 ID |
| event_type | string | 事件类型 |
| payload | json | 事件内容 |
| created_at | datetime | 创建时间 |

## 11. 后端 API 草案

### 11.1 用户端

```text
POST /api/auth/login
POST /api/auth/logout
GET  /api/me

GET  /api/agents
GET  /api/agents/{agent_id}

GET  /api/conversations
POST /api/conversations
GET  /api/conversations/{conversation_id}
PATCH /api/conversations/{conversation_id}
DELETE /api/conversations/{conversation_id}

POST /api/conversations/{conversation_id}/messages
POST /api/conversations/{conversation_id}/stop
GET  /api/conversations/{conversation_id}/events
```

### 11.2 管理端

```text
GET    /api/admin/tenants
POST   /api/admin/tenants
PATCH  /api/admin/tenants/{tenant_id}

GET    /api/admin/users
POST   /api/admin/users
PATCH  /api/admin/users/{user_id}

GET    /api/admin/roles
POST   /api/admin/roles
PATCH  /api/admin/roles/{role_id}

GET    /api/admin/industries
POST   /api/admin/industries
PATCH  /api/admin/industries/{industry_id}

GET    /api/admin/agents
POST   /api/admin/agents
PATCH  /api/admin/agents/{agent_id}
POST   /api/admin/agents/{agent_id}/publish
POST   /api/admin/agents/{agent_id}/offline

GET    /api/admin/audit-logs
GET    /api/admin/runtime/status
POST   /api/admin/runtime/tasks/{task_id}/stop
```

## 12. 前端页面

### 12.1 用户端页面

- 登录页
- 行业选择/确认页
- 智能体工作台
- 智能体列表
- 对话页面
- 历史会话页
- 个人设置页

### 12.2 管理端页面

- 管理端首页
- 租户管理
- 用户管理
- 角色管理
- 行业模板管理
- 智能体管理
- 智能体编辑器
- 工具权限配置
- 技能配置
- 知识库配置
- 运行监控
- 审计日志

## 13. 安全要求

1. 所有用户请求必须经过业务后端鉴权，前端不能直接访问 Hermes API Server。
2. Hermes API Server 只允许内网访问，必须配置 API Key。
3. 普通用户默认禁用高危工具，包括终端、文件删除、系统命令、无限制网络访问。
4. 工具调用需要记录审计日志。
5. 高危工具可配置人工审批。
6. 租户之间的配置、记忆、日志、文件和知识库必须隔离。
7. 上传文件需要做类型、大小和病毒/恶意内容检查。
8. 所有密钥只存后端或 Hermes runtime 配置，不返回前端。

## 14. MVP 范围

### 14.1 必须完成

- 用户登录
- 租户、用户、角色基础管理
- 行业模板管理
- 智能体管理
- 角色绑定智能体
- 用户端智能体列表
- 用户端聊天
- Hermes API Server 调用
- 会话列表和历史
- 基础审计日志
- 工具集白名单

### 14.2 暂缓

- 复杂计费
- Marketplace
- 多语言
- 高级工作流编排
- 完整知识库后台
- 多模型自动路由可视化
- 私有化部署控制台

## 15. 里程碑

### 阶段 0：技术验证

周期：1 周

- 启动 Hermes API Server
- 外部后端调用 `/v1/chat/completions`
- 验证 `X-Hermes-Session-Id`
- 验证 `X-Hermes-Session-Key`
- 验证基础流式输出
- 验证工具集限制

### 阶段 1：MVP

周期：3-5 周

- 完成账号体系
- 完成管理端基础配置
- 完成用户端聊天
- 完成角色绑定智能体
- 完成基础审计
- 完成标准模式部署

### 阶段 2：企业化增强

周期：4-8 周

- 增加租户级隔离实例池
- 增加运行监控
- 增加人工审批
- 增加知识库
- 增加用量统计
- 增加强隔离容器模式

### 阶段 3：商业化

周期：持续迭代

- 计费
- 套餐
- 模板市场
- 行业智能体市场
- 客户私有化部署
- SLA 与告警

## 16. 验收标准

1. 管理员可以创建行业、角色和智能体。
2. 管理员可以配置某个角色可使用哪些智能体。
3. 用户登录后只能看到自己角色授权的智能体。
4. 用户可以与智能体对话，并持续保留会话上下文。
5. 后端可以根据不同智能体配置调用不同 Hermes runtime。
6. 高危工具默认不可用。
7. 管理端可以查看用户会话和基础工具调用日志。
8. 租户之间不能互相访问会话、配置和日志。

## 17. 主要风险

| 风险 | 说明 | 应对 |
| --- | --- | --- |
| 工具权限过大 | Hermes 工具能力强，可能访问系统资源 | 默认工具白名单，强制审批，高危工具隔离 |
| 单进程多租户污染 | 动态切换 `HERMES_HOME` 容易出现配置污染 | 使用多进程或多容器隔离 |
| 成本不可控 | 多用户长会话消耗 token 高 | 限流、配额、模型策略、会话压缩 |
| 日志合规 | 对话和工具日志可能包含敏感信息 | 脱敏、权限控制、保留周期 |
| 行业提示词质量 | 行业模板质量影响效果 | 模板评审、灰度发布、用户反馈闭环 |

## 18. 待确认问题

1. 首期目标行业是哪几个？
2. 是否面向外部客户 SaaS，还是企业内部多账号？
3. 是否需要租户级独立模型 API Key？
4. 是否允许普通用户使用终端、文件、浏览器类工具？
5. 是否需要知识库作为 MVP 必选项？
6. 是否需要移动端适配？
7. 首期部署是单机、多进程，还是容器集群？

