# Learning System

这是一个本地优先的自适应学习系统原型，包含 FastAPI 后端、Next.js 前端、SQLAlchemy/Alembic 数据层、LangGraph 学习编排、文档入库、MCP 只读官方来源工具和 Docker Compose 配置。

## 本地环境

推荐在 Windows PowerShell 中使用仓库内虚拟环境：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
cd frontend
npm ci
cd ..
```

## 数据库迁移

Windows 本地推荐用 `python -m alembic`，避免裸 `alembic.exe` 在没有 `PYTHONPATH` 时找不到 `backend`：

```powershell
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
```

当前只有一个 Alembic head：`20261007_0029`。`0013` 为 `baseline_diagnostics` 增加模板版本、模板哈希、评分明细和按用户隔离的幂等 `request_id`；旧记录回填为 `legacy_unversioned`。`0014` 为文档增加可空的大小、稳定错误码、页数、块数、解析器版本与处理时间字段，不伪造历史处理元数据。`0015` 增加结构化长期记忆持久化、用户/目标复合归属外键、用户作用域幂等约束及启用/过期索引；不包含 API、LLM 或自动捕获。

`0016` 之后依次为：Assessment V2 元数据与幂等持久化、会话线程与 agent run 追踪字段、版本化文档索引与按 provider 身份隔离的 embedding 缓存、T3 契约与反馈存储、用户 AI 配置控制面、MCP 审批运行锁修正、私有动态诊断路线图、Embedding-3 的 pgvector 存储扩展、用户文档按学习目标归属、已保存学习节点。其中 `20260818_0022` 与 `20260821_0024` 是合并多个 head 的 merge revision。

## 启动开发服务

后端：

```powershell
.\scripts\dev-backend.ps1
```

前端：

```powershell
cd frontend
npm run dev
```

默认前端地址是 `http://127.0.0.1:3000`，后端地址是 `http://127.0.0.1:8000`。

预览环境或自定义域名需要把前端 origin 加入 `CORS_ALLOWED_ORIGINS`，多个值用英文逗号分隔。

## 身份与工作区恢复

私有 API 仅接受 Bearer JWT；Access Token 只驻留在页面内存，Refresh Token 只保存在 HttpOnly Cookie。注册错误统一返回 `detail.code`，包括 `auth.email_already_registered`、`auth.weak_password`、`auth.invalid_display_name` 与 `auth.registration_conflict`。

登录后前端调用 `GET /api/goals` 恢复最近的 active 学习目标及状态；真实文件使用 `POST /api/documents` multipart 上传，可通过 `GET /api/documents/{document_id}` 查询 `pending`、`processing`、`success` 或 `failed` 状态。上述私有接口都按当前 JWT Principal 进行资源隔离。

认证数据由 `users`、`auth_sessions` 和 `refresh_tokens` 承载。Refresh Token 只以哈希形式保存并在刷新时轮换；前端不会把 Access Token 或 Refresh Token 写入 localStorage/sessionStorage。

### Admin、JWT 密钥与邀请注册

首次部署可用 `.env.example` 创建根 `.env`。已有 `.env` 时，在原文件中补齐配置。用下面的命令生成一次 `JWT_SECRET_KEY`，把结果保存到 Git 忽略的根 `.env`，重启或重建容器时继续使用同一值。密钥至少需要 32 字节，缺失或过短会阻止 API 启动。更换密钥会使已签发的 Access Token 失效。

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

`scripts/dev-backend.ps1` 和 Docker Compose 都读取根 `.env`，进程环境中同名变量优先。使用示例配置启动本地 HTTP 时，`APP_ENV=development`。生产部署设置 `APP_ENV=production`，使用 HTTPS 并配置实际前端的 `AUTH_ALLOWED_ORIGINS` 和 `CORS_ALLOWED_ORIGINS`。留空 `AUTH_COOKIE_SECURE` 和 `AUTH_REFRESH_COOKIE_NAME` 时由环境决定默认值，生产模式使用 Secure Cookie `__Host-learning_refresh`。Docker/Linux 还需要下文的 `SECRET_STORE_MASTER_KEY`，它独立于 JWT 签名密钥。

