# Hermes Desktop Shell

Electron 桌面壳的第一阶段实现。

当前职责：

- 启动时自动拉起本地 `local_api`
- 自动选择 `127.0.0.1:37700-37710` 可用端口
- 为本次桌面会话生成一次性 `localhost_token`
- 通过 preload 向 renderer 暴露 `window.__HERMES_DESKTOP__.getBackendInfo()`
- 关闭桌面应用时回收本地 Python 后端进程

当前桌面模式下默认展示的是已经兼容 local API 的页面：

- `Config`
- `Skills`
- `Docs`

还没有在桌面模式开放的 dashboard-only 页面会被隐藏，避免 Electron 启动后落到只适用于 `hermes dashboard` 的路径。

## 开发前提

- Python 虚拟环境：优先 `.venv`（`uv` 默认管理方式）
- Web renderer 依赖：`web/node_modules`
- Electron 依赖：`desktop/node_modules`

## 本地开发

1. 安装 Python 依赖并准备虚拟环境

```bash
uv sync
```

2. 安装 renderer 与 Electron 依赖

```bash
npm --prefix web install
npm --prefix desktop install
```

3. 构建 renderer 到 `hermes_cli/web_dist`

```bash
npm --prefix web run build
```

4. 启动桌面壳

```bash
npm --prefix desktop run dev
```

## 可选环境变量

- `PYTHON`：显式指定 Electron 拉起后端时使用的 Python 可执行文件
- `HERMES_DESKTOP_RENDERER_URL`：开发时改为加载一个外部 renderer URL，而不是本地 `hermes_cli/web_dist/index.html`

示例：

```bash
HERMES_DESKTOP_RENDERER_URL=http://127.0.0.1:5173 npm --prefix desktop run dev
```

如果不设置 `PYTHON`，桌面壳会按以下顺序查找：

1. 仓库根目录 `.venv`
2. 仓库根目录 `venv`
3. macOS/Linux 回退到 `python3`
4. Windows 回退到 `python`
