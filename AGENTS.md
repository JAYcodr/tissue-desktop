# Agent Guide (Tissue Desktop)

> 本仓库是 [tissue](https://github.com/chris-2s/tissue) 的 Electron 桌面版。核心目标：**复用上游前后端代码，只做最小桌面化改造**，避免上游更新后难以合并。

This repo is a FastAPI + SQLite backend with a Vite/React frontend, wrapped in Electron for desktop use.

---

## Repo Map

| 目录 / 文件 | 说明 |
|-------------|------|
| `app/` | FastAPI 后端（mostly unchanged from upstream） |
| `alembic/`, `alembic.ini` | DB migrations（SQLite by default） |
| `frontend/` | Vite + React + TS + Ant Design UI（mostly unchanged from upstream） |
| `electron/` | Electron main process, preload script, builder config |
| `scripts/` | 构建脚本（build-backend.py, sync-version.js） |
| `docs/` | 设计文档、审计报告、规范标准 |
| `docs/standards/` | **代码风格规范** + **发版工作流规范** |
| `release/`, `dist-electron/`, `backend_dist/` | 构建产物（不手工编辑） |
| `nginx/`, `Dockerfile`, `entrypoint` | 上游继承，桌面版不使用 |

---

## Build / Lint / Test Commands

### Desktop 全栈

| 命令 | 说明 |
|------|------|
| `npm install` | 安装所有依赖（workspaces 会自动安装 frontend 依赖） |
| `npm run dev` | 开发模式：编译 Electron → 启动 Vite + Electron → 自动启动 Python sidecar |
| `npm run build:frontend` | 构建前端（desktop 模式） |
| `npm run build:electron` | 编译 Electron 主进程 + preload |
| `npm run build:backend` | PyInstaller 打包后端为独立可执行文件 |
| `npm run build` | 完整构建：sync:version → frontend → electron → backend → electron-builder |
| `npm run lint` | 前端 ESLint 检查 |

### 后端（Python）

```bash
# 安装依赖
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 开发运行（桌面模式）
uvicorn app.desktop_main:app --reload --host 127.0.0.1 --port 8000

# DB 迁移
alembic upgrade head
alembic revision -m "message"   # 创建迁移（需要手动编辑）

# 语法/导入检查（无测试套件时的降级验证）
python -m compileall app
```

### 前端（Vite + React）

```bash
cd frontend
npm install
npm run dev              # 开发服务器（Docker 模式）
npm run build:desktop    # 构建（桌面模式）
npm run lint             # ESLint
```

### 当前测试状态

该仓库目前**没有测试文件**（无 `tests/`、`pytest.ini`、`*.test.*`）。如有测试需求，建议后续添加后在本节补充运行命令。

---

## Git 工作流

不直接推 `main`。所有变更通过 PR 合入。

```
feature 分支 → 创建 PR → CI 通过 → squash merge 到 main
```

### 操作步骤

| 步骤 | 操作 |
|------|------|
| **1** | 从 `main` 切出 `feature/<功能名>` 分支 |
| **2** | 在 feature 分支上开发和提交 |
| **3** | 推送到远程：`git push -u origin feature/<功能名>` |
| **4** | 在 GitHub 创建 Pull Request → 等待 CI 通过 |
| **5** | squash merge 到 `main`，删除远程 feature 分支 |
| **6** | 本地切回 `main`，`git pull` 同步 |

### 分支命名

- `feature/<功能名>` — 新功能 / 改进
- `fix/<问题描述>` — bug 修复
- `docs/<内容>` — 文档变更

### 注意

- 不要直接推 `main`
- PR 标题清晰描述变更内容
- 发版相关 PR 需提前 bump `package.json` 版本号（见下方发版工作流）

---

## Electron 主进程职责

`electron/main/index.ts` 负责：

- 在空闲端口启动 Python sidecar（开发环境用 `uvicorn app.desktop_main:app`，生产用 PyInstaller 产物）
- 设置环境变量：`TISSUE_DESKTOP=1`、`TISSUE_DESKTOP_DATA_DIR`、`TISSUE_DESKTOP_PORT`
- 等待 `/api/common/health` 就绪后显示窗口
- 提供 IPC 通道：`get-backend-url`、`get-user-data-path`、`open-directory`

`electron/preload/index.ts` 通过 `contextBridge.exposeInMainWorld` 暴露 `window.electronAPI`。

`frontend/src/configs/desktop.ts` 从 `window.electronAPI.backendUrl` 读取后端地址（已含 `/api` 前缀）。

---

## 桌面运行时路径约定

- macOS: `~/Library/Application Support/tissue-desktop/`
- Windows: `%APPDATA%/tissue-desktop/`
- 后端绑定到 `127.0.0.1` 动态端口
- 前端通过 `window.electronAPI.getBackendUrl()` 获取后端地址

---

## 代码规范速查

> **详细规范请直接参考 `docs/standards/code-style.md`**，包含完整反例与修复示例。
> 发版流程请参考 `docs/standards/release-workflow.md`。

### 核心原则

| 原则 | 说明 |
|------|------|
| **不破坏上游** | 优先新增文件，少改上游文件。必须改时加 `DESKTOP-MODIFIED` 注释标记原因 |
| **模块级禁止初始化** | `import` 时不能执行文件系统操作、读环境变量、网络请求、数据库连接 |
| **禁止静默回退** | 配置项不可用 `||` 回退到硬编码值，应 throw 明确的错误 |
| **禁止宽泛 catch** | 捕获具体异常类型；空 catch 块不允许 |
| **日志前缀统一** | `[backend]` `[shell]` `[renderer]` `[electron]` |
| **`__file__` 定锚** | 路径计算依赖 `__file__` / `__dirname`，不依赖 `cwd` |

### Python 特有

- 绝对导入：`from app.xxx import yyy`（与现有代码一致）
- 类型提示：Python 3.11 风格（`X | None`、`list[str]`），Pydantic v2（`model_dump()`）
- 分层：`app/api/` 路由（thin handler）→ `app/service/` 业务逻辑 → `app/db/` 数据访问
- 响应：统一 `app.schema.r.R` 包装（`R.ok(data)`、`R.list(data, total=...)`）
- 异常：抛出 `BizException` / `AuthenticationException` / `AuthorizationException`
- 日志：`from app.utils.logger import logger`，不用 `print()`
- JWT secret 在 `app/utils/security.py` 硬编码（上游遗留），**不要扩大此模式**

### TypeScript / 前端特有

- TypeScript `strict` 模式，ESLint 检查
- API 调用通过 `frontend/src/utils/requests.ts`（Axios 实例），401 自动触发登出
- 三个构建模式配置：

| 模式 | 配置 | backend URL |
|------|------|-------------|
| `docker` | `frontend/src/configs/docker.ts` | `document.location.origin + '/api'` |
| `desktop` | `frontend/src/configs/desktop.ts` | `window.electronAPI.backendUrl` |
| `development` | `frontend/src/configs/development.ts` | `http://127.0.0.1:8000/api` |

### Electron 安全

- `contextIsolation: true`、`nodeIntegration: false`（必须保持）
- 所有主进程 ↔ 渲染进程通信通过 `contextBridge.exposeInMainWorld`
- 外部导航通过 `will-navigate` + `setWindowOpenHandler` 拦截后用 `shell.openExternal`
- URL 白名单用 `new URL(url).origin` 精确比较，不用 `startsWith`

---

## 发版工作流速查

详见 `docs/standards/release-workflow.md`。

| 步骤 | 操作 |
|------|------|
| 1 | 手动 bump `package.json` 的 `version` |
| 2 | 运行 `npm run sync:version`（自动生成 `version.py`，不提交） |
| 3 | 提交 PR，`check-version.yml` 会验证版本号是否已 bump |
| 4 | 合并到 `main` 后 CI 自动构建并发布到 GitHub Releases |

注意：`electron/builder.config.cjs` 的 `publish.releaseType` 必须是 `release`（不是 `draft`）。

---

## 禁止修改

- 构建产物：`dist/`、`frontend/dist/`、`dist-electron/`、`backend_dist/`、`release/`
- 环境变量文件：`.env`（含 `.env.*`）
- `version.py`（自动生成，已 `.gitignore`，不应提交）

---

## 提交前自检清单

逐项确认后再提交。详细检查项（含反例）见 `docs/standards/code-style.md` §10。

- [ ] 对上游文件的修改都加了 `DESKTOP-MODIFIED: <原因>` 注释
- [ ] 没有模块级文件系统操作（延迟到函数调用）
- [ ] 没有 `any` 类型或隐式 `any`
- [ ] 没有 `||` 静默回退到硬编码值
- [ ] `catch` 块不是空的，异常要么记录要么抛出
- [ ] `Promise` 拒绝都有 `.catch` 或 `try/await`
- [ ] 环境变量在依赖它的模块 import 前已设置
- [ ] 日志有统一前缀（`[backend]`、`[shell]`、`[renderer]`）
- [ ] 发版相关修改已 bump `package.json` 并运行 `sync:version`
- [ ] 无硬编码敏感信息（密码、API Key、SSH 私钥）
- [ ] 新增导入未形成循环依赖（`A → B → A`）

---

## 相关文档索引

| 文件 | 内容 |
|------|------|
| `docs/standards/code-style.md` | 代码风格规范（修改标记/模块初始化/类型安全/错误处理/Electron安全/命名/导入排序） |
| `docs/standards/release-workflow.md` | 发版工作流规范（版本管理/PR检查/自动发布/SemVer） |
| `docs/specs/2026-06-17-tissue-desktop-electron.md` | 桌面版实现 Spec |
| `docs/specs/2026-06-18-project-standards.md` | 项目标准 Spec |