公开注册默认关闭。首次迁移后，通过 PostgreSQL 中的 `users` 表创建应用 Admin；脚本交互读取密码，不接受命令行明文密码，也不会把已有 learner 提升为 Admin：

```powershell
docker compose exec backend python scripts/bootstrap_admin.py --email admin@example.com --display-name Administrator
```

本地 PowerShell 也可以在 PostgreSQL 迁移后执行 Bootstrap。先让根 `.env` 中的 `DATABASE_URL` 指向宿主机可访问的 PostgreSQL，例如将 Compose 主机名 `postgres` 改为 `127.0.0.1`。

```powershell
. .\scripts\load-env.ps1 -Path .\.env
.\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv\Scripts\python.exe -m scripts.bootstrap_admin --email admin@example.com --display-name Administrator
```

Admin 通过 `POST /api/auth/login` 获取 Access Token，然后用 Bearer Token 调用 `POST /api/admin/invitations`，请求体为 `{"email":"learner@example.com"}`。生产环境的登录请求需要携带已配置的前端 `Origin`。响应中的 `token` 和相对路径 `invite_url` 仅显示一次；把前端地址接到相对路径前并安全地交给受邀人，例如 `http://127.0.0.1:3000/register#invite=...`。邀请绑定邮箱、7 天有效且只能使用一次。`GET /api/admin/invitations` 可查看状态，`DELETE /api/admin/invitations/{id}` 可撤销未使用的邀请。Admin 还可以通过 `GET /api/admin/users` 和 `PATCH /api/admin/users/{id}/status`（`{"status":"disabled"}` 或 `{"status":"active"}`）管理 learner。停用用户会撤销现有会话；这些管理接口不提供跨用户学习数据访问。

需要临时开放公开注册时，在根 `.env` 设置 `AUTH_PUBLIC_REGISTRATION_ENABLED=true`，关闭时改回 `false`。本地开发重新运行后端启动脚本。Compose 部署运行 `docker compose up -d backend`，让容器重新载入环境变量。生产部署应保持 `false`。现有用户仍可登录。

## LLM/RAG 离线评测

评测基础设施的使用方式、安全边界和结果说明见 [evals/README.md](evals/README.md)，正式验收记录见 [LLM/RAG 评测验收文档](docs/engineering/llm-rag-evaluation-acceptance.md)。Mock Smoke 不会调用远程模型，也不代表真实模型质量。

## 验证

Windows 上 pytest 默认临时目录可能没有权限。推荐使用仓库脚本，它会把 `TMP` 和 `TEMP` 固定到已忽略的 `.tmp/`：

```powershell
.\scripts\test.ps1
```

完整前端验证：

```powershell
cd frontend
npm run test:ui-routes
npm run test:unit
npm run lint
npm run build
npm run test:e2e -- --project=chromium
```

最近一次全板块回归的结果、未验证项和缺陷清单见 [全板块回归验收记录（2026-09-25）](docs/engineering/regression-acceptance-2026-09-25.md)。

Compose 配置校验：

```powershell
docker compose config
```

完整 Compose 重建与 smoke：

```powershell
.\scripts\verify-compose.ps1
```

注意：`docker compose config` 只验证配置可解析，不等于容器真实启动成功。`verify-compose.ps1` 会精确针对当前仓库的 Compose 项目执行 `down -v`，因此会删除该项目的 PostgreSQL 与 MinIO 卷，然后无缓存重建、启动并检查 8 个服务（`postgres`、`redis`、`minio`、`backend`、`worker`、`scheduler`、`mcp`、`frontend`）、HTTP 探针、迁移 head 和非 root UID。运行它需要 Docker Desktop Linux daemon。

前端镜像在构建阶段执行 `npm ci`，可用 `NPM_REGISTRY` 指定 npm registry（默认 `https://registry.npmjs.org/`）。受限网络中在根 `.env` 或 shell 中设置该变量即可让 Compose 构建走镜像源，例如 `NPM_REGISTRY=https://registry.npmmirror.com/`。

## 回归验收状态（2026-09-26 复核）

全板块回归验收的完整结论、未验证项与缺陷清单见 [全板块回归验收记录（2026-09-25）](docs/engineering/regression-acceptance-2026-09-25.md)。当前基线：

