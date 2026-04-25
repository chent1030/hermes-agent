# Hermes Agent 项目模块结构文档

**生成日期**：2026-04-25  
**项目**：https://github.com/NousResearch/hermes-agent  
**描述**：Hermes Agent 是 Nous Research 开发的自改进 AI Agent，具有内置学习循环、技能自创建、持久内存、多平台支持（CLI、Telegram、Discord 等）和多种后端（本地、Docker、Modal、Daytona 等）。

本文档按主要**模块（目录/包）**组织，列出每个模块的主要职责及关键文件的作用。项目采用 Python 开发，使用 `pyproject.toml` 管理依赖，支持大量可选特性（messaging、voice、mcp、rl、web 等）。

## 1. 根目录核心文件

- **cli.py**：主 CLI 入口，提供交互式终端界面、slash 命令解析、TUI（Text User Interface）。
- **run_agent.py**：Agent 主运行脚本，负责启动会话、模型加载、工具初始化和主循环。
- **toolsets.py**：工具集管理系统，定义工具分组、注册和分发逻辑。
- **toolset_distributions.py**：工具集分布配置，管理不同场景下的工具启用策略。
- **hermes_state.py**：全局状态管理，处理会话状态、内存持久化、上下文压缩。
- **hermes_logging.py**：日志系统配置，提供结构化日志和调试支持。
- **hermes_constants.py**：项目常量定义（如路径、版本、默认配置）。
- **hermes_time.py**：时间相关工具（时区、调度辅助）。
- **utils.py**：通用工具函数库。
- **mcp_serve.py**：MCP (Model Context Protocol) 服务入口，支持外部工具扩展。
- **model_tools.py**：模型相关工具（如切换 provider、上下文管理）。
- **trajectory_compressor.py**：轨迹压缩，用于 RL 训练和上下文优化。
- **batch_runner.py**：批量运行脚本，用于生成训练数据或并行实验。
- **rl_cli.py**：强化学习 CLI 工具。
- **mini_swe_runner.py**：小型 SWE-bench 运行器（软件工程基准测试）。
- **pyproject.toml**：项目配置、依赖和可选 extras 定义（all、dev、messaging、voice、mcp、rl 等）。
- **README.md**：项目介绍、安装、使用和文档链接。
- **CONTRIBUTING.md**：贡献指南。
- **AGENTS.md**：Agent 专用上下文指令文件。
- **hermes**：可执行入口脚本。

## 2. agent/ - 核心 Agent 逻辑（最重要模块）

包含 Agent 的推理循环、规划、工具调用、记忆管理和自改进逻辑。

- 主要负责 Agent 的 "大脑" 部分，实现闭环学习（从经验创建技能、自我反思、知识持久化）。
- 关键文件包括 agent loop、memory management、planning、skill creation 等。

## 3. hermes_cli/ - CLI/TUI 实现（55+ 文件）

- 实现丰富的终端用户界面、命令补全、多行编辑、历史记录、流式输出。
- 包含 prompt_toolkit 集成、键盘绑定、界面组件。

## 4. tools/ - 工具系统（70+ 文件，主工具集）

- 提供 40+ 个工具，覆盖文件操作、Web 浏览、代码执行、终端后端（Docker、SSH、Modal、Daytona）、图像分析等。
- **toolsets.py** 协调工具注册和权限控制。
- 支持 MCP 集成，可动态扩展工具。

## 5. skills/ - 技能系统

- 核心特性：Agent 可自主创建、改进和复用技能（procedural memory）。
- 包含 Skills Hub、技能持久化、自我改进循环、从对话中提取技能的逻辑。
- `optional-skills/` 存放可选/社区技能。

## 6. gateway/ - 消息网关

- 支持 Telegram、Discord、Slack、WhatsApp、Signal、Email、Home Assistant 等平台。
- 实现跨平台会话连续性、语音备忘录转录、gateway 进程管理。
- 与 `tui_gateway/` 配合提供统一接口。

## 7. cron/ - 定时任务系统

- 内置 cron 调度器，支持自然语言定时任务（"每天早上9点发报告"）。
- 任务可投递到任意平台，支持持久化。

## 8. ui-tui/ & tui_gateway/ - 终端 UI 组件

- 实现高级 TUI（富文本、交互组件、状态栏等）。
- 处理终端输入输出、流式渲染、中断处理。

## 9. web/ - Web 仪表盘

- 提供 localhost Web UI 和 FastAPI 后端（`hermes dashboard`）。
- 包含前端 SPA（website/ 目录用于构建文档/前端）。

## 10. environments/ - 研究与 RL 环境

- Atropos RL 环境、轨迹生成、训练数据管道。
- 支持批量轨迹生成和下一代工具调用模型训练。

## 11. acp_adapter/ & acp_registry/ - ACP (Agent Client Protocol) 支持

- 实现 Agent 客户端协议适配器和注册表，支持标准化 Agent 交互。

## 12. plugins/ - 插件系统

- 动态插件加载机制，支持扩展功能。

## 13. nix/ & docker/ & scripts/ - 部署与打包

- **nix/**：Nix 打包配置（flake.nix）。
- **docker/**：Dockerfile 和 docker-compose 配置，支持容器化部署。
- **scripts/**：安装脚本（setup-hermes.sh、install.sh）、测试、发布脚本。
- **packaging/**：打包相关配置。

## 14. tests/ - 测试套件

- 单元测试、集成测试、RL 测试、端到端测试。

## 15. website/ - 文档网站

- 生成 https://hermes-agent.nousresearch.com/docs/ 的源代码（包含 developer-guide/architecture 等文档）。

## 16. 其他重要目录/文件

- **.plans/** & **plans/**：规划文件和开发计划。
- **optional-skills/**：可选技能集合。
- **tinker-atropos/**：RL 相关集成。
- **.github/**：GitHub workflows 和 issue 模板。
- **MEMORY.md** & 内存系统相关（位于 `~/.hermes/` 但项目中定义了持久化逻辑）。

## 架构概述

- **核心循环**：CLI/TUI → Agent Core (reasoning + tool calling) → Tools/Skills → Memory/Cron → Output (多平台)。
- **自改进特性**：技能自动创建、记忆 nudging、Honcho 用户建模、FTS5 搜索、跨会话回忆。
- **灵活性**：支持任意 LLM provider（OpenRouter、Anthropic、OpenAI、本地模型等），多种运行后端（本地、VPS、serverless）。
- **安全**：命令审批、容器隔离、权限控制。

## 如何使用本文档

1. 查看具体模块目录下的 `__init__.py` 或主要 `.py` 文件获取更多细节。
2. 参考在线文档：https://hermes-agent.nousresearch.com/docs/developer-guide/architecture
3. 运行 `hermes doctor` 或查看 `CONTRIBUTING.md` 了解开发设置。

---

**备注**：本项目规模较大（数百个文件），本文档提供**高层次模块视图**。如需特定模块的更深入文件级分析，请指定模块名称，我可以进一步展开。

文档由 Claude Code 根据项目结构、README、pyproject.toml 和文件命名自动生成。