- 后端 `scripts/test.ps1`：`1354 passed / 0 failed / 2 warnings`。SQLite 并发提交测试预置 legacy conversation 后稳定通过；真实 PostgreSQL 并发请求返回 `[200, 409]`。三个 PostgreSQL 专项脚本均通过。MCP 入口回归用例已从红转绿。
- 前端：`test:ui-routes`、`test:unit`（26/26）、`ESLint`（0 error、1 warning）、Next.js 16.3.6 production build、Chromium E2E（47/47）通过。
- 真实 provider：`.env` 中 LLM/Vision/Embedding/Brave/Judge 密钥为空，本轮全部走确定性/mock 路径，remote 成功链路仍未验证。
- Alembic（2026-09-26 验收记录）：当时唯一 head 为 `20260831_0027`，SQLite 与 PostgreSQL 的迁移循环通过。当前 head 为 `20261007_0029`；本次已验证 SQLite 迁移，PostgreSQL 验证仍需在 Docker daemon 可用后执行。
- `npm audit --omit=dev --audit-level=high`：Next 16.3.6、sharp 0.35.4、eslint-config-next 16.3.6 后退出码 `0`，剩 1 项 moderate（低于门禁阈值）。
- Docker：Docker Desktop 29.3.1，镜像加速器生效；隔离项目 `learning-system-regression-20260926` 的 8 服务 Compose 重建、HTTP/MCP 探针、数据库 head 和非 root 检查通过，服务保持运行。
- 本页下方按日期的「稳定基线状态（2026-07-18）」「真实诊断状态（2026-07-18）」「真实文件上传状态（2026-07-18）」为历史记录，其中的测试数量、前端版本与迁移 head 已被本节取代。

## 稳定基线状态（2026-07-18）

- 后端 `compileall + pytest`：`218 passed, 1 warning`。
- 前端：`npm ci`、route contract、ESLint、Next.js 16 production build 均通过；Chromium E2E 为 `4 passed`。
- `npm audit --omit=dev --audit-level=high`：退出码 `0`，`0 high`、`0 critical`，仍有 Next.js 内嵌 PostCSS 引出的 `2 moderate`。
- Compose：无缓存重建和 7 服务 smoke 通过；弱开发凭据使 `/api/health/ready` 返回预期的 `503 not_ready`，不代表服务不可达。
- Draft PR 的 `backend-tests`、`frontend-quality`、`frontend-e2e`、`migration-postgres`、`docker-build` 五个 Job 全绿。

完整证据见 [稳定基线验收记录](docs/engineering/stable-baseline-acceptance-2026-07-18.md)。

## 真实诊断状态（2026-07-18）

版本化诊断模板、纯函数评分、原子幂等 onboarding 与四步真实用户表单已经完成。前端从受认证的 `GET /api/onboarding/diagnostic-template?domain=ai_app_dev` 加载安全模板，并用一次性 `request_id` 提交目标、偏好、自评和知识题；后端在一个事务中创建 Goal、BaselineDiagnostic、Initial Plan 和 State Snapshot。模板响应不包含正确答案、难度或内部权重。

当前验证为后端 `262 passed, 1 warning`，前端 route contract、ESLint、Next.js production build 通过，Chromium E2E `9 passed`，覆盖必答题拦截、双击防重、401 refresh 重放 ID 不变、网络失败后保留全部表单和相同 ID 手动重试。真实诊断未增加环境变量。

## 真实文件上传状态（2026-07-18）

真实文件闭环已经完成：`POST /api/documents` 只接受由 JWT Principal 归属的单个 multipart `UploadFile`，分块读取并限制大小，校验文件名、扩展名、MIME、magic/content 和解析器能力；支持 PDF、PPTX、常见图片、Markdown 与 TXT。对象存储或数据库失败会回滚文档并补偿清理对象。原 JSON `POST /api/documents/upload` 已标记 deprecated，但继续支持 Markdown 笔记并复用同一创建服务。

`0014` 增加处理元数据；Worker 维护 `pending → processing → success/failed`，基础设施失败在重试耗尽前回到 pending。文档列表和单项响应只返回安全状态字段，不返回 object key、chunk、内部堆栈或 provider 信息。前端设置页提供独立的文件拖拽/选择与 Markdown 笔记入口、本地校验、取消选择、防重复上传、状态轮询和身份切换隔离。

当前验证为后端 `295 passed, 1 warning`，前端 route contract、ESLint、Next.js production build 通过，Chromium E2E `15 passed`。其中上传 E2E 覆盖 FormData boundary、成功/失败轮询、重新选择竞态、身份切换、非法文件、服务端拒绝和双击防重。本阶段没有新增环境变量。

长期记忆、LangGraph checkpointer、多轮历史、混合 RAG、RRF/rerank 和新 Agent 不在当前实施范围内；remote embedding/LLM/Brave 的真实 key smoke、生产告警与人工重放仍待外部环境验收。

`NEXT_PUBLIC_API_BASE_URL` is a frontend build-time value. Set it in the shell or a root `.env` file before `docker compose build` when the browser must call a non-default API URL. Changing only the running container environment cannot rewrite the already-built browser bundle; the local default is `http://127.0.0.1:8000`.

Compose loads `.env.example` as documented defaults and then an optional root `.env`. Provider keys and service credentials can also be supplied directly from the shell; shell/root `.env` values override the examples for backend, worker, scheduler, and MCP together. Production mode intentionally remains not-ready while database/MinIO credentials use their development defaults or required LLM, embedding, vision, or search credentials are missing.

For the bundled PostgreSQL service, set `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`, plus a matching `DATABASE_URL` for the application services. `MINIO_ACCESS_KEY` and `MINIO_SECRET_KEY` configure both MinIO itself and the application clients.

## MCP Server

MCP 提供只读官方来源检索，以及用于图片、PDF 和 PPTX 理解的 `ocr_image` 与 `parse_document`：

```powershell
.\.venv\Scripts\python.exe -m backend.app.mcp_server
```

Streamable HTTP 端点默认为 `http://127.0.0.1:8001/mcp`；Docker Compose 同样映射到宿主机 `8001` 端口。只有需要改变监听地址时才设置 `MCP_HOST` 和 `MCP_PORT`。

## DeepSeek 与智谱配置

真实密钥只写入项目根目录 `.env`：

```env
LLM_PROVIDER=deepseek
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=替换为DeepSeek密钥
LLM_MODEL=deepseek-v4-flash
DEEPSEEK_FLASH_MODEL=deepseek-v4-flash
DEEPSEEK_PRO_MODEL=deepseek-v4-pro
DEEPSEEK_REASONING_EFFORT=high

VISION_ENABLED=true
VISION_BASE_URL=https://open.bigmodel.cn/api/paas/v4
VISION_API_KEY=替换为智谱密钥
VISION_MODEL=glm-4.5v
```

Tutor chat 默认使用 Flash。调用 `/api/tutor/chat` 或 `/api/tutor/chat/stream` 时可增加 `"model_tier": "pro"` 处理复杂推理；grounding 修复也固定使用 Pro。两个档位都会开启 DeepSeek thinking，但系统只把最终 `content` 写入会话。

视觉凭据与文本模型完全分离。文档上传和 MCP 的 `ocr_image`/`parse_document` 只使用 `VISION_*`，不会把图片或智谱请求发送到 DeepSeek。

Embedding 也必须独立设置 `EMBEDDING_BASE_URL`、`EMBEDDING_API_KEY`、`EMBEDDING_MODEL` 与 `EMBEDDING_DIMENSIONS`，不要指向 DeepSeek。切换 embedding provider、model 或 dimensions 后，需要按照项目 reset/reseed 流程重建 RAG 索引。

直接运行 `scripts/dev-backend.ps1` 时，脚本会读取根 `.env`；当前 PowerShell 会话中已设置的同名变量优先。Docker Compose 也会读取根 `.env`。

## Runtime Configuration

### 用户 API 密钥存储

Docker/Linux 使用 `SECRET_STORE_BACKEND=postgres_encrypted`，通过现有
`SecretCipher`（AES-256-GCM）加密后保存到 PostgreSQL 的 `encrypted_secrets`。
`user_secret_references` 仅保存用户、模型或 MCP 槽位的密钥引用。每次读写使用独立短会话；
API 与 Worker 使用相同 factory 和持久化数据。密钥接口只返回配置状态和掩码。

首次配置时生成一次 32 字节主密钥，将结果保存到 Git 忽略的根 `.env` 中：

```powershell
.\.venv\Scripts\python.exe -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

```env
SECRET_STORE_BACKEND=postgres_encrypted
SECRET_STORE_MASTER_KEY=<上一步生成的值>
SECRET_STORE_KEY_VERSION=1
```

重启及重建镜像必须沿用相同主密钥和版本。缺失或非法主密钥、backend 或版本会在初始化时报错；
不会在应用启动时随机生成密钥。主密钥不随数据库保存，须单独保管；丢失或更换会导致旧密文无法解密。
本轮不实现密钥轮换。原生 Windows 仍可显式选择 `SECRET_STORE_BACKEND=windows`。
Docker 中的 backend、worker、scheduler 和 mcp 继承相同配置。

页面先保存模型信息，再保存密钥；测试连接使用已持久化配置，请先点击保存，再测试连接。
历史 Windows 凭据不会自动导入 Docker，需要重新填写并保存一次。

LLM Gateway uses `LLM_MAX_RETRIES` for short transient HTTP retries before returning `runtime_metadata.llm.mode=degraded`.

Celery document ingestion uses a durable database Outbox. The `scheduler` Compose service runs Celery Beat and republishes due or stale-leased events. `DOCUMENT_OUTBOX_DISPATCH_INTERVAL_SECONDS` controls the scan interval, `DOCUMENT_OUTBOX_DISPATCH_LEASE_SECONDS` controls the publish lease, and `DOCUMENT_PROCESSING_MAX_ATTEMPTS` / `DOCUMENT_PROCESSING_RETRY_DELAY_SECONDS` control processing retry convergence.

Document uploads are bounded at the raw request, decoded file, parser, and embedding-work layers. `DOCUMENT_MAX_REQUEST_BYTES` limits the request before JSON parsing, `DOCUMENT_MAX_UPLOAD_BYTES` limits decoded content, `DOCUMENT_MAX_PDF_PAGES` / `DOCUMENT_MAX_IMAGE_PIXELS` limit parser work, and `DOCUMENT_MAX_EXTRACTED_CHARS` / `DOCUMENT_MAX_CHUNKS` bound decompressed text and embedding quota.

Production-like deployments should set `APP_ENV=production` and check readiness before routing traffic:

```powershell
curl http://127.0.0.1:8000/api/health/ready
```

`/api/health/ready` returns `503` with a `missing` list when production configuration is incomplete or unsafe and an `unavailable` list when a configured database, Redis, or MinIO dependency cannot be reached. Production also requires the real provider modes (`celery`, `minio`, `openai`, `pgvector`, `brave`, and `tesseract`). `READINESS_PROBE_TIMEOUT_SECONDS` bounds each dependency probe. The default `tutor/tutor` database credentials and `minioadmin/minioadmin` MinIO credentials in `.env.example` are development examples and are intentionally rejected in production readiness checks.

The backend, worker, and scheduler reuse one backend image and run as UID `10001`; the frontend runs as the non-root `node` user.

## Assessment, mastery, and planning V2

Assessment creation (`POST /api/assessments` and `/api/assessments/phase`) requires a client-generated UUID `request_id`. Reusing it with the same payload returns the original public assessment; changing the payload returns `409 assessment.request_id_payload_conflict`. Submission also uses UUID idempotency and returns either `graded` or `review_required`, with public grading mode, confidence, mastery updates, observer decision, and a proposed-only plan adjustment.

Correct options, reference answers, complete rubrics, raw provider responses, prompts, and submitted answer text remain internal. Choice responses contain option IDs and labels only. Open and scenario responses are graded remotely only when configured; hybrid mode otherwise uses deterministic fallback or marks the result for human review.

The V2 evaluation fixtures are sanitized JSONL records under `evaluation/assessment_v2`. Run the deterministic gate locally with:

```powershell
.\.venv\Scripts\python.exe scripts\run-assessment-v2-evals.py
```

Set `ASSESSMENT_REMOTE_EVAL_ENABLED=true` only when deliberately running the opt-in remote evaluation gate with the same sanitized fixtures. Assessment V2 environment variables are documented in `.env.example`, including generator/grader mode, grading lease duration, and maximum grading attempts.
